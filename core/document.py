"""Document reading helpers shared by the engine and the UI.

Supports plain-text files (UTF-8 with or without BOM, then CP1256) and Word
``.docx`` documents (paragraphs and tables), returning clean text plus a small
metadata dictionary for the workspace summary.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

from core.book import Block, is_scene_break, looks_like_heading, plain

TEXT_EXTENSIONS = {".txt", ".md", ".text"}
DOCX_EXTENSIONS = {".docx"}
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | DOCX_EXTENSIONS


@dataclass
class Document:
    path: str
    text: str
    encoding: str = "utf-8"
    meta: dict = field(default_factory=dict)
    blocks: list = field(default_factory=list)   # core.book.Block, in reading order
    assets: dict = field(default_factory=dict)   # image name -> bytes

    @property
    def name(self) -> str:
        return os.path.basename(self.path)

    @property
    def words(self) -> int:
        return int(self.meta.get("words") or len(self.text.split()))

    @property
    def characters(self) -> int:
        return int(self.meta.get("characters") or len(self.text))

    @property
    def warnings(self) -> list[str]:
        """What the translation will not contain, in words for the user."""
        return list(self.meta.get("warnings") or [])

    @property
    def paragraphs(self) -> int:
        return int(self.meta.get("paragraphs") or len([p for p in self.text.split("\n") if p.strip()]))


def is_supported(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in SUPPORTED_EXTENSIONS


def _arabic_letter_share(text: str) -> float:
    letters = [char for char in text if char.isalpha()]
    if not letters:
        return 0.0
    arabic = sum(1 for char in letters if "\u0600" <= char <= "\u06FF")
    return arabic / len(letters)


def _decode_text(raw: bytes) -> tuple[str, str] | tuple[None, None]:
    """Decode a text file and report the encoding that was actually used."""
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        try:
            return raw.decode("utf-16"), "utf-16"
        except UnicodeDecodeError:
            pass
    if raw.startswith(b"\xef\xbb\xbf"):
        try:
            return raw.decode("utf-8-sig"), "utf-8-sig"
        except UnicodeDecodeError:
            pass
    try:
        return raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        pass

    # Arabic Windows files decode as CP1256; Western legacy files also decode
    # without error, so only accept CP1256 when it really produces Arabic text.
    try:
        candidate = raw.decode("cp1256")
        if _arabic_letter_share(candidate) >= 0.20:
            return candidate, "cp1256"
    except UnicodeDecodeError:
        pass
    try:
        return raw.decode("cp1252"), "cp1252"
    except UnicodeDecodeError:
        pass
    return raw.decode("latin-1"), "latin-1"


def read_text_file(path: str) -> tuple[str, str]:
    """Return ``(text, encoding)`` or raise ``ValueError`` when undecodable."""
    with open(path, "rb") as handle:
        raw = handle.read()
    text, encoding = _decode_text(raw)
    if text is None:
        raise ValueError("Unsupported text encoding (expected UTF-8 or CP1256).")
    return text, encoding


# ── Plain text → blocks ─────────────────────────────────────────────────────
def _is_hard_wrapped(groups: list[list[str]]) -> bool:
    """Detect text whose paragraphs were wrapped at a fixed width (e.g. e-texts)."""
    inner = [line for group in groups if len(group) >= 3 for line in group[:-1]]
    if len(inner) < 6 or len(inner) < 0.5 * sum(len(group) for group in groups):
        return False
    regular = sum(1 for line in inner if 45 <= len(line) <= 100)
    ended = sum(1 for line in inner if line.rstrip().endswith((".", "!", "?", "؟", '"', "”", "»")))
    return regular >= 0.85 * len(inner) and ended <= 0.35 * len(inner)


def blocks_from_text(text: str) -> list[Block]:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    groups = [[line.strip() for line in part.split("\n") if line.strip()]
              for part in re.split(r"\n\s*\n", normalized)]
    groups = [group for group in groups if group]
    if _is_hard_wrapped(groups):
        lines = [" ".join(group) for group in groups]
    else:
        lines = [line for group in groups for line in group]

    blocks = []
    for line in lines:
        markdown = re.match(r"^(#{1,6})\s+(.+)$", line)
        if is_scene_break(line):
            blocks.append(Block("break"))
        elif markdown:
            blocks.append(Block("heading", markdown.group(2).strip(), level=len(markdown.group(1))))
        elif looks_like_heading(line):
            blocks.append(Block("heading", line, level=1))
        else:
            blocks.append(Block("paragraph", line))
    return blocks


# ── Word → blocks ───────────────────────────────────────────────────────────
# Containers that Word puts around content. Their text belongs to the book.
_BLOCK_WRAPPERS = {"sdt", "sdtContent", "customXml", "ins", "moveTo"}
_INLINE_WRAPPERS = _BLOCK_WRAPPERS | {"hyperlink", "smartTag", "fldSimple", "dir", "bdo"}
# Text the reader of the document does not see, or that Word generates itself.
_IGNORED = {"del", "moveFrom", "Fallback"}


def _tag(element) -> str:
    return element.tag.split("}")[-1] if isinstance(element.tag, str) else ""


def _is_contents_table(element) -> bool:
    """A generated table of contents: Word rebuilds it from the headings."""
    return _tag(element) == "sdt" and any(
        _tag(node) == "docPartGallery" and "Table of Contents" in node.attrib.values()
        for properties in element if _tag(properties) == "sdtPr" for node in properties.iter())


def _is_ignored(element) -> bool:
    return any(_tag(parent) in _IGNORED or _is_contents_table(parent) for parent in element.iterancestors())


def _children(element, wanted: set[str], wrappers: set[str]):
    """Children of the wanted kinds in reading order, looking inside wrappers."""
    for child in element:
        tag = _tag(child)
        if tag in wanted:
            yield child
        elif tag in wrappers and not _is_contents_table(child):
            yield from _children(child, wanted, wrappers)


def _read_notes(document, kind: str, prefix: str) -> dict[str, str]:
    """Return ``{prefix + id: text}`` for real notes (separators are skipped)."""
    from lxml import etree

    for rel in document.part.rels.values():
        if rel.reltype.endswith(f"/{kind}") and not rel.is_external:
            root = etree.fromstring(rel.target_part.blob, etree.XMLParser(resolve_entities=False))
            notes = {}
            for note in root:
                attributes = {name.split("}")[-1]: value for name, value in note.attrib.items()}
                if attributes.get("type") in ("separator", "continuationSeparator", "continuationNotice"):
                    continue
                text = "".join(node.text or "" for node in note.iter()
                               if _tag(node) == "t" and not _is_ignored(node)).strip()
                if text and attributes.get("id"):
                    notes[prefix + attributes["id"]] = text
            return notes
    return {}


def _list_style(paragraph) -> str:
    """Name of the built-in Word style that reproduces a list paragraph."""
    name = paragraph.style.name if paragraph.style is not None else ""
    if name.startswith("List ") and name != "List Paragraph":
        return name
    properties = paragraph._p.pPr
    if properties is None or properties.numPr is None or properties.numPr.numId is None:
        return ""
    number, indent = properties.numPr.numId.val, properties.numPr.ilvl
    level = indent.val if indent is not None else 0
    try:
        root = paragraph.part.numbering_part.element
        abstract = root.xpath(f"w:num[@w:numId='{number}']/w:abstractNumId/@w:val")[0]
        formats = root.xpath(
            f"w:abstractNum[@w:abstractNumId='{abstract}']/w:lvl[@w:ilvl='{level}']/w:numFmt/@w:val")
        return "List Bullet" if formats and formats[0] == "bullet" else "List Number"
    except Exception:  # noqa: BLE001 - damaged numbering must not block the book
        return "List Bullet"


def _paragraph_markup(paragraph, notes: dict[str, str], read: set) -> tuple[str, list[str]]:
    """Paragraph text with ``<b>/<i>`` tags and ``{{fnN}}`` markers.

    Every text element used is added to ``read``, so the caller can tell what was missed.
    """
    from docx.text.run import Run

    pieces: list[list] = []   # [text, bold, italic]
    used: list[str] = []
    for element in _children(paragraph._p, {"r"}, _INLINE_WRAPPERS):
        run = Run(element, paragraph)
        text = run.text
        for child in element:
            tag = _tag(child)
            if tag == "t":
                read.add(child)
            elif tag in ("footnoteReference", "endnoteReference"):
                number = next((v for k, v in child.attrib.items() if k.endswith("}id")), "")
                number = ("e" if tag == "endnoteReference" else "") + number
                if number in notes:
                    text += f"{{{{fn{number}}}}}"
                    used.append(number)
        if not text:
            continue
        style = (bool(run.bold), bool(run.italic))
        if not text.strip() and pieces:
            style = (pieces[-1][1], pieces[-1][2])
        if pieces and (pieces[-1][1], pieces[-1][2]) == style:
            pieces[-1][0] += text
        else:
            pieces.append([text, *style])

    out = ""
    for text, bold, italic in pieces:
        core = text.strip()
        if not core:
            out += text
            continue
        lead, tail = text[:len(text) - len(text.lstrip())], text[len(text.rstrip()):]
        if italic:
            core = f"<i>{core}</i>"
        if bold:
            core = f"<b>{core}</b>"
        out += lead + core + tail
    return out.strip(), used


def _heading_level(paragraph) -> int:
    name = (paragraph.style.name or "") if paragraph.style is not None else ""
    if name == "Title":
        return 1
    match = re.match(r"Heading (\d)", name, re.I)
    return int(match.group(1)) if match else 0


def _missed_text(document, read: set) -> list[str]:
    """Warnings about visible text that is not in the blocks."""
    from docx.oxml.ns import qn

    warnings = []
    missed = [node.text.strip() for node in document.element.body.iter(qn("w:t"))
              if node not in read and (node.text or "").strip() and not _is_ignored(node)]
    if missed:
        sample = " ".join(missed)
        warnings.append(f"{len(sample.split())} word(s) of the document could not be read and will be missing "
                        f"from the translation: “{sample[:120]}”")
    for section in document.sections:
        for part in (section.header, section.footer):
            if not part.is_linked_to_previous and re.search(
                    r"[^\W\d_]{2}", " ".join(paragraph.text for paragraph in part.paragraphs)):
                warnings.append("Page headers and footers are not translated.")
                return warnings
    return warnings


def _read_docx(path: str) -> tuple[list[Block], dict[str, bytes], list[str]]:
    from docx import Document as DocxDocument
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.text.paragraph import Paragraph

    document = DocxDocument(path)
    notes = {**_read_notes(document, "footnotes", ""), **_read_notes(document, "endnotes", "e")}
    blocks: list[Block] = []
    assets: dict[str, bytes] = {}
    read: set = set()
    table_number = 0

    def add_notes(used) -> None:
        for number in used:
            blocks.append(Block("footnote", notes[number], data={"note": number}))

    def add_images(paragraph) -> None:
        for drawing in paragraph._p.xpath(".//w:drawing"):
            if next(drawing.iterancestors(qn("w:p"))) is not paragraph._p:
                continue   # inside a text box, which is read on its own
            for rel_id in drawing.xpath(".//a:blip/@r:embed"):
                part = document.part.related_parts.get(rel_id)
                if part is None:
                    continue
                name = os.path.basename(str(part.partname))
                assets[name] = part.blob
                extent = drawing.xpath(".//wp:extent/@cx")
                blocks.append(Block("image", data={"name": name, "cx": int(extent[0]) if extent else 0}))

    def add_paragraph(element) -> None:
        paragraph = Paragraph(element, document)
        text, used = _paragraph_markup(paragraph, notes, read)
        add_images(paragraph)
        if plain(text) or used:
            level = _heading_level(paragraph)
            align = {WD_ALIGN_PARAGRAPH.CENTER: "center"}.get(paragraph.alignment, "")
            if is_scene_break(plain(text)):
                blocks.append(Block("break"))
            elif level or looks_like_heading(text):
                blocks.append(Block("heading", re.sub(r"</?[ib]>", "", text), level=level or 1, align=align))
            else:
                name = paragraph.style.name if paragraph.style is not None else ""
                style = name if name in ("Quote", "Intense Quote") else _list_style(paragraph)
                blocks.append(Block("paragraph", text, style=style, align=align))
            add_notes(used)
        for box in element.iter(qn("w:txbxContent")):
            if next(box.iterancestors(qn("w:p"))) is element and not _is_ignored(box):
                add_content(box)

    def add_table(element) -> None:
        nonlocal table_number
        table_number += 1
        number = table_number
        for row in _children(element, {"tr"}, _BLOCK_WRAPPERS):
            cells, used = [], []
            for cell in _children(row, {"tc"}, _BLOCK_WRAPPERS):
                parts = []
                for paragraph in cell.iter(qn("w:p")):
                    if _is_ignored(paragraph):
                        continue
                    text, references = _paragraph_markup(Paragraph(paragraph, document), notes, read)
                    parts.append(re.sub(r"</?[ib]>", "", text))
                    used += references
                cells.append(re.sub(r"\s+", " ", " ".join(parts)).strip().replace("|", "/"))
            if any(cells):
                blocks.append(Block("row", " | ".join(cells), data={"table": number}))
                add_notes(used)

    def add_content(container) -> None:
        # In document order, so tables and text boxes keep their position.
        for child in _children(container, {"p", "tbl"}, _BLOCK_WRAPPERS):
            if _tag(child) == "p":
                add_paragraph(child)
            else:
                add_table(child)

    add_content(document.element.body)
    return blocks, assets, _missed_text(document, read)


def read_document(path: str) -> Document:
    """Read a supported document and compute lightweight statistics."""
    extension = os.path.splitext(path)[1].lower()
    if not os.path.exists(path):
        raise FileNotFoundError(path)

    assets: dict[str, bytes] = {}
    warnings: list[str] = []
    if extension in DOCX_EXTENSIONS:
        blocks, assets, warnings = _read_docx(path)
        text = "\n".join(plain(block.text) for block in blocks if block.kind != "image")
        encoding = "docx"
    elif extension in TEXT_EXTENSIONS or extension == "":
        text, encoding = read_text_file(path)
        blocks = blocks_from_text(text)
    else:
        raise ValueError(f"Unsupported document type: {extension or 'unknown'}")

    paragraphs = [line for line in text.splitlines() if line.strip()]
    try:
        size = os.path.getsize(path)
    except OSError:
        size = 0
    meta = {
        "words": len(text.split()),
        "characters": len(text),
        "paragraphs": len(paragraphs),
        "encoding": encoding,
        "extension": extension,
        "size": size,
        "warnings": warnings,
    }
    return Document(path=path, text=text, encoding=encoding, meta=meta, blocks=blocks, assets=assets)


__all__ = [
    "TEXT_EXTENSIONS",
    "DOCX_EXTENSIONS",
    "SUPPORTED_EXTENSIONS",
    "Document",
    "is_supported",
    "blocks_from_text",
    "read_text_file",
    "read_document",
]

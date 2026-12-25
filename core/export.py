"""Print-ready Word, EPUB 3 and plain-text output built from a book project."""

from __future__ import annotations

import html
import io
import mimetypes
import os
import uuid
import zipfile
from datetime import datetime, timezone

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Emu, Inches, Pt, RGBColor

from core.book import Block, inline_runs, plain

_PAGE = (Inches(6), Inches(9))
_AFTER_BIDI = tuple(f"w:{name}" for name in (
    "adjustRightInd", "snapToGrid", "spacing", "ind", "contextualSpacing", "mirrorIndents", "suppressOverlap",
    "jc", "textDirection", "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr",
    "sectPr", "pPrChange"))
_NOTES_TITLE = {"ar": "الهوامش", "en": "Notes", "fr": "Notes", "de": "Anmerkungen", "es": "Notas"}


def translated_blocks(project) -> list[tuple[Block, str]]:
    """``(block, translation)`` in reading order; stops at the first untranslated text."""
    texts: dict[int, list[str]] = {}
    pending = None
    for unit in project.units():
        if not unit.text:
            pending = unit.block
            break
        texts.setdefault(unit.block, []).append(unit.text)
    result = []
    for index, block in enumerate(project.blocks()):
        if pending is not None and index >= pending:
            break
        if block.kind in ("break", "image"):
            result.append((block, ""))
        elif index in texts:
            result.append((block, " ".join(texts[index])))
    while pending is not None and result and result[-1][0].kind == "break":
        result.pop()
    return result


class _Notes:
    """Numbers footnotes through the book and hands them out chapter by chapter."""

    def __init__(self, items):
        self.texts = {b.data.get("note"): text for b, text in items if b.kind == "footnote"}
        self.numbers: dict[str, int] = {}
        self.waiting: list[str] = []

    def number(self, note: str) -> int:
        if note not in self.numbers:
            self.numbers[note] = len(self.numbers) + 1
            self.waiting.append(note)
        return self.numbers[note]

    def flush(self) -> list[tuple[int, str]]:
        ready = [(self.numbers[note], self.texts.get(note, "")) for note in self.waiting]
        self.waiting = []
        return [item for item in ready if item[1]]


# ── Word ────────────────────────────────────────────────────────────────────
def _set_rtl(paragraph) -> None:
    properties = paragraph._p.get_or_add_pPr()
    if properties.find(qn("w:bidi")) is None:
        properties.insert_element_before(OxmlElement("w:bidi"), *_AFTER_BIDI)


def _style_font(style, name: str, size: float, rtl: bool) -> None:
    """Set Latin and complex-script (Arabic) font and size together."""
    style.font.name = name
    style.font.size = Pt(size)
    properties = style.element.get_or_add_rPr()
    fonts = properties.find(qn("w:rFonts"))
    for theme in ("asciiTheme", "hAnsiTheme", "cstheme", "eastAsiaTheme"):
        fonts.attrib.pop(qn(f"w:{theme}"), None)
    fonts.set(qn("w:cs"), name)
    fonts.set(qn("w:eastAsia"), name)
    if rtl:
        size_cs = properties.find(qn("w:szCs"))
        if size_cs is None:
            size_cs = OxmlElement("w:szCs")
            properties.find(qn("w:sz")).addnext(size_cs)
        size_cs.set(qn("w:val"), str(int(size * 2)))


def _add_runs(paragraph, text: str, rtl: bool, notes: _Notes | None = None) -> None:
    for piece, bold, italic, note in inline_runs(text):
        if note:
            if notes is None or note not in notes.texts:
                continue
            run = paragraph.add_run(str(notes.number(note)))
            run.font.superscript = True
        else:
            run = paragraph.add_run(piece)
            run.bold = bold or None
            run.italic = italic or None
        if rtl:
            run.font.rtl = True
            if bold:
                run.font.cs_bold = True
            if italic:
                run.font.cs_italic = True


def _page_number(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    paragraph._p.append(field)


def write_docx(project, path: str) -> None:
    items = translated_blocks(project)
    language = project.get("target_lang") or "en"
    rtl = language == "ar"
    font = "Times New Roman" if rtl else "Georgia"
    notes = _Notes(items)

    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = _PAGE
    section.left_margin = section.right_margin = Inches(0.8)
    section.top_margin = section.bottom_margin = Inches(0.85)
    _page_number(section.footer.paragraphs[0])

    normal = document.styles["Normal"]
    _style_font(normal, font, 14 if rtl else 11, rtl)
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.line_spacing = 1.35
    normal.paragraph_format.widow_control = True
    for level in range(1, 7):
        style = document.styles[f"Heading {level}"]
        _style_font(style, font, max(12, 22 - 3 * level) + (2 if rtl else 0), rtl)
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.paragraph_format.space_before = Pt(36 if level == 1 else 18)
        style.paragraph_format.space_after = Pt(18 if level == 1 else 10)

    after_opening = True   # the first paragraph after a heading or break is not indented
    empty = True
    table = None

    def finish(paragraph) -> None:
        if rtl:
            _set_rtl(paragraph)

    def add_notes() -> None:
        ready = notes.flush()
        if not ready:
            return
        title = document.add_paragraph(style="Heading 4")
        _add_runs(title, _NOTES_TITLE.get(language, "Notes"), rtl)
        finish(title)
        for number, text in ready:
            paragraph = document.add_paragraph()
            _add_runs(paragraph, f"{number}. {plain(text)}", rtl)
            finish(paragraph)

    for block, text in items:
        if block.kind == "footnote":
            continue
        if block.kind != "row":
            table = None
        if block.kind == "image":
            data = project.asset(block.data.get("name", ""))
            if data:
                width = min(int(block.data.get("cx") or Inches(4)), int(Inches(4.3)))
                try:
                    document.add_picture(io.BytesIO(data), width=Emu(width))
                    document.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
                except Exception:  # noqa: BLE001 - formats python-docx cannot embed (EMF, SVG)
                    document.add_paragraph("[image]").alignment = WD_ALIGN_PARAGRAPH.CENTER
            after_opening = True
        elif block.kind == "break":
            paragraph = document.add_paragraph("* * *")
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_before = paragraph.paragraph_format.space_after = Pt(12)
            after_opening = True
        elif block.kind == "row":
            cells = [cell.strip() for cell in text.split("|")]
            if table is None or table[0] != block.data.get("table") or len(cells) != len(table[1].columns):
                table = (block.data.get("table"), document.add_table(rows=0, cols=len(cells)))
                table[1].style = "Table Grid"
                if rtl:
                    table[1]._tbl.tblPr.insert_element_before(
                        OxmlElement("w:bidiVisual"), "w:tblStyleRowBandSize", "w:tblStyleColBandSize", "w:tblW",
                        "w:jc", "w:tblCellSpacing", "w:tblInd", "w:tblBorders", "w:shd", "w:tblLayout",
                        "w:tblCellMar", "w:tblLook")
            for cell, value in zip(table[1].add_row().cells, cells):
                _add_runs(cell.paragraphs[0], value, rtl, notes)
                finish(cell.paragraphs[0])
            after_opening = True
        elif block.kind == "heading":
            level = min(6, max(1, block.level))
            if level == 1:
                add_notes()
            paragraph = document.add_paragraph(style=f"Heading {level}")
            _add_runs(paragraph, text, rtl, notes)
            paragraph.paragraph_format.page_break_before = level == 1 and not empty
            if level == 1 or block.align == "center":
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            finish(paragraph)
            after_opening = True
        else:
            try:
                paragraph = document.add_paragraph(style=block.style or None)
            except KeyError:
                paragraph = document.add_paragraph()
            for index, line in enumerate(text.split("\n")):
                if index:
                    paragraph.add_run().add_break(WD_BREAK.LINE)
                _add_runs(paragraph, line, rtl, notes)
            if block.align == "center":
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif "\n" not in text:
                # Justified. (In a bidi paragraph Word swaps left and right, so "right" would
                # push Arabic to the left edge.)
                paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            if not block.style and block.align != "center" and not after_opening:
                paragraph.paragraph_format.first_line_indent = Inches(0.25)
            finish(paragraph)
            after_opening = False
        empty = False
    add_notes()

    document.core_properties.title = project.get("name") or ""
    document.core_properties.language = language
    document.core_properties.comments = "Translated with Secure Translator Pro"
    document.save(path)


# ── Plain text ──────────────────────────────────────────────────────────────
def write_txt(project, path: str) -> None:
    lines = []
    for block, text in translated_blocks(project):
        if block.kind == "break":
            lines.append("* * *")
        elif block.kind == "footnote":
            lines.append(f"[{plain(text)}]")
        elif text:
            lines.append(plain(text))
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n\n".join(lines))


# ── EPUB 3 ──────────────────────────────────────────────────────────────────
_CSS = """body{font-family:serif;line-height:1.6;margin:5%}
h1,h2{text-align:center;margin:2em 0 1.2em;line-height:1.3}
p{margin:0;text-indent:1.4em;text-align:justify}
h1+p,h2+p,h3+p,.break+p,p.first,p.center,p.note{text-indent:0}
p.center,.break{text-align:center}.break{margin:1.2em 0;text-indent:0}
blockquote{margin:1em 8%}img{max-width:100%}.image{text-align:center;margin:1em 0;text-indent:0}
table{border-collapse:collapse;margin:1em auto}td{border:1px solid #888;padding:.3em .6em}
sup{line-height:0}.notes{margin-top:2em;border-top:1px solid #888;padding-top:1em;font-size:.9em}"""

_CONTAINER = """<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>
<rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>"""


def _xhtml_runs(text: str, notes: _Notes) -> str:
    out = []
    for piece, bold, italic, note in inline_runs(text):
        if note:
            if note in notes.texts:
                number = notes.number(note)
                out.append(f'<sup><a epub:type="noteref" id="ref{number}" href="#note{number}">{number}</a></sup>')
            continue
        value = html.escape(piece, quote=False).replace("\n", "<br/>")
        if italic:
            value = f"<em>{value}</em>"
        if bold:
            value = f"<strong>{value}</strong>"
        out.append(value)
    return "".join(out)


def _clean_xml(text: str) -> str:
    """Drop control characters that make XHTML invalid."""
    return "".join(ch for ch in text if ch in "\t\n\r" or ord(ch) >= 32)


def write_epub(project, path: str) -> None:
    items = translated_blocks(project)
    language = project.get("target_lang") or "en"
    direction = "rtl" if language == "ar" else "ltr"
    title = html.escape(project.get("name") or "Book")
    notes = _Notes(items)

    chapters: list[dict] = []
    images: list[str] = []
    body: list[str] = []
    chapter_title = ""
    open_row = None   # table id
    open_list = ""

    def close_groups() -> None:
        nonlocal open_row, open_list
        if open_row is not None:
            body.append("</table>")
            open_row = None
        if open_list:
            body.append(f"</{open_list}>")
            open_list = ""

    def close_chapter() -> None:
        close_groups()
        ready = notes.flush()
        if ready:
            body.append('<div class="notes">' + "".join(
                f'<aside epub:type="footnote" id="note{n}"><p class="note"><a href="#ref{n}">{n}</a>. '
                f"{html.escape(plain(t), quote=False)}</p></aside>" for n, t in ready) + "</div>")
        if body:
            chapters.append({"title": chapter_title, "body": "\n".join(body)})
            body.clear()

    for block, text in items:
        if block.kind == "footnote":
            continue
        list_tag = {"List Bullet": "ul", "List Number": "ol"}.get(block.style[:11].strip(), "")
        if block.kind != "row" and open_row is not None or open_list and open_list != list_tag:
            close_groups()
        if block.kind == "heading":
            # Consecutive headings ("Part One" / "Chapter One") share one page.
            if block.level == 1 and any(not part.startswith("<h") for part in body):
                close_chapter()
                chapter_title = ""
            if block.level == 1:
                chapter_title = " — ".join(x for x in (chapter_title, plain(text)) if x)
            level = min(6, max(1, block.level))
            body.append(f"<h{level}>{_xhtml_runs(text, notes)}</h{level}>")
        elif block.kind == "break":
            body.append('<p class="break">* * *</p>')
        elif block.kind == "image":
            name = block.data.get("name", "")
            kind = mimetypes.guess_type(name)[0] or ""
            if kind in ("image/png", "image/jpeg", "image/gif", "image/svg+xml"):
                if name not in images:
                    images.append(name)
                body.append(f'<p class="image"><img src="images/{html.escape(name)}" alt=""/></p>')
        elif block.kind == "row":
            if open_row != block.data.get("table"):
                close_groups()
                open_row = block.data.get("table")
                body.append("<table>")
            body.append("<tr>" + "".join(f"<td>{_xhtml_runs(c.strip(), notes)}</td>" for c in text.split("|")) + "</tr>")
        elif list_tag:
            if not open_list:
                open_list = list_tag
                body.append(f"<{list_tag}>")
            body.append(f"<li>{_xhtml_runs(text, notes)}</li>")
        elif "Quote" in block.style:
            body.append(f"<blockquote><p>{_xhtml_runs(text, notes)}</p></blockquote>")
        else:
            css = ' class="center"' if block.align == "center" else ""
            body.append(f"<p{css}>{_xhtml_runs(text, notes)}</p>")
    close_chapter()

    def page(name: str, content: str) -> str:
        return _clean_xml(
            '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE html>\n'
            f'<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" '
            f'lang="{language}" xml:lang="{language}" dir="{direction}"><head><title>{name}</title>'
            f'<link rel="stylesheet" type="text/css" href="style.css"/></head><body>\n{content}\n</body></html>')

    manifest = ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
                '<item id="css" href="style.css" media-type="text/css"/>']
    spine, links = [], []
    for number, chapter in enumerate(chapters, 1):
        manifest.append(f'<item id="c{number}" href="c{number}.xhtml" media-type="application/xhtml+xml"/>')
        spine.append(f'<itemref idref="c{number}"/>')
        links.append(f'<li><a href="c{number}.xhtml">{html.escape(chapter["title"]) or title}</a></li>')
    for number, name in enumerate(images, 1):
        manifest.append(f'<item id="i{number}" href="images/{html.escape(name)}" '
                        f'media-type="{mimetypes.guess_type(name)[0]}"/>')
    identifier = project.get("epub_id")
    if not identifier:
        identifier = f"urn:uuid:{uuid.uuid4()}"
        project.set("epub_id", identifier)
    package = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">'
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f'<dc:identifier id="id">{identifier}</dc:identifier><dc:title>{title}</dc:title>'
        f'<dc:language>{language}</dc:language><meta property="dcterms:modified">'
        f'{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}</meta></metadata>'
        f'<manifest>{"".join(manifest)}</manifest>'
        f'<spine page-progression-direction="{direction}">{"".join(spine)}</spine></package>')
    nav = page(title, f'<nav epub:type="toc"><h1>{title}</h1><ol>{"".join(links)}</ol></nav>')

    temporary = path + ".tmp"
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
        # The specification requires this entry first and uncompressed.
        archive.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        archive.writestr("META-INF/container.xml", _CONTAINER)
        archive.writestr("OEBPS/content.opf", _clean_xml(package))
        archive.writestr("OEBPS/nav.xhtml", nav)
        archive.writestr("OEBPS/style.css", _CSS)
        for number, chapter in enumerate(chapters, 1):
            archive.writestr(f"OEBPS/c{number}.xhtml", page(html.escape(chapter["title"]) or title, chapter["body"]))
        for name in images:
            archive.writestr(f"OEBPS/images/{name}", project.asset(name) or b"")
    os.replace(temporary, path)


__all__ = ["write_docx", "write_epub", "write_txt", "translated_blocks"]

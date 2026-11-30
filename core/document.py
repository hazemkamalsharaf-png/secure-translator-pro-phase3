"""Document reading helpers shared by the engine and the UI.

Supports plain-text files (UTF-8 with or without BOM, then CP1256) and Word
``.docx`` documents (paragraphs and tables), returning clean text plus a small
metadata dictionary for the workspace summary.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

TEXT_EXTENSIONS = {".txt", ".md", ".text"}
DOCX_EXTENSIONS = {".docx"}
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | DOCX_EXTENSIONS


@dataclass
class Document:
    path: str
    text: str
    encoding: str = "utf-8"
    meta: dict = field(default_factory=dict)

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


def _read_docx(path: str) -> str:
    from docx import Document as DocxDocument
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    document = DocxDocument(path)
    lines: list[str] = []

    # Walk the body in document order so tables keep their position.
    for child in document.element.body.iterchildren():
        tag = child.tag.split("}")[-1]
        if tag == "p":
            lines.append(Paragraph(child, document).text)
        elif tag == "tbl":
            table = Table(child, document)
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                if any(cells):
                    lines.append(" | ".join(cells))

    return "\n".join(lines).strip()


def read_document(path: str) -> Document:
    """Read a supported document and compute lightweight statistics."""
    extension = os.path.splitext(path)[1].lower()
    if not os.path.exists(path):
        raise FileNotFoundError(path)

    if extension in DOCX_EXTENSIONS:
        text = _read_docx(path)
        encoding = "docx"
    elif extension in TEXT_EXTENSIONS or extension == "":
        text, encoding = read_text_file(path)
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
    }
    return Document(path=path, text=text, encoding=encoding, meta=meta)


__all__ = [
    "TEXT_EXTENSIONS",
    "DOCX_EXTENSIONS",
    "SUPPORTED_EXTENSIONS",
    "Document",
    "is_supported",
    "read_text_file",
    "read_document",
]

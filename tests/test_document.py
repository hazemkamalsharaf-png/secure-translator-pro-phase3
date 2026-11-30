"""Tests for document reading (TXT encodings and DOCX)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from docx import Document as DocxDocument
from docx.table import Table
from docx.text.paragraph import Paragraph

from core.document import is_supported, read_document, read_text_file


class TestDocumentReader(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.temp_dir.cleanup()

    def _write(self, name: str, data: bytes) -> str:
        path = os.path.join(self.temp_dir.name, name)
        with open(path, "wb") as handle:
            handle.write(data)
        return path

    def test_supported_extensions(self):
        self.assertTrue(is_supported("book.txt"))
        self.assertTrue(is_supported("book.DOCX"))
        self.assertFalse(is_supported("book.pdf"))
        self.assertFalse(is_supported("book"))

    def test_utf8_and_bom(self):
        text = "مرحبا بالعالم"
        for name, encoding in (("plain.txt", "utf-8"), ("bom.txt", "utf-8-sig")):
            path = self._write(name, text.encode(encoding))
            loaded = read_document(path)
            self.assertEqual(loaded.text, text)
            self.assertEqual(loaded.words, 2)

    def test_cp1256(self):
        text = "نص عربي قديم"
        path = self._write("legacy.txt", text.encode("cp1256"))
        loaded = read_document(path)
        self.assertEqual(loaded.text, text)
        self.assertEqual(loaded.encoding, "cp1256")

    def test_utf16_with_bom(self):
        text = "Unicode text"
        path = self._write("utf16.txt", text.encode("utf-16"))
        loaded = read_document(path)
        self.assertEqual(loaded.text, text)

    def test_western_legacy_is_not_decoded_as_arabic(self):
        text = "café déjà vu — résumé"
        path = self._write("legacy_fr.txt", text.encode("cp1252"))
        loaded = read_document(path)
        self.assertEqual(loaded.text, text)
        self.assertEqual(loaded.encoding, "cp1252")

    def test_stats(self):
        path = self._write("stats.txt", "one two three\n\nfour five\n".encode("utf-8"))
        loaded = read_document(path)
        self.assertEqual(loaded.words, 5)
        self.assertEqual(loaded.paragraphs, 2)
        self.assertGreaterEqual(loaded.characters, 20)

    def test_docx_paragraphs_and_tables(self):
        source = DocxDocument()
        source.add_paragraph("First paragraph.")
        table = source.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "Name"
        table.cell(0, 1).text = "Value"
        source.add_paragraph("Last paragraph.")
        path = os.path.join(self.temp_dir.name, "doc.docx")
        source.save(path)

        loaded = read_document(path)
        self.assertIn("First paragraph.", loaded.text)
        self.assertIn("Name | Value", loaded.text)
        self.assertIn("Last paragraph.", loaded.text)
        self.assertEqual(loaded.encoding, "docx")

    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            read_document(os.path.join(self.temp_dir.name, "missing.txt"))

    def test_unsupported_extension(self):
        path = os.path.join(self.temp_dir.name, "file.pdf")
        with open(path, "wb") as handle:
            handle.write(b"%PDF-1.4")
        with self.assertRaises(ValueError):
            read_document(path)


if __name__ == "__main__":
    unittest.main()

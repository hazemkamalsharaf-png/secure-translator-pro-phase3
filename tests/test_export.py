"""Word round trip, EPUB validity and Arabic layout."""

from __future__ import annotations

import base64
import io
import os
import sys
import tempfile
import unittest
import zipfile
from xml.etree import ElementTree

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls, qn

from core.document import read_document
from core.export import write_docx, write_epub, write_txt
from core.project import BookProject

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")


def make_source(path: str) -> None:
    document = Document()
    document.add_heading("Chapter One", 1)
    paragraph = document.add_paragraph("He was ")
    paragraph.add_run("never").italic = True
    paragraph.add_run(" there & <gone>.")
    paragraph._p.append(parse_xml(f'<w:r {nsdecls("w")}><w:footnoteReference w:id="2"/></w:r>'))
    document.add_picture(io.BytesIO(PNG))
    document.add_paragraph("* * *")
    document.add_paragraph("First item", style="List Number")
    document.add_paragraph("Second item", style="List Number")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = "Name", "Age"
    document.add_heading("Chapter Two", 1)
    document.add_paragraph("The end.")
    notes = (f'<w:footnotes {nsdecls("w")}><w:footnote w:type="separator" w:id="0"><w:p/></w:footnote>'
             '<w:footnote w:id="2"><w:p><w:r><w:t>An old saying.</w:t></w:r></w:p></w:footnote></w:footnotes>')
    part = Part(PackURI("/word/footnotes.xml"),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml",
                notes.encode(), document.part.package)
    document.part.relate_to(part, RELATIONSHIP_TYPE.FOOTNOTES)
    row_note = '<w:r %s><w:endnoteReference w:id="3"/></w:r>' % nsdecls("w")
    table.cell(0, 1).paragraphs[0]._p.append(parse_xml(row_note))
    endnotes = (f'<w:endnotes {nsdecls("w")}><w:endnote w:id="3"><w:p><w:r><w:t>In years.</w:t></w:r></w:p>'
                "</w:endnote></w:endnotes>")
    part = Part(PackURI("/word/endnotes.xml"),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.endnotes+xml",
                endnotes.encode(), document.part.package)
    document.part.relate_to(part, RELATIONSHIP_TYPE.ENDNOTES)
    document.save(path)


class TestExport(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = self.temp.name
        source = os.path.join(self.root, "book.docx")
        make_source(source)
        self.document = read_document(source)
        self.project = BookProject.open_for(self.document, self.root, "كتابي & <1>"[:7], "en", "ar", 3000)
        self.project.save_units([(u.idx, u.source.replace("there", "هناك"), []) for u in self.project.units()])

    def tearDown(self):
        self.temp.cleanup()

    def test_structure_is_read(self):
        kinds = [block.kind for block in self.document.blocks]
        self.assertEqual(kinds, ["heading", "paragraph", "footnote", "image", "break", "paragraph", "paragraph",
                                 "row", "footnote", "heading", "paragraph"])
        self.assertEqual(self.document.blocks[1].text, "He was <i>never</i> there & <gone>.{{fn2}}")
        self.assertEqual(self.document.blocks[5].style, "List Number")

    def test_word_keeps_formatting(self):
        path = os.path.join(self.root, "out.docx")
        write_docx(self.project, path)
        document = Document(path)
        paragraphs = document.paragraphs
        self.assertEqual(paragraphs[0].style.name, "Heading 1")
        self.assertEqual([r.text for r in paragraphs[1].runs if r.italic], ["never"])
        self.assertEqual([r.text for r in paragraphs[1].runs if r.font.superscript], ["1"])
        self.assertIn("1. An old saying.", [p.text for p in paragraphs])
        self.assertEqual(len(document.inline_shapes), 1)
        self.assertEqual(document.tables[0].cell(0, 1).text, "Age2")   # with its note number
        self.assertIn("2. In years.", [p.text for p in paragraphs])
        chapter = next(p for p in paragraphs if p.text == "Chapter Two")
        self.assertTrue(chapter.paragraph_format.page_break_before)

    def test_arabic_paragraphs_are_not_pushed_left(self):
        path = os.path.join(self.root, "out.docx")
        write_docx(self.project, path)
        paragraph = Document(path).paragraphs[1]
        properties = [child.tag for child in paragraph._p.pPr]
        self.assertLess(properties.index(qn("w:bidi")), properties.index(qn("w:jc")))   # schema order
        self.assertEqual(paragraph.alignment, WD_ALIGN_PARAGRAPH.JUSTIFY)
        self.assertTrue(paragraph.runs[0].font.rtl)

    def test_epub_is_well_formed(self):
        path = os.path.join(self.root, "out.epub")
        write_epub(self.project, path)
        with zipfile.ZipFile(path) as archive:
            first = archive.infolist()[0]
            self.assertEqual((first.filename, first.compress_type), ("mimetype", zipfile.ZIP_STORED))
            names = archive.namelist()
            for name in names:
                if name.endswith((".xhtml", ".opf", ".xml")):
                    ElementTree.fromstring(archive.read(name))
            package = archive.read("OEBPS/content.opf").decode()
            self.assertIn('page-progression-direction="rtl"', package)
            chapter = archive.read("OEBPS/c1.xhtml").decode()
            self.assertIn("<em>never</em>", chapter)
            self.assertIn('id="note1"', chapter)
            self.assertIn("&lt;gone&gt;", chapter)
            self.assertEqual(sum(n.startswith("OEBPS/images/") for n in names), 1)
            self.assertIn("OEBPS/c2.xhtml", names)

    def test_partial_output_stops_at_first_gap(self):
        with self.project._connect() as db:
            db.execute("UPDATE units SET text = '' WHERE source = 'Second item'")
        path = os.path.join(self.root, "out.txt")
        write_txt(self.project, path)
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("First item", text)
        self.assertNotIn("Age", text)


if __name__ == "__main__":
    unittest.main()

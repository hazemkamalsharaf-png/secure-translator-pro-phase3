"""Tests for the book project, term matching and the context sent to the model."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.book import Block
from core.document import Document
from core.memory import BookMemory, normalize, term_in, whole_word_pattern
from core.project import BookProject


def book(*texts):
    blocks = [Block("heading", t, 1) if t.startswith("Chapter") else Block("paragraph", t) for t in texts]
    return Document("book.txt", "\n".join(texts), blocks=blocks)


class TestTermMatching(unittest.TestCase):
    def test_no_match_inside_other_words(self):
        self.assertFalse(term_in("art", normalize("the heart of the party")))
        self.assertTrue(term_in("art", normalize("Art is long")))
        self.assertTrue(term_in("Omar", normalize("Omar’s house")))

    def test_arabic_prefixes_suffixes_and_vowels(self):
        for text in ("ويوسف رحل", "ليوسف", "يُوسُف", "قال يوسف."):
            self.assertTrue(term_in("يوسف", normalize(text)), text)
        self.assertTrue(term_in("مدينة", normalize("في مدينتهم")))
        self.assertTrue(term_in("القاهرة", normalize("للقاهرة")))
        self.assertTrue(term_in("أحمد", normalize("احمد")))
        for text in ("عليهم السلام", "على الطريق", "عليه"):
            self.assertFalse(term_in("علي", normalize(text)), text)
        self.assertTrue(term_in("علي", normalize("وعلي هنا"), name=True))
        self.assertFalse(term_in("سعد", normalize("مسعدة")))

    def test_replacement(self):
        self.assertEqual(whole_word_pattern("Yousef").sub("Yusuf", "Yousef's Yousefi"), "Yusuf's Yousefi")
        self.assertEqual(whole_word_pattern("يوسف").sub("جوزيف", "ويوسف قال ليوسف"), "وجوزيف قال لجوزيف")


class ProjectCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = self.temp.name

    def tearDown(self):
        self.temp.cleanup()

    def open(self, document, source="en", target="ar"):
        return BookProject.open_for(document, self.root, "book", source, target, 3000)


class TestProject(ProjectCase):
    def test_language_pairs_are_separate(self):
        document = book("One.", "Two.")
        first = self.open(document)
        first.save_units([(0, "واحد", [])])
        self.assertEqual(self.open(document, "en", "fr").counts()["done"], 0)
        self.assertEqual(self.open(document).counts()["done"], 1)

    def test_edited_source_keeps_finished_paragraphs(self):
        project = self.open(book("One.", "Two.", "Three."))
        project.save_units([(0, "واحد", []), (1, "اثنان", []), (2, "ثلاثة", [])])
        again = self.open(book("One.", "New.", "Two.", "Three."))
        self.assertEqual([u.text for u in again.units()], ["واحد", "", "اثنان", "ثلاثة"])

    def test_different_book_with_same_name_gets_its_own_project(self):
        first = self.open(book("One.", "Two."))
        second = self.open(book("Alpha.", "Beta."))
        self.assertNotEqual(first.directory, second.directory)

    def test_human_edit_is_protected_and_remembered(self):
        project = self.open(book("One."))
        project.save_units([(0, "قديم", [])])
        project.save_human_edit(0, "جديد")
        project.save_units([(0, "آلي", [])])
        self.assertEqual(project.unit(0).text, "جديد")
        self.assertEqual(project.recent_edits()[0]["after"], "جديد")

    def test_first_rendering_wins_and_gender_is_filled_in(self):
        project = self.open(book("One."))
        self.assertTrue(project.add_term("Yusuf", "يوسف", "character"))
        self.assertFalse(project.add_term("yusuf", "جوزيف", "character", "male"))
        term = project.terms()[0]
        self.assertEqual((term["target"], term["gender"]), ("يوسف", "male"))

    def test_archive_keeps_the_old_work(self):
        project = self.open(book("One."))
        destination = project.archive()
        self.assertTrue(os.path.exists(os.path.join(destination, "project_old.db")))
        self.assertEqual(BookProject.list_projects(self.root), [])


class TestContext(ProjectCase):
    def test_packet_contains_story_people_terms_and_neighbours(self):
        project = self.open(book("Chapter 1", "Salma met Omar.", "Chapter 2", "Salma waited.", "He came late.",
                                 "They left."))
        project.update_section(0, summary="Salma meets Omar.", analysed=1)
        project.set("style", "- plain prose")
        project.add_term("Salma", "سلمى", "character", "female")
        project.add_term("Omar", "عمر", "character", "male")
        project.save_units([(1, "التقت سلمى بعمر.", []), (3, "انتظرت سلمى.", [])])
        packet = BookMemory(project).packet([project.unit(4)])
        self.assertIn("plain prose", packet.book)
        self.assertIn("Salma meets Omar.", packet.passage)       # the story so far
        self.assertIn("Salma -> سلمى (female)", packet.passage)  # present though not named here
        self.assertIn("انتظرت سلمى.", packet.passage)            # previous translation
        self.assertIn("Salma waited.", packet.passage)           # previous source
        self.assertIn("They left.", packet.passage)              # what comes next
        self.assertNotIn("He came late.", packet.passage)

    def test_literary_editor_sees_neither_source_nor_the_chapter_summary(self):
        project = self.open(book("Salma met Omar.", "She left.", "He stayed."))
        project.update_section(0, summary="Salma meets Omar.")
        project.save_units([(0, "التقت سلمى بعمر.", []), (1, "رحلت.", [])])
        passage = BookMemory(project).packet([project.unit(1)], for_editor=True).passage
        self.assertIn("التقت سلمى بعمر.", passage)
        for hidden in ("Salma meets Omar.", "Salma met Omar.", "He stayed."):
            self.assertNotIn(hidden, passage)

    def test_precedence_of_terms(self):
        project = self.open(book("Art and Omar."))
        project.add_term("Art", "الفن")
        project.add_term("Omar", "عُمر")
        project.update_term(project.terms()[1]["id"], "عمر", "male")
        memory = BookMemory(project, [{"source": "Art", "target": "آرت", "notes": "a man's name"},
                                      {"source": "Omar", "target": "أومار", "notes": ""}])
        terms = memory.packet([project.unit(0)]).terms
        self.assertIn("Art -> آرت (a man's name)", terms)   # house glossary beats the analysis
        self.assertIn("Omar -> عمر", terms)                 # the editor's decision beats the house


if __name__ == "__main__":
    unittest.main()

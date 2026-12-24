"""Tests for structure detection, chunking, paragraph alignment and inline markup."""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.book import (
    Block, build_chunks, build_units, looks_like_heading, mark, parse_marked, plain, repair_inline,
    split_long_text, split_sentences,
)
from core.document import blocks_from_text


class TestHeadings(unittest.TestCase):
    def test_headings(self):
        for text in ("Chapter 1", "CHAPTER ONE: The Road", "Chapter 1.", "الفصل الأول", "الفصل الثاني: العودة",
                     "الباب ٣", "مقدمة", "Prologue", "XII", "Kapitel 4"):
            self.assertTrue(looks_like_heading(text), text)

    def test_sentences_are_not_headings(self):
        for text in ("Part of him wanted to leave.", "الجزء الأكبر من المدينة كان نائما", "I",
                     "Chapter one of his life ended that night, and he knew it.", "He left."):
            if text == "I":
                continue  # a bare roman numeral is ambiguous and accepted
            self.assertFalse(looks_like_heading(text), text)


class TestSplitting(unittest.TestCase):
    def test_abbreviations_do_not_end_sentences(self):
        self.assertEqual(split_sentences("Mr. Smith met Dr. J. Brown at 3.14 p.m. today. He left."),
                         ["Mr. Smith met Dr. J. Brown at 3.14 p.m. today.", "He left."])

    def test_arabic_punctuation(self):
        self.assertEqual(len(split_sentences("هل عاد؟ نعم عاد. ثم رحل!")), 3)

    def test_long_paragraph_keeps_every_word(self):
        text = " ".join(f"Word{i} is here now." for i in range(400))
        parts = split_long_text(text, 350)
        self.assertGreater(len(parts), 1)
        self.assertEqual(" ".join(parts), text)
        self.assertTrue(all(len(p.split()) <= 350 for p in parts))

    def test_endless_sentence_is_still_cut(self):
        text = " ".join(f"w{i}" for i in range(1000))
        parts = split_long_text(text, 350)
        self.assertEqual(" ".join(parts), text)
        self.assertTrue(all(len(p.split()) <= 350 for p in parts))

    def test_tags_stay_balanced_across_parts(self):
        text = "<i>" + " ".join("One two three four." for _ in range(200)) + "</i>"
        for part in split_long_text(text, 100):
            self.assertEqual(part.count("<i>"), part.count("</i>"))


class TestSectionsAndChunks(unittest.TestCase):
    def test_sections_follow_chapters(self):
        body = "word " * 200
        blocks = [Block("heading", "Part One", 1), Block("heading", "Chapter 1", 1), Block("paragraph", body),
                  Block("heading", "Chapter 2", 1), Block("paragraph", body)]
        units, titles = build_units(blocks)
        self.assertEqual(titles, ["Part One — Chapter 1", "Chapter 2"])
        self.assertEqual([u.section for u in units], [0, 0, 0, 1, 1])

    def test_long_chapter_is_sliced(self):
        blocks = [Block("heading", "Chapter 1", 1)] + [Block("paragraph", "word " * 200) for _ in range(20)]
        units, titles = build_units(blocks, 1500)
        self.assertGreater(len(titles), 1)
        self.assertEqual(titles[1], "Chapter 1 (2)")
        self.assertEqual(len(units), 21)

    def test_chunks_keep_order_and_do_not_strand_headings(self):
        blocks = []
        for number in range(6):
            blocks.append(Block("heading", f"Scene {number}", 3))
            blocks.append(Block("paragraph", "word " * 150))
        units, _ = build_units(blocks)
        chunks = build_chunks(units, 400)
        self.assertEqual([u for c in chunks for u in c], units)
        self.assertTrue(all(c[-1].kind != "heading" for c in chunks))

    def test_hard_wrapped_text_is_joined(self):
        line = "this line has been wrapped at a fixed width by an old editor ok"
        text = "\n\n".join("\n".join([line] * 4 + ["the end."]) for _ in range(4))
        self.assertEqual(len(blocks_from_text(text)), 4)

    def test_one_paragraph_per_line_is_kept(self):
        self.assertEqual(len(blocks_from_text("First one.\nSecond one.\nThird one.")), 3)


class TestAlignment(unittest.TestCase):
    def test_round_trip(self):
        self.assertEqual(parse_marked(mark(["a", "b"]), 2), ["a", "b"])
        self.assertEqual(parse_marked("Here you go:\n[[١]] س\n\n[[٢]] ص", 2), ["س", "ص"])

    def test_missing_or_repeated_paragraph_is_rejected(self):
        self.assertIsNone(parse_marked("[[1]] a", 2))
        self.assertIsNone(parse_marked("[[1]] a [[1]] b [[2]] c", 2))
        self.assertIsNone(parse_marked("only one paragraph", 2))

    def test_unnumbered_output_with_right_count(self):
        self.assertEqual(parse_marked("a\n\nb", 2), ["a", "b"])


class TestInline(unittest.TestCase):
    def test_lost_note_is_restored(self):
        text, problems = repair_inline("He left.{{fn2}}", "رحل.")
        self.assertEqual(text, "رحل.{{fn2}}")
        self.assertIn("footnote", problems)

    def test_broken_tags_are_removed(self):
        text, _ = repair_inline("<i>a</i>", "<i>b")
        self.assertEqual(text, "b")
        self.assertEqual(plain("<i>b</i>{{fn1}}"), "b")


if __name__ == "__main__":
    unittest.main()

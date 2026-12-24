"""Tests for text cleaning, and output validation."""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.text_utils import (
    build_style_sample,
    extract_translation,
    strip_markdown,
    strip_thinking,
    validate_chunk,
)

LT = chr(60)   # <
GT = chr(62)   # >
THINK_OPEN = LT + "think" + GT
THINK_CLOSE = LT + "/think" + GT
TRANSLATION_OPEN = LT + "translation" + GT
TRANSLATION_CLOSE = LT + "/translation" + GT


class TestTextCleaning(unittest.TestCase):
    def test_strip_thinking(self):
        self.assertEqual(strip_thinking("hello"), "hello")
        self.assertEqual(strip_thinking("a   " + THINK_OPEN + "secret" + THINK_CLOSE + "b"), "a   b")
        self.assertEqual(strip_thinking("internal" + THINK_CLOSE + "answer"), "answer")
        self.assertEqual(strip_thinking("before  " + THINK_OPEN + "unfinished"), "before")
        self.assertEqual(strip_thinking(""), "")

    def test_extract_translation_prefers_longest(self):
        raw = (
            TRANSLATION_OPEN + "short" + TRANSLATION_CLOSE + " noise " +
            TRANSLATION_OPEN + "the real translation" + TRANSLATION_CLOSE
        )
        self.assertEqual(extract_translation(raw), "the real translation")
        self.assertEqual(extract_translation(TRANSLATION_OPEN + "only opening"), "only opening")
        self.assertEqual(extract_translation("plain text"), "plain text")

    def test_strip_markdown(self):
        text = "# Title\n\n**bold** and __also bold__ and `code`\n\n* * *\n- not a list"
        cleaned = strip_markdown(text)
        self.assertNotIn("#", cleaned)
        self.assertNotIn("**", cleaned)
        self.assertIn("bold", cleaned)
        self.assertIn("* * *", cleaned)

    def test_scene_break_normalisation(self):
        for break_mark in ("***", "---", "~~~", "###"):
            self.assertIn("* * *", strip_markdown(break_mark))


class TestStyleSample(unittest.TestCase):
    def test_short_text_is_returned_whole(self):
        text = "short document"
        self.assertEqual(build_style_sample(text), text)

    def test_long_text_has_three_sections(self):
        text = "\n".join(f"Paragraph {index} with some words in it." for index in range(400))
        sample = build_style_sample(text, max_chars=900)
        self.assertLessEqual(len(sample), 1200)
        self.assertGreaterEqual(sample.count("[…]"), 1)
        self.assertIn("Paragraph 0", sample)
        self.assertIn("Paragraph 321", sample)


class TestValidation(unittest.TestCase):
    def test_empty(self):
        self.assertFalse(validate_chunk("hello", "", "en", "ar")[0])

    def test_valid_arabic(self):
        source = "The sun rose over the quiet city and the streets began to fill with people."
        translated = "أشرقت الشمس فوق المدينة الهادئة وبدأت الشوارع تمتلئ بالناس."
        ok, reason = validate_chunk(source, translated, "en", "ar")
        self.assertTrue(ok, reason)

    def test_too_short_arabic(self):
        ok, reason = validate_chunk("one two three four five six seven", "قصير", "en", "ar")
        self.assertFalse(ok)
        self.assertIn("too short", reason)

    def test_english_left_in_arabic_target(self):
        source = "one two three four five six seven eight nine ten"
        ok, reason = validate_chunk(source, "one two three four five six seven eight nine ten", "en", "ar")
        self.assertFalse(ok)
        self.assertIn("Arabic", reason)

    def test_refusal_rejected(self):
        source = "one two three four five six seven eight nine ten"
        translated = "I can't translate this text for you, sorry."
        ok, reason = validate_chunk(source, translated, "en", "fr")
        self.assertFalse(ok)

    def test_leaked_tags_rejected(self):
        ok, reason = validate_chunk(
            "hello world", TRANSLATION_OPEN + "bonjour le monde" + TRANSLATION_CLOSE, "en", "fr"
        )
        self.assertFalse(ok)
        self.assertIn("tags", reason)


if __name__ == "__main__":
    unittest.main()

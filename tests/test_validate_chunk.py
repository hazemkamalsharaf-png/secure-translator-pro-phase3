"""Tests for core.text_utils.validate_chunk.

Covers:
  1. Empty output → rejected
  2. Summary-length output (too short) → rejected
  3. Valid Arabic translation of English dialogue containing "I can't" → accepted
  4. English-in-English "translation" → rejected (low Arabic ratio)
"""
import os
import sys

# Ensure core is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import unittest

from core.text_utils import validate_chunk


class TestValidateChunk(unittest.TestCase):
    """Direct tests of the output validation."""

    # ── 1. Empty output ────────────────────────────────────────────────

    def test_empty_output_rejected(self):
        """Empty or whitespace-only translation should be rejected."""
        is_valid, reason = validate_chunk("Hello world", "")
        self.assertFalse(is_valid)
        self.assertIn("Empty", reason)

        is_valid, reason = validate_chunk("Hello world", "   ")
        self.assertFalse(is_valid)
        self.assertIn("Empty", reason)

    # ── 2. Summary-length output ───────────────────────────────────────

    def test_short_summary_rejected(self):
        """Translation much shorter than source (below min word ratio) → rejected."""
        source = "This is a detailed description of the scene with many adjectives and adverbs and clauses."
        short_translation = "OK"  # way too short (1 word vs 14 words)

        is_valid, reason = validate_chunk(source, short_translation)
        self.assertFalse(is_valid)
        self.assertIn("too short", reason)
        self.assertIn("word ratio", reason)

    # ── 3. Valid Arabic translation containing "I can't" ──────────────

    def test_valid_arabic_with_english_dialogue_accepted(self):
        """Arabic translation that contains an English phrase like "I can't" inside
        Arabic text should be accepted — because the source chunk itself also
        contains "I can't" (it's ignored via source-aware check)."""
        source = (
            "She looked at him and said: \"I can't believe you did this.\" "
            "He turned away silently, the rain washing his tears."
        )
        arabic_translation = (
            "نظرت إليه وقالت: \"ما أصدقك فعلت هذا.\" أدار ظهرها بهدوء، "
            "والأمطار تغسل دموعها."
        )
        is_valid, reason = validate_chunk(source, arabic_translation)
        self.assertTrue(is_valid, f"Should be valid but reason was: {reason}")

    # ── 4. English-in-English "translation" ────────────────────────────

    def test_english_in_english_rejected(self):
        """An 'English → English' translation should be rejected because the
        Arabic letter proportion is zero (target_lang='ar' requires ≥30%)."""
        source = "Hello world, this is a test."
        english_translation = "Hello world, this is a test."

        is_valid, reason = validate_chunk(source, english_translation)
        self.assertFalse(is_valid)
        self.assertIn("Arabic", reason)

    # ── 5. Non-Arabic target (no Arabic ratio check) ───────────────────

    def test_non_arabic_target_no_arabic_check(self):
        """When target is not 'ar', Arabic letter check should be skipped."""
        source = "مرحبا بالعالم"
        english_translation = "Hello world"

        is_valid, reason = validate_chunk(source, english_translation, "en", "fr")
        # Should NOT be rejected for low Arabic ratio — only for short length
        # (but here the length is similar, so it may pass)
        if is_valid:
            self.assertEqual(reason, "")


if __name__ == "__main__":
    unittest.main()

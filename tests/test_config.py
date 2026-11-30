"""Tests for configuration loading, validation and persistence."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from data.config import DEFAULT_CONFIG, ConfigManager


class TestConfigManager(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.temp_dir.name, "config.json")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_defaults_when_file_missing(self):
        manager = ConfigManager(self.path)
        self.assertEqual(manager.get("engine_mode"), "local")
        self.assertEqual(manager.get("source_lang"), "en")
        self.assertEqual(manager.get("target_lang"), "ar")
        self.assertEqual(manager.get("local_settings", "timeout"), 300)

    def test_deep_merge_keeps_missing_defaults(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            json.dump({"local_settings": {"model_name": "custom"}}, handle)
        manager = ConfigManager(self.path)
        self.assertEqual(manager.get("local_settings", "model_name"), "custom")
        self.assertEqual(manager.get("local_settings", "timeout"), 300)
        self.assertTrue(manager.get("cloud_settings", "provider"))

    def test_invalid_values_are_repaired(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            json.dump(
                {
                    "engine_mode": "quantum",
                    "theme_mode": "neon",
                    "source_lang": "ar",
                    "target_lang": "ar",
                    "ui_scale": 99,
                    "local_settings": {"timeout": "abc", "max_retries": -4},
                },
                handle,
            )
        manager = ConfigManager(self.path)
        self.assertEqual(manager.get("engine_mode"), "local")
        self.assertEqual(manager.get("theme_mode"), "dark")
        self.assertNotEqual(manager.get("source_lang"), manager.get("target_lang"))
        self.assertLessEqual(manager.get("ui_scale"), 1.35)
        self.assertEqual(manager.get("local_settings", "timeout"), 300)
        self.assertEqual(manager.get("local_settings", "max_retries"), 0)

    def test_save_is_utf8_and_atomic(self):
        manager = ConfigManager(self.path)
        config = manager.get_config()
        config["translator_persona"] = "مترجم أدبي — يحافظ على الأسلوب"
        config["local_settings"]["model_name"] = "نموذج"
        self.assertTrue(manager.save(config))
        self.assertFalse(os.path.exists(self.path + ".tmp"))

        with open(self.path, encoding="utf-8") as handle:
            raw = handle.read()
        self.assertIn("مترجم أدبي", raw)
        reloaded = ConfigManager(self.path)
        self.assertIn("مترجم أدبي", reloaded.get("translator_persona"))

    def test_get_with_subkey_and_missing(self):
        manager = ConfigManager(self.path)
        self.assertEqual(manager.get("local_settings", "base_url"), DEFAULT_CONFIG["local_settings"]["base_url"])
        self.assertIsNone(manager.get("does_not_exist"))
        self.assertIsNone(manager.get("engine_mode", "nested"))

    def test_corrupt_json_falls_back_to_defaults(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("{ this is not json")
        manager = ConfigManager(self.path)
        self.assertEqual(manager.get("engine_mode"), "local")

    def test_recent_files_are_sanitised(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            json.dump({"recent_files": ["a.txt", "", 5, None, "b.txt"]}, handle)
        manager = ConfigManager(self.path)
        self.assertEqual(manager.get("recent_files"), ["a.txt", "b.txt"])


if __name__ == "__main__":
    unittest.main()

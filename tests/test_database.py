"""Tests for the SQLite glossary manager."""

from __future__ import annotations

import csv
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from data.database import GlossaryManager


class TestGlossaryManager(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "glossary.db")
        self.manager = GlossaryManager(self.db_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_add_and_list_sorted(self):
        self.assertTrue(self.manager.add_term("Zebra", "حمار وحشي"))
        self.assertTrue(self.manager.add_entry("apple", "تفاحة"))
        self.assertFalse(self.manager.add_term("", "x"))
        entries = self.manager.get_all_entries()
        self.assertEqual([entry["source"] for entry in entries], ["apple", "Zebra"])
        self.assertEqual(self.manager.count(), 2)

    def test_add_or_update_is_case_insensitive(self):
        self.assertEqual(self.manager.add_or_update("House", "منزل"), "added")
        self.assertEqual(self.manager.add_or_update("house", "بيت"), "updated")
        entries = self.manager.get_all_entries()
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["target"], "بيت")

    def test_update_by_id(self):
        self.manager.add_term("moon", "قمر")
        entry = self.manager.get_all_entries()[0]
        self.assertTrue(self.manager.update_entry(entry["id"], "moon", "هلال"))
        self.assertEqual(self.manager.get_entry(entry["id"])["target"], "هلال")
        self.assertIsNone(self.manager.get_entry(9999))

    def test_delete(self):
        self.manager.add_term("sun", "شمس")
        entry = self.manager.get_all_entries()[0]
        self.manager.delete_entry(entry["id"])
        self.assertEqual(self.manager.count(), 0)

    def test_search(self):
        self.manager.add_term("night", "ليل")
        self.manager.add_term("day", "نهار")
        self.assertEqual(len(self.manager.search("لي")), 1)
        self.assertEqual(len(self.manager.search("NIGHT")), 1)
        self.assertEqual(len(self.manager.search("")), 2)
        self.assertEqual(self.manager.search("nothing"), [])

    def test_import_and_export_csv(self):
        source = os.path.join(self.temp_dir.name, "in.csv")
        with open(source, "w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["source", "translation"])
            writer.writerow(["river", "نهر"])
            writer.writerow(["sea", "بحر"])
            writer.writerow(["", "ignored"])
        added, skipped = self.manager.import_csv(source)
        self.assertEqual(added, 2)
        self.assertEqual(skipped, 1)

        target = os.path.join(self.temp_dir.name, "out.csv")
        count = self.manager.export_csv(target)
        self.assertEqual(count, 2)
        with open(target, encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.reader(handle))
        self.assertEqual(rows[0], ["source", "translation"])
        self.assertEqual({row[0] for row in rows[1:]}, {"river", "sea"})

    def test_format_for_prompt(self):
        self.assertEqual(self.manager.format_for_prompt([]), "")
        text = self.manager.format_for_prompt([{"source": "a", "target": "ب"}])
        self.assertIn("a -> ب", text)

    def test_backup_creates_file(self):
        self.manager.add_term("wind", "ريح")
        target_dir = os.path.join(self.temp_dir.name, "backups")
        path = self.manager.backup(target_dir)
        self.assertTrue(os.path.exists(path))
        restored = GlossaryManager(path)
        self.assertEqual(restored.count(), 1)


if __name__ == "__main__":
    unittest.main()

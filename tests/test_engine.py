"""End-to-end engine tests with a fake agent orchestrator (no network)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from docx import Document

import core.engine as engine_module
from core.engine import TranslationEngine
from core.text_utils import append_progress, chunk_hash
from data.config import ConfigManager


class FakeAgent:
    """Cheap stand-in for AgentOrchestrator that returns valid Arabic text."""

    temperature_offset = 0.0
    instances: list["FakeAgent"] = []
    drafting_calls = 0

    def __init__(self, config_manager, stop_event=None):
        self.config_manager = config_manager
        self.stop_event = stop_event
        FakeAgent.instances.append(self)

    def run_style_profiler_agent(self, sample, persona=""):
        return "DOCUMENT STYLE & VOICE BLUEPRINT:\n- plain modern prose"

    def run_drafting_agent(self, text, context, glossary, tone, persona):
        FakeAgent.drafting_calls += 1
        words = max(1, len(text.split()))
        return " ".join(["كلمة"] * words)

    def run_critic_agent(self, draft, source_text="", glossary_rules="", tone_info=None):
        return draft

    def run_cultural_expert_agent(self, refined, source_text="", glossary_rules="", tone_info=None):
        return refined

    def close(self):
        pass


class FakeBadAgent(FakeAgent):
    """Returns untranslated English, so validation must reject every attempt."""

    def run_drafting_agent(self, text, context, glossary, tone, persona):
        FakeAgent.drafting_calls += 1
        return text


class TestTranslationEngine(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = self.temp_dir.name
        self.source = os.path.join(self.root, "book.txt")
        self.output = os.path.join(self.root, "out")
        self.archive = os.path.join(self.root, "archive")

        self.config = ConfigManager(os.path.join(self.root, "config.json"))
        settings = self.config.get_config()
        settings["source_lang"] = "en"
        settings["target_lang"] = "ar"
        self.config.save(settings)

        FakeAgent.drafting_calls = 0
        FakeAgent.instances = []
        self._original = engine_module.AgentOrchestrator
        engine_module.AgentOrchestrator = FakeAgent

    def tearDown(self):
        engine_module.AgentOrchestrator = self._original
        self.temp_dir.cleanup()

    def _write_source(self, paragraphs: int = 4) -> None:
        with open(self.source, "w", encoding="utf-8") as handle:
            for index in range(paragraphs):
                handle.write(
                    "This is paragraph number %d. It contains several words so the chunking "
                    "logic has something realistic to work with.\n\n" % index
                )

    def _engine(self, **callbacks):
        events = {"progress": [], "errors": [], "complete": [], "cancelled": [], "logs": []}
        engine = TranslationEngine(
            input_file=self.source,
            output_dir=self.output,
            archive_dir=self.archive,
            config_manager=self.config,
            progress_callback=lambda c, t, s: events["progress"].append((c, t, s)),
            error_callback=lambda message: events["errors"].append(message),
            completion_callback=lambda path: events["complete"].append(path),
            cancelled_callback=lambda path: events["cancelled"].append(path),
            log_callback=lambda message: events["logs"].append(message),
            persona="test persona",
        )
        return engine, events

    def test_successful_run_creates_docx_and_archives_source(self):
        self._write_source()
        engine, events = self._engine()
        engine.run()

        self.assertEqual(events["errors"], [])
        self.assertEqual(len(events["complete"]), 1)
        output_path = events["complete"][0]
        self.assertTrue(os.path.exists(output_path))
        self.assertTrue(output_path.endswith("_translated.docx"))
        self.assertFalse(os.path.exists(self.source))
        self.assertEqual(os.listdir(self.archive), ["book.txt"])
        self.assertTrue(any("Translation finished" in line for line in events["logs"]))
        self.assertTrue(events["progress"])

        document = Document(output_path)
        self.assertGreaterEqual(len(document.paragraphs), 1)
        self.assertIn("كلمة", document.paragraphs[0].text)

    def test_plain_text_copy_option(self):
        self._write_source()
        settings = self.config.get_config()
        settings["save_txt_copy"] = True
        self.config.save(settings)
        engine, events = self._engine()
        engine.run()

        output_path = events["complete"][0]
        text_path = os.path.splitext(output_path)[0] + ".txt"
        self.assertTrue(os.path.exists(text_path))
        with open(text_path, encoding="utf-8") as handle:
            self.assertIn("كلمة", handle.read())

    def test_existing_output_gets_unique_name(self):
        self._write_source()
        os.makedirs(self.output, exist_ok=True)
        with open(os.path.join(self.output, "book_translated.docx"), "w") as handle:
            handle.write("old")
        engine, events = self._engine()
        engine.run()
        self.assertTrue(events["complete"][0].endswith("book_translated (2).docx"))

    def test_cancel_before_start_writes_nothing(self):
        self._write_source()
        engine, events = self._engine()
        engine.stop()
        engine.run()
        self.assertEqual(events["complete"], [])
        self.assertEqual(events["errors"], [])
        self.assertEqual(len(events["cancelled"]), 1)
        self.assertFalse(os.path.exists(self.output) and os.listdir(self.output))

    def test_invalid_output_reports_failure(self):
        engine_module.AgentOrchestrator = FakeBadAgent
        self._write_source(paragraphs=2)
        engine, events = self._engine()
        engine.run()
        self.assertEqual(events["complete"], [])
        self.assertEqual(len(events["errors"]), 1)
        self.assertIn("Chunk", events["errors"][0])
        self.assertTrue(os.path.exists(self.source))  # source kept for a retry

    def test_resume_reuses_finished_chunks(self):
        self._write_source(paragraphs=40)
        os.makedirs(self.output, exist_ok=True)
        progress_path = os.path.join(self.output, "book.progress.jsonl")

        engine, events = self._engine()
        with open(self.source, encoding="utf-8") as handle:
            content = handle.read()
        chunks = engine._split_into_word_chunks(content)
        self.assertGreater(len(chunks), 1)

        # Mark every chunk except the last as done.
        for index, chunk in enumerate(chunks[:-1]):
            append_progress(progress_path, index, chunk,
                            " ".join(["كلمة"] * len(chunk.split())), True)

        engine.run()
        self.assertEqual(events["errors"], [])
        self.assertEqual(FakeAgent.drafting_calls, 1)
        self.assertTrue(any("Resuming" in line for line in events["logs"]))
        self.assertTrue(os.path.exists(events["complete"][0]))


if __name__ == "__main__":
    unittest.main()

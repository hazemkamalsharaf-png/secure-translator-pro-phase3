"""End-to-end engine tests with a fake agent orchestrator (no network)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from docx import Document

import core.engine as engine_module
from core.agents import TransportError
from core.engine import TranslationEngine, export_project, retranslate_unit
from core.project import BookProject
from data.config import ConfigManager
from data.database import GlossaryManager
from tests.fakes import FakeAgent, translate_marked


class FakeBadAgent(FakeAgent):
    """Returns untranslated English, so validation must reject every attempt."""

    def run_drafting_agent(self, text, packet=None, persona="", note=""):
        self.calls.append(("draft", packet, text))
        return text


class FakeOfflineAgent(FakeAgent):
    def run_drafting_agent(self, text, packet=None, persona="", note=""):
        self.calls.append(("draft", packet, text))
        raise TransportError("server is down.")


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

        FakeAgent.reset()
        self._database_path = engine_module.database_path
        engine_module.database_path = lambda: os.path.join(self.root, "glossary.db")
        self._original = engine_module.AgentOrchestrator
        engine_module.AgentOrchestrator = FakeAgent

    def tearDown(self):
        engine_module.AgentOrchestrator = self._original
        engine_module.database_path = self._database_path
        self.temp_dir.cleanup()

    def _write_source(self, paragraphs: int = 4) -> None:
        with open(self.source, "w", encoding="utf-8") as handle:
            for index in range(paragraphs):
                handle.write(
                    "This is paragraph number %d. It contains several words so the chunking "
                    "logic has something realistic to work with.\n\n" % index
                )

    def _write_book(self, chapters: int = 3, paragraphs: int = 8) -> None:
        with open(self.source, "w", encoding="utf-8") as handle:
            for chapter in range(chapters):
                handle.write(f"Chapter {chapter + 1}\n\n")
                for index in range(paragraphs):
                    handle.write(f"Omar walked through street {index} of town {chapter} and thought about the "
                                 "long road that had brought him back home after all those years. " * 3 + "\n\n")

    def _project(self) -> BookProject:
        return BookProject(BookProject.list_projects(self.output)[0])

    def _engine(self, **options):
        events = {"review": [], "progress": [], "errors": [], "complete": [], "cancelled": [], "logs": []}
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
            review_callback=lambda stage, path: events["review"].append(stage),
            **options,
        )
        return engine, events

    def test_successful_run_creates_docx_and_copies_source(self):
        self._write_source()
        engine, events = self._engine()
        engine.run()

        self.assertEqual(events["errors"], [])
        self.assertEqual(len(events["complete"]), 1)
        output_path = events["complete"][0]
        self.assertTrue(os.path.exists(output_path))
        self.assertTrue(output_path.endswith("_translated.docx"))
        self.assertTrue(os.path.exists(self.source))   # the user's file is never moved
        self.assertEqual(os.listdir(self.archive), ["book.txt"])
        engine._archive_source("book")
        self.assertEqual(os.listdir(self.archive), ["book.txt"])   # no second identical copy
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
        self.assertIn("could not be translated", events["errors"][0])
        self.assertTrue(os.path.exists(self.source))  # source kept for a retry

    def test_every_passage_after_the_first_carries_book_memory(self):
        self._write_book()
        engine, events = self._engine()
        engine.run()
        self.assertEqual(events["errors"], [])
        for name in ("draft", "review", "edit"):
            packets = [packet for agent, packet, _text in FakeAgent.calls if agent == name]
            self.assertGreaterEqual(len(packets), 3, name)
            self.assertTrue(all("plain prose" in p.book and "A synopsis." in p.book for p in packets), name)
            self.assertTrue(all("Omar -> عمر (male)" in p.terms for p in packets), name)
            self.assertTrue(all("[PREVIOUS PASSAGE — APPROVED TRANSLATION" in p.passage for p in packets[1:]), name)
            # The literary editor judges the prose alone and must not see the source.
            sees_source = [("[PREVIOUS PASSAGE — SOURCE]" in p.passage) for p in packets[1:]]
            self.assertEqual(set(sees_source), {name != "edit"}, name)
            self.assertIn("Summary of Chapter 1.", packets[-1].passage)
        self.assertNotIn("Invented", [t["source"] for t in self._project().terms()])

    def test_stop_and_resume_translates_only_the_rest(self):
        self._write_book()
        engine, events = self._engine()
        engine.progress_callback = lambda c, t, s: engine.stop() if s.startswith("Chapter 2") and "done" in s else None
        engine.run()
        self.assertEqual(len(events["cancelled"]), 1)
        self.assertTrue(events["cancelled"][0].endswith("_PARTIAL.docx"))
        drafts, analyses = FakeAgent.count("draft"), FakeAgent.count("analysis")

        engine, events = self._engine()
        engine.run()
        self.assertEqual(events["errors"], [])
        self.assertTrue(any("Resuming" in line for line in events["logs"]))
        self.assertEqual(FakeAgent.count("analysis"), analyses)
        texts = [text for agent, _p, text in FakeAgent.calls[0:] if agent == "draft"]
        self.assertEqual(len(texts), len(set(texts)))   # nothing translated twice
        self.assertGreater(len(texts), drafts)
        self.assertFalse(os.path.exists(os.path.join(self.output, "book_PARTIAL.docx")))

    def test_changing_language_does_not_mix_translations(self):
        self._write_book()
        engine, _events = self._engine()
        engine.progress_callback = lambda c, t, s: engine.stop() if "done" in s else None
        engine.run()
        self.config.update(target_lang="fr")
        engine, events = self._engine()
        engine.run()
        self.assertFalse(any("Resuming" in line for line in events["logs"]))

    def test_approval_pauses_for_names_then_for_the_sample(self):
        self._write_book()
        engine, events = self._engine(approve_first=True)
        engine.run()
        self.assertEqual(events["review"], ["memory"])
        self.assertEqual(FakeAgent.count("draft"), 0)

        project = self._project()
        project.update_term(project.terms()[0]["id"], "عُمَر", "male")
        project.set("memory_approved", True)
        engine, events = self._engine(approve_first=True)
        engine.run()
        self.assertEqual(events["review"], ["sample"])
        self.assertTrue(os.path.exists(self.source))
        first = next(p for agent, p, _t in FakeAgent.calls if agent == "draft")
        self.assertIn("Omar -> عُمَر", first.terms)

        project.set("sample_approved", True)
        engine, events = self._engine(approve_first=True)
        engine.run()
        self.assertEqual(len(events["complete"]), 1)

    def test_truncated_output_splits_the_passage(self):
        self._write_book(chapters=1)
        FakeAgent.max_words = 200
        engine, events = self._engine()
        engine.run()
        self.assertEqual(events["errors"], [])
        self.assertEqual(self._project().counts()["done"], 9)

    def test_offline_model_stops_at_once(self):
        engine_module.AgentOrchestrator = FakeOfflineAgent
        self._write_book()
        engine, events = self._engine()
        engine.run()
        self.assertEqual(FakeAgent.count("draft"), 1)
        self.assertIn("start the same file again", events["errors"][0])

    def test_literary_edit_cannot_change_facts(self):
        class Vandal(FakeAgent):
            def run_literary_edit_agent(self, text, packet=None, persona=""):
                return text.replace("street", "").replace(" 1 ", " 9 ")

        engine_module.AgentOrchestrator = Vandal
        self._write_book(chapters=1)
        engine, events = self._engine()
        engine.run()
        self.assertTrue(any("rejected" in line for line in events["logs"]))
        self.assertFalse(any(" 9 " in unit.text for unit in self._project().units()))

    def test_final_check_suggests_but_never_rewrites(self):
        class Checker(FakeAgent):
            def run_check_agent(self, source, translation, packet=None):
                fixed = translate_marked(source).split("\n\n")[1].split("]] ")[1] + " صحيح"
                return [{"p": 2, "severity": "major", "type": "meaning", "note": "wrong", "fix": fixed},
                        {"p": 99, "severity": "major", "note": "bad number"}, {"p": None}]

        engine_module.AgentOrchestrator = Checker
        self._write_book(chapters=1)
        engine, events = self._engine()
        engine.run()
        unit = self._project().unit(1)
        self.assertFalse(unit.text.endswith("صحيح"))
        self.assertTrue(any((i.get("suggestion") or "").endswith("صحيح") for i in unit.issues))
        report = os.path.join(self._project().directory, "quality_report.html")
        with open(report, encoding="utf-8") as handle:
            self.assertIn("wrong", handle.read())

    def test_repeating_a_partial_check_does_not_repeat_its_notes(self):
        class Unsteady(FakeAgent):
            def run_check_agent(self, source, translation, packet=None):
                self.calls.append(("check", packet, source))
                if FakeAgent.count("check") in (2, 3):   # both attempts of the second part
                    raise ValueError("invalid JSON")
                return [{"p": 1, "severity": "minor", "type": "meaning", "note": f"n{FakeAgent.count('check')}"}]

        engine_module.AgentOrchestrator = Unsteady
        self._write_book(chapters=1, paragraphs=30)
        for _run in range(2):
            engine, events = self._engine()
            engine.run()
            self.assertEqual(events["errors"], [])
        notes = [[i for i in unit.issues if i.get("origin") == "check"] for unit in self._project().units()]
        self.assertEqual(max(map(len, notes)), 1)

    def test_names_are_checked_against_the_whole_book_before_use(self):
        class Auditor(FakeAgent):
            def run_analysis_agent(self, text, title="", known=""):
                data = super().run_analysis_agent(text, title, known)
                data["summary"] = "They walk along the Path of Faith."
                data["terms"] = [{"source": "long road", "target": "Path of Faith"}, {"source": "home", "target": "بيت"}]
                return data

            def run_term_audit_agent(self, entries, summaries=""):
                self.calls.append(("audit", None, entries))
                return {"fix": [{"source": "Long road", "target": "الطريق الطويل", "gender": "unknown"},
                                {"source": "not listed", "target": "x"}, {}], "remove": ["home", "Omar"]}

        engine_module.AgentOrchestrator = Auditor
        self._write_book()
        engine, _events = self._engine()
        engine.run()
        entries = next(text for agent, _p, text in FakeAgent.calls if agent == "audit")
        self.assertIn("town 2", entries)   # evidence from the last chapter, not only the first
        packet = next(p for agent, p, _t in FakeAgent.calls if agent == "draft")
        self.assertIn("long road -> الطريق الطويل", packet.terms)
        self.assertNotIn("home ->", packet.terms)
        self.assertIn("Omar -> عمر (male)", packet.terms)   # a person is never dropped
        self.assertIn("along the الطريق الطويل", packet.passage)
        self.assertEqual(FakeAgent.count("audit"), 1)

    def test_name_check_cannot_give_two_names_the_same_word(self):
        class Merger(FakeAgent):
            def run_analysis_agent(self, text, title="", known=""):
                data = super().run_analysis_agent(text, title, known)
                data["places"] = [{"source": "home", "target": "رشيد"}]
                return data

            def run_term_audit_agent(self, entries, summaries=""):
                return {"fix": [{"source": "Omar", "target": "الحاج رشيد"}], "remove": []}

        engine_module.AgentOrchestrator = Merger
        self._write_book()
        engine, events = self._engine()
        engine.run()
        self.assertEqual(next(t["target"] for t in self._project().terms() if t["source"] == "Omar"), "عمر")
        self.assertTrue(any("already another name" in line for line in events["logs"]))

    def test_new_names_are_remembered(self):
        class Learner(FakeAgent):
            def run_review_agent(self, source, draft, packet=None, persona=""):
                self.calls.append(("review", packet, source))
                return draft, [("town", "كلمة"), ("Nowhere", "لامكان")]

        engine_module.AgentOrchestrator = Learner
        self._write_book()
        engine, _events = self._engine()
        engine.run()
        self.assertEqual([t["source"] for t in self._project().terms() if t["origin"] == "learned"], ["town"])
        last = [p for agent, p, _t in FakeAgent.calls if agent == "draft"][-1]
        self.assertIn("town -> كلمة", last.terms)

    def test_retranslate_and_export_again(self):
        self._write_book(chapters=1)
        engine, events = self._engine()
        engine.run()
        project = self._project()
        self.config.update(source_lang="fr", target_lang="de")   # must not matter
        self.assertIn("كلمة", retranslate_unit(project, 1, self.config, "softer"))
        project.save_human_edit(1, "نص المحرر")
        path = export_project(project, self.output, self.config.get_config())
        self.assertNotEqual(path, events["complete"][0])
        self.assertIn("نص المحرر", [p.text for p in Document(path).paragraphs])

    def test_house_glossary_reaches_the_model_with_notes(self):
        GlossaryManager(os.path.join(self.root, "glossary.db")).add_term("street", "شارع", "not طريق")
        self._write_book(chapters=1)
        engine, _events = self._engine()
        engine.run()
        packet = next(p for agent, p, _t in FakeAgent.calls if agent == "draft")
        self.assertIn("street -> شارع (not طريق)", packet.terms)


if __name__ == "__main__":
    unittest.main()

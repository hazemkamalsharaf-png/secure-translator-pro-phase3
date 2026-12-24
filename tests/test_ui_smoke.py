"""Smoke test that builds the real Tk window once and exercises the shell.

A single Tk root per process is intentional: repeatedly creating and destroying
interpreters makes Tcl's init.tcl lookup flaky on Windows.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class TestMainWindowSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        config_path = os.path.join(cls.temp_dir.name, "config.json")

        from data.config import ConfigManager
        from ui.theme import ThemeManager, sync_appearance

        cls.config = ConfigManager(config_path)
        settings = cls.config.get_config()
        settings["theme_mode"] = "dark"
        cls.config.save(settings)
        ThemeManager.get_instance().set_mode("dark")
        sync_appearance("dark")

        from ui.main_window import MainWindow

        try:
            cls.app = MainWindow(config_manager=cls.config)
        except Exception as exc:  # no display / broken Tcl installation
            raise unittest.SkipTest(f"Tk window unavailable: {exc}") from exc
        cls.app.update()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.app.destroy()
        except Exception:
            pass
        cls.temp_dir.cleanup()

    def test_window_shell_and_tabs(self):
        from ui.theme import ThemeManager

        self.app.select_tab("translation")
        self.app.update()
        self.assertEqual(self.app.current_tab, "translation")
        self.assertEqual(
            set(self.app.sidebar.nav_items),
            {"translation", "review", "glossary", "settings", "about"},
        )

        for name in ("review", "glossary", "settings", "about", "translation"):
            self.app.select_tab(name)
            self.app.update()
            self.assertEqual(self.app.current_tab, name)
            self.assertTrue(self.app.tabs[name].winfo_exists())

        # Theme toggle round-trip.
        start = ThemeManager.get_instance().mode
        self.app.sidebar.toggle_theme()
        self.app.update()
        self.assertNotEqual(ThemeManager.get_instance().mode, start)
        self.app.sidebar.toggle_theme()
        self.app.update()
        self.assertEqual(ThemeManager.get_instance().mode, start)

        # The connection panel follows the selected engine type.
        self.app.select_tab("settings")
        self.app.update()
        settings_tab = self.app.tabs["settings"]

        settings_tab.engine_mode_var.set("local")
        settings_tab._update_engine_state()
        self.app.update()
        self.assertTrue(settings_tab.local_card.winfo_ismapped())
        self.assertFalse(settings_tab.cloud_card.winfo_ismapped())
        self.assertTrue(hasattr(settings_tab, "base_url_var"))
        self.assertTrue(hasattr(settings_tab, "local_api_key_var"))
        self.assertTrue(hasattr(settings_tab, "model_name_var"))

        settings_tab.engine_mode_var.set("cloud")
        settings_tab._update_engine_state()
        self.app.update()
        self.assertTrue(settings_tab.cloud_card.winfo_ismapped())
        self.assertFalse(settings_tab.local_card.winfo_ismapped())
        self.assertTrue(hasattr(settings_tab, "cloud_endpoint_var"))
        self.assertTrue(hasattr(settings_tab, "api_key_var"))
        self.assertTrue(hasattr(settings_tab, "cloud_model_var"))

        # Every connection widget must be packed, mapped and inside its row.
        for widget in (
            settings_tab.provider_combo,
            settings_tab.cloud_url_entry,
            settings_tab.cloud_model_combo,
            settings_tab.api_entry,
        ):
            self.assertEqual(widget.winfo_manager(), "pack")
            self.assertTrue(widget.winfo_ismapped())
            self.assertGreater(widget.winfo_width(), 100)

        # A manual OpenAI-compatible endpoint can be typed and saved.
        settings_tab.provider_var.set("OpenAI-compatible API")
        settings_tab._on_provider_change()
        self.app.update()
        self.assertEqual(str(settings_tab.cloud_url_entry.cget("state")), "normal")
        settings_tab.cloud_url_var.set("https://api.example.com/v1")
        settings_tab.cloud_model_var.set("my-model")
        settings_tab.api_key_var.set("secret")
        settings_tab.save()
        self.app.update()
        cloud = settings_tab.config_manager.get("cloud_settings")
        self.assertEqual(cloud["provider"], "openai")
        self.assertEqual(cloud["base_url"], "https://api.example.com/v1")
        self.assertEqual(cloud["model_name"], "my-model")
        self.assertEqual(cloud["api_key"], "secret")

        settings_tab.provider_var.set("Google Gemini")
        settings_tab._on_provider_change()
        self.app.update()
        self.assertEqual(str(settings_tab.cloud_url_entry.cget("state")), "disabled")

        # Quality options are saved with the rest of the settings.
        settings_tab.chunk_words_var.set("700")
        settings_tab.stage_model_vars["edit"].set("editor-model")
        settings_tab.save()
        self.assertEqual(settings_tab.config_manager.get("chunk_words"), 700)
        self.assertEqual(settings_tab.config_manager.get("stage_models")["edit"], "editor-model")

        # Persona presets show readable names and Reset really resets.
        translation = self.app.tabs["translation"]
        self.assertIn("Literary", translation.preset_combo.cget("values"))
        translation.txt_persona.delete("0.0", "end")
        translation._reset_persona()
        self.assertIn("literary translator", translation.txt_persona.get("0.0", "end"))

        # Toast overlay shows and clears without leaking windows.
        toast = self.app.tabs["translation"]._toast
        toast.show("Test", "A short message", "success", duration=500)
        self.app.update()
        self.assertGreaterEqual(len(toast._toasts), 1)
        toast.clear()
        self.app.update()
        self.assertEqual(toast._toasts, [])

    def test_book_from_analysis_to_export(self):
        """Approve names → approve the sample → correct a paragraph → export."""
        import time

        import core.engine as engine_module
        from core.project import BookProject
        from tests.fakes import FakeAgent

        root = self.temp_dir.name
        out, source = os.path.join(root, "out"), os.path.join(root, "novel.txt")
        with open(source, "w", encoding="utf-8") as handle:
            for chapter in range(3):
                handle.write(f"Chapter {chapter + 1}\n\n")
                handle.write("\n\n".join(["Omar walked a long way home and thought about the road. " * 6] * 7) + "\n\n")
        self.config.update(output_dir=out, archive_dir=os.path.join(root, "arc"), source_lang="en", target_lang="ar",
                           engine_mode="local", approve_first=True)
        FakeAgent.reset()
        original = engine_module.AgentOrchestrator, engine_module.database_path
        engine_module.AgentOrchestrator = FakeAgent
        engine_module.database_path = lambda: os.path.join(root, "glossary.db")
        translation, review = self.app.tabs["translation"], self.app.tabs["review"]
        translation.approve_first_var.set(True)

        def wait(condition):
            deadline = time.monotonic() + 30
            while not condition():
                self.assertLess(time.monotonic(), deadline, "timed out")
                self.app.update()
                time.sleep(0.01)

        try:
            self.app.select_tab("translation")
            translation.continue_with(source)
            wait(lambda: self.app.current_tab == "review")
            self.assertEqual(review.project.get("waiting"), "memory")
            review._term_rows[0]["target"].set("عمرو")
            review.approve_and_continue()
            wait(lambda: self.app.current_tab == "review")
            self.assertEqual(review.project.get("waiting"), "sample")
            self.assertEqual(review.project.terms()[0]["target"], "عمرو")

            idx = list(review._unit_rows)[1]
            review._set_text(idx, "تصحيح المحرر لهذه الفقرة")
            review.approve_and_continue()
            wait(lambda: translation._output_path)
            project = BookProject(BookProject.list_projects(out)[0])
            self.assertEqual(project.unit(idx).text, "تصحيح المحرر لهذه الفقرة")
            self.assertTrue(project.get("complete"))
            last = [p for agent, p, _t in FakeAgent.calls if agent == "draft"][-1]
            self.assertIn("تصحيح المحرر", last.passage)

            self.app.select_tab("review")
            review.flagged_var.set(True)
            review._reset_units()
            review.flagged_var.set(False)
            review._show_page("Text")
            review._reset_units()
            review.export()
            self.app.update()
            names = os.listdir(out)
            self.assertIn("novel_translated.epub", names)
            self.assertIn("novel_translated (2).docx", names)
        finally:
            engine_module.AgentOrchestrator, engine_module.database_path = original


if __name__ == "__main__":
    unittest.main()

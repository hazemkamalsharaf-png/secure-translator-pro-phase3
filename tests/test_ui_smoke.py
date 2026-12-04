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
            {"translation", "glossary", "settings", "about"},
        )

        for name in ("glossary", "settings", "about", "translation"):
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

        # Toast overlay shows and clears without leaking windows.
        toast = self.app.tabs["translation"]._toast
        toast.show("Test", "A short message", "success", duration=500)
        self.app.update()
        self.assertGreaterEqual(len(toast._toasts), 1)
        toast.clear()
        self.app.update()
        self.assertEqual(toast._toasts, [])


if __name__ == "__main__":
    unittest.main()

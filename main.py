"""Secure Translator Pro — application entry point."""

from __future__ import annotations

import os
import sys
import traceback

# Make bundled and source runs resolve packages the same way.
ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from paths import config_path, ensure_data_dirs  # noqa: E402
from version import APP_NAME  # noqa: E402


def _install_exception_hook() -> None:
    """Log uncaught exceptions and show them instead of dying silently."""
    from core.logging_helper import AppLogger

    logger = AppLogger.get_instance()

    def handle(exc_type, exc_value, exc_tb):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        message = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        logger.error(message)
        try:
            from tkinter import messagebox

            messagebox.showerror(
                APP_NAME,
                "An unexpected error occurred. Details were written to the application log.\n\n"
                f"{exc_value}",
            )
        except Exception:
            pass

    sys.excepthook = handle


def main() -> int:
    try:
        ensure_data_dirs()
    except OSError as exc:
        try:
            from tkinter import messagebox

            messagebox.showerror(
                APP_NAME,
                "The application cannot create its data folder.\n\n"
                f"{exc}\n\nChoose a writable location by setting the LOCALAPPDATA "
                "environment variable, then start the app again.",
            )
        except Exception:
            print(f"Cannot create data folder: {exc}", file=sys.stderr)
        return 1

    _install_exception_hook()

    from data.config import ConfigManager
    from data.secret_store import open_store
    from ui.main_window import MainWindow
    from ui.theme import ThemeManager, sync_appearance

    config = ConfigManager(config_path(), open_store())

    theme = ThemeManager.get_instance()
    theme_mode = config.get("theme_mode") or "dark"
    theme.set_mode(theme_mode)
    theme.set_scale(float(config.get("ui_scale") or 1.0))
    sync_appearance(theme_mode)

    app = MainWindow(config_manager=config)
    app.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())

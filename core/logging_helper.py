"""Application logging: rotating file log plus a console warning stream."""

from __future__ import annotations

import logging
import os
import sys
from logging.handlers import RotatingFileHandler

from paths import logs_dir


class AppLogger:
    """Thread-safe logger shared by the whole application."""

    _instance: "AppLogger | None" = None

    @classmethod
    def get_instance(cls) -> "AppLogger":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, log_file: str | None = None):
        log_file = log_file or os.path.join(logs_dir(), "app.log")

        self.logger = logging.getLogger("SecureTranslatorPro")
        self.logger.setLevel(logging.DEBUG)
        self.logger.propagate = False

        if self.logger.handlers:
            return

        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
        )

        try:
            file_handler = RotatingFileHandler(
                log_file, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
            )
            file_handler.setLevel(logging.DEBUG)
            file_handler.setFormatter(formatter)
            self.logger.addHandler(file_handler)
        except OSError:
            pass

        # A windowed PyInstaller build has no stdout — only attach a console
        # handler when the stream really exists and is writable.
        if sys.stdout is not None and not getattr(sys, "frozen", False):
            try:
                console_handler = logging.StreamHandler(sys.stdout)
                console_handler.setLevel(logging.WARNING)
                console_handler.setFormatter(formatter)
                self.logger.addHandler(console_handler)
            except Exception:
                pass

    # -- convenience API ---------------------------------------------------
    def info(self, message: str) -> None:
        self.logger.info(message)

    def warning(self, message: str) -> None:
        self.logger.warning(message)

    def error(self, message: str) -> None:
        self.logger.error(message)

    def debug(self, message: str) -> None:
        self.logger.debug(message)

    def exception(self, message: str) -> None:
        self.logger.exception(message)

    def tail(self, lines: int = 60) -> str:
        """Return the last ``lines`` lines of the log (used by the UI)."""
        path = os.path.join(logs_dir(), "app.log")
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as handle:
                return "".join(handle.readlines()[-lines:])
        except OSError:
            return ""

    @property
    def log_path(self) -> str:
        return os.path.join(logs_dir(), "app.log")


__all__ = ["AppLogger"]

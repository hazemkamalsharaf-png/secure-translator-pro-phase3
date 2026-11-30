"""Filesystem locations used by the application.

Development and frozen (PyInstaller) runs need very different answers:

* **Assets** are read-only and ship inside the bundle (``_MEIPASS``).
* **User data** (config, glossary, logs, translations) must be writable. Inside
  an installer the program lives under ``Program Files``, so writing next to the
  executable fails for standard users. Frozen builds therefore keep user data in
  ``%LOCALAPPDATA%\\SecureTranslatorPro``.
"""

from __future__ import annotations

import os
import sys

from version import APP_SLUG


def is_frozen() -> bool:
    """True when running from a PyInstaller bundle."""
    return bool(getattr(sys, "frozen", False))


def bundle_dir() -> str:
    """Directory that contains the bundled, read-only resources."""
    if is_frozen():
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def project_root() -> str:
    """Root of the source tree (or of the unpacked bundle)."""
    return bundle_dir()


def _user_data_root() -> str:
    if sys.platform == "win32":
        bases = [os.environ.get("LOCALAPPDATA"), os.environ.get("APPDATA")]
    elif sys.platform == "darwin":
        bases = [os.path.join(os.path.expanduser("~"), "Library", "Application Support")]
    else:
        bases = [os.environ.get("XDG_DATA_HOME"), os.path.join(os.path.expanduser("~"), ".local", "share")]
    bases.append(os.path.join(os.path.expanduser("~"), f".{APP_SLUG.lower()}"))
    import tempfile

    bases.append(os.path.join(tempfile.gettempdir(), APP_SLUG))

    for base in bases:
        if not base:
            continue
        candidate = os.path.join(base, APP_SLUG)
        try:
            os.makedirs(candidate, exist_ok=True)
            # Some locked-down machines allow the folder but deny writes.
            probe = os.path.join(candidate, ".write-test")
            with open(probe, "w", encoding="utf-8") as handle:
                handle.write("ok")
            os.remove(probe)
            return candidate
        except OSError:
            continue
    # Last resort: the system temp directory always exists.
    return os.path.join(tempfile.gettempdir(), APP_SLUG)


_DATA_DIR: str | None = None


def data_dir() -> str:
    """Writable data directory (created on demand, with fallbacks)."""
    global _DATA_DIR
    if _DATA_DIR is not None:
        return _DATA_DIR
    if is_frozen():
        path = os.path.join(_user_data_root(), "data")
    else:
        path = os.path.join(project_root(), "data")
    try:
        os.makedirs(path, exist_ok=True)
    except OSError:
        import tempfile

        path = os.path.join(tempfile.gettempdir(), APP_SLUG, "data")
        os.makedirs(path, exist_ok=True)
    _DATA_DIR = path
    return path


def data_path(*parts: str) -> str:
    """Absolute path to a file inside the writable data directory."""
    return os.path.join(data_dir(), *parts)


def assets_dir() -> str:
    """Absolute path to the bundled ``data/assets`` directory."""
    return os.path.join(bundle_dir(), "data", "assets")


def assets_path(*parts: str) -> str:
    """Absolute path to a bundled asset (fonts, icons)."""
    return os.path.join(assets_dir(), *parts)


def logs_dir() -> str:
    path = data_path("logs")
    os.makedirs(path, exist_ok=True)
    return path


def output_dir() -> str:
    path = data_path("translated")
    os.makedirs(path, exist_ok=True)
    return path


def archive_dir() -> str:
    path = data_path("archived")
    os.makedirs(path, exist_ok=True)
    return path


def config_path() -> str:
    return data_path("config.json")


def database_path() -> str:
    return data_path("glossary.db")


def ensure_data_dirs() -> None:
    """Create every directory the application writes to."""
    for path in (data_dir(), logs_dir(), output_dir(), archive_dir()):
        os.makedirs(path, exist_ok=True)


def open_in_explorer(path: str) -> bool:
    """Open a file or folder with the platform's default handler."""
    try:
        if not path:
            return False
        if os.path.isfile(path):
            target = path
        elif os.path.isdir(path):
            target = path
        else:
            target = os.path.dirname(path) or path
        if sys.platform == "win32":
            os.startfile(target)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            import subprocess

            subprocess.Popen(["open", target])
        else:
            import subprocess

            subprocess.Popen(["xdg-open", target])
        return True
    except Exception:
        return False


__all__ = [
    "is_frozen",
    "bundle_dir",
    "project_root",
    "data_dir",
    "data_path",
    "assets_dir",
    "assets_path",
    "logs_dir",
    "output_dir",
    "archive_dir",
    "config_path",
    "database_path",
    "ensure_data_dirs",
    "open_in_explorer",
]

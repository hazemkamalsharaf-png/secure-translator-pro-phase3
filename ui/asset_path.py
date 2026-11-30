"""Backward-compatible access to the path helpers (see :mod:`paths`)."""

from paths import (  # noqa: F401
    assets_dir,
    assets_path,
    data_dir,
    data_path,
    project_root,
)

__all__ = ["assets_path", "assets_dir", "data_path", "data_dir", "project_root", "core_dir"]


def core_dir() -> str:
    """Return the absolute path to the ``core`` package."""
    import os

    return os.path.join(project_root(), "core")

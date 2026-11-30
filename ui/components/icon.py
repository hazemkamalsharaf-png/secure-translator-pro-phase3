"""Cached CTkImage icons for buttons, cards and navigation."""

from __future__ import annotations

import tkinter

import customtkinter as ctk

from ui.icon_factory import render_icon
from ui.theme import THEMES, ThemeManager

theme = ThemeManager.get_instance()

_CACHE: dict[tuple, ctk.CTkImage | None] = {}


def _interpreter_id() -> int:
    """Identify the live Tk interpreter.

    CTkImage objects are bound to the interpreter that created them, so the
    cache must never be shared between two roots (unit tests, relaunches).
    """
    root = getattr(tkinter, "_default_root", None)
    try:
        return int(root.tk.interpaddr()) if root is not None else 0
    except Exception:
        return id(root) if root is not None else 0


def clear_cache() -> None:
    _CACHE.clear()


def icon_image(name: str, token: str | None = "text_muted", size: int = 18,
               light: str | None = None, dark: str | None = None):
    """Return a cached ``CTkImage`` that follows light/dark mode.

    ``token`` picks a theme colour pair; ``light``/``dark`` override one side.
    Returns ``None`` when the icon is unknown, so callers can fall back to text.
    """
    light_color = light or (THEMES["light"].get(token or "text_muted"))
    dark_color = dark or (THEMES["dark"].get(token or "text_muted"))
    key = (_interpreter_id(), name, light_color, dark_color, size)
    if key in _CACHE:
        return _CACHE[key]

    render_px = max(size * 2, 32)
    light_img = render_icon(name, light_color, render_px) if light_color else None
    dark_img = render_icon(name, dark_color, render_px) if dark_color else None
    if light_img is None and dark_img is None:
        _CACHE[key] = None
        return None
    # A missing side falls back to the other one.
    light_img = light_img or dark_img
    dark_img = dark_img or light_img
    image = ctk.CTkImage(light_image=light_img, dark_image=dark_img, size=(size, size))
    _CACHE[key] = image
    return image


__all__ = ["icon_image", "clear_cache"]

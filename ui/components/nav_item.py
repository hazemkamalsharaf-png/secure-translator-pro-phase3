"""Sidebar navigation item — icon + label with hover and active states."""

from __future__ import annotations

import customtkinter as ctk

from ui.components.icon import icon_image
from ui.icon_factory import has_icon
from ui.theme import THEMES, ThemeManager, token_pair

theme = ThemeManager.get_instance()

_ICON_NORMAL = THEMES["dark"]["sidebar_icon"]
_ICON_ACTIVE = THEMES["dark"]["sidebar_active_icon"]


def _icon_char(name: str) -> str:
    """Text fallback for platforms where the vector icon cannot be rendered."""
    return {
        "book": "▤",
        "glossary": "▥",
        "settings": "⚙",
        "info": "ⓘ",
        "translate": "⇄",
        "search": "⌕",
        "check": "✓",
        "x": "✕",
        "play": "▶",
        "file": "▤",
        "folder": "▸",
        "moon": "☾",
        "sun": "☀",
    }.get(name, "●")


class NavItem(ctk.CTkFrame):
    """A single sidebar row: accent bar, icon and label."""

    HEIGHT = 44

    def __init__(self, master, icon_name: str, label: str, command=None, **kwargs):
        super().__init__(master, fg_color="transparent", corner_radius=10,
                         height=self.HEIGHT, **kwargs)
        self._command = command
        self._icon_name = icon_name
        self._label = label
        self._active = False

        self.grid_propagate(False)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(2, weight=1)

        self._accent = ctk.CTkFrame(
            self, width=3, height=20, corner_radius=2, fg_color="transparent"
        )
        self._accent.grid(row=0, column=0, padx=(10, 0))

        self._icon_label = ctk.CTkLabel(
            self,
            text="" if has_icon(icon_name) else _icon_char(icon_name),
            image=icon_image(icon_name, None, 19, light=_ICON_NORMAL, dark=_ICON_NORMAL),
            width=26,
            font=ctk.CTkFont(size=16),
            text_color=token_pair("sidebar_icon"),
        )
        self._icon_label.grid(row=0, column=1, padx=(12, 10))

        self._text_label = ctk.CTkLabel(
            self,
            text=label,
            font=theme.ctk_font("body"),
            text_color=token_pair("sidebar_icon"),
            anchor="w",
        )
        self._text_label.grid(row=0, column=2, sticky="ew", padx=(0, 12))

        for widget in (self, self._accent, self._icon_label, self._text_label):
            widget.bind("<Enter>", self._on_enter, add="+")
            widget.bind("<Leave>", self._on_leave, add="+")
            widget.bind("<Button-1>", self._on_click, add="+")
            try:
                widget.configure(cursor="hand2")
            except Exception:
                pass

    # ------------------------------------------------------------------
    def _on_enter(self, _event=None):
        if not self._active:
            self.configure(fg_color=token_pair("sidebar_hover"))

    def _on_leave(self, _event=None):
        if not self._active:
            self.configure(fg_color="transparent")

    def _on_click(self, _event=None):
        if self._command:
            self._command()
        return "break"

    # ------------------------------------------------------------------
    def activate(self) -> None:
        self._active = True
        self.configure(fg_color=token_pair("sidebar_active"))
        self._accent.configure(fg_color=token_pair("primary"))
        self._icon_label.configure(
            image=icon_image(self._icon_name, None, 19, light=_ICON_ACTIVE, dark=_ICON_ACTIVE)
            if has_icon(self._icon_name) else None,
            text_color=token_pair("sidebar_active_icon"),
        )
        self._text_label.configure(
            text_color=token_pair("sidebar_active_icon"),
            font=theme.ctk_font("body", weight="bold"),
        )

    def deactivate(self) -> None:
        self._active = False
        self.configure(fg_color="transparent")
        self._accent.configure(fg_color="transparent")
        self._icon_label.configure(
            image=icon_image(self._icon_name, None, 19, light=_ICON_NORMAL, dark=_ICON_NORMAL)
            if has_icon(self._icon_name) else None,
            text_color=token_pair("sidebar_icon"),
        )
        self._text_label.configure(
            text_color=token_pair("sidebar_icon"),
            font=theme.ctk_font("body"),
        )

    def is_active(self) -> bool:
        return self._active


__all__ = ["NavItem"]

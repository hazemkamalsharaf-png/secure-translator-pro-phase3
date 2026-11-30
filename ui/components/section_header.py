"""Section header — title, optional subtitle and a trailing action slot."""

from __future__ import annotations

import customtkinter as ctk

from ui.theme import ThemeManager, token_pair

theme = ThemeManager.get_instance()


class SectionHeader(ctk.CTkFrame):
    """A lightweight titled divider used inside long forms."""

    def __init__(self, master, title: str, subtitle: str | None = None):
        super().__init__(master, fg_color="transparent")
        self.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            self,
            text=title,
            font=theme.ctk_font("section"),
            text_color=token_pair("text_muted"),
            anchor="w",
        ).grid(row=0, column=0, sticky="ew", pady=(0, 6))

        if subtitle:
            ctk.CTkLabel(
                self,
                text=subtitle,
                font=theme.ctk_font("small"),
                text_color=token_pair("text_muted"),
                anchor="w",
            ).grid(row=1, column=0, sticky="ew")

        self._line = ctk.CTkFrame(
            self, height=1, fg_color=token_pair("border_light"), corner_radius=0
        )
        self._line.grid(row=2, column=0, sticky="ew", pady=(8, 0))


__all__ = ["SectionHeader"]

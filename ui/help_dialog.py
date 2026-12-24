"""Keyboard shortcut cheat-sheet dialog."""

from __future__ import annotations

import customtkinter as ctk

from ui.components.dialog import BaseDialog
from ui.strings import t
from ui.theme import ThemeManager, token_pair

theme = ThemeManager.get_instance()

SHORTCUTS = [
    ("Ctrl + 1 … 5", "shortcut_tabs"),
    ("Ctrl + O", "shortcut_browse"),
    ("Ctrl + Enter", "shortcut_start"),
    ("Esc", "shortcut_cancel"),
    ("Ctrl + S", "shortcut_save"),
    ("Ctrl + Shift + L", "shortcut_theme"),
    ("F1", "shortcut_help"),
    ("Esc", "shortcut_close"),
]


class ShortcutsDialog(BaseDialog):
    def __init__(self, parent):
        super().__init__(parent, t("shortcuts_title"), t("shortcuts_subtitle"),
                         width=520, icon_name="terminal")

        table = ctk.CTkFrame(self.body_frame, fg_color="transparent")
        table.pack(fill="both", expand=True)
        table.grid_columnconfigure(1, weight=1)

        for index, (keys, description_key) in enumerate(SHORTCUTS):
            key_chip = ctk.CTkLabel(
                table,
                text=keys,
                font=theme.ctk_font("small_bold"),
                text_color=token_pair("text"),
                fg_color=token_pair("surface_hover"),
                corner_radius=6,
                height=26,
                width=150,
            )
            key_chip.grid(row=index, column=0, sticky="w", padx=(0, 16), pady=4)

            ctk.CTkLabel(
                table,
                text=t(description_key),
                font=theme.ctk_font("body"),
                text_color=token_pair("text_secondary"),
                anchor="w",
            ).grid(row=index, column=1, sticky="ew", pady=4)

        self.add_button(t("btn_close"), lambda: self.close(True), "primary", "check")
        self.bind("<Return>", lambda _e: self.close(True))


__all__ = ["ShortcutsDialog"]

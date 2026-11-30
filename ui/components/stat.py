"""Compact statistic tile used on the workspace header strip."""

from __future__ import annotations

import customtkinter as ctk

from ui.components.icon import icon_image
from ui.theme import ThemeManager, token_pair

theme = ThemeManager.get_instance()


class StatTile(ctk.CTkFrame):
    """Icon + caption + value, sized for a three-up header row."""

    def __init__(self, master, caption: str, value: str = "—", icon_name: str = "info"):
        super().__init__(master, fg_color=token_pair("surface"), corner_radius=theme.radius("md"),
                         border_width=1, border_color=token_pair("border"))
        self.grid_columnconfigure(1, weight=1)

        icon_box = ctk.CTkFrame(
            self, width=36, height=36, corner_radius=10,
            fg_color=token_pair("primary_soft"),
        )
        icon_box.grid(row=0, column=0, rowspan=2, padx=(14, 12), pady=12)
        icon_box.grid_propagate(False)
        ctk.CTkLabel(
            icon_box, text="", image=icon_image(icon_name, "primary", 18)
        ).place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(
            self,
            text=caption.upper(),
            font=theme.ctk_font("small_bold", size=9),
            text_color=token_pair("text_muted"),
            anchor="w",
        ).grid(row=0, column=1, sticky="sw", pady=(12, 0))

        self._value = ctk.CTkLabel(
            self,
            text=value,
            font=theme.ctk_font("label_bold"),
            text_color=token_pair("text"),
            anchor="w",
        )
        self._value.grid(row=1, column=1, sticky="nw", padx=(0, 12), pady=(0, 12))

    def set_value(self, value: str) -> None:
        self._value.configure(text=value)


__all__ = ["StatTile"]

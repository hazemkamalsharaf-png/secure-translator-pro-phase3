"""Status badges and pills."""

from __future__ import annotations

import customtkinter as ctk

from ui.theme import ThemeManager, token_pair

theme = ThemeManager.get_instance()

_STATE_TOKENS = {
    "idle": ("text_muted", "surface_hover"),
    "ready": ("success", "success_soft"),
    "pending": ("warning", "warning_soft"),
    "running": ("primary", "primary_soft"),
    "done": ("success", "success_soft"),
    "success": ("success", "success_soft"),
    "error": ("danger", "danger_soft"),
    "failed": ("danger", "danger_soft"),
    "cancelled": ("warning", "warning_soft"),
    "needs_review": ("accent", "accent_soft"),
}


def _badge_colors(state: str):
    fg, bg = _STATE_TOKENS.get(state, _STATE_TOKENS["idle"])
    return token_pair(fg), token_pair(bg)


class StatusBadge(ctk.CTkLabel):
    """A small coloured state badge."""

    def __init__(self, master, state: str = "idle", text: str | None = None):
        if text is None:
            text = state.replace("_", " ").title()
        fg, bg = _badge_colors(state)
        super().__init__(
            master,
            text=text,
            font=theme.ctk_font("small_bold"),
            text_color=fg,
            fg_color=bg,
            corner_radius=theme.radius("pill"),
            width=84,
            height=24,
            anchor="center",
        )
        self._state = state

    def set_state(self, state: str, text: str | None = None) -> None:
        self._state = state
        fg, bg = _badge_colors(state)
        self.configure(
            text_color=fg,
            fg_color=bg,
            text=text if text is not None else state.replace("_", " ").title(),
        )


class Pill(ctk.CTkFrame):
    """Icon + label chip used for metadata rows."""

    def __init__(self, master, text: str, icon_name: str | None = None,
                 token: str = "text_muted", soft: str = "surface_hover"):
        super().__init__(master, fg_color=token_pair(soft), corner_radius=theme.radius("pill"))
        self.grid_columnconfigure(1, weight=1)

        if icon_name:
            from ui.components.icon import icon_image

            ctk.CTkLabel(
                self, text="", image=icon_image(icon_name, token, 14), width=16
            ).grid(row=0, column=0, padx=(10, 4), pady=5)
            pad = (0, 10)
        else:
            pad = (10, 10)

        self._label = ctk.CTkLabel(
            self,
            text=text,
            font=theme.ctk_font("small"),
            text_color=token_pair(token),
            anchor="w",
        )
        self._label.grid(row=0, column=1, padx=pad, pady=5, sticky="ew")

    def set_text(self, text: str) -> None:
        self._label.configure(text=text)


class StatusIndicator(ctk.CTkLabel):
    """A compact coloured dot + label."""

    def __init__(self, master, state: str = "idle"):
        fg, _ = _badge_colors(state)
        super().__init__(
            master,
            text=f"●  {state.replace('_', ' ').title()}",
            font=theme.ctk_font("small"),
            text_color=fg,
            fg_color="transparent",
            anchor="w",
        )

    def set_state(self, state: str) -> None:
        fg, _ = _badge_colors(state)
        self.configure(text_color=fg, text=f"●  {state.replace('_', ' ').title()}")


__all__ = ["StatusBadge", "StatusIndicator", "Pill"]

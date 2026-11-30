"""In-window toast notifications.

Toasts are drawn inside the application window (not as separate top-levels),
so they follow the window, never steal focus, and work in every window manager.
"""

from __future__ import annotations

import math

import customtkinter as ctk

from ui.components.icon import icon_image
from ui.theme import ThemeManager, token_pair

theme = ThemeManager.get_instance()

_KINDS = {
    "success": ("success", "success_soft", "check"),
    "error": ("danger", "danger_soft", "x"),
    "warning": ("warning", "warning_soft", "info"),
    "info": ("primary", "primary_soft", "info"),
}


class Toast:
    """Transient stacked notifications anchored to the window's top-right."""

    WIDTH = 372
    MARGIN = 18
    GAP = 8
    MIN_HEIGHT = 76

    def __init__(self, master):
        self.master = master
        self._root = master.winfo_toplevel()
        self._toasts: list[tuple[ctk.CTkFrame, int]] = []

    def show(self, title: str, message: str, kind: str = "info", duration: int = 4200) -> None:
        try:
            self._root.after(0, lambda: self._show(title, message, kind, duration))
        except Exception:
            pass

    # ------------------------------------------------------------------
    def _show(self, title: str, message: str, kind: str, duration: int) -> None:
        try:
            if not self._root.winfo_exists():
                return
        except Exception:
            return

        accent_token, _soft_token, glyph = _KINDS.get(kind, _KINDS["info"])
        wraps = max(1, math.ceil(len(message) / 46))
        height = self.MIN_HEIGHT + (wraps - 1) * 15

        frame = ctk.CTkFrame(
            self._root,
            width=self.WIDTH,
            height=height,
            corner_radius=12,
            fg_color=token_pair("surface"),
            border_width=1,
            border_color=token_pair(accent_token),
        )
        frame.grid_propagate(False)
        frame.grid_columnconfigure(2, weight=1)

        accent = ctk.CTkFrame(frame, width=4, corner_radius=2, fg_color=token_pair(accent_token))
        accent.grid(row=0, column=0, sticky="ns", padx=(0, 10), pady=1)

        ctk.CTkLabel(
            frame, text="", image=icon_image(glyph, accent_token, 18), width=24
        ).grid(row=0, column=1, sticky="nw", padx=(2, 8), pady=(14, 0))

        text_col = ctk.CTkFrame(frame, fg_color="transparent")
        text_col.grid(row=0, column=2, sticky="nsew", padx=(0, 8), pady=(10, 10))
        text_col.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            text_col,
            text=title,
            font=theme.ctk_font("label_bold"),
            text_color=token_pair(accent_token),
            anchor="w",
        ).grid(row=0, column=0, sticky="ew")

        ctk.CTkLabel(
            text_col,
            text=message,
            font=theme.ctk_font("small"),
            text_color=token_pair("text_muted"),
            anchor="w",
            justify="left",
            wraplength=self.WIDTH - 120,
        ).grid(row=1, column=0, sticky="ew", pady=(2, 0))

        ctk.CTkButton(
            frame,
            text="",
            image=icon_image("x", "text_muted", 13),
            width=24,
            height=24,
            corner_radius=6,
            fg_color="transparent",
            hover_color=token_pair("surface_hover"),
            command=lambda f=frame: self._dismiss(f),
        ).grid(row=0, column=3, sticky="ne", padx=(0, 10), pady=(10, 0))

        self._toasts.append((frame, height))
        self._restack()
        frame.after(duration, lambda f=frame: self._dismiss(f))

    def _restack(self) -> None:
        offset = self.MARGIN
        alive: list[tuple[ctk.CTkFrame, int]] = []
        for frame, height in self._toasts:
            try:
                exists = frame.winfo_exists()
            except Exception:
                exists = False
            if not exists:
                continue
            try:
                frame.place(relx=1.0, x=-(self.MARGIN + self.WIDTH), y=offset)
                frame.lift()
            except Exception:
                continue
            alive.append((frame, height))
            offset += height + self.GAP
        self._toasts = alive

    def _dismiss(self, frame: ctk.CTkFrame) -> None:
        self._toasts = [(item, height) for item, height in self._toasts if item is not frame]
        try:
            if frame.winfo_exists():
                frame.destroy()
        except Exception:
            pass
        self._restack()

    def clear(self) -> None:
        for frame, _height in list(self._toasts):
            self._dismiss(frame)


class ToastBanner(ctk.CTkFrame):
    """A persistent inline banner that can be dismissed."""

    def __init__(self, master, kind: str = "success"):
        self._kind = kind
        accent_token, soft_token, _glyph = _KINDS.get(kind, _KINDS["info"])
        super().__init__(master, fg_color=token_pair(soft_token), corner_radius=0, height=42)

        self.lbl = ctk.CTkLabel(
            self,
            text=kind.title(),
            font=theme.ctk_font("label_bold"),
            text_color=token_pair(accent_token),
            anchor="w",
        )
        self.lbl.pack(side="left", padx=14, pady=8)

        ctk.CTkButton(
            self,
            text="",
            image=icon_image("x", accent_token, 13),
            width=24,
            height=24,
            corner_radius=6,
            fg_color="transparent",
            hover_color=token_pair(soft_token),
            command=self.hide,
        ).pack(side="right", padx=14, pady=8)

    def set_message(self, text: str) -> None:
        self.lbl.configure(text=text)

    def hide(self) -> None:
        self.pack_forget()

    def show(self) -> None:
        self.pack(fill="x", side="top")


__all__ = ["Toast", "ToastBanner"]

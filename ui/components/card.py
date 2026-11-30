"""Card component — elevated panel with an optional header and action slot."""

from __future__ import annotations

import customtkinter as ctk

from ui.theme import ThemeManager, token_pair

theme = ThemeManager.get_instance()


class Card(ctk.CTkFrame):
    """A content card with an optional title, subtitle and header actions.

    ``card.body_frame`` is the container for content. ``add_action_button`` puts
    a compact ghost button in the header, aligned to the end.
    """

    def __init__(self, master, title: str | None = None, subtitle: str | None = None,
                 padding: str = "md", *, tone: str = "surface", **kwargs):
        pad = theme.spacing(padding)
        radius = theme.radius("lg")
        fg = "transparent" if tone == "transparent" else token_pair(tone)

        super().__init__(
            master,
            corner_radius=radius,
            border_width=0 if tone == "transparent" else 1,
            border_color=token_pair("border"),
            fg_color=fg,
            **kwargs,
        )

        self._padding = pad
        self._title = title
        self._subtitle = subtitle
        self._title_label = None
        self._subtitle_label = None
        self._actions = None
        self._header = None

        if title or subtitle:
            self._build_header()
        else:
            self.body_frame = ctk.CTkFrame(self, fg_color="transparent")
            self.body_frame.pack(fill="both", expand=True, padx=pad, pady=pad)

    # ------------------------------------------------------------------
    def _build_header(self) -> None:
        pad = self._padding
        self._header = ctk.CTkFrame(self, fg_color="transparent")
        self._header.pack(fill="x", padx=pad, pady=(pad, 0))
        self._header.grid_columnconfigure(0, weight=1)

        text_col = ctk.CTkFrame(self._header, fg_color="transparent")
        text_col.grid(row=0, column=0, sticky="w")

        if self._title:
            self._title_label = ctk.CTkLabel(
                text_col,
                text=self._title,
                font=theme.ctk_font("card_title"),
                text_color=token_pair("text"),
                anchor="w",
            )
            self._title_label.pack(anchor="w")

        if self._subtitle:
            self._subtitle_label = ctk.CTkLabel(
                text_col,
                text=self._subtitle,
                font=theme.ctk_font("small"),
                text_color=token_pair("text_muted"),
                anchor="w",
            )
            self._subtitle_label.pack(anchor="w", pady=(2, 0))

        self._divider = ctk.CTkFrame(
            self, height=1, fg_color=token_pair("border_light"), corner_radius=0
        )
        self._divider.pack(fill="x", padx=pad, pady=(pad - 2, 0))

        self.body_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.body_frame.pack(fill="both", expand=True, padx=pad, pady=(pad - 4, pad))

    # ------------------------------------------------------------------
    def set_title(self, title: str) -> None:
        self._title = title
        if self._title_label is not None:
            self._title_label.configure(text=title)

    def set_subtitle(self, subtitle: str) -> None:
        self._subtitle = subtitle
        if self._subtitle_label is not None:
            self._subtitle_label.configure(text=subtitle)

    def add_action_button(self, text: str, command=None, icon_name: str | None = None,
                          width: int = 0):
        """Add a compact secondary button to the header's trailing edge."""
        if self._header is None:
            return None
        if self._actions is None:
            self._actions = ctk.CTkFrame(self._header, fg_color="transparent")
            self._actions.grid(row=0, column=1, sticky="e")

        image = None
        if icon_name:
            from ui.components.icon import icon_image

            image = icon_image(icon_name, "text_secondary", 15)

        kwargs = dict(
            text=text,
            image=image,
            compound="left" if image else "text",
            command=command,
            font=theme.ctk_font("small_bold"),
            fg_color="transparent",
            hover_color=token_pair("surface_hover"),
            text_color=token_pair("text_secondary"),
            corner_radius=theme.radius("sm"),
            height=28,
            border_width=0,
        )
        if width:
            kwargs["width"] = width
        button = ctk.CTkButton(self._actions, **kwargs)
        button.pack(side="right", padx=(8, 0))
        return button


__all__ = ["Card"]

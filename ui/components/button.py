"""Styled button variants with icon support and a loading state."""

from __future__ import annotations

import customtkinter as ctk

from ui.components.icon import icon_image
from ui.theme import ThemeManager, token_pair

theme = ThemeManager.get_instance()

_ON_FILL = ("#ffffff", "#ffffff")


class StyledButton(ctk.CTkButton):
    """Base button with theme-aware colours for each visual variant."""

    def __init__(self, master, text, command=None, variant="primary",
                 font_name=None, height=38, width=None, icon_name=None,
                 icon_token="text_on_primary", **kwargs):
        self._variant = variant
        self._icon_name = icon_name
        self._icon_token = icon_token
        self._loading = False
        self._base_text = text

        btn_font = theme.ctk_font("label_bold") if font_name is None else ctk.CTkFont(
            family=font_name, size=13, weight="bold"
        )
        image = icon_image(icon_name, icon_token, 17) if icon_name else None

        base = dict(
            text=text,
            image=image,
            compound="left" if image else "text",
            font=btn_font,
            height=height,
            corner_radius=theme.radius("sm"),
            border_width=0,
            command=command,
        )
        if width is not None:
            base["width"] = width
        base.update(kwargs)
        super().__init__(master, **base)
        self._set_colors(variant)

    # ------------------------------------------------------------------
    def _set_colors(self, variant: str = "primary") -> None:
        border_width = 0
        border_color = token_pair("border")

        if variant == "primary":
            fg, hover, text = token_pair("primary"), token_pair("primary_hover"), _ON_FILL
        elif variant == "secondary":
            fg, hover, text = token_pair("surface"), token_pair("surface_hover"), token_pair("text")
            border_width, border_color = 1, token_pair("border")
        elif variant == "subtle":
            fg, hover, text = token_pair("surface_hover"), token_pair("surface_active"), token_pair("text")
        elif variant == "ghost":
            fg, hover, text = "transparent", token_pair("surface_hover"), token_pair("text_secondary")
        elif variant == "danger":
            fg, hover, text = token_pair("danger"), token_pair("danger_hover"), _ON_FILL
        elif variant == "danger-ghost":
            fg, hover, text = "transparent", token_pair("danger_soft"), token_pair("danger")
        elif variant == "success":
            fg, hover, text = token_pair("success"), token_pair("primary_hover"), _ON_FILL
        else:
            fg, hover, text = token_pair("primary"), token_pair("primary_hover"), _ON_FILL

        self.configure(
            fg_color=fg,
            hover_color=hover,
            text_color=text,
            text_color_disabled=token_pair("text_muted"),
            border_width=border_width,
            border_color=border_color,
        )

    def set_variant(self, variant: str) -> None:
        self._variant = variant
        self._set_colors(variant)

    def set_loading(self, loading: bool, text: str | None = None) -> None:
        """Disable the button and swap its label while a task runs."""
        self._loading = loading
        self.configure(
            state="disabled" if loading else "normal",
            text=(text or "Working…") if loading else self._base_text,
            image=None if loading else (icon_image(self._icon_name, self._icon_token, 17) if self._icon_name else None),
        )


class PrimaryButton(StyledButton):
    def __init__(self, master, text, command=None, **kwargs):
        super().__init__(master, text, command, variant="primary", **kwargs)


class SecondaryButton(StyledButton):
    def __init__(self, master, text, command=None, **kwargs):
        super().__init__(master, text, command, variant="secondary",
                         icon_token="text_secondary", **kwargs)


class GhostButton(StyledButton):
    def __init__(self, master, text, command=None, **kwargs):
        super().__init__(master, text, command, variant="ghost",
                         icon_token="text_muted", **kwargs)


class DangerButton(StyledButton):
    def __init__(self, master, text, command=None, **kwargs):
        super().__init__(master, text, command, variant="danger", **kwargs)


class DangerGhostButton(StyledButton):
    def __init__(self, master, text, command=None, **kwargs):
        super().__init__(master, text, command, variant="danger-ghost",
                         icon_token="danger", **kwargs)


class SubtleButton(StyledButton):
    def __init__(self, master, text, command=None, **kwargs):
        super().__init__(master, text, command, variant="subtle",
                         icon_token="text_secondary", **kwargs)


__all__ = [
    "StyledButton",
    "PrimaryButton",
    "SecondaryButton",
    "GhostButton",
    "DangerButton",
    "DangerGhostButton",
    "SubtleButton",
]

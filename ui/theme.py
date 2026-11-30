"""Design tokens and typography for Secure Translator Pro.

Everything visual flows through this module: colour pairs (light, dark),
spacing, radii, font scale and icon loading. Widgets should never hard-code a
colour, so switching appearance mode restyles the whole application at once.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass

import customtkinter as ctk


# ---------------------------------------------------------------------------
# Colour tokens
# ---------------------------------------------------------------------------
THEMES: dict[str, dict[str, str]] = {
    "light": {
        "bg": "#f4f6fb",
        "bg_alt": "#eef1f8",
        "surface": "#ffffff",
        "surface_hover": "#f1f4fa",
        "surface_active": "#e8ecf6",
        "elevated": "#ffffff",
        "input": "#fbfcff",
        "border": "#dde3ee",
        "border_strong": "#c9d2e3",
        "border_light": "#eaeef6",
        "primary": "#4f46e5",
        "primary_hover": "#4338ca",
        "primary_soft": "#eef2ff",
        "primary_text": "#3730a3",
        "accent": "#0ea5e9",
        "accent_soft": "#e0f2fe",
        "success": "#15803d",
        "success_soft": "#dcfce7",
        "warning": "#b45309",
        "warning_soft": "#fef3c7",
        "danger": "#dc2626",
        "danger_hover": "#b91c1c",
        "danger_soft": "#fee2e2",
        "info": "#0369a1",
        "info_soft": "#e0f2fe",
        "text": "#0f172a",
        "text_secondary": "#475569",
        "text_muted": "#6b7a90",
        "text_on_primary": "#ffffff",
        "sidebar_bg": "#0f172a",
        "sidebar_fg": "#f8fafc",
        "sidebar_active": "#1e293b",
        "sidebar_hover": "#16223a",
        "sidebar_icon": "#94a3b8",
        "sidebar_active_icon": "#ffffff",
        "sidebar_border": "#1e293b",
        "shadow": "#0f172a",
        "text_accent": "#ffffff",
    },
    "dark": {
        "bg": "#0a0f1e",
        "bg_alt": "#0d1426",
        "surface": "#121a2e",
        "surface_hover": "#19233c",
        "surface_active": "#202c49",
        "elevated": "#16203a",
        "input": "#0e1629",
        "border": "#243153",
        "border_strong": "#324263",
        "border_light": "#1c2742",
        "primary": "#6366f1",
        "primary_hover": "#818cf8",
        "primary_soft": "#1e1b4b",
        "primary_text": "#c7d2fe",
        "accent": "#38bdf8",
        "accent_soft": "#0c4a6e",
        "success": "#4ade80",
        "success_soft": "#052e1b",
        "warning": "#fbbf24",
        "warning_soft": "#3b2a08",
        "danger": "#f87171",
        "danger_hover": "#fca5a5",
        "danger_soft": "#3f1d24",
        "info": "#7dd3fc",
        "info_soft": "#0b3247",
        "text": "#f8fafc",
        "text_secondary": "#cbd5e1",
        "text_muted": "#94a3b8",
        "text_on_primary": "#ffffff",
        "sidebar_bg": "#070c19",
        "sidebar_fg": "#f8fafc",
        "sidebar_active": "#1b2540",
        "sidebar_hover": "#111a2e",
        "sidebar_icon": "#8fa0ba",
        "sidebar_active_icon": "#ffffff",
        "sidebar_border": "#1b2540",
        "shadow": "#000000",
        "text_accent": "#ffffff",
    },
}

FONT_SCALES = {"small": 0.92, "default": 1.0, "large": 1.12, "xlarge": 1.24}


def token_pair(name: str):
    """Return a ``(light, dark)`` pair so CustomTkinter swaps it automatically."""
    try:
        return (THEMES["light"][name], THEMES["dark"][name])
    except KeyError as exc:  # pragma: no cover - developer feedback
        raise KeyError(f"Unknown theme token: {name!r}") from exc


def entry_style() -> dict:
    """Shared colours for entries, combo boxes and text areas."""
    return {
        "fg_color": token_pair("input"),
        "border_color": token_pair("border"),
        "text_color": token_pair("text"),
        "placeholder_text_color": token_pair("text_muted"),
    }


def combo_style() -> dict:
    style = entry_style()
    style.pop("placeholder_text_color", None)
    style.update(
        {
            "button_color": token_pair("surface_hover"),
            "button_hover_color": token_pair("surface_active"),
            "dropdown_fg_color": token_pair("surface"),
            "dropdown_hover_color": token_pair("surface_hover"),
            "dropdown_text_color": token_pair("text"),
        }
    )
    return style


def radio_style() -> dict:
    return {
        "fg_color": token_pair("primary"),
        "hover_color": token_pair("primary_hover"),
        "border_color": token_pair("border_strong"),
        "text_color": token_pair("text"),
    }


def switch_style() -> dict:
    return {
        "progress_color": token_pair("primary"),
        "button_color": token_pair("surface"),
        "button_hover_color": token_pair("surface_hover"),
        "fg_color": token_pair("border_strong"),
        "text_color": token_pair("text"),
    }


# ---------------------------------------------------------------------------
# Spacing, radii, sizes
# ---------------------------------------------------------------------------
SPACING = {"4": 4, "8": 8, "12": 12, "16": 16, "20": 20, "24": 24, "32": 32}
RADIUS = {"sm": 8, "md": 12, "lg": 16, "xl": 22, "pill": 999}
PAD = {"sm": 10, "md": 16, "lg": 22, "xl": 30}
SIDEBAR_WIDTH = 248


# ---------------------------------------------------------------------------
# Typography
# ---------------------------------------------------------------------------
FONTS = {
    "mega": (30, "bold"),
    "display": (26, "bold"),
    "heading": (22, "bold"),
    "subhead": (16, "bold"),
    "card_title": (14, "bold"),
    "section": (12, "bold"),
    "body": (13, "normal"),
    "label": (13, "normal"),
    "label_bold": (13, "bold"),
    "small": (11, "normal"),
    "small_bold": (11, "bold"),
    "muted": (12, "normal"),
    "mono": (11, "normal"),
}

ARABIC_FONT_FAMILY = "IBM Plex Sans Arabic"


def _fallback_family() -> str:
    if sys.platform == "win32":
        return "Segoe UI"
    if sys.platform == "darwin":
        return "Helvetica Neue"
    return "Noto Sans"


@dataclass(frozen=True)
class FontSpec:
    family: str
    size: int
    weight: str


class ThemeManager:
    """Holds the active appearance mode and font cache."""

    _instance: "ThemeManager | None" = None

    @classmethod
    def get_instance(cls) -> "ThemeManager":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self) -> None:
        self._current_mode = "dark"
        self._scale = 1.0
        self._fonts: dict[str, str] = {}
        self._font_cache: dict[tuple[str, int, str], ctk.CTkFont] = {}
        self._icon_cache: dict[str, object] = {}
        self._register_arabic_fonts()

    # -- fonts -------------------------------------------------------------
    def _register_arabic_fonts(self) -> None:
        try:
            from ui.asset_path import assets_path

            regular = assets_path("fonts/IBM_Plex_Sans_Arabic.ttf")
            bold = assets_path("fonts/IBM_Plex_Sans_Arabic_Bold.ttf")
            for path in (regular, bold):
                if os.path.exists(path):
                    ctk.FontManager.load_font(path)
            if os.path.exists(regular):
                self._fonts[ARABIC_FONT_FAMILY] = regular
        except Exception:
            pass  # fall back to the system UI font

    @property
    def family(self) -> str:
        return ARABIC_FONT_FAMILY if ARABIC_FONT_FAMILY in self._fonts else _fallback_family()

    def font(self, name: str = "body", size: int | None = None, weight: str | None = None) -> ctk.CTkFont:
        base_size, base_weight = FONTS.get(name, (13, "normal"))
        size = int(round((size if size is not None else base_size) * self._scale))
        weight = weight or base_weight
        key = (self.family, size, weight)
        if key not in self._font_cache:
            self._font_cache[key] = ctk.CTkFont(family=self.family, size=size, weight=weight)
        return self._font_cache[key]

    def ctk_font(self, name: str = "body", size: int | None = None, weight: str | None = None) -> ctk.CTkFont:
        return self.font(name, size, weight)

    def set_scale(self, scale: float) -> None:
        self._scale = max(0.85, min(1.35, float(scale or 1.0)))
        self._font_cache.clear()

    @property
    def scale(self) -> float:
        return self._scale

    # -- colours -----------------------------------------------------------
    def color(self, token: str, mode: str | None = None) -> str:
        return THEMES[mode or self._current_mode][token]

    def get_all(self, mode: str | None = None) -> dict[str, str]:
        return dict(THEMES[mode or self._current_mode])

    def set_mode(self, mode: str) -> None:
        if mode in ("light", "dark"):
            self._current_mode = mode

    @property
    def mode(self) -> str:
        return self._current_mode

    # -- spacing -----------------------------------------------------------
    def pad(self, level: str) -> int:
        return PAD.get(level, 16)

    def radius(self, level: str) -> int:
        return RADIUS.get(level, 12)

    def spacing(self, level: str) -> int:
        return SPACING.get(level, 8)

    # -- icons -------------------------------------------------------------
    def register_icon(self, name: str, light_img, dark_img) -> None:
        self._icon_cache[f"{name}_light"] = light_img
        self._icon_cache[f"{name}_dark"] = dark_img

    def icon_image(self, name: str, mode: str | None = None):
        return self._icon_cache.get(f"{name}_{mode or self._current_mode}")

    get_icon = icon_image


def sync_appearance(mode: str) -> None:
    """Keep CustomTkinter's own light/dark switch aligned with the tokens."""
    if mode in ("light", "dark"):
        ctk.set_appearance_mode(mode)


# ---------------------------------------------------------------------------
# Backward-compatible no-ops: widgets use (light, dark) pairs already.
# ---------------------------------------------------------------------------
def apply_theme(widget, theme_tokens: dict, dark: bool = True):
    return None


def apply_theme_to_widget(widget, cfg: dict, dark: bool = True):
    return None


def apply_app_theme(app, theme_tokens: dict, dark: bool = True):
    return None

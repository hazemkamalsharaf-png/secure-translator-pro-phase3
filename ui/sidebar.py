"""Application sidebar: brand, grouped navigation, theme switch and version."""

from __future__ import annotations

import customtkinter as ctk

from ui.components.icon import icon_image
from ui.components.nav_item import NavItem
from ui.strings import APP_VERSION, t
from ui.theme import SIDEBAR_WIDTH, ThemeManager, token_pair
from version import APP_SHORT_NAME, REPO_URL

theme = ThemeManager.get_instance()


class Sidebar(ctk.CTkFrame):
    """Fixed-width dark navigation rail."""

    WIDTH = SIDEBAR_WIDTH

    WORKSPACE_ITEMS = [
        ("translation", "translate", "tab_translation"),
        ("review", "book", "tab_review"),
        ("glossary", "glossary", "tab_glossary"),
    ]
    SYSTEM_ITEMS = [
        ("settings", "settings", "tab_settings"),
        ("about", "info", "tab_about"),
    ]

    def __init__(self, master, select_tab_callback, on_theme_change=None):
        super().__init__(
            master,
            width=self.WIDTH,
            corner_radius=0,
            fg_color=token_pair("sidebar_bg"),
        )
        self.select_tab_callback = select_tab_callback
        self.on_theme_change = on_theme_change
        self._active_tab = None

        self.grid_propagate(False)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=0)  # brand
        self.grid_rowconfigure(1, weight=0)  # workspace nav
        self.grid_rowconfigure(2, weight=0)  # system nav
        self.grid_rowconfigure(3, weight=1)  # spacer
        self.grid_rowconfigure(4, weight=0)  # footer

        self.nav_items: dict[str, NavItem] = {}
        self._build_brand()
        self._build_navigation()
        self._build_footer()
        self._update_theme_button()

    # ------------------------------------------------------------------
    def _build_brand(self) -> None:
        brand = ctk.CTkFrame(self, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="ew", padx=20, pady=(26, 22))
        brand.grid_columnconfigure(1, weight=1)

        logo = ctk.CTkFrame(
            brand, width=40, height=40, corner_radius=12, fg_color=token_pair("primary")
        )
        logo.grid(row=0, column=0, rowspan=2, padx=(0, 12))
        logo.grid_propagate(False)
        ctk.CTkLabel(
            logo,
            text="",
            image=icon_image("translate", None, 21, light="#ffffff", dark="#ffffff"),
        ).place(relx=0.5, rely=0.5, anchor="center")

        name_row = ctk.CTkFrame(brand, fg_color="transparent")
        name_row.grid(row=0, column=1, sticky="sw")
        ctk.CTkLabel(
            name_row,
            text=APP_SHORT_NAME,
            font=theme.ctk_font("label_bold"),
            text_color=token_pair("sidebar_fg"),
            anchor="w",
        ).pack(side="left")
        ctk.CTkLabel(
            name_row,
            text=t("sidebar_pro_badge"),
            height=17,
            corner_radius=5,
            fg_color=token_pair("primary"),
            text_color="#ffffff",
            font=theme.ctk_font("small_bold", size=9),
            width=32,
        ).pack(side="left", padx=(6, 0))

        ctk.CTkLabel(
            brand,
            text=t("sidebar_tagline"),
            font=theme.ctk_font("small"),
            text_color=token_pair("sidebar_icon"),
            anchor="w",
        ).grid(row=1, column=1, sticky="nw")

    def _section_label(self, parent, key: str) -> None:
        ctk.CTkLabel(
            parent,
            text=t(key).upper(),
            font=theme.ctk_font("small_bold", size=10),
            text_color=token_pair("sidebar_icon"),
            anchor="w",
        ).pack(fill="x", padx=14, pady=(0, 6))

    def _build_navigation(self) -> None:
        workspace = ctk.CTkFrame(self, fg_color="transparent")
        workspace.grid(row=1, column=0, sticky="ew", padx=12)
        self._section_label(workspace, "sidebar_section_workspace")
        for tab_name, icon_name, label_key in self.WORKSPACE_ITEMS:
            self._add_nav_item(workspace, tab_name, icon_name, label_key)

        system = ctk.CTkFrame(self, fg_color="transparent")
        system.grid(row=2, column=0, sticky="ew", padx=12, pady=(22, 0))
        self._section_label(system, "sidebar_section_system")
        for tab_name, icon_name, label_key in self.SYSTEM_ITEMS:
            self._add_nav_item(system, tab_name, icon_name, label_key)

    def _add_nav_item(self, parent, tab_name, icon_name, label_key) -> None:
        item = NavItem(
            parent,
            icon_name=icon_name,
            label=t(label_key),
            command=lambda name=tab_name: self.select_tab(name),
        )
        item.pack(fill="x", padx=0, pady=3)
        self.nav_items[tab_name] = item

    def _build_footer(self) -> None:
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.grid(row=4, column=0, sticky="ew", padx=16, pady=(10, 18))
        footer.grid_columnconfigure(0, weight=1)

        ctk.CTkFrame(
            footer, height=1, corner_radius=0, fg_color=token_pair("sidebar_border")
        ).grid(row=0, column=0, sticky="ew", pady=(0, 12))

        self._theme_btn = ctk.CTkButton(
            footer,
            text="",
            font=theme.ctk_font("small"),
            fg_color=token_pair("sidebar_active"),
            hover_color=token_pair("sidebar_hover"),
            text_color=token_pair("sidebar_fg"),
            height=38,
            corner_radius=9,
            anchor="w",
            command=self.toggle_theme,
        )
        self._theme_btn.grid(row=1, column=0, sticky="ew")

        version_row = ctk.CTkFrame(footer, fg_color="transparent")
        version_row.grid(row=2, column=0, sticky="ew", pady=(12, 0))
        version_row.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            version_row,
            text=APP_VERSION,
            font=theme.ctk_font("small"),
            text_color=token_pair("sidebar_icon"),
            anchor="w",
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(
            version_row,
            text="GitHub",
            font=theme.ctk_font("small"),
            fg_color="transparent",
            hover_color=token_pair("sidebar_hover"),
            text_color=token_pair("sidebar_icon"),
            height=22,
            width=54,
            command=lambda: self._open_repo(),
        ).grid(row=0, column=1, sticky="e")

    @staticmethod
    def _open_repo() -> None:
        try:
            import webbrowser

            webbrowser.open(REPO_URL)
        except Exception:
            pass

    # ------------------------------------------------------------------
    def set_active(self, name: str) -> None:
        """Highlight a tab without firing the navigation callback."""
        self._active_tab = name
        for tab_name, item in self.nav_items.items():
            item.activate() if tab_name == name else item.deactivate()

    def select_tab(self, name: str) -> None:
        self.set_active(name)
        if self.select_tab_callback:
            self.select_tab_callback(name)

    # ------------------------------------------------------------------
    def toggle_theme(self) -> None:
        new_mode = "dark" if theme.mode == "light" else "light"
        theme.set_mode(new_mode)
        self._update_theme_button()
        if self.on_theme_change:
            self.on_theme_change(new_mode)

    def _update_theme_button(self) -> None:
        dark_active = theme.mode == "dark"
        label = t("sidebar_theme_light") if dark_active else t("sidebar_theme_dark")
        glyph = "sun" if dark_active else "moon"
        self._theme_btn.configure(
            text=f"  {label}",
            image=icon_image(glyph, None, 16, light="#cbd5e1", dark="#cbd5e1"),
            compound="left",
        )

    # Backwards-compatible aliases
    _toggle_theme = toggle_theme
    _update_theme_icons = lambda self, _mode=None: self._update_theme_button()


__all__ = ["Sidebar"]

"""Main application window: top bar, page switching and global shortcuts."""

from __future__ import annotations

import os
import tkinter as tk

import customtkinter as ctk

from paths import assets_path
from ui.help_dialog import ShortcutsDialog
from ui.sidebar import Sidebar
from ui.strings import t
from ui.tabs.about_tab import AboutTab
from ui.tabs.glossary_tab import GlossaryTab
from ui.tabs.review_tab import ReviewTab
from ui.tabs.settings_tab import SettingsTab
from ui.tabs.translation_tab import TranslationTab
from ui.theme import ThemeManager, token_pair, sync_appearance
from version import APP_NAME, APP_VERSION

theme = ThemeManager.get_instance()


class MainWindow(ctk.CTk):
    """Three-pane shell: sidebar, top bar and the active tab page."""

    TOPBAR_HEIGHT = 72
    MIN_SIZE = (1040, 680)
    DEFAULT_SIZE = (1320, 840)

    TAB_TITLE_KEYS = {
        "translation": ("tab_translation", "trans_subtitle"),
        "review": ("tab_review", "review_subtitle"),
        "glossary": ("tab_glossary", "glossary_subtitle"),
        "settings": ("tab_settings", "settings_subtitle"),
        "about": ("tab_about", "about_subtitle"),
    }

    def __init__(self, config_manager):
        super().__init__()

        # Icons are CTkImage objects bound to this interpreter; a fresh window
        # (relaunch or a new test root) must not reuse stale images.
        from ui.components.icon import clear_cache

        clear_cache()

        self.config_manager = config_manager
        self.current_tab = None
        self._selecting = False
        self._shortcuts_dialog = None

        self.title(APP_NAME)
        self.minsize(*self.MIN_SIZE)
        self.configure(fg_color=token_pair("bg"))
        self._set_window_icon()
        self._restore_geometry()

        self.grid_columnconfigure(0, weight=0, minsize=Sidebar.WIDTH)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.sidebar = Sidebar(self, self.select_tab, on_theme_change=self.on_theme_change)
        self.sidebar.grid(row=0, column=0, sticky="nsew")

        self._build_content_area()

        self.tabs: dict[str, ctk.CTkFrame] = {}
        self._init_tabs()
        self.select_tab("translation")
        self._bind_shortcuts()

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def _build_content_area(self) -> None:
        self.content_frame = ctk.CTkFrame(
            self, corner_radius=0, fg_color=token_pair("bg")
        )
        self.content_frame.grid(row=0, column=1, sticky="nsew")
        self.content_frame.grid_columnconfigure(0, weight=1)
        self.content_frame.grid_rowconfigure(2, weight=1)

        self._create_top_bar()

        ctk.CTkFrame(
            self.content_frame, height=1, corner_radius=0, fg_color=token_pair("border")
        ).grid(row=1, column=0, sticky="ew")

        self.body_frame = ctk.CTkFrame(
            self.content_frame, fg_color=token_pair("bg"), corner_radius=0
        )
        self.body_frame.grid(row=2, column=0, sticky="nsew")
        self.body_frame.grid_columnconfigure(0, weight=1)
        self.body_frame.grid_rowconfigure(0, weight=1)

    def _create_top_bar(self) -> None:
        bar = ctk.CTkFrame(
            self.content_frame,
            height=self.TOPBAR_HEIGHT,
            fg_color=token_pair("bg"),
            corner_radius=0,
        )
        bar.grid(row=0, column=0, sticky="ew")
        bar.grid_propagate(False)
        bar.grid_columnconfigure(0, weight=1)
        bar.grid_rowconfigure(0, weight=1)

        title_col = ctk.CTkFrame(bar, fg_color="transparent")
        title_col.grid(row=0, column=0, sticky="w", padx=(32, 12))

        self.top_bar_title = ctk.CTkLabel(
            title_col,
            text=t("tab_translation"),
            font=theme.ctk_font("heading"),
            text_color=token_pair("text"),
            anchor="w",
        )
        self.top_bar_title.pack(anchor="w")

        self.top_bar_subtitle = ctk.CTkLabel(
            title_col,
            text=t("trans_subtitle"),
            font=theme.ctk_font("small"),
            text_color=token_pair("text_muted"),
            anchor="w",
        )
        self.top_bar_subtitle.pack(anchor="w", pady=(1, 0))

        actions = ctk.CTkFrame(bar, fg_color="transparent")
        actions.grid(row=0, column=1, sticky="e", padx=(12, 28))

        ctk.CTkButton(
            actions,
            text="F1",
            font=theme.ctk_font("small_bold"),
            width=34,
            height=30,
            corner_radius=8,
            fg_color="transparent",
            hover_color=token_pair("surface_hover"),
            border_width=1,
            border_color=token_pair("border"),
            text_color=token_pair("text_muted"),
            command=self.show_shortcuts,
        ).pack(side="left", padx=(0, 10))

        version_pill = ctk.CTkLabel(
            actions,
            text=APP_VERSION,
            font=theme.ctk_font("small_bold"),
            text_color=token_pair("primary_text"),
            fg_color=token_pair("primary_soft"),
            corner_radius=theme.radius("pill"),
            height=28,
            width=64,
        )
        version_pill.pack(side="left")

    def _init_tabs(self) -> None:
        self.tabs["translation"] = TranslationTab(self.body_frame, self.config_manager)
        self.tabs["review"] = ReviewTab(self.body_frame, self.config_manager)
        self.tabs["glossary"] = GlossaryTab(self.body_frame)
        self.tabs["settings"] = SettingsTab(self.body_frame, config_manager=self.config_manager)
        self.tabs["about"] = AboutTab(self.body_frame, self.config_manager)
        for tab in self.tabs.values():
            tab.grid(row=0, column=0, sticky="nsew")

    # ------------------------------------------------------------------
    # Window chrome
    # ------------------------------------------------------------------
    def _set_window_icon(self) -> None:
        ico = assets_path("app.ico")
        try:
            if os.path.exists(ico):
                self.iconbitmap(ico)
                return
        except Exception:
            pass

        try:
            from PIL import Image, ImageTk

            from ui.icon_factory import render_icon

            image = render_icon("translate", "#6366f1", 64)
            if image is not None:
                self._icon_photo = ImageTk.PhotoImage(image)
                self.iconphoto(True, self._icon_photo)
        except Exception:
            pass

    def _restore_geometry(self) -> None:
        geometry = self.config_manager.get("window_geometry")
        if isinstance(geometry, str) and "x" in geometry:
            try:
                self.geometry(geometry)
            except Exception:
                pass
        else:
            width, height = self.DEFAULT_SIZE
            x = max(0, (self.winfo_screenwidth() - width) // 2)
            y = max(0, (self.winfo_screenheight() - height) // 2 - 20)
            self.geometry(f"{width}x{height}+{x}+{y}")

        if self.config_manager.get("window_maximized"):
            self.after(120, self._maximize)

    def _maximize(self) -> None:
        try:
            self.state("zoomed")
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------
    def select_tab(self, name: str) -> None:
        if name not in self.tabs or self._selecting:
            return
        self._selecting = True
        try:
            for tab in self.tabs.values():
                tab.grid_remove()
            self.tabs[name].grid()
            self.current_tab = name

            title_key, subtitle_key = self.TAB_TITLE_KEYS.get(name, (None, None))
            self.top_bar_title.configure(text=t(title_key) if title_key else name.title())
            self.top_bar_subtitle.configure(text=t(subtitle_key) if subtitle_key else "")

            self.sidebar.set_active(name)

            on_show = getattr(self.tabs[name], "on_show", None)
            if callable(on_show):
                on_show()
        finally:
            self._selecting = False

    def _bind_shortcuts(self) -> None:
        for index, name in enumerate(("translation", "review", "glossary", "settings", "about"), start=1):
            self.bind(f"<Control-Key-{index}>", lambda _e, n=name: self.select_tab(n))

        self.bind("<F1>", lambda _e: self.show_shortcuts())
        self.bind("<Control-o>", lambda _e: self._translation_action("browse_file"))
        self.bind("<Control-O>", lambda _e: self._translation_action("browse_file"))
        self.bind("<Control-Return>", lambda _e: self._translation_action("start_translation"))
        self.bind("<Escape>", lambda _e: self._escape_pressed())
        self.bind("<Control-s>", lambda _e: self._save_current_tab())
        self.bind("<Control-S>", lambda _e: self._save_current_tab())
        self.bind("<Control-Shift-L>", lambda _e: self.sidebar.toggle_theme())

    def open_review(self, directory: str, stage: str) -> None:
        """Bring a book that waits for approval to the front."""
        self.select_tab("review")
        self.tabs["review"].open_project(directory, stage)

    def set_languages(self, source: str, target: str) -> None:
        """Follow the direction of a resumed book, in Settings too."""
        if (source, target) != (self.config_manager.get("source_lang"), self.config_manager.get("target_lang")):
            self.config_manager.update(source_lang=source, target_lang=target)
            self.tabs["settings"].show_languages(source, target)

    def _translation_action(self, method: str) -> None:
        tab = self.tabs.get("translation")
        if tab is not None:
            self.select_tab("translation")
            action = getattr(tab, method, None)
            if callable(action):
                action()

    def _escape_pressed(self) -> None:
        """Esc stops a running translation without changing pages."""
        translation = self.tabs.get("translation")
        if translation is not None and translation.is_running():
            translation.cancel_translation()

    def _save_current_tab(self) -> None:
        tab = self.tabs.get(self.current_tab)
        save = getattr(tab, "save", None)
        if callable(save):
            save()

    def show_shortcuts(self) -> None:
        if self._shortcuts_dialog is not None:
            try:
                if self._shortcuts_dialog.winfo_exists():
                    self._shortcuts_dialog.lift()
                    return
            except Exception:
                pass
        self._shortcuts_dialog = ShortcutsDialog(self)
        self._shortcuts_dialog.show(wait=False)

    # ------------------------------------------------------------------
    # Theme
    # ------------------------------------------------------------------
    def on_theme_change(self, mode: str) -> None:
        theme.set_mode(mode)
        sync_appearance(mode)
        try:
            cfg = self.config_manager.get_config()
            cfg["theme_mode"] = mode
            self.config_manager.save(cfg)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Close / lifecycle
    # ------------------------------------------------------------------
    def _on_close(self) -> None:
        translation = self.tabs.get("translation")
        is_running = bool(getattr(translation, "is_running", lambda: False)())

        if is_running:
            from ui.components.dialog import ConfirmDialog

            if not ConfirmDialog.ask(
                self,
                t("quit_title"),
                t("quit_body"),
                confirm_text=t("quit_confirm"),
                danger=True,
                icon_name="warning",
            ):
                return
            stop = getattr(translation, "cancel_translation", None)
            if callable(stop):
                stop(confirm=False)
            shutdown = getattr(translation, "shutdown", None)
            if callable(shutdown):
                shutdown()

        try:
            cfg = self.config_manager.get_config()
            if self.state() == "zoomed":
                cfg["window_maximized"] = True
            else:
                cfg["window_geometry"] = self.geometry()
                cfg["window_maximized"] = False
            self.config_manager.save(cfg)
        except Exception:
            pass

        try:
            self.destroy()
        except Exception:
            pass


__all__ = ["MainWindow"]

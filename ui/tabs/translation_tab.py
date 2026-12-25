"""Translation workspace: document selection, persona, run controls and log."""

from __future__ import annotations

import os
import queue
import threading
import time
from datetime import datetime

import customtkinter as ctk
from tkinter import filedialog

from core.document import is_supported, read_document
from core.engine import TranslationEngine
from paths import archive_dir, open_in_explorer, output_dir
from ui.components.button import GhostButton, PrimaryButton, SecondaryButton
from ui.components.card import Card
from ui.components.dialog import ConfirmDialog
from ui.components.stat import StatTile
from ui.components.toast import Toast
from ui.strings import t
from ui.theme import ThemeManager, entry_style, token_pair

theme = ThemeManager.get_instance()

MAX_FILE_BYTES = 20 * 1024 * 1024
PRESET_KEYS = {
    "trans_preset_literary": "trans_preset_literary_text",
    "trans_preset_technical": "trans_preset_technical_text",
    "trans_preset_faithful": "trans_preset_faithful_text",
    "trans_preset_casual": "trans_preset_casual_text",
}
MAX_RECENT = 4


def _human_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


def _shorten(path: str, limit: int = 58) -> str:
    if len(path) <= limit:
        return path
    return "…" + path[-(limit - 1):]


class TranslationTab(ctk.CTkFrame):
    """The main workspace page."""

    def __init__(self, master, config_manager):
        super().__init__(master, fg_color=token_pair("bg"))

        self.config_manager = config_manager
        self._toast = Toast(self)
        self._engine: TranslationEngine | None = None
        self._running = False
        self._stopping = False
        self._selected_path = ""
        self._selected_token = 0
        self._document = None
        self._output_path = ""
        self._start_when_loaded = False
        self._started_at = None
        self._eta_job = None
        self._stacked = False
        self._events: queue.Queue = queue.Queue()

        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color=token_pair("bg"), corner_radius=0)
        self.scroll_frame.pack(fill="both", expand=True)

        self.wrapper = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        self.wrapper.pack(fill="x", padx=28, pady=(22, 30))
        self.wrapper.grid_columnconfigure(0, weight=1)

        self._build_stats()
        self._build_columns()
        self._build_source_card()
        self._build_persona_card()
        self._build_options_card()
        self._build_run_card()
        self._build_log_card()

        self.bind("<Configure>", self._on_resize, add="+")
        self._load_persona_from_config()
        self._refresh_stats()
        self.after(60, self._drain_events)

    # ------------------------------------------------------------------
    # Worker-thread → UI bridge
    # ------------------------------------------------------------------
    def _post(self, kind: str, *payload) -> None:
        """Queue an event for the Tk main thread (never touch Tk from a worker)."""
        self._events.put((kind, payload))

    def _drain_events(self) -> None:
        while True:
            try:
                kind, payload = self._events.get_nowait()
            except queue.Empty:
                break
            try:
                if kind == "doc":
                    self._handle_document_loaded(*payload)
                elif kind == "progress":
                    self._apply_progress(*payload)
                elif kind == "log":
                    self._append_log(payload[0])
                elif kind == "error":
                    self._apply_error(payload[0])
                elif kind == "complete":
                    self._apply_complete(payload[0])
                elif kind == "review":
                    self._apply_review(*payload)
                elif kind == "cancelled":
                    self._apply_cancelled(payload[0] if payload else "")
            except Exception:  # noqa: BLE001 - one bad event must not kill the loop
                from core.logging_helper import AppLogger

                AppLogger.get_instance().exception("UI event failed")
        try:
            if self.winfo_exists():
                self.after(60, self._drain_events)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def _build_stats(self) -> None:
        strip = ctk.CTkFrame(self.wrapper, fg_color="transparent")
        strip.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        for column in range(3):
            strip.grid_columnconfigure(column, weight=1, uniform="stats")

        self.stat_engine = StatTile(strip, t("trans_stat_engine"), "—", "settings")
        self.stat_engine.grid(row=0, column=0, sticky="ew", padx=(0, 10))

        self.stat_language = StatTile(strip, t("trans_stat_language"), "—", "translate")
        self.stat_language.grid(row=0, column=1, sticky="ew", padx=5)

        self.stat_glossary = StatTile(strip, t("trans_stat_glossary"), "—", "glossary")
        self.stat_glossary.grid(row=0, column=2, sticky="ew", padx=(10, 0))

    def _build_columns(self) -> None:
        self.columns = ctk.CTkFrame(self.wrapper, fg_color="transparent")
        self.columns.grid(row=1, column=0, sticky="ew")
        self.columns.grid_columnconfigure(0, weight=3, uniform="cols")
        self.columns.grid_columnconfigure(1, weight=2, uniform="cols")

        self.left_column = ctk.CTkFrame(self.columns, fg_color="transparent")
        self.left_column.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        self.left_column.grid_columnconfigure(0, weight=1)

        self.right_column = ctk.CTkFrame(self.columns, fg_color="transparent")
        self.right_column.grid(row=0, column=1, sticky="nsew", padx=(14, 0))
        self.right_column.grid_columnconfigure(0, weight=1)

    def _on_resize(self, event) -> None:
        narrow = event.width < 980
        if narrow == self._stacked:
            return
        self._stacked = narrow
        if narrow:
            self.columns.grid_columnconfigure(0, weight=1, uniform="")
            self.columns.grid_columnconfigure(1, weight=0, uniform="")
            self.left_column.grid_configure(row=0, column=0, padx=0)
            self.right_column.grid_configure(row=1, column=0, padx=0, pady=(14, 0))
        else:
            self.columns.grid_columnconfigure(0, weight=3, uniform="cols")
            self.columns.grid_columnconfigure(1, weight=2, uniform="cols")
            self.left_column.grid_configure(row=0, column=0, padx=(0, 14), pady=0)
            self.right_column.grid_configure(row=0, column=1, padx=(14, 0), pady=0)

    # ------------------------------------------------------------------
    # Source document
    # ------------------------------------------------------------------
    def _build_source_card(self) -> None:
        card = Card(self.left_column, t("trans_source_label"), t("trans_source_subtitle"))
        card.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        self.source_card = card

        self.drop_zone = ctk.CTkFrame(
            card.body_frame,
            fg_color=token_pair("input"),
            corner_radius=theme.radius("md"),
            border_width=1,
            border_color=token_pair("border_strong"),
            height=164,
        )
        self.drop_zone.pack(fill="x")
        self.drop_zone.pack_propagate(False)

        ctk.CTkLabel(
            self.drop_zone, text="", image=self._icon("upload", "primary", 26), width=30
        ).pack(pady=(20, 2))

        self.drop_title = ctk.CTkLabel(
            self.drop_zone,
            text=t("trans_drop_hint"),
            font=theme.ctk_font("label_bold"),
            text_color=token_pair("text"),
        )
        self.drop_title.pack()

        ctk.CTkLabel(
            self.drop_zone,
            text=t("trans_supported_formats"),
            font=theme.ctk_font("small"),
            text_color=token_pair("text_muted"),
        ).pack(pady=(2, 8))

        PrimaryButton(
            self.drop_zone,
            text=t("trans_browse"),
            command=self.browse_file,
            height=34,
            width=150,
            icon_name="folder",
        ).pack()

        for widget in (self.drop_zone, self.drop_title):
            widget.bind("<Button-1>", lambda _e: self.browse_file())

        # Selected file panel (hidden until a file is chosen)
        self.file_panel = ctk.CTkFrame(card.body_frame, fg_color="transparent")

        icon_box = ctk.CTkFrame(
            self.file_panel, width=46, height=46, corner_radius=12,
            fg_color=token_pair("primary_soft"),
        )
        icon_box.grid(row=0, column=0, rowspan=2, padx=(0, 12))
        icon_box.grid_propagate(False)
        ctk.CTkLabel(icon_box, text="", image=self._icon("file", "primary", 20)).place(
            relx=0.5, rely=0.5, anchor="center"
        )

        self.file_name_label = ctk.CTkLabel(
            self.file_panel,
            text="",
            font=theme.ctk_font("label_bold"),
            text_color=token_pair("text"),
            anchor="w",
        )
        self.file_name_label.grid(row=0, column=1, sticky="w")

        self.file_meta_label = ctk.CTkLabel(
            self.file_panel,
            text="",
            font=theme.ctk_font("small"),
            text_color=token_pair("text_muted"),
            anchor="w",
        )
        self.file_meta_label.grid(row=1, column=1, sticky="w", pady=(2, 0))

        buttons = ctk.CTkFrame(self.file_panel, fg_color="transparent")
        buttons.grid(row=0, column=2, rowspan=2, sticky="e")
        GhostButton(
            buttons, text=t("trans_change"), command=self.browse_file,
            height=30, width=76, icon_name="refresh",
        ).pack(side="left", padx=(0, 6))
        GhostButton(
            buttons, text=t("trans_remove"), command=self.clear_file,
            height=30, width=76, icon_name="x",
        ).pack(side="left")

        self.file_panel.grid_columnconfigure(1, weight=1)

        # Recent documents
        self.recent_frame = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        self.recent_title = ctk.CTkLabel(
            self.recent_frame,
            text=t("trans_recent").upper(),
            font=theme.ctk_font("small_bold", size=9),
            text_color=token_pair("text_muted"),
            anchor="w",
        )
        self.recent_title.pack(anchor="w", pady=(10, 4))
        self.recent_buttons = ctk.CTkFrame(self.recent_frame, fg_color="transparent", height=1)
        self.recent_buttons.pack(fill="x")
        self.recent_frame.pack(fill="x", pady=(8, 0))

    def _show_selected(self, document) -> None:
        self._document = document
        self._selected_path = document.path
        self.drop_zone.pack_forget()
        self.file_panel.pack(fill="x", before=self.recent_frame)
        self.file_name_label.configure(text=document.name)
        size = int(document.meta.get("size") or 0)
        self.file_meta_label.configure(
            text=(
                f"{_human_size(size) if size else '—'}  ·  "
                f"{document.words:,} {t('trans_words')}  ·  "
                f"{document.paragraphs:,} {t('trans_paragraphs')}"
            )
        )
        if document.warnings:
            self._toast.show(t("toast_warning"), "\n".join(document.warnings), "warning")
        self._remember_recent(document.path)
        self._set_idle_status(t("trans_status_ready_hint"))

    def clear_file(self) -> None:
        self._selected_path = ""
        self._document = None
        self.file_panel.pack_forget()
        self.drop_zone.pack(fill="x", before=self.recent_frame)
        self._set_idle_status(t("trans_status_ready_hint"))

    def browse_file(self) -> None:
        if self._running:
            self._toast.show(t("toast_info"), t("trans_already_running"), "info")
            return
        path = filedialog.askopenfilename(
            title=t("trans_browse_title"),
            filetypes=[
                ("Documents", "*.txt *.docx *.md"),
                ("Text files", "*.txt"),
                ("Word documents", "*.docx"),
                ("All files", "*.*"),
            ],
        )
        if path:
            self.select_file(path)

    def select_file(self, path: str) -> None:
        if not path:
            return
        if self._running:
            self._toast.show(t("toast_info"), t("trans_already_running"), "info")
            return
        if not is_supported(path):
            self._toast.show(t("toast_warning"), t("trans_invalid_file"), "warning")
            return
        if not os.path.exists(path):
            self._toast.show(t("toast_error"), t("trans_file_missing"), "error")
            return
        try:
            size = os.path.getsize(path)
        except OSError:
            self._toast.show(t("toast_error"), t("trans_cannot_read_file"), "error")
            return
        if size > MAX_FILE_BYTES:
            self._toast.show(t("toast_warning"), t("trans_file_too_large"), "warning")
            return

        self._selected_path = path
        self._selected_token += 1
        token = self._selected_token

        self._show_loading_file(path)

        def worker():
            try:
                document = read_document(path)
                error = None
            except Exception as exc:  # noqa: BLE001 - surfaced to the user
                document, error = None, str(exc)
            self._post("doc", token, document, error)

        threading.Thread(target=worker, daemon=True).start()

    def _show_loading_file(self, path: str) -> None:
        self.drop_zone.pack_forget()
        self.file_panel.pack(fill="x", before=self.recent_frame)
        self.file_name_label.configure(text=os.path.basename(path))
        self.file_meta_label.configure(text=t("trans_reading_document"))

    def _handle_document_loaded(self, token: int, document, error: str | None) -> None:
        if token != self._selected_token:
            return
        if error or document is None:
            self._start_when_loaded = False
            self.clear_file()
            self._toast.show(t("toast_error"), error or t("trans_cannot_read_file"), "error")
            return
        self._show_selected(document)
        if self._start_when_loaded:
            self._start_when_loaded = False
            self.start_translation()

    def _remember_recent(self, path: str) -> None:
        try:
            cfg = self.config_manager.get_config()
            recent = [p for p in (cfg.get("recent_files") or []) if p != path]
            recent.insert(0, path)
            cfg["recent_files"] = recent[:MAX_RECENT]
            self.config_manager.save(cfg)
        except Exception:
            pass
        self._refresh_recent()

    def _refresh_recent(self) -> None:
        for child in self.recent_buttons.winfo_children():
            child.destroy()

        recent = []
        try:
            recent = [p for p in (self.config_manager.get("recent_files") or []) if os.path.exists(p)]
        except Exception:
            pass
        recent = recent[:MAX_RECENT]

        if not recent:
            self.recent_title.configure(text=t("trans_recent").upper() + " · " + t("trans_recent_empty"))
            return

        self.recent_title.configure(text=t("trans_recent").upper())
        for path in recent:
            GhostButton(
                self.recent_buttons,
                text=_shorten(os.path.basename(path), 46),
                command=lambda p=path: self.select_file(p),
                height=28,
                icon_name="file",
                anchor="w",
            ).pack(side="top", fill="x", pady=1)

    # ------------------------------------------------------------------
    # Persona
    # ------------------------------------------------------------------
    def _build_persona_card(self) -> None:
        card = Card(self.left_column, t("trans_persona_label"), t("trans_persona_subtitle"))
        card.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        card.add_action_button(t("trans_persona_reset"), self._reset_persona, "refresh")

        top = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        top.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(
            top, text=t("trans_preset_label"), font=theme.ctk_font("small"),
            text_color=token_pair("text_muted"),
        ).pack(side="left", padx=(0, 10))

        self.preset_var = ctk.StringVar(value=t("trans_preset_literary"))
        self.preset_combo = ctk.CTkComboBox(
            top,
            values=[t(key) for key in PRESET_KEYS],
            variable=self.preset_var,
            state="readonly",
            font=theme.ctk_font("body"),
            height=32,
            width=170,
            corner_radius=theme.radius("sm"),
            border_width=1,
            button_color=token_pair("surface_hover"),
            button_hover_color=token_pair("surface_active"),
            dropdown_fg_color=token_pair("surface"),
            dropdown_hover_color=token_pair("surface_hover"),
            dropdown_text_color=token_pair("text"),
            fg_color=token_pair("input"),
            border_color=token_pair("border"),
            text_color=token_pair("text"),
            command=self._apply_preset,
        )
        self.preset_combo.pack(side="left")

        self.txt_persona = ctk.CTkTextbox(
            card.body_frame,
            font=theme.ctk_font("body"),
            corner_radius=theme.radius("sm"),
            border_width=1,
            border_color=token_pair("border"),
            fg_color=token_pair("surface"),
            text_color=token_pair("text"),
            height=112,
            wrap="word",
        )
        self.txt_persona.pack(fill="x")
        self.txt_persona.insert("0.0", t("trans_persona_default"))
        self.txt_persona.bind("<KeyRelease>", lambda _e: self._update_persona_count())

        footer = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        footer.pack(fill="x", pady=(6, 0))
        ctk.CTkLabel(
            footer,
            text=t("trans_persona_help"),
            font=theme.ctk_font("small"),
            text_color=token_pair("text_muted"),
            anchor="w",
            wraplength=360,
            justify="left",
        ).pack(side="left", fill="x", expand=True)
        self.persona_count = ctk.CTkLabel(
            footer, text="", font=theme.ctk_font("small"),
            text_color=token_pair("text_muted"),
        )
        self.persona_count.pack(side="right")
        self._update_persona_count()

    def _apply_preset(self, value: str) -> None:
        key = next((text for name, text in PRESET_KEYS.items() if t(name) == value), None)
        if key:
            self.txt_persona.delete("0.0", "end")
            self.txt_persona.insert("0.0", t(key))
            self._update_persona_count()

    def _reset_persona(self) -> None:
        self.preset_var.set(t("trans_preset_literary"))
        self._apply_preset(t("trans_preset_literary"))

    def _update_persona_count(self) -> None:
        text = self.txt_persona.get("0.0", "end").strip()
        self.persona_count.configure(text=t("trans_persona_chars", count=len(text)))

    def _load_persona_from_config(self) -> None:
        saved = self.config_manager.get("translator_persona")
        if isinstance(saved, str) and saved.strip():
            self.txt_persona.delete("0.0", "end")
            self.txt_persona.insert("0.0", saved)
            self.preset_var.set(next((t(name) for name, text in PRESET_KEYS.items() if t(text) == saved),
                                     t("trans_preset_custom")))
            self._update_persona_count()

    # ------------------------------------------------------------------
    # Options
    # ------------------------------------------------------------------
    def _build_options_card(self) -> None:
        card = Card(self.left_column, t("trans_options"))
        card.grid(row=2, column=0, sticky="ew", pady=(0, 14))
        self.open_when_done_var = ctk.BooleanVar(
            value=bool(self.config_manager.get("open_when_done"))
        )
        self.save_txt_var = ctk.BooleanVar(value=bool(self.config_manager.get("save_txt_copy")))

        self.approve_first_var = ctk.BooleanVar(value=bool(self.config_manager.get("approve_first")))
        self.export_epub_var = ctk.BooleanVar(value=bool(self.config_manager.get("export_epub")))
        self._option_switch(card.body_frame, t("trans_approve_first"),
                            self.approve_first_var, "approve_first")
        self._option_switch(card.body_frame, t("trans_export_epub"),
                            self.export_epub_var, "export_epub")
        self._option_switch(card.body_frame, t("trans_open_when_done"),
                            self.open_when_done_var, "open_when_done")
        self._option_switch(card.body_frame, t("trans_save_txt"),
                            self.save_txt_var, "save_txt_copy")

    def _option_switch(self, parent, label: str, variable: ctk.BooleanVar, config_key: str) -> None:
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=2)
        switch = ctk.CTkSwitch(
            row,
            text="",
            variable=variable,
            width=40,
            height=20,
            switch_width=36,
            switch_height=18,
            progress_color=token_pair("primary"),
            button_color=token_pair("surface"),
            button_hover_color=token_pair("surface_hover"),
            fg_color=token_pair("border_strong"),
        )
        switch.pack(side="left", padx=(0, 12))
        ctk.CTkLabel(
            row, text=label, font=theme.ctk_font("body"),
            text_color=token_pair("text_secondary"), anchor="w",
        ).pack(side="left", fill="x", expand=True)
        switch.configure(command=lambda: self._save_option(config_key, variable.get()))

    def _save_option(self, key: str, value) -> None:
        try:
            cfg = self.config_manager.get_config()
            cfg[key] = value
            self.config_manager.save(cfg)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Run card
    # ------------------------------------------------------------------
    def _build_run_card(self) -> None:
        card = Card(self.right_column, t("trans_status_ready"), t("trans_status_ready_hint"))
        card.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        self.run_card = card

        head = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        head.pack(fill="x")
        head.grid_columnconfigure(1, weight=1)

        from ui.components.badge import StatusBadge

        self.status_badge = StatusBadge(head, "idle", t("trans_status_ready"))
        self.status_badge.grid(row=0, column=0, sticky="w")
        self.percent_label = ctk.CTkLabel(
            head, text="0%", font=theme.ctk_font("display"),
            text_color=token_pair("text"),
        )
        self.percent_label.grid(row=0, column=1, sticky="e")

        self.progress_bar = ctk.CTkProgressBar(
            card.body_frame,
            progress_color=token_pair("primary"),
            fg_color=token_pair("border"),
            height=9,
            corner_radius=5,
        )
        self.progress_bar.set(0)
        self.progress_bar.pack(fill="x", pady=(12, 8))

        self.status_label = ctk.CTkLabel(
            card.body_frame,
            text=t("trans_status_ready_hint"),
            font=theme.ctk_font("small"),
            text_color=token_pair("text_muted"),
            anchor="w",
            justify="left",
            wraplength=300,
        )
        self.status_label.pack(fill="x")

        metrics = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        metrics.pack(fill="x", pady=(14, 12))
        for column in range(3):
            metrics.grid_columnconfigure(column, weight=1)

        self.metric_chunk = self._metric(metrics, "trans_chunk", "0 / 0", 0)
        self.metric_elapsed = self._metric(metrics, "trans_elapsed", "0:00", 1)
        self.metric_eta = self._metric(metrics, "trans_eta", "—", 2)

        actions = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        actions.pack(fill="x", pady=(4, 0))
        self.btn_start = PrimaryButton(
            actions, text=t("trans_start"), command=self.start_translation,
            height=40, icon_name="play",
        )
        self.btn_start.pack(side="left", fill="x", expand=True)
        self.btn_cancel = GhostButton(
            actions, text=t("trans_cancel"), command=self.cancel_translation,
            height=40, width=96, icon_name="x", state="disabled",
        )
        self.btn_cancel.pack(side="left", padx=(8, 0))

        self.output_actions = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        self.btn_open_doc = SecondaryButton(
            self.output_actions, text=t("trans_open_output"), icon_name="external",
            command=self._open_output_document, height=34,
        )
        self.btn_open_doc.pack(side="left", fill="x", expand=True)
        GhostButton(
            self.output_actions, text=t("trans_open_folder"), icon_name="folder",
            command=self._open_output_folder, height=34,
        ).pack(side="left", padx=(8, 0))

    def _metric(self, parent, key: str, value: str, column: int):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid(row=0, column=column, sticky="w", padx=(0 if column == 0 else 8, 0))
        caption_key = {
            "trans_chunk": "trans_progress_label",
            "trans_elapsed": "trans_elapsed",
            "trans_eta": "trans_eta",
        }[key]
        ctk.CTkLabel(
            frame, text=t(caption_key).upper(), font=theme.ctk_font("small_bold", size=9),
            text_color=token_pair("text_muted"), anchor="w",
        ).pack(anchor="w")
        label = ctk.CTkLabel(
            frame, text=value, font=theme.ctk_font("label_bold"),
            text_color=token_pair("text"), anchor="w",
        )
        label.pack(anchor="w")
        return label

    # ------------------------------------------------------------------
    # Activity log
    # ------------------------------------------------------------------
    def _build_log_card(self) -> None:
        card = Card(self.right_column, t("trans_log_title"), t("trans_log_subtitle"))
        card.grid(row=1, column=0, sticky="ew")
        card.add_action_button(t("trans_log_copy"), self._copy_log, "download")
        card.add_action_button(t("trans_log_clear"), self._clear_log, "trash")

        self.log_box = ctk.CTkTextbox(
            card.body_frame,
            font=ctk.CTkFont(family="Consolas", size=11),
            fg_color=token_pair("input"),
            text_color=token_pair("text_secondary"),
            border_width=1,
            border_color=token_pair("border"),
            corner_radius=theme.radius("sm"),
            height=220,
            wrap="word",
        )
        self.log_box.pack(fill="both", expand=True)
        self.log_box.insert("0.0", t("trans_log_empty"))
        self.log_box.configure(state="disabled")
        self._log_lines: list[str] = []

    def _append_log(self, message: str) -> None:
        try:
            if not self.winfo_exists():
                return
        except Exception:
            return
        stamp = datetime.now().strftime("%H:%M:%S")
        line = f"[{stamp}] {message}"
        self._log_lines.append(line)
        self.log_box.configure(state="normal")
        if len(self._log_lines) == 1:
            self.log_box.delete("0.0", "end")
        self.log_box.insert("end", line + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _copy_log(self) -> None:
        try:
            self.clipboard_clear()
            self.clipboard_append("\n".join(self._log_lines))
            self._toast.show(t("toast_success"), t("trans_log_copied"), "success")
        except Exception:
            pass

    def _clear_log(self) -> None:
        self._log_lines.clear()
        self.log_box.configure(state="normal")
        self.log_box.delete("0.0", "end")
        self.log_box.insert("0.0", t("trans_log_empty"))
        self.log_box.configure(state="disabled")

    # ------------------------------------------------------------------
    # Engine lifecycle
    # ------------------------------------------------------------------
    def is_running(self) -> bool:
        return self._running

    def shutdown(self, timeout: float = 4.0) -> None:
        """Stop the engine and give it a moment to save a partial document."""
        if self._engine is not None and self._engine.is_alive():
            try:
                self._engine.stop()
                self._engine.join(timeout)
            except Exception:
                pass

    def start_translation(self) -> None:
        if self._running:
            self._toast.show(t("toast_info"), t("trans_already_running"), "info")
            return

        path = self._selected_path
        if not path or not os.path.exists(path):
            self._toast.show(t("toast_warning"), t("trans_select_file_hint"), "warning")
            self.browse_file()
            return

        if not self._engine_ready():
            return

        out_dir = (self.config_manager.get("output_dir") or "").strip() or output_dir()
        arc_dir = (self.config_manager.get("archive_dir") or "").strip() or archive_dir()
        try:
            os.makedirs(out_dir, exist_ok=True)
            os.makedirs(arc_dir, exist_ok=True)
        except OSError as exc:
            self._toast.show(t("toast_error"), f"{t('settings_output_dir')}: {exc}", "error")
            return

        persona = self.txt_persona.get("0.0", "end").strip() or t("trans_persona_default")
        self._save_option("translator_persona", persona)

        self._running = True
        self._stopping = False
        self._output_path = ""
        self._started_at = time.monotonic()
        self.btn_start.configure(state="disabled", text=t("trans_status_running"))
        self.btn_cancel.configure(state="normal")
        self.output_actions.pack_forget()
        self.progress_bar.set(0)
        self.percent_label.configure(text="0%")
        self.metric_chunk.configure(text="0 / 0")
        self.metric_elapsed.configure(text="0:00")
        self.metric_eta.configure(text="—")
        self.status_badge.set_state("running", t("trans_status_running"))
        self.run_card.set_title(t("trans_status_running"))
        self.run_card.set_subtitle("")
        self._set_status_text(t("trans_preparing"))
        self._clear_log()
        self._append_log(f"Starting translation: {os.path.basename(path)}")
        self._append_log(f"Engine: {self._engine_label()}")
        self._tick()

        try:
            self._engine = TranslationEngine(
                input_file=path,
                output_dir=out_dir,
                archive_dir=arc_dir,
                config_manager=self.config_manager,
                progress_callback=self._on_progress,
                error_callback=self._on_error,
                completion_callback=self._on_complete,
                cancelled_callback=self._on_cancelled,
                log_callback=self._on_log,
                persona=persona,
                approve_first=bool(self.approve_first_var.get()),
                review_callback=lambda stage, directory: self._post("review", stage, directory),
            )
            self._engine.start()
        except Exception as exc:  # noqa: BLE001 - construction must never crash the UI
            self._running = False
            self._apply_error(str(exc))

    def _engine_ready(self) -> bool:
        mode = self.config_manager.get("engine_mode") or "local"
        if mode == "cloud":
            settings = self.config_manager.get("cloud_settings") or {}
            provider = (settings.get("provider") or "gemini").strip().lower()
            if provider in ("gemini", "google"):
                if not (settings.get("api_key") or "").strip():
                    self._toast.show(t("toast_warning"), t("trans_missing_api_key"), "warning")
                    self.winfo_toplevel().select_tab("settings")
                    return False
            else:
                if not (settings.get("base_url") or "").strip():
                    self._toast.show(t("toast_warning"), t("trans_missing_cloud_url"), "warning")
                    self.winfo_toplevel().select_tab("settings")
                    return False
                if not (settings.get("model_name") or "").strip():
                    self._toast.show(t("toast_warning"), t("trans_missing_cloud_model"), "warning")
                    self.winfo_toplevel().select_tab("settings")
                    return False
        return True

    def cancel_translation(self, confirm: bool = True) -> None:
        if not self._running or self._engine is None:
            return
        if self._stopping:
            return
        if confirm:
            if not ConfirmDialog.ask(
                self,
                t("trans_stop_title"),
                t("trans_stop_body"),
                confirm_text=t("trans_stop_confirm"),
                danger=True,
                icon_name="warning",
            ):
                return
        self._stopping = True
        self.status_badge.set_state("pending", t("trans_status_stopping"))
        self._set_status_text(t("trans_stopping"))
        self.btn_cancel.configure(state="disabled")
        self._append_log("Stop requested — saving finished work…")
        try:
            self._engine.stop()
        except Exception:
            pass

    def _finish(self) -> None:
        self._running = False
        self._stopping = False
        self.btn_start.configure(state="normal", text=t("trans_start"))
        self.btn_cancel.configure(state="disabled")
        if self._eta_job is not None:
            try:
                self.after_cancel(self._eta_job)
            except Exception:
                pass
            self._eta_job = None

    # -- engine callbacks (worker thread) ------------------------------
    def _on_progress(self, current: int, total: int, status: str) -> None:
        self._post("progress", current, total, status)

    def _on_log(self, message: str) -> None:
        self._post("log", message)

    def _on_error(self, message: str) -> None:
        self._post("error", message)

    def _on_complete(self, output_path: str) -> None:
        self._post("complete", output_path)

    def _on_cancelled(self, partial_path: str = "") -> None:
        self._post("cancelled", partial_path)

    # -- UI application ------------------------------------------------
    def _apply_progress(self, current: int, total: int, status: str) -> None:
        percent = int((current / total) * 100) if total else 0
        self.progress_bar.set(percent / 100)
        self.percent_label.configure(text=t("trans_pct", percent=percent))
        self.metric_chunk.configure(text=f"{current} / {total}")
        if status:
            self._set_status_text(status)
        if self._started_at and current > 0:
            elapsed = time.monotonic() - self._started_at
            remaining = (elapsed / current) * max(0, total - current)
            self.metric_eta.configure(text=self._format_duration(remaining))

    def _apply_complete(self, output_path: str) -> None:
        self._finish()
        self._output_path = output_path or ""
        self.progress_bar.set(1)
        self.percent_label.configure(text="100%")
        self.metric_eta.configure(text="0:00")
        self.status_badge.set_state("done", t("trans_status_success"))
        self.run_card.set_title(t("trans_success_title"))
        self.run_card.set_subtitle(t("trans_status_success_msg"))
        name = os.path.basename(output_path) if output_path else t("trans_status_success")
        self._set_status_text(name)
        self._append_log(f"Done: {output_path}")
        self.output_actions.pack(fill="x", pady=(10, 0))
        self._toast.show(t("toast_success"), t("trans_success_msg"), "success")
        if self.open_when_done_var.get() and output_path:
            open_in_explorer(output_path)

    def _apply_error(self, message: str) -> None:
        self._finish()
        self.status_badge.set_state("error", t("trans_status_error"))
        self.run_card.set_title(t("trans_failed_title"))
        self.run_card.set_subtitle("")
        self._set_status_text(message)
        self._append_log(f"Error: {message}")
        self._toast.show(t("toast_error"), message, "error")

    def _apply_cancelled(self, partial_path: str = "") -> None:
        self._finish()
        self.status_badge.set_state("cancelled", t("trans_status_cancelled"))
        self.run_card.set_title(t("trans_status_cancelled"))
        self.run_card.set_subtitle("")
        self._set_status_text(t("trans_cancelled"))
        self._append_log("Translation stopped by the user.")
        if partial_path:
            self._output_path = partial_path
            self.output_actions.pack(fill="x", pady=(10, 0))
        self._toast.show(t("toast_info"), t("trans_cancelled"), "info")

    def _apply_review(self, stage: str, directory: str) -> None:
        self._finish()
        self.status_badge.set_state("needs_review", t("trans_waiting_title"))
        self.run_card.set_title(t("trans_waiting_title"))
        self.run_card.set_subtitle("")
        self._set_status_text(t("trans_waiting_msg"))
        self.winfo_toplevel().open_review(directory, stage)

    def continue_with(self, path: str) -> None:
        """Resume a book from the review page."""
        if self._document is not None and os.path.normcase(self._selected_path) == os.path.normcase(path):
            self.start_translation()
        else:
            self._start_when_loaded = True
            self.select_file(path)

    def _set_idle_status(self, text: str) -> None:
        if self._running:
            return
        self.status_badge.set_state("idle", t("trans_status_ready"))
        self.run_card.set_title(t("trans_status_ready"))
        self.run_card.set_subtitle("")
        self._set_status_text(text)

    def _set_status_text(self, text: str) -> None:
        self.status_label.configure(text=text)

    def _open_output_document(self) -> None:
        if self._output_path and os.path.exists(self._output_path):
            open_in_explorer(self._output_path)
        else:
            self._toast.show(t("toast_warning"), t("trans_file_missing"), "warning")

    def _open_output_folder(self) -> None:
        path = self._output_path or (self.config_manager.get("output_dir") or output_dir())
        folder = path if os.path.isdir(path) else os.path.dirname(path)
        open_in_explorer(folder or path)

    # ------------------------------------------------------------------
    # ETA ticker
    # ------------------------------------------------------------------
    def _tick(self) -> None:
        if not self._running:
            return
        if self._started_at:
            self.metric_elapsed.configure(text=self._format_duration(time.monotonic() - self._started_at))
        self._eta_job = self.after(1000, self._tick)

    @staticmethod
    def _format_duration(seconds: float) -> str:
        seconds = max(0, int(seconds))
        minutes, seconds = divmod(seconds, 60)
        hours, minutes = divmod(minutes, 60)
        if hours:
            return f"{hours}:{minutes:02d}:{seconds:02d}"
        return f"{minutes}:{seconds:02d}"

    # ------------------------------------------------------------------
    # Stats and integration points
    # ------------------------------------------------------------------
    def _engine_label(self) -> str:
        mode = self.config_manager.get("engine_mode") or "local"
        return t("trans_engine_cloud") if mode == "cloud" else t("trans_engine_local")

    def _refresh_stats(self) -> None:
        self.stat_engine.set_value(self._engine_label())
        source = self.config_manager.get("source_lang") or "en"
        target = self.config_manager.get("target_lang") or "ar"
        self.stat_language.set_value(f"{source.upper()}  →  {target.upper()}")
        try:
            from data.database import GlossaryManager
            from paths import database_path

            count = GlossaryManager(database_path()).count()
            self.stat_glossary.set_value(f"{count:,}")
        except Exception:
            self.stat_glossary.set_value("—")

    def on_show(self) -> None:
        """Called by MainWindow whenever this tab becomes visible."""
        self._refresh_stats()
        self._refresh_recent()

    def save(self) -> None:
        self._save_option("translator_persona", self.txt_persona.get("0.0", "end").strip())

    # -- helpers -------------------------------------------------------
    @staticmethod
    def _icon(name: str, token: str, size: int):
        from ui.components.icon import icon_image

        return icon_image(name, token, size)


__all__ = ["TranslationTab"]

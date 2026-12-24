"""Settings page: appearance, language pair, folders and engine configuration."""

from __future__ import annotations

import json
import os
import threading
import urllib.request

import customtkinter as ctk
from tkinter import filedialog

from data.config import DEFAULT_CONFIG
from paths import archive_dir, data_dir, open_in_explorer, output_dir
from ui.components.button import GhostButton, PrimaryButton, SecondaryButton
from ui.components.card import Card
from ui.components.dialog import ConfirmDialog
from ui.components.toast import Toast
from ui.strings import t
from ui.theme import (
    ThemeManager,
    combo_style,
    entry_style,
    radio_style,
    sync_appearance,
    token_pair,
)
from version import APP_VERSION

theme = ThemeManager.get_instance()

LANGUAGES = {"en": "English", "ar": "Arabic", "fr": "French", "de": "German", "es": "Spanish"}
GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com"
CLOUD_MODELS = ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"]
OPENAI_MODELS = ["gpt-4o-mini", "gpt-4o", "o3-mini", "deepseek-chat", "openrouter/auto"]
FONT_SCALES = {"Compact": 0.92, "Default": 1.0, "Large": 1.12}
SCALE_LABELS = {value: label for label, value in FONT_SCALES.items()}


def _provider_choices():
    return [
        (t("settings_provider_gemini"), "gemini"),
        (t("settings_provider_openai"), "openai"),
    ]


def _provider_display(code: str) -> str:
    code = (code or "gemini").strip().lower()
    for label, value in _provider_choices():
        if value == code:
            return label
    # Any other OpenAI-compatible provider name is treated as a custom API.
    return t("settings_provider_openai")


def _provider_code(display: str) -> str:
    text = (display or "").strip().lower()
    for label, value in _provider_choices():
        if text in (label.lower(), value):
            return value
    if "gemini" in text or "google" in text:
        return "gemini"
    return "openai"


def _lang_display(code: str) -> str:
    name = LANGUAGES.get(code)
    return f"{name} ({code})" if name else (code or "")


def _lang_code(display: str) -> str:
    display = (display or "").strip()
    if display.endswith(")") and "(" in display:
        return display.rsplit("(", 1)[1].rstrip(")").strip()
    return display


def _models_url(base_url: str) -> str:
    base = (base_url or "").strip().rstrip("/")
    suffix = "/chat/completions"
    if base.endswith(suffix):
        base = base[: -len(suffix)]
    return base + "/models"


class SettingsTab(ctk.CTkFrame):
    """Configuration form with validation, connection tests and reset."""

    MAX_CONTENT_WIDTH = 900
    LABEL_WIDTH = 170
    MIN_SIDE_PAD = 28

    def __init__(self, master, config_manager=None):
        super().__init__(master, fg_color=token_pair("bg"))

        from data.config import ConfigManager

        self.config_manager = config_manager or ConfigManager(
            os.path.join(data_dir(), "config.json")
        )
        self._toast = Toast(self)
        self._status_job = None
        self._dirty = False
        self._loading = True
        self._api_visible = False
        self._local_api_visible = False
        self._fetch_result = None
        self._test_result = None
        self._test_active: str | None = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color=token_pair("bg"), corner_radius=0)
        self.scroll_frame.grid(row=0, column=0, sticky="nsew")

        self.wrapper = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        self.wrapper.pack(fill="x", anchor="n", padx=self.MIN_SIDE_PAD, pady=(22, 16))
        self.wrapper.grid_columnconfigure(0, weight=1)

        self._build_appearance_card()
        self._build_language_card()
        self._build_folders_card()
        self._build_engine_card()
        self._build_local_card()
        self._build_cloud_card()
        self._build_quality_card()
        self._build_save_bar()

        self.bind("<Configure>", self._on_resize, add="+")
        self._loading = False
        self._track_changes()
        self._update_engine_state()
        self._set_dirty(False)

    # ------------------------------------------------------------------
    # Layout helpers
    # ------------------------------------------------------------------
    def _on_resize(self, event) -> None:
        side = max(self.MIN_SIDE_PAD, (event.width - self.MAX_CONTENT_WIDTH) // 2)
        self.wrapper.pack_configure(padx=side)

    def _label(self, parent, text: str) -> ctk.CTkLabel:
        return ctk.CTkLabel(
            parent,
            text=text,
            font=theme.ctk_font("body"),
            text_color=token_pair("text_secondary"),
            anchor="w",
            width=self.LABEL_WIDTH,
        )

    def _row(self, card, label_text: str, control_factory) -> ctk.CTkFrame:
        """Create a label + control row; the control is parented to the row.

        The control must be created with ``row`` as its master. Building it
        inside the row is what keeps the entry/combobox visible and clipped to
        the card on every DPI scale.
        """
        row = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        row.pack(fill="x", pady=(0, 11))
        self._label(row, label_text).pack(side="left", padx=(0, 10))
        control = control_factory(row)
        control.pack(side="left", fill="x", expand=True)
        return row

    def _entry(self, parent, variable, placeholder: str = "", width: int | None = None) -> ctk.CTkEntry:
        kwargs = dict(
            textvariable=variable,
            placeholder_text=placeholder,
            font=theme.ctk_font("body"),
            height=38,
            corner_radius=theme.radius("sm"),
            border_width=1,
            **entry_style(),
        )
        if width:
            kwargs["width"] = width
        return ctk.CTkEntry(parent, **kwargs)

    def _combo(self, parent, variable, values, command=None, width: int | None = None,
               state: str = "normal") -> ctk.CTkComboBox:
        kwargs = dict(
            values=values,
            variable=variable,
            font=theme.ctk_font("body"),
            height=38,
            corner_radius=theme.radius("sm"),
            border_width=1,
            state=state,
            **combo_style(),
        )
        if command is not None:
            kwargs["command"] = command
        if width:
            kwargs["width"] = width
        return ctk.CTkComboBox(parent, **kwargs)

    def _hint(self, parent, text: str) -> ctk.CTkLabel:
        label = ctk.CTkLabel(
            parent,
            text=text,
            font=theme.ctk_font("small"),
            text_color=token_pair("text_muted"),
            anchor="w",
            justify="left",
            wraplength=self.MAX_CONTENT_WIDTH - 80,
        )
        label.pack(fill="x", pady=(0, 10))
        return label

    # ------------------------------------------------------------------
    # Cards
    # ------------------------------------------------------------------
    def _build_appearance_card(self) -> None:
        card = Card(self.wrapper, t("settings_appearance"), t("settings_theme_hint"))
        card.grid(row=5, column=0, sticky="ew", pady=(0, 14))

        theme_row = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        theme_row.pack(fill="x", pady=(0, 10))
        self._label(theme_row, t("settings_theme")).pack(side="left", padx=(0, 10))

        self.theme_var = ctk.StringVar(value=theme.mode)
        for key, value in (("settings_theme_light", "light"), ("settings_theme_dark", "dark")):
            ctk.CTkRadioButton(
                theme_row,
                text=t(key),
                variable=self.theme_var,
                value=value,
                command=self._apply_theme_choice,
                font=theme.ctk_font("body"),
                **radio_style(),
            ).pack(side="left", padx=(0, 18))

        scale_row = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        scale_row.pack(fill="x")
        self._label(scale_row, t("settings_font_scale")).pack(side="left", padx=(0, 10))
        saved_scale = float(self.config_manager.get("ui_scale") or 1.0)
        self.scale_var = ctk.StringVar(value=SCALE_LABELS.get(saved_scale, "Default"))
        self._combo(scale_row, self.scale_var, list(FONT_SCALES), width=160).pack(side="left")
        ctk.CTkLabel(
            scale_row,
            text=t("settings_restart_note"),
            font=theme.ctk_font("small"),
            text_color=token_pair("text_muted"),
        ).pack(side="left", padx=(12, 0))

    def _build_language_card(self) -> None:
        card = Card(self.wrapper, t("settings_translation"), "Choose the direction of the pipeline.")
        card.grid(row=3, column=0, sticky="ew", pady=(0, 14))

        row = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        row.pack(fill="x")

        src_col = ctk.CTkFrame(row, fg_color="transparent")
        src_col.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkLabel(src_col, text=t("settings_source_lang"), font=theme.ctk_font("small_bold"),
                     text_color=token_pair("text_muted"), anchor="w").pack(anchor="w", pady=(0, 4))
        self.lang_src_var = ctk.StringVar(value=_lang_display(self.config_manager.get("source_lang") or "en"))
        self._combo(src_col, self.lang_src_var,
                    [_lang_display(code) for code in LANGUAGES], state="readonly").pack(fill="x")

        GhostButton(
            row, text="", command=self._swap_languages, width=40, height=38, icon_name="swap"
        ).pack(side="left", padx=6, pady=(18, 0))

        tgt_col = ctk.CTkFrame(row, fg_color="transparent")
        tgt_col.pack(side="left", fill="x", expand=True, padx=(8, 0))
        ctk.CTkLabel(tgt_col, text=t("settings_target_lang"), font=theme.ctk_font("small_bold"),
                     text_color=token_pair("text_muted"), anchor="w").pack(anchor="w", pady=(0, 4))
        self.lang_tgt_var = ctk.StringVar(value=_lang_display(self.config_manager.get("target_lang") or "ar"))
        self._combo(tgt_col, self.lang_tgt_var,
                    [_lang_display(code) for code in LANGUAGES], state="readonly").pack(fill="x")

    def _build_folders_card(self) -> None:
        card = Card(self.wrapper, t("settings_output_and_archive"))
        card.grid(row=4, column=0, sticky="ew", pady=(0, 14))

        self.out_dir_var = ctk.StringVar(
            value=self.config_manager.get("output_dir") or output_dir()
        )
        self._path_row(card, t("settings_output_dir"), self.out_dir_var, t("settings_output_help"))

        self.archive_dir_var = ctk.StringVar(
            value=self.config_manager.get("archive_dir") or archive_dir()
        )
        self._path_row(card, t("settings_archive_dir"), self.archive_dir_var, t("settings_archive_help"))

    def _path_row(self, card, label_text: str, variable, hint: str) -> None:
        row = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        row.pack(fill="x", pady=(0, 4))
        self._label(row, label_text).pack(side="left", padx=(0, 10))
        SecondaryButton(
            row, text=t("settings_browse"), command=lambda: self._browse_dir(variable),
            height=36, width=96, icon_name="folder",
        ).pack(side="right")
        GhostButton(
            row, text="", command=lambda: open_in_explorer(variable.get()),
            height=36, width=38, icon_name="external",
        ).pack(side="right", padx=(0, 6))
        self._entry(row, variable).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkLabel(
            card.body_frame, text=hint, font=theme.ctk_font("small"),
            text_color=token_pair("text_muted"), anchor="w",
        ).pack(fill="x", pady=(0, 10))

    def _build_engine_card(self) -> None:
        card = Card(self.wrapper, t("settings_engine"))
        card.grid(row=0, column=0, sticky="ew", pady=(0, 14))

        self.engine_mode_var = ctk.StringVar(value=self.config_manager.get("engine_mode") or "local")
        row = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        row.pack(fill="x")
        for key, value in (("settings_engine_local", "local"), ("settings_engine_cloud", "cloud")):
            ctk.CTkRadioButton(
                row, text=t(key), variable=self.engine_mode_var, value=value,
                command=self._update_engine_state, font=theme.ctk_font("body"), **radio_style(),
            ).pack(side="left", padx=(0, 22), pady=2)
        self._hint(card.body_frame, t("settings_connection_hint"))

    def _build_local_card(self) -> None:
        self.local_card = Card(self.wrapper, t("settings_local_model"), t("settings_local_help"))
        self.local_card.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        card = self.local_card
        local = self.config_manager.get("local_settings") or {}

        self.local_badge = ctk.CTkLabel(
            card.body_frame, text="", font=theme.ctk_font("small_bold"),
            corner_radius=theme.radius("pill"), height=24, width=190,
        )
        self.local_badge.pack(anchor="w", pady=(0, 10))

        self.base_url_var = ctk.StringVar(value=local.get("base_url") or DEFAULT_CONFIG["local_settings"]["base_url"])
        self._row(
            card,
            t("settings_base_url"),
            lambda row: self._entry(row, self.base_url_var, "http://localhost:1234/v1/chat/completions"),
        )
        self._hint(card.body_frame, t("settings_base_url_help"))

        self.local_api_key_var = ctk.StringVar(value=local.get("api_key") or "")

        def make_local_api_row(row):
            api_row = ctk.CTkFrame(row, fg_color="transparent")
            self.local_api_entry = self._entry(
                api_row, self.local_api_key_var, t("settings_local_api_placeholder")
            )
            self.local_api_entry.configure(show="•")
            self.local_api_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
            self.local_api_toggle = SecondaryButton(
                api_row, text=t("settings_show"),
                command=self._toggle_local_api_visibility, height=38, width=76,
            )
            self.local_api_toggle.pack(side="left")
            return api_row

        self._row(card, t("settings_local_api"), make_local_api_row)
        self._hint(card.body_frame, t("settings_local_api_help"))

        self.model_name_var = ctk.StringVar(value=local.get("model_name") or "local-model")

        def make_model_row(row):
            model_row = ctk.CTkFrame(row, fg_color="transparent")
            self.model_combo = self._combo(
                model_row, self.model_name_var, [self.model_name_var.get()]
            )
            self.model_combo.pack(side="left", fill="x", expand=True, padx=(0, 8))
            self.fetch_btn = SecondaryButton(
                model_row, text=t("settings_fetch_models"), command=self._fetch_models,
                height=38, width=124, icon_name="refresh",
            )
            self.fetch_btn.pack(side="left")
            return model_row

        self._row(card, t("settings_model_name"), make_model_row)

        numbers = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        numbers.pack(fill="x", pady=(0, 6))
        self.timeout_var = ctk.StringVar(value=str(local.get("timeout", 300)))
        self.retries_var = ctk.StringVar(value=str(local.get("max_retries", 2)))
        self.max_tokens_var = ctk.StringVar(value=str(local.get("max_tokens", 12000)))

        for index, (label, variable, width) in enumerate(
            ((t("settings_timeout"), self.timeout_var, 110),
             (t("settings_max_retries"), self.retries_var, 90),
             (t("settings_max_tokens"), self.max_tokens_var, 130))
        ):
            column = ctk.CTkFrame(numbers, fg_color="transparent")
            column.pack(side="left", fill="x", expand=True, padx=(0 if index == 0 else 14, 0))
            ctk.CTkLabel(column, text=label, font=theme.ctk_font("small_bold"),
                         text_color=token_pair("text_muted"), anchor="w").pack(anchor="w", pady=(0, 4))
            self._entry(column, variable, width=width).pack(fill="x")
        self._hint(card.body_frame,
                   f"{t('settings_timeout_help')} {t('settings_max_retries_help')} {t('settings_max_tokens_help')}")

        test_row = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        test_row.pack(fill="x", pady=(2, 0))
        self.local_test_btn = SecondaryButton(
            test_row, text=t("settings_test_local"), command=self._test_local,
            height=34, width=150, icon_name="check",
        )
        self.local_test_btn.pack(side="left")
        self.local_status = ctk.CTkLabel(
            test_row, text=t("settings_connection_idle"), font=theme.ctk_font("small"),
            text_color=token_pair("text_muted"), anchor="w",
        )
        self.local_status.pack(side="left", fill="x", expand=True, padx=(12, 0))

    def _build_cloud_card(self) -> None:
        self.cloud_card = Card(self.wrapper, t("settings_cloud_api"), t("settings_cloud_help"))
        self.cloud_card.grid(row=2, column=0, sticky="ew", pady=(0, 14))
        card = self.cloud_card
        cloud = self.config_manager.get("cloud_settings") or {}

        self.cloud_badge = ctk.CTkLabel(
            card.body_frame, text="", font=theme.ctk_font("small_bold"),
            corner_radius=theme.radius("pill"), height=24, width=190,
        )
        self.cloud_badge.pack(anchor="w", pady=(0, 10))

        self._current_provider = _provider_code(cloud.get("provider") or "gemini")
        saved_model = (cloud.get("model_name") or "").strip()
        self._url_drafts = {
            "gemini": GEMINI_ENDPOINT,
            "openai": (cloud.get("base_url") or "").strip(),
        }
        self._model_drafts = {
            "gemini": saved_model if self._current_provider == "gemini" else CLOUD_MODELS[0],
            "openai": saved_model if self._current_provider == "openai" else OPENAI_MODELS[0],
        }

        self.provider_var = ctk.StringVar(value=_provider_display(self._current_provider))

        def make_provider(row):
            self.provider_combo = self._combo(
                row,
                self.provider_var,
                [label for label, _value in _provider_choices()],
                state="readonly",
                command=self._on_provider_change,
            )
            return self.provider_combo

        self._row(card, t("settings_provider"), make_provider)

        initial_url = self._url_drafts[self._current_provider]
        self.cloud_url_var = ctk.StringVar(value=initial_url)

        def make_cloud_url(row):
            self.cloud_url_entry = self._entry(row, self.cloud_url_var, GEMINI_ENDPOINT)
            return self.cloud_url_entry

        self._row(card, t("settings_base_url"), make_cloud_url)
        self.cloud_url_hint = self._hint(card.body_frame, t("settings_cloud_url_help"))
        # Backwards-compatible name used by older probes.
        self.cloud_endpoint_var = self.cloud_url_var

        self.cloud_model_var = ctk.StringVar(value=self._model_drafts[self._current_provider])

        def make_cloud_model(row):
            self.cloud_model_combo = self._combo(
                row,
                self.cloud_model_var,
                CLOUD_MODELS if self._current_provider == "gemini" else OPENAI_MODELS,
            )
            return self.cloud_model_combo

        self._row(card, t("settings_model_name"), make_cloud_model)
        self._hint(card.body_frame, t("settings_cloud_model_help"))

        self.api_key_var = ctk.StringVar(value=cloud.get("api_key") or "")

        def make_cloud_api_row(row):
            api_row = ctk.CTkFrame(row, fg_color="transparent")
            self.api_entry = self._entry(
                api_row, self.api_key_var, t("settings_api_key_placeholder")
            )
            self.api_entry.configure(show="•")
            self.api_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
            self.api_toggle = SecondaryButton(
                api_row, text=t("settings_show"), command=self._toggle_api_visibility,
                height=38, width=76,
            )
            self.api_toggle.pack(side="left")
            return api_row

        self._row(card, t("settings_cloud_api_key"), make_cloud_api_row)
        self._hint(card.body_frame, t("settings_api_key_help"))

        numbers = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        numbers.pack(fill="x", pady=(0, 8))
        self.cloud_retries_var = ctk.StringVar(value=str(cloud.get("max_retries", 2)))
        self.cloud_max_tokens_var = ctk.StringVar(value=str(cloud.get("max_output_tokens", 0)))
        for index, (label, variable) in enumerate(
            ((t("settings_max_retries"), self.cloud_retries_var),
             (t("settings_max_tokens"), self.cloud_max_tokens_var))
        ):
            column = ctk.CTkFrame(numbers, fg_color="transparent")
            column.pack(side="left", fill="x", expand=True, padx=(0 if index == 0 else 14, 0))
            ctk.CTkLabel(column, text=label, font=theme.ctk_font("small_bold"),
                         text_color=token_pair("text_muted"), anchor="w").pack(anchor="w", pady=(0, 4))
            self._entry(column, variable, width=130).pack(fill="x")

        test_row = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        test_row.pack(fill="x", pady=(2, 0))
        self.cloud_test_btn = SecondaryButton(
            test_row, text=t("settings_test_cloud"), command=self._test_cloud,
            height=34, width=140, icon_name="check",
        )
        self.cloud_test_btn.pack(side="left")
        self.cloud_status = ctk.CTkLabel(
            test_row, text=t("settings_connection_idle"), font=theme.ctk_font("small"),
            text_color=token_pair("text_muted"), anchor="w",
        )
        self.cloud_status.pack(side="left", fill="x", expand=True, padx=(12, 0))
        self._apply_provider_ui(self._current_provider)

    def _build_quality_card(self) -> None:
        card = Card(self.wrapper, t("settings_quality"), t("settings_quality_help"))
        card.grid(row=6, column=0, sticky="ew", pady=(0, 14))

        self.literary_edit_var = ctk.BooleanVar(value=bool(self.config_manager.get("literary_edit")))
        self.final_check_var = ctk.BooleanVar(value=bool(self.config_manager.get("final_check")))
        for key, variable in (("settings_literary_edit", self.literary_edit_var),
                              ("settings_final_check", self.final_check_var)):
            ctk.CTkSwitch(card.body_frame, text=t(key), variable=variable, font=theme.ctk_font("body"),
                          text_color=token_pair("text_secondary"), progress_color=token_pair("primary")
                          ).pack(anchor="w", pady=(0, 8))

        self.chunk_words_var = ctk.StringVar(value=str(self.config_manager.get("chunk_words") or 0))
        self.context_words_var = ctk.StringVar(value=str(self.config_manager.get("context_words") or 0))
        self._row(card, t("settings_chunk_words"), lambda row: self._entry(row, self.chunk_words_var))
        self._row(card, t("settings_context_words"), lambda row: self._entry(row, self.context_words_var))
        self._hint(card.body_frame, t("settings_words_help"))

        self._hint(card.body_frame, t("settings_stage_models"))
        saved = self.config_manager.get("stage_models") or {}
        self.stage_model_vars = {}
        for stage in DEFAULT_CONFIG["stage_models"]:
            variable = ctk.StringVar(value=saved.get(stage) or "")
            self.stage_model_vars[stage] = variable
            self._row(card, t(f"settings_stage_{stage}"), lambda row, v=variable: self._entry(row, v))

    def show_languages(self, source: str, target: str) -> None:
        """Reflect a direction chosen elsewhere without marking the page as changed."""
        self._loading = True
        self.lang_src_var.set(_lang_display(source))
        self.lang_tgt_var.set(_lang_display(target))
        self._loading = False

    def _build_save_bar(self) -> None:
        bar = ctk.CTkFrame(self, fg_color=token_pair("bg"))
        bar.grid(row=1, column=0, sticky="ew", padx=self.MIN_SIDE_PAD, pady=(6, 16))
        bar.grid_columnconfigure(0, weight=1)

        self.status_label = ctk.CTkLabel(
            bar, text="", font=theme.ctk_font("small"),
            text_color=token_pair("text_muted"), anchor="w",
        )
        self.status_label.grid(row=0, column=0, sticky="w")

        GhostButton(
            bar, text=t("settings_reset"), command=self._reset_defaults,
            height=38, width=150, icon_name="refresh",
        ).grid(row=0, column=1, padx=(0, 8))

        self.save_btn = PrimaryButton(
            bar, text=t("settings_save"), command=self.save,
            height=40, width=170, icon_name="check",
        )
        self.save_btn.grid(row=0, column=2)

    # ------------------------------------------------------------------
    # Behaviour
    # ------------------------------------------------------------------
    def _apply_theme_choice(self) -> None:
        mode = self.theme_var.get()
        theme.set_mode(mode)
        sync_appearance(mode)
        top = self.winfo_toplevel()
        handler = getattr(top, "on_theme_change", None)
        if callable(handler):
            handler(mode)

    def _swap_languages(self) -> None:
        source, target = self.lang_src_var.get(), self.lang_tgt_var.get()
        self.lang_src_var.set(target)
        self.lang_tgt_var.set(source)

    def _update_engine_state(self) -> None:
        """Show only the connection panel for the selected engine type."""
        if getattr(self, "local_card", None) is None:
            return

        local_active = self.engine_mode_var.get() != "cloud"
        if local_active:
            self.cloud_card.grid_remove()
            self.local_card.grid()
        else:
            self.local_card.grid_remove()
            self.cloud_card.grid()

        active_card, badge = (
            (self.local_card, self.local_badge) if local_active
            else (self.cloud_card, self.cloud_badge)
        )
        active_card.configure(border_color=token_pair("primary"))
        badge.configure(
            text="●  " + t("settings_active_engine"),
            fg_color=token_pair("primary_soft"),
            text_color=token_pair("primary_text"),
        )
        self._mark_dirty()
        try:
            # Bring the connection fields into view when the type changes.
            self.scroll_frame._parent_canvas.yview_moveto(0)
        except Exception:
            pass

    def _on_provider_change(self, _display=None) -> None:
        code = _provider_code(self.provider_var.get())
        if code == self._current_provider:
            return
        self._url_drafts[self._current_provider] = self.cloud_url_var.get().strip()
        self._model_drafts[self._current_provider] = self.cloud_model_var.get().strip()
        self._current_provider = code
        self._apply_provider_ui(code)
        self._mark_dirty()

    def _apply_provider_ui(self, code: str) -> None:
        """Enable/disable the URL and model suggestions for the provider."""
        if code == "gemini":
            self.cloud_url_entry.configure(
                state="disabled", placeholder_text=GEMINI_ENDPOINT
            )
            self.cloud_url_var.set(GEMINI_ENDPOINT)
            self.cloud_model_combo.configure(values=list(CLOUD_MODELS))
            current = self.cloud_model_var.get().strip()
            if not current or current in OPENAI_MODELS:
                self.cloud_model_var.set(self._model_drafts["gemini"] or CLOUD_MODELS[0])
            self.cloud_url_hint.configure(text=t("settings_cloud_url_help"))
        else:
            self.cloud_url_entry.configure(
                state="normal", placeholder_text="https://api.openai.com/v1"
            )
            self.cloud_url_var.set(self._url_drafts["openai"])
            current = self.cloud_model_var.get().strip()
            if current in CLOUD_MODELS:
                current = ""
            values = list(OPENAI_MODELS)
            if current and current not in values:
                values.insert(0, current)
            self.cloud_model_combo.configure(values=values)
            if not current:
                self.cloud_model_var.set(self._model_drafts["openai"] or OPENAI_MODELS[0])
            self.cloud_url_hint.configure(text=t("settings_cloud_url_help"))

    def _toggle_local_api_visibility(self) -> None:
        self._local_api_visible = not self._local_api_visible
        self.local_api_entry.configure(show="" if self._local_api_visible else "•")
        self.local_api_toggle.configure(
            text=t("settings_hide") if self._local_api_visible else t("settings_show")
        )

    def _local_headers(self) -> dict:
        key = self.local_api_key_var.get().strip()
        return {"Authorization": f"Bearer {key}"} if key else {}

    def _toggle_api_visibility(self) -> None:
        self._api_visible = not self._api_visible
        self.api_entry.configure(show="" if self._api_visible else "•")
        self.api_toggle.configure(
            text=t("settings_hide") if self._api_visible else t("settings_show")
        )

    def _browse_dir(self, variable) -> None:
        path = filedialog.askdirectory(title=t("settings_browse_title"))
        if path:
            variable.set(path)
            self._mark_dirty()

    # -- model discovery ----------------------------------------------
    def _fetch_models(self) -> None:
        url = _models_url(self.base_url_var.get())
        # Read Tk variables on the UI thread; workers must never touch widgets.
        headers = self._local_headers()
        self.fetch_btn.configure(state="disabled", text=t("settings_testing"))
        self._fetch_result = None

        def worker():
            try:
                request = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(request, timeout=6) as response:
                    data = json.loads(response.read().decode("utf-8"))
                ids = [model.get("id") for model in data.get("data", []) if model.get("id")]
                self._fetch_result = ("ok", ids)
            except Exception as exc:  # noqa: BLE001
                self._fetch_result = ("error", str(exc))

        threading.Thread(target=worker, daemon=True).start()
        self.after(150, self._poll_fetch)

    def _poll_fetch(self) -> None:
        if self._fetch_result is None:
            self.after(150, self._poll_fetch)
            return
        kind, payload = self._fetch_result
        self.fetch_btn.configure(state="normal", text=t("settings_fetch_models"))
        if kind == "ok" and payload:
            self.model_combo.configure(values=payload)
            if self.model_name_var.get() not in payload:
                self.model_name_var.set(payload[0])
            self._toast.show(t("toast_success"), f"Found {len(payload)} model(s).", "success")
        elif kind == "ok":
            self._toast.show(t("toast_warning"), "Server answered but no models are loaded.", "warning")
        else:
            self._toast.show(t("toast_error"), t("settings_test_fail", error=payload), "error")

    # -- connection tests ---------------------------------------------
    def _begin_test(self, kind: str) -> bool:
        if self._test_active is not None:
            return False
        self._test_active = kind
        self._test_result = None
        self.local_test_btn.configure(state="disabled")
        self.cloud_test_btn.configure(state="disabled")
        return True

    def _test_local(self) -> None:
        if not self._begin_test("local"):
            return
        url = _models_url(self.base_url_var.get())
        headers = self._local_headers()
        self.local_test_btn.set_loading(True, t("settings_testing"))
        self.local_status.configure(text=t("settings_testing"), text_color=token_pair("text_muted"))

        def worker():
            try:
                request = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(request, timeout=6) as response:
                    data = json.loads(response.read().decode("utf-8"))
                models = [m.get("id") for m in data.get("data", []) if m.get("id")]
                self._test_result = ("ok", models)
            except Exception as exc:  # noqa: BLE001
                self._test_result = ("error", str(exc))

        threading.Thread(target=worker, daemon=True).start()
        self.after(150, lambda: self._poll_test(self.local_test_btn, self.local_status, local=True))

    def _test_cloud(self) -> None:
        provider = _provider_code(self.provider_var.get())
        api_key = self.api_key_var.get().strip()
        model = self.cloud_model_var.get().strip()
        if provider == "gemini" and not api_key:
            self._toast.show(t("toast_warning"), t("trans_missing_api_key"), "warning")
            return
        if provider == "openai" and not self.cloud_url_var.get().strip():
            self._toast.show(t("toast_warning"), "Enter the API URL first.", "warning")
            return
        if not self._begin_test("cloud"):
            return
        self.cloud_test_btn.set_loading(True, t("settings_testing"))
        self.cloud_status.configure(text=t("settings_testing"), text_color=token_pair("text_muted"))

        if provider == "openai":
            url = _models_url(self.cloud_url_var.get())
            headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}

            def worker():
                try:
                    request = urllib.request.Request(url, headers=headers)
                    with urllib.request.urlopen(request, timeout=8) as response:
                        data = json.loads(response.read().decode("utf-8"))
                    models = [m.get("id") for m in data.get("data", []) if m.get("id")]
                    self._test_result = ("ok_models", models or [model or "api"])
                except Exception as exc:  # noqa: BLE001
                    self._test_result = ("error", str(exc))

        else:
            def worker():
                try:
                    from core.agents import _load_gemini

                    kind, sdk = _load_gemini()
                    if kind == "new":
                        client = sdk.Client(api_key=api_key)
                        next(iter(client.models.list()))
                    else:
                        sdk.configure(api_key=api_key)
                        next(iter(sdk.list_models()))
                    self._test_result = ("ok", model)
                except Exception as exc:  # noqa: BLE001
                    self._test_result = ("error", str(exc))

        threading.Thread(target=worker, daemon=True).start()
        self.after(150, lambda: self._poll_test(self.cloud_test_btn, self.cloud_status, local=False))

    def _poll_test(self, button, status_label, local: bool) -> None:
        if self._test_result is None:
            self.after(150, lambda: self._poll_test(button, status_label, local))
            return
        kind, payload = self._test_result
        self._test_active = None
        button.set_loading(False)
        self.local_test_btn.configure(state="normal")
        self.cloud_test_btn.configure(state="normal")
        if kind == "ok":
            if local:
                text = t("settings_test_ok_local", count=len(payload))
            else:
                text = t("settings_test_ok_cloud")
            status_label.configure(text=text, text_color=token_pair("success"))
            self._toast.show(t("toast_success"), text, "success")
        elif kind == "ok_models":
            text = t("settings_test_ok_local", count=len(payload))
            status_label.configure(text=text, text_color=token_pair("success"))
            self._toast.show(t("toast_success"), text, "success")
        else:
            text = t("settings_test_fail", error=str(payload)[:160])
            status_label.configure(text=text, text_color=token_pair("danger"))
            self._toast.show(t("toast_error"), text, "error")

    # -- dirty state ---------------------------------------------------
    def _track_changes(self) -> None:
        variables = [
            self.theme_var, self.scale_var, self.lang_src_var, self.lang_tgt_var,
            self.out_dir_var, self.archive_dir_var, self.engine_mode_var,
            self.base_url_var, self.local_api_key_var, self.model_name_var,
            self.timeout_var, self.retries_var,
            self.max_tokens_var, self.provider_var, self.cloud_model_var, self.api_key_var,
            self.cloud_url_var, self.cloud_retries_var, self.cloud_max_tokens_var,
            self.literary_edit_var, self.final_check_var, self.chunk_words_var, self.context_words_var,
            *self.stage_model_vars.values(),
        ]
        for variable in variables:
            variable.trace_add("write", lambda *_args: self._mark_dirty())

    def _mark_dirty(self) -> None:
        if self._loading:
            return
        self._set_dirty(True)

    def _set_dirty(self, dirty: bool) -> None:
        self._dirty = dirty
        if dirty:
            self.status_label.configure(text=t("settings_unsaved"), text_color=token_pair("warning"))
        else:
            self.status_label.configure(text=t("settings_saved_short"), text_color=token_pair("text_muted"))

    # -- save / reset --------------------------------------------------
    @staticmethod
    def _to_int(value, fallback: int, minimum: int = 0) -> int | None:
        try:
            number = int(str(value).strip())
        except (TypeError, ValueError):
            return None
        return max(minimum, number)

    def _validate(self) -> bool:
        source = _lang_code(self.lang_src_var.get())
        target = _lang_code(self.lang_tgt_var.get())
        if source == target:
            self._toast.show(t("toast_error"), t("settings_same_language"), "error")
            return False

        for variable, label, minimum in (
            (self.timeout_var, t("settings_timeout"), 5),
            (self.retries_var, t("settings_max_retries"), 0),
            (self.max_tokens_var, t("settings_max_tokens"), 0),
            (self.cloud_retries_var, t("settings_max_retries"), 0),
            (self.cloud_max_tokens_var, t("settings_max_tokens"), 0),
        ):
            if self._to_int(variable.get(), 0, minimum) is None:
                self._toast.show(
                    t("toast_error"),
                    t("settings_invalid_number", field=label, minimum=minimum),
                    "error",
                )
                return False
        return True

    def save(self) -> None:
        if self._loading or not self._validate():
            return

        config = self.config_manager.get_config()
        config["source_lang"] = _lang_code(self.lang_src_var.get())
        config["target_lang"] = _lang_code(self.lang_tgt_var.get())
        config["engine_mode"] = self.engine_mode_var.get()
        config["output_dir"] = self.out_dir_var.get().strip()
        config["archive_dir"] = self.archive_dir_var.get().strip()
        config["ui_scale"] = FONT_SCALES.get(self.scale_var.get(), 1.0)
        config["theme_mode"] = self.theme_var.get()
        config["literary_edit"] = bool(self.literary_edit_var.get())
        config["final_check"] = bool(self.final_check_var.get())
        config["chunk_words"] = self._to_int(self.chunk_words_var.get(), 0, 0)
        config["context_words"] = self._to_int(self.context_words_var.get(), 0, 0)
        config["stage_models"] = {name: v.get().strip() for name, v in self.stage_model_vars.items()}

        local = config.get("local_settings") if isinstance(config.get("local_settings"), dict) else {}
        local["base_url"] = self.base_url_var.get().strip() or DEFAULT_CONFIG["local_settings"]["base_url"]
        local["api_key"] = self.local_api_key_var.get().strip()
        local["model_name"] = self.model_name_var.get().strip() or "local-model"
        local["timeout"] = self._to_int(self.timeout_var.get(), 300, 5)
        local["max_retries"] = self._to_int(self.retries_var.get(), 2, 0)
        local["max_tokens"] = self._to_int(self.max_tokens_var.get(), 12000, 0)
        config["local_settings"] = local

        cloud = config.get("cloud_settings") if isinstance(config.get("cloud_settings"), dict) else {}
        provider = _provider_code(self.provider_var.get())
        cloud["provider"] = provider
        cloud["base_url"] = "" if provider == "gemini" else self.cloud_url_var.get().strip()
        default_model = CLOUD_MODELS[0] if provider == "gemini" else OPENAI_MODELS[0]
        cloud["model_name"] = self.cloud_model_var.get().strip() or default_model
        cloud["api_key"] = self.api_key_var.get().strip()
        cloud["max_retries"] = self._to_int(self.cloud_retries_var.get(), 2, 0)
        cloud["max_output_tokens"] = self._to_int(self.cloud_max_tokens_var.get(), 0, 0)
        config["cloud_settings"] = cloud

        if self.config_manager.save(config):
            self._set_dirty(False)
            self.status_label.configure(text=t("settings_saved"))
            if self._status_job is not None:
                try:
                    self.after_cancel(self._status_job)
                except Exception:
                    pass
            self._status_job = self.after(
                4000, lambda: self.status_label.configure(text=t("settings_saved_short"))
            )
            self._toast.show(t("toast_success"), t("settings_saved"), "success")
            top = self.winfo_toplevel()
            handler = getattr(top, "on_theme_change", None)
            if callable(handler):
                handler(self.theme_var.get())
        else:
            self._toast.show(t("toast_error"), t("settings_save_error"), "error")

    def _reset_defaults(self) -> None:
        if not ConfirmDialog.ask(
            self, t("settings_reset_title"), t("settings_reset_body"),
            confirm_text=t("settings_reset"), danger=True, icon_name="refresh",
        ):
            return

        config = self.config_manager.get_config()
        for key, value in DEFAULT_CONFIG.items():
            if key not in ("recent_files", "window_geometry", "translator_persona"):
                config[key] = value.copy() if isinstance(value, dict) else value
        if self.config_manager.save(config):
            self.load_settings()
            self._toast.show(t("toast_success"), t("settings_reset_done"), "success")
            self._apply_theme_choice()

    def load_settings(self) -> None:
        """Reload values from the configuration (also used after a reset)."""
        self._loading = True
        try:
            config = self.config_manager.get_config()
            self.theme_var.set(config.get("theme_mode") or "dark")
            self.scale_var.set(SCALE_LABELS.get(float(config.get("ui_scale") or 1.0), "Default"))
            self.lang_src_var.set(_lang_display(config.get("source_lang") or "en"))
            self.lang_tgt_var.set(_lang_display(config.get("target_lang") or "ar"))
            self.engine_mode_var.set(config.get("engine_mode") or "local")
            self.out_dir_var.set(config.get("output_dir") or output_dir())
            self.archive_dir_var.set(config.get("archive_dir") or archive_dir())

            local = config.get("local_settings") or {}
            self.base_url_var.set(local.get("base_url") or DEFAULT_CONFIG["local_settings"]["base_url"])
            self.local_api_key_var.set(local.get("api_key") or "")
            self.model_name_var.set(local.get("model_name") or "local-model")
            self.timeout_var.set(str(local.get("timeout", 300)))
            self.retries_var.set(str(local.get("max_retries", 2)))
            self.max_tokens_var.set(str(local.get("max_tokens", 12000)))

            cloud = config.get("cloud_settings") or {}
            provider = _provider_code(cloud.get("provider") or "gemini")
            saved_model = (cloud.get("model_name") or "").strip()
            self._current_provider = provider
            self._url_drafts = {
                "gemini": GEMINI_ENDPOINT,
                "openai": (cloud.get("base_url") or "").strip(),
            }
            self._model_drafts = {
                "gemini": saved_model if provider == "gemini" else CLOUD_MODELS[0],
                "openai": saved_model if provider == "openai" else OPENAI_MODELS[0],
            }
            self.provider_var.set(_provider_display(provider))
            self.cloud_url_var.set(self._url_drafts[provider])
            self.cloud_model_var.set(self._model_drafts[provider])
            self.api_key_var.set(cloud.get("api_key") or "")
            self.cloud_retries_var.set(str(cloud.get("max_retries", 2)))
            self.cloud_max_tokens_var.set(str(cloud.get("max_output_tokens", 0)))
            self._apply_provider_ui(provider)

            self._update_engine_state()
        finally:
            self._loading = False
            self._set_dirty(False)

    def on_show(self) -> None:
        """Reflect an external theme change without flagging unsaved edits."""
        if self.theme_var.get() != theme.mode:
            dirty = self._dirty
            self._loading = True
            try:
                self.theme_var.set(theme.mode)
            finally:
                self._loading = False
            self._set_dirty(dirty)


__all__ = ["SettingsTab"]

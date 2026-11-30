"""About page: identity, feature summary, environment and update check."""

from __future__ import annotations

import json
import platform
import sys
import threading
import urllib.request
import webbrowser

import customtkinter as ctk

from paths import data_dir, logs_dir, open_in_explorer
from ui.components.button import GhostButton, SecondaryButton
from ui.components.card import Card
from ui.components.icon import icon_image
from ui.help_dialog import ShortcutsDialog
from ui.strings import t
from ui.theme import ThemeManager, token_pair
from version import (
    APP_AUTHOR,
    APP_DESCRIPTION,
    APP_NAME,
    APP_VERSION,
    ISSUES_URL,
    RELEASES_URL,
    REPO_OWNER,
    REPO_NAME,
    REPO_URL,
)

theme = ThemeManager.get_instance()


class AboutTab(ctk.CTkFrame):
    """Static information page with a live update check."""

    MAX_CONTENT_WIDTH = 860

    def __init__(self, master, config_manager=None):
        super().__init__(master, fg_color=token_pair("bg"))
        self.config_manager = config_manager
        self._update_result = None
        self._checking = False

        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color=token_pair("bg"), corner_radius=0)
        self.scroll_frame.pack(fill="both", expand=True)

        self.wrapper = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        self.wrapper.pack(fill="x", anchor="n", padx=28, pady=(22, 28))
        self.wrapper.grid_columnconfigure(0, weight=1)

        self._build_hero()
        self._build_features()
        self._build_environment()
        self._build_updates()
        self._build_footer()
        self.bind("<Configure>", self._on_resize, add="+")

    def _on_resize(self, event) -> None:
        side = max(28, (event.width - self.MAX_CONTENT_WIDTH) // 2)
        self.wrapper.pack_configure(padx=side)

    # ------------------------------------------------------------------
    def _build_hero(self) -> None:
        card = Card(self.wrapper, padding="lg")
        card.grid(row=0, column=0, sticky="ew", pady=(0, 16))

        hero = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        hero.pack(fill="x")

        logo = ctk.CTkFrame(
            hero, width=58, height=58, corner_radius=16, fg_color=token_pair("primary")
        )
        logo.grid(row=0, column=0, rowspan=2, padx=(0, 16))
        logo.grid_propagate(False)
        ctk.CTkLabel(
            logo, text="", image=icon_image("translate", None, 30, light="#ffffff", dark="#ffffff")
        ).place(relx=0.5, rely=0.5, anchor="center")

        title_row = ctk.CTkFrame(hero, fg_color="transparent")
        title_row.grid(row=0, column=1, sticky="sw")
        ctk.CTkLabel(
            title_row, text=APP_NAME, font=theme.ctk_font("display"),
            text_color=token_pair("text"), anchor="w",
        ).pack(side="left")
        ctk.CTkLabel(
            title_row, text=APP_VERSION, font=theme.ctk_font("small_bold"),
            text_color=token_pair("primary_text"), fg_color=token_pair("primary_soft"),
            corner_radius=theme.radius("pill"), height=24, width=58,
        ).pack(side="left", padx=(10, 0))

        ctk.CTkLabel(
            hero, text=APP_DESCRIPTION, font=theme.ctk_font("body"),
            text_color=token_pair("text_muted"), anchor="w", justify="left", wraplength=560,
        ).grid(row=1, column=1, sticky="nw", pady=(3, 0))

        buttons = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        buttons.pack(fill="x", pady=(18, 0))
        SecondaryButton(
            buttons, text=t("about_github"), icon_name="external",
            command=lambda: self._open(REPO_URL), height=36,
        ).pack(side="left")
        GhostButton(
            buttons, text=t("about_release_notes"), icon_name="file",
            command=lambda: self._open(RELEASES_URL), height=36,
        ).pack(side="left", padx=(8, 0))
        GhostButton(
            buttons, text=t("about_report_issue"), icon_name="info",
            command=lambda: self._open(ISSUES_URL), height=36,
        ).pack(side="left", padx=(8, 0))

    def _build_features(self) -> None:
        card = Card(self.wrapper, t("about_features"))
        card.grid(row=1, column=0, sticky="ew", pady=(0, 16))

        for key in (
            "about_feature_1", "about_feature_2", "about_feature_3",
            "about_feature_4", "about_feature_5",
        ):
            row = ctk.CTkFrame(card.body_frame, fg_color="transparent")
            row.pack(fill="x", pady=3)
            ctk.CTkLabel(
                row, text="", image=icon_image("check", "success", 15), width=20
            ).pack(side="left", padx=(0, 10))
            ctk.CTkLabel(
                row, text=t(key), font=theme.ctk_font("body"),
                text_color=token_pair("text_secondary"), anchor="w",
                justify="left", wraplength=700,
            ).pack(side="left", fill="x", expand=True)

    def _build_environment(self) -> None:
        card = Card(self.wrapper, t("about_system"))
        card.grid(row=2, column=0, sticky="ew", pady=(0, 16))

        rows = [
            (t("about_system_python"), f"{platform.python_version()}"),
            (t("about_system_tk"), f"Tk {self.tk.call('info', 'patchlevel')}"),
            (t("about_system_platform"), f"{platform.system()} {platform.release()}"),
            (t("about_system_ctk"), getattr(ctk, "__version__", "—")),
            ("Data", data_dir()),
            ("Logs", logs_dir()),
        ]
        for index, (label, value) in enumerate(rows):
            ctk.CTkLabel(
                card.body_frame, text=label, font=theme.ctk_font("small_bold"),
                text_color=token_pair("text_muted"), anchor="w", width=110,
            ).grid(row=index, column=0, sticky="w", pady=2)
            ctk.CTkLabel(
                card.body_frame, text=value, font=theme.ctk_font("small"),
                text_color=token_pair("text_secondary"), anchor="w", justify="left",
                wraplength=560,
            ).grid(row=index, column=1, sticky="w", pady=2)
        card.body_frame.grid_columnconfigure(1, weight=1)

        actions = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        actions.grid(row=len(rows), column=0, columnspan=2, sticky="w", pady=(12, 0))
        GhostButton(
            actions, text=t("trans_open_folder"), icon_name="folder",
            command=lambda: open_in_explorer(data_dir()), height=32,
        ).pack(side="left")
        GhostButton(
            actions, text=t("about_shortcuts"), icon_name="terminal",
            command=self._show_shortcuts, height=32,
        ).pack(side="left", padx=(8, 0))

    def _build_updates(self) -> None:
        card = Card(self.wrapper, t("about_updates"), t("about_updates_subtitle"))
        card.grid(row=3, column=0, sticky="ew", pady=(0, 16))

        row = ctk.CTkFrame(card.body_frame, fg_color="transparent")
        row.pack(fill="x")
        self.update_btn = SecondaryButton(
            row, text=t("about_check_updates"), command=self.check_updates,
            height=36, width=160, icon_name="refresh",
        )
        self.update_btn.pack(side="left")
        self.update_status = ctk.CTkLabel(
            row, text="", font=theme.ctk_font("small"),
            text_color=token_pair("text_muted"), anchor="w",
        )
        self.update_status.pack(side="left", fill="x", expand=True, padx=(12, 0))

    def _build_footer(self) -> None:
        footer = ctk.CTkFrame(self.wrapper, fg_color="transparent")
        footer.grid(row=4, column=0, sticky="ew")
        ctk.CTkLabel(
            footer,
            text=f"{t('about_made_by', author=APP_AUTHOR)}  ·  {t('about_license')}",
            font=theme.ctk_font("small"),
            text_color=token_pair("text_muted"),
            anchor="w",
        ).pack(anchor="w")

    # ------------------------------------------------------------------
    def _open(self, url: str) -> None:
        try:
            webbrowser.open(url)
        except Exception:
            pass

    def _show_shortcuts(self) -> None:
        dialog = ShortcutsDialog(self.winfo_toplevel())
        dialog.show(wait=False)

    # ------------------------------------------------------------------
    # Update check
    # ------------------------------------------------------------------
    def check_updates(self) -> None:
        if self._checking:
            return
        self._checking = True
        self.update_btn.set_loading(True, t("about_checking"))
        self.update_status.configure(text=t("about_checking"), text_color=token_pair("text_muted"))
        self._update_result = None

        def worker():
            url = f"https://api.github.com/repos/{REPO_OWNER}/{REPO_NAME}/releases/latest"
            request = urllib.request.Request(url, headers={"User-Agent": f"SecureTranslatorPro/{APP_VERSION}"})
            try:
                with urllib.request.urlopen(request, timeout=8) as response:
                    data = json.loads(response.read().decode("utf-8"))
                self._update_result = ("ok", data.get("tag_name", ""), data.get("html_url", RELEASES_URL))
            except Exception as exc:  # noqa: BLE001
                self._update_result = ("error", str(exc), "")

        threading.Thread(target=worker, daemon=True).start()
        self.after(200, self._poll_updates)

    @staticmethod
    def _version_tuple(value: str) -> tuple[int, ...]:
        import re

        parts = [int(part) for part in re.findall(r"\d+", value or "")[:4]]
        while len(parts) < 3:
            parts.append(0)
        return tuple(parts)

    def _poll_updates(self) -> None:
        if self._update_result is None:
            self.after(200, self._poll_updates)
            return
        self._checking = False
        self.update_btn.set_loading(False)
        kind, payload, url = self._update_result
        if kind == "error":
            self.update_status.configure(text=t("about_update_error"), text_color=token_pair("danger"))
            return

        latest_tag = str(payload).strip()
        if self._version_tuple(latest_tag) > self._version_tuple(APP_VERSION):
            self.update_status.configure(
                text=t("about_update_available", version=latest_tag), text_color=token_pair("warning")
            )
            if not hasattr(self, "_update_link"):
                self._update_link = GhostButton(
                    self.update_status.master, text=t("about_release_notes"),
                    command=lambda u=url: self._open(u), height=30, icon_name="external",
                )
            self._update_link.pack(side="left", padx=(10, 0))
        else:
            self.update_status.configure(text=t("about_up_to_date"), text_color=token_pair("success"))

    def on_show(self) -> None:
        pass


__all__ = ["AboutTab"]

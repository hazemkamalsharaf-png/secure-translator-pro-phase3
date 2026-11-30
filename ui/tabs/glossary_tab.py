"""Glossary manager page: search, inline actions, CSV import/export."""

from __future__ import annotations

import os
from datetime import datetime

import customtkinter as ctk
from tkinter import filedialog

from data.database import GlossaryManager
from paths import data_dir, database_path
from ui.components.button import GhostButton, PrimaryButton, SecondaryButton
from ui.components.card import Card
from ui.components.dialog import ConfirmDialog, FormDialog
from ui.components.toast import Toast
from ui.strings import t
from ui.theme import ThemeManager, entry_style, token_pair

theme = ThemeManager.get_instance()


class GlossaryTab(ctk.CTkFrame):
    """Local term base used to keep names and recurring terms consistent."""

    def __init__(self, master):
        super().__init__(master, fg_color=token_pair("bg"))

        self.db_path = database_path()
        self.manager = GlossaryManager(self.db_path)
        self._toast = Toast(self)
        self._rows: list[ctk.CTkFrame] = []
        self._search_job = None
        self._total = 0

        self.toolbar = ctk.CTkFrame(self, fg_color="transparent")
        self.toolbar.pack(fill="x", side="top", padx=28, pady=(18, 10))
        self.toolbar.grid_columnconfigure(0, weight=1)

        search_wrap = ctk.CTkFrame(self.toolbar, fg_color="transparent")
        search_wrap.grid(row=0, column=0, sticky="ew", padx=(0, 12))
        search_wrap.grid_columnconfigure(0, weight=1)

        self.search_var = ctk.StringVar()
        self.search_entry = ctk.CTkEntry(
            search_wrap,
            textvariable=self.search_var,
            placeholder_text=t("glossary_search_placeholder"),
            font=theme.ctk_font("body"),
            height=38,
            corner_radius=theme.radius("sm"),
            border_width=1,
            **entry_style(),
        )
        self.search_entry.grid(row=0, column=0, sticky="ew")
        self.search_var.trace_add("write", lambda *_args: self._schedule_search())

        SecondaryButton(
            self.toolbar,
            text=t("glossary_import_csv"),
            command=self.import_csv,
            height=38,
            width=124,
            icon_name="upload",
        ).grid(row=0, column=1, padx=(0, 8))

        SecondaryButton(
            self.toolbar,
            text=t("glossary_export_csv"),
            command=self.export_csv,
            height=38,
            width=124,
            icon_name="download",
        ).grid(row=0, column=2, padx=(0, 8))

        PrimaryButton(
            self.toolbar,
            text=t("glossary_add_term"),
            command=self.add_term,
            height=38,
            width=132,
            icon_name="plus",
        ).grid(row=0, column=3)

        self.table_shell = Card(self, padding="sm")
        self.table_shell.pack(fill="both", expand=True, padx=28, pady=(0, 20))

        header = ctk.CTkFrame(self.table_shell.body_frame, fg_color="transparent")
        header.pack(fill="x", padx=10, pady=(4, 6))
        header.grid_columnconfigure(0, weight=3, uniform="glossary")
        header.grid_columnconfigure(1, weight=2, uniform="glossary")

        ctk.CTkLabel(
            header, text=t("glossary_term_label").upper(), font=theme.ctk_font("small_bold", size=9),
            text_color=token_pair("text_muted"), anchor="w",
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            header, text=t("glossary_translation_label").upper(), font=theme.ctk_font("small_bold", size=9),
            text_color=token_pair("text_muted"), anchor="w",
        ).grid(row=0, column=1, sticky="w")
        ctk.CTkLabel(
            header, text="", width=84,
        ).grid(row=0, column=2, sticky="e")

        ctk.CTkFrame(
            self.table_shell.body_frame, height=1, fg_color=token_pair("border_light"), corner_radius=0
        ).pack(fill="x")

        self.entries = ctk.CTkScrollableFrame(
            self.table_shell.body_frame, fg_color="transparent", corner_radius=0
        )
        self.entries.pack(fill="both", expand=True, pady=(4, 0))

        footer = ctk.CTkFrame(self.table_shell.body_frame, fg_color="transparent")
        footer.pack(fill="x", padx=10, pady=(4, 2))
        self.count_label = ctk.CTkLabel(
            footer, text="", font=theme.ctk_font("small"), text_color=token_pair("text_muted"), anchor="w"
        )
        self.count_label.pack(side="left")

        self._refresh_table()

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------
    def _schedule_search(self) -> None:
        if self._search_job is not None:
            try:
                self.after_cancel(self._search_job)
            except Exception:
                pass
        self._search_job = self.after(160, self._refresh_table)

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------
    def _clear_rows(self) -> None:
        for row in self._rows:
            try:
                row.destroy()
            except Exception:
                pass
        self._rows.clear()

    def _refresh_table(self) -> None:
        self._search_job = None
        self._clear_rows()

        query = self.search_var.get().strip()
        try:
            entries = self.manager.search(query) if query else self.manager.get_all_entries()
            self._total = self.manager.count()
        except Exception as exc:  # noqa: BLE001
            self._toast.show(t("toast_error"), str(exc), "error")
            entries, self._total = [], 0

        self.count_label.configure(
            text=t("glossary_showing", shown=len(entries), total=self._total)
        )

        if not entries:
            self._render_empty(query)
            return

        for index, entry in enumerate(entries):
            self._render_row(entry, index)

    def _render_empty(self, query: str) -> None:
        frame = ctk.CTkFrame(self.entries, fg_color="transparent")
        frame.pack(fill="both", expand=True, pady=40)
        self._rows.append(frame)

        ctk.CTkLabel(
            frame,
            text="",
            image=self._icon("glossary", "text_muted", 34),
        ).pack(pady=(0, 8))

        if query:
            title, hint = t("glossary_empty_title"), t("glossary_no_results", query=query)
        else:
            title, hint = t("glossary_empty_title"), t("glossary_empty_hint")

        ctk.CTkLabel(
            frame, text=title, font=theme.ctk_font("subhead"),
            text_color=token_pair("text"),
        ).pack()
        ctk.CTkLabel(
            frame, text=hint, font=theme.ctk_font("body"),
            text_color=token_pair("text_muted"), wraplength=420, justify="center",
        ).pack(pady=(4, 10))
        if not query:
            PrimaryButton(
                frame, text=t("glossary_add_term"), command=self.add_term,
                height=36, width=140, icon_name="plus",
            ).pack()

    def _render_row(self, entry: dict, index: int) -> None:
        base = token_pair("surface_hover") if index % 2 == 0 else token_pair("surface")
        row = ctk.CTkFrame(self.entries, fg_color=base, corner_radius=theme.radius("sm"))
        row.pack(fill="x", pady=1)
        row.grid_columnconfigure(0, weight=3, uniform="glossary")
        row.grid_columnconfigure(1, weight=2, uniform="glossary")

        source = ctk.CTkLabel(
            row, text=entry["source"], font=theme.ctk_font("label_bold"),
            text_color=token_pair("text"), anchor="w", justify="left", wraplength=420,
        )
        source.grid(row=0, column=0, sticky="ew", padx=(10, 8), pady=9)

        target = ctk.CTkLabel(
            row, text=entry["target"], font=theme.ctk_font("body"),
            text_color=token_pair("text_secondary"), anchor="w", justify="left", wraplength=320,
        )
        target.grid(row=0, column=1, sticky="ew", padx=(0, 8), pady=9)

        actions = ctk.CTkFrame(row, fg_color="transparent")
        actions.grid(row=0, column=2, sticky="e", padx=(0, 8))

        GhostButton(
            actions, text="", command=lambda e=entry: self.edit_term(e),
            width=32, height=30, icon_name="edit",
        ).pack(side="left", padx=(0, 4))
        GhostButton(
            actions, text="", command=lambda e=entry: self.delete_term(e),
            width=32, height=30, icon_name="trash",
        ).pack(side="left")

        self._rows.append(row)

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def add_term(self) -> None:
        values = FormDialog.ask(
            self,
            t("glossary_add_title"),
            t("glossary_csv_hint"),
            [
                {"key": "source", "label": t("glossary_term_label"), "value": "",
                 "placeholder": t("glossary_term_placeholder"), "required": True,
                 "required_message": t("glossary_term_required")},
                {"key": "target", "label": t("glossary_translation_label"), "value": "",
                 "placeholder": t("glossary_translation_placeholder"), "required": True,
                 "required_message": t("glossary_translation_required")},
            ],
            confirm_text=t("glossary_add"),
            icon_name="plus",
        )
        if not values:
            return

        source, target = values["source"], values["target"]
        existing = self.manager.find_by_source(source)
        if existing:
            if not ConfirmDialog.ask(
                self,
                t("glossary_edit_title"),
                t("glossary_duplicate", term=source),
                confirm_text=t("glossary_save"),
                icon_name="edit",
            ):
                return
            self.manager.update_entry(existing["id"], source, target)
            message = t("glossary_updated_success")
        else:
            self.manager.add_or_update(source, target)
            message = t("glossary_added_success")

        self._toast.show(t("toast_success"), message, "success")
        self._refresh_table()

    def edit_term(self, entry: dict) -> None:
        values = FormDialog.ask(
            self,
            t("glossary_edit_title"),
            entry["source"],
            [
                {"key": "source", "label": t("glossary_term_label"), "value": entry["source"],
                 "required": True, "required_message": t("glossary_term_required")},
                {"key": "target", "label": t("glossary_translation_label"), "value": entry["target"],
                 "required": True, "required_message": t("glossary_translation_required")},
            ],
            confirm_text=t("glossary_save"),
            icon_name="edit",
        )
        if not values:
            return

        duplicate = self.manager.find_by_source(values["source"])
        if duplicate and duplicate["id"] != entry["id"]:
            self._toast.show(
                t("toast_warning"), t("glossary_duplicate", term=values["source"]), "warning"
            )
            return

        self.manager.update_entry(entry["id"], values["source"], values["target"])
        self._toast.show(t("toast_success"), t("glossary_updated_success"), "success")
        self._refresh_table()

    def delete_term(self, entry: dict) -> None:
        if not ConfirmDialog.ask(
            self,
            t("glossary_confirm_delete_title"),
            t("glossary_confirm_delete_body", term=entry["source"]),
            confirm_text=t("glossary_delete"),
            danger=True,
            icon_name="trash",
        ):
            return
        try:
            self.manager.delete_entry(entry["id"])
            self._toast.show(t("toast_success"), t("glossary_deleted_success"), "success")
            self._refresh_table()
        except Exception as exc:  # noqa: BLE001
            self._toast.show(t("toast_error"), str(exc), "error")

    # ------------------------------------------------------------------
    # CSV
    # ------------------------------------------------------------------
    def import_csv(self) -> None:
        path = filedialog.askopenfilename(
            title=t("glossary_import_title"),
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            added, skipped = self.manager.import_csv(path)
            self._toast.show(
                t("toast_success"), t("glossary_imported", count=added, skipped=skipped), "success"
            )
            self._refresh_table()
        except Exception as exc:  # noqa: BLE001
            self._toast.show(t("toast_error"), str(exc), "error")

    def export_csv(self) -> None:
        default = os.path.join(data_dir(), f"glossary_{datetime.now():%Y%m%d}.csv")
        path = filedialog.asksaveasfilename(
            title=t("glossary_export_title"),
            defaultextension=".csv",
            initialfile=os.path.basename(default),
            initialdir=data_dir(),
            filetypes=[("CSV files", "*.csv")],
        )
        if not path:
            return
        try:
            count = self.manager.export_csv(path)
            self._toast.show(t("toast_success"), t("glossary_exported", path=path), "success")
            self.count_label.configure(text=t("glossary_showing", shown=count, total=count))
        except Exception as exc:  # noqa: BLE001
            self._toast.show(t("toast_error"), str(exc), "error")

    # ------------------------------------------------------------------
    def load_entries(self) -> None:
        self.search_var.set("")
        self._refresh_table()

    def on_show(self) -> None:
        self._refresh_table()

    def save(self) -> None:
        """Ctrl+S is a no-op here; edits are saved immediately."""

    @staticmethod
    def _icon(name: str, token: str, size: int):
        from ui.components.icon import icon_image

        return icon_image(name, token, size)


__all__ = ["GlossaryTab"]

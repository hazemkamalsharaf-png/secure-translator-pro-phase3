"""Book review page: approve names, compare source and translation, correct, export."""

from __future__ import annotations

import os
import queue
import threading

import customtkinter as ctk

from core.engine import REVIEW_MEMORY, REVIEW_SAMPLE, export_project, retranslate_unit
from core.project import BookProject
from paths import open_in_explorer, output_dir
from ui.components.badge import StatusBadge
from ui.components.button import DangerGhostButton, GhostButton, PrimaryButton, SecondaryButton
from ui.components.card import Card
from ui.components.dialog import ConfirmDialog, FormDialog
from ui.components.toast import Toast
from ui.strings import t
from ui.theme import ThemeManager, combo_style, entry_style, token_pair

theme = ThemeManager.get_instance()

TERMS_PER_PAGE = 25
UNITS_PER_PAGE = 6
GENDERS = ["", "male", "female", "plural"]


class ReviewTab(ctk.CTkFrame):
    """The editor's desk for one book."""

    def __init__(self, master, config_manager):
        super().__init__(master, fg_color=token_pair("bg"))
        self.config_manager = config_manager
        self.project: BookProject | None = None
        self._directories: dict[str, str] = {}
        self._term_rows: list[dict] = []
        self._unit_rows: dict[int, dict] = {}
        self._term_page = self._unit_page = 0
        self._busy = False
        self._events: queue.Queue = queue.Queue()
        self._toast = Toast(self)

        self._build_header()
        self._build_pages()
        self._show_page(t("review_names"))
        self.after(120, self._drain_events)

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def _build_header(self) -> None:
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=28, pady=(18, 8))
        bar.grid_columnconfigure(1, weight=1)

        self.project_var = ctk.StringVar()
        self.project_combo = ctk.CTkComboBox(
            bar, values=[], variable=self.project_var, state="readonly", width=300, height=38,
            font=theme.ctk_font("body"), corner_radius=theme.radius("sm"), border_width=1,
            command=lambda _v: self._open_selected(), **combo_style())
        self.project_combo.grid(row=0, column=0, sticky="w")


        actions = ctk.CTkFrame(bar, fg_color="transparent")
        actions.grid(row=0, column=2, sticky="e")
        self.start_over_btn = DangerGhostButton(
            actions, text=t("review_start_over"), command=self.start_over, height=38, width=100, icon_name="refresh")
        self.start_over_btn.pack(side="left", padx=(0, 6))
        self.report_btn = SecondaryButton(
            actions, text=t("review_report"), command=self.open_report, height=38, width=126, icon_name="shield")
        self.report_btn.pack(side="left", padx=(0, 6))
        self.export_btn = SecondaryButton(
            actions, text=t("review_export"), command=self.export, height=38, width=100, icon_name="download")
        self.export_btn.pack(side="left", padx=(0, 6))
        self.continue_btn = PrimaryButton(
            actions, text=t("review_continue"), command=self.approve_and_continue, height=38, width=190,
            icon_name="check")
        self.continue_btn.pack(side="left")

        second = ctk.CTkFrame(self, fg_color="transparent")
        second.pack(fill="x", padx=28, pady=(0, 8))
        self.page_switch = ctk.CTkSegmentedButton(
            second, values=[t("review_names"), t("review_text")], command=self._show_page,
            font=theme.ctk_font("label_bold"), height=34, selected_color=token_pair("primary"),
            selected_hover_color=token_pair("primary_hover"), fg_color=token_pair("surface_hover"),
            unselected_color=token_pair("surface_hover"), unselected_hover_color=token_pair("surface_active"),
            text_color=token_pair("text"))
        self.page_switch.pack(side="left")
        self.badge = StatusBadge(second, "idle", "—")
        self.badge.pack(side="right")
        self.hint = ctk.CTkLabel(second, text="", font=theme.ctk_font("small"), anchor="w", justify="left",
                                 text_color=token_pair("text_muted"), wraplength=560)
        self.hint.pack(side="left", padx=14, fill="x", expand=True)

    def _build_pages(self) -> None:
        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.pack(fill="both", expand=True, padx=28, pady=(0, 18))

        # Names and style
        self.names_page = ctk.CTkScrollableFrame(self.body, fg_color="transparent", corner_radius=0)
        self.style_card = Card(self.names_page, t("review_style"), t("review_style_hint"))
        self.style_card.pack(fill="x", pady=(0, 12))
        columns = ctk.CTkFrame(self.style_card.body_frame, fg_color="transparent")
        columns.pack(fill="x")
        columns.grid_columnconfigure((0, 1), weight=1, uniform="brief")
        self.synopsis_box = self._text(columns, 130)
        self.synopsis_box.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.style_box = self._text(columns, 130)
        self.style_box.grid(row=0, column=1, sticky="ew", padx=(6, 0))

        self.terms_card = Card(self.names_page, t("review_terms"), t("review_terms_hint"))
        self.terms_card.pack(fill="x")
        self.terms_card.add_action_button(t("review_save_names"), self.save_names, "check")
        self.terms_card.add_action_button(t("glossary_add_term"), self.add_term, "plus")
        self.terms_frame = ctk.CTkFrame(self.terms_card.body_frame, fg_color="transparent")
        self.terms_frame.pack(fill="x")
        self.terms_frame.grid_columnconfigure(0, weight=3)
        self.terms_frame.grid_columnconfigure(1, weight=3)
        self.terms_frame.grid_columnconfigure(3, weight=5)
        self.term_pager = self._pager(self.terms_card.body_frame, self._turn_terms)

        # Text
        self.text_page = ctk.CTkFrame(self.body, fg_color="transparent")
        filters = ctk.CTkFrame(self.text_page, fg_color="transparent")
        filters.pack(fill="x", pady=(0, 8))
        self.section_var = ctk.StringVar()
        self.section_combo = ctk.CTkComboBox(
            filters, values=[], variable=self.section_var, state="readonly", width=320, height=34,
            font=theme.ctk_font("body"), corner_radius=theme.radius("sm"), border_width=1,
            command=lambda _v: self._reset_units(), **combo_style())
        self.section_combo.pack(side="left")
        self.flagged_var = ctk.BooleanVar(value=False)
        ctk.CTkSwitch(
            filters, text=t("review_only_flagged"), variable=self.flagged_var, command=self._reset_units,
            font=theme.ctk_font("body"), text_color=token_pair("text_secondary"),
            progress_color=token_pair("primary")).pack(side="left", padx=16)
        self.unit_pager = self._pager(filters, self._turn_units, side="right")
        self.units_frame = ctk.CTkScrollableFrame(self.text_page, fg_color="transparent", corner_radius=0)
        self.units_frame.pack(fill="both", expand=True)

    def _text(self, parent, height: int) -> ctk.CTkTextbox:
        return ctk.CTkTextbox(
            parent, height=height, wrap="word", font=theme.ctk_font("body"), corner_radius=theme.radius("sm"),
            border_width=1, border_color=token_pair("border"), fg_color=token_pair("input"),
            text_color=token_pair("text"))

    def _pager(self, parent, turn, side: str = "bottom") -> ctk.CTkLabel:
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(side=side, pady=(0 if side == "right" else 8, 0))
        GhostButton(frame, text=t("review_prev"), command=lambda: turn(-1), width=60, height=30).pack(side="left")
        label = ctk.CTkLabel(frame, text="", font=theme.ctk_font("small"), width=60,
                             text_color=token_pair("text_muted"))
        label.pack(side="left")
        GhostButton(frame, text=t("review_next"), command=lambda: turn(1), width=60, height=30).pack(side="left")
        return label

    def _show_page(self, name: str) -> None:
        self.page_switch.set(name)
        self.names_page.pack_forget()
        self.text_page.pack_forget()
        (self.names_page if name == t("review_names") else self.text_page).pack(fill="both", expand=True)

    # ------------------------------------------------------------------
    # Projects
    # ------------------------------------------------------------------
    def _output_dir(self) -> str:
        return (self.config_manager.get("output_dir") or "").strip() or output_dir()

    def on_show(self) -> None:
        self.reload_projects(self.project.directory if self.project else None)

    def reload_projects(self, select: str | None = None) -> None:
        self._directories = {}
        for directory in BookProject.list_projects(self._output_dir()):
            self._directories[os.path.basename(directory).removesuffix("_project")] = directory
        names = list(self._directories)
        self.project_combo.configure(values=names)
        if select and os.path.normcase(select) not in map(os.path.normcase, self._directories.values()):
            select = None
        chosen = next((n for n, d in self._directories.items()
                       if select and os.path.normcase(d) == os.path.normcase(select)), names[0] if names else "")
        self.project_var.set(chosen)
        self._open_selected()

    def open_project(self, directory: str, stage: str = "") -> None:
        """Called when the engine pauses for approval."""
        self.reload_projects(directory)
        self._show_page(t("review_text") if stage == REVIEW_SAMPLE else t("review_names"))

    def _open_selected(self) -> None:
        directory = self._directories.get(self.project_var.get())
        self.project = BookProject(directory) if directory else None
        self._term_page = self._unit_page = 0
        for box, key in ((self.synopsis_box, "synopsis"), (self.style_box, "style")):
            box.delete("0.0", "end")
            box.insert("0.0", (self.project.get(key, "") if self.project else "") or "")
        titles = [f"{s.idx + 1}. {s.title or t('review_opening')}" for s in self.project.sections()] \
            if self.project else []
        self.section_combo.configure(values=titles)
        self.section_var.set(titles[0] if titles else "")
        self._render_status()
        self._render_terms()
        self._render_units()

    def _render_status(self) -> None:
        state = "normal" if self.project else "disabled"
        for button in (self.start_over_btn, self.report_btn, self.export_btn, self.continue_btn):
            button.configure(state=state)
        if self.project is None:
            self.badge.set_state("idle", "—")
            self.hint.configure(text=t("review_empty"))
            return
        counts = self.project.counts()
        waiting = self.project.get("waiting", "")
        complete = bool(self.project.get("complete"))
        self.badge.set_state("done" if complete else "needs_review" if waiting else "pending", t(
            "review_progress", done=counts["done"], total=counts["total"], flagged=counts["flagged"]))
        self.hint.configure(text=t({REVIEW_MEMORY: "review_hint_memory", REVIEW_SAMPLE: "review_hint_sample"}.get(
            waiting, "review_hint_done" if complete else "review_hint_progress")))
        self.continue_btn.configure(
            text=t("review_approve") if waiting else t("review_continue"),
            state="disabled" if complete else "normal")
        self.export_btn.configure(state="normal" if counts["done"] else "disabled")
        self.report_btn.configure(state="normal" if complete else "disabled")

    def _engine_running(self) -> bool:
        tab = getattr(self.winfo_toplevel(), "tabs", {}).get("translation")
        running = bool(tab is not None and tab.is_running())
        if running:
            self._toast.show(t("toast_info"), t("review_engine_running"), "info")
        return running

    # ------------------------------------------------------------------
    # Names
    # ------------------------------------------------------------------
    @staticmethod
    def _page_slice(items: list, page: int, size: int) -> tuple[list, int, int]:
        pages = max(1, (len(items) + size - 1) // size)
        page = min(max(0, page), pages - 1)
        return items[page * size:(page + 1) * size], page, pages

    def _turn_terms(self, step: int) -> None:
        if self._save_terms():
            self._term_page += step
            self._render_terms()

    def _render_terms(self) -> None:
        for child in self.terms_frame.winfo_children():
            child.destroy()
        self._term_rows = []
        terms = self.project.terms() if self.project else []
        shown, self._term_page, pages = self._page_slice(terms, self._term_page, TERMS_PER_PAGE)
        self.term_pager.configure(text=f"{self._term_page + 1} / {pages}")
        if not shown:
            ctk.CTkLabel(self.terms_frame, text=t("review_no_terms"), font=theme.ctk_font("body"),
                         text_color=token_pair("text_muted")).grid(row=0, column=0, columnspan=5, pady=16)
            return
        for column, key in enumerate(("glossary_term_label", "glossary_translation_label", "review_gender",
                                      "review_note")):
            ctk.CTkLabel(self.terms_frame, text=t(key).upper(), font=theme.ctk_font("small_bold", size=9),
                         text_color=token_pair("text_muted"), anchor="w").grid(row=0, column=column, sticky="w")
        for index, term in enumerate(shown, 1):
            mark = " ✓" if term["locked"] else ""
            ctk.CTkLabel(self.terms_frame, text=f"{term['source']}{mark}", font=theme.ctk_font("label_bold"),
                         text_color=token_pair("text"), anchor="w", wraplength=220, justify="left"
                         ).grid(row=index, column=0, sticky="ew", padx=(0, 8), pady=3)
            row = {"term": term, "target": ctk.StringVar(value=term["target"]),
                   "gender": ctk.StringVar(value=term["gender"]), "note": ctk.StringVar(value=term["note"])}
            for column, key in ((1, "target"), (3, "note")):
                ctk.CTkEntry(self.terms_frame, textvariable=row[key], font=theme.ctk_font("body"), height=34,
                             corner_radius=theme.radius("sm"), border_width=1, **entry_style()
                             ).grid(row=index, column=column, sticky="ew", padx=(0, 8), pady=3)
            ctk.CTkComboBox(self.terms_frame, values=GENDERS, variable=row["gender"], state="readonly", width=104,
                            height=34, font=theme.ctk_font("body"), corner_radius=theme.radius("sm"),
                            border_width=1, **combo_style()).grid(row=index, column=2, padx=(0, 8))
            GhostButton(self.terms_frame, text="", width=32, height=30, icon_name="trash",
                        command=lambda i=term["id"]: self._delete_term(i)).grid(row=index, column=4)
            self._term_rows.append(row)

    def _save_terms(self, lock_all: bool = False) -> bool:
        """Store changed rows; offer to apply a new rendering to finished text."""
        if self.project is None:
            return True
        renamed = []
        for row in self._term_rows:
            term = row["term"]
            target, gender, note = (row[key].get().strip() for key in ("target", "gender", "note"))
            if not target:
                self._toast.show(t("toast_warning"), t("glossary_translation_required"), "warning")
                return False
            if (target, gender, note) != (term["target"], term["gender"], term["note"]):
                self.project.update_term(term["id"], target, gender, note)
                if target != term["target"]:
                    renamed.append((term["target"], target))
                term.update(target=target, gender=gender, note=note, locked=1)
        for old, new in renamed:
            count = self.project.replace_in_text(old, new, dry_run=True)
            if count and ConfirmDialog.ask(self, t("review_replace_title"),
                                           t("review_replace_body", old=old, new=new, count=count),
                                           confirm_text=t("review_replace_confirm")):
                self.project.replace_in_text(old, new)
                self._render_units()
        return True

    def save_names(self, quiet: bool = False) -> bool:
        if self.project is None or not self._save_terms():
            return False
        self.project.set("synopsis", self.synopsis_box.get("0.0", "end").strip())
        self.project.set("style", self.style_box.get("0.0", "end").strip())
        if not quiet:
            self._render_terms()
            self._toast.show(t("toast_success"), t("review_names_saved"), "success")
        return True

    def save(self) -> None:
        """Ctrl+S saves whatever page is open."""
        if self.page_switch.get() == t("review_names"):
            self.save_names()
        else:
            self._save_open_units()

    def add_term(self) -> None:
        if self.project is None or not self._save_terms():
            return
        values = FormDialog.ask(self, t("glossary_add_title"), t("review_terms_hint"), [
            {"key": "source", "label": t("glossary_term_label"), "required": True},
            {"key": "target", "label": t("glossary_translation_label"), "required": True},
            {"key": "note", "label": t("review_note")},
        ])
        if values:
            if not self.project.add_term(values["source"], values["target"], note=values["note"],
                                         origin="editor", locked=True):
                self._toast.show(t("toast_warning"), t("glossary_duplicate", term=values["source"]), "warning")
            self._term_page = 10 ** 6   # new terms are listed last
            self._render_terms()

    def _delete_term(self, term_id: int) -> None:
        if self._save_terms():
            self.project.delete_term(term_id)
            self._render_terms()

    # ------------------------------------------------------------------
    # Text
    # ------------------------------------------------------------------
    def _reset_units(self) -> None:
        self._save_open_units(quiet=True)
        self._unit_page = 0
        self._render_units()

    def _turn_units(self, step: int) -> None:
        self._save_open_units(quiet=True)
        self._unit_page += step
        self._render_units()

    def _render_units(self) -> None:
        for child in self.units_frame.winfo_children():
            child.destroy()
        self._unit_rows = {}
        units = []
        if self.project is not None and self.section_var.get():
            if self.flagged_var.get():
                units = [u for u in self.project.units() if u.issues]   # the whole book
            else:
                units = self.project.units(int(self.section_var.get().split(".")[0]) - 1)
        shown, self._unit_page, pages = self._page_slice(units, self._unit_page, UNITS_PER_PAGE)
        self.unit_pager.configure(text=f"{self._unit_page + 1} / {pages}")
        if not shown:
            ctk.CTkLabel(self.units_frame, text=t("review_no_units"), font=theme.ctk_font("body"),
                         text_color=token_pair("text_muted")).pack(pady=30)
        for unit in shown:
            self._render_unit(unit)
        try:
            self.units_frame._parent_canvas.yview_moveto(0)
        except Exception:
            pass

    def _fill(self, box: ctk.CTkTextbox, text: str, language: str) -> None:
        box.insert("0.0", text)
        if language == "ar":
            box.tag_config("rtl", justify="right")
            box.tag_add("rtl", "0.0", "end")

    def _render_unit(self, unit) -> None:
        card = Card(self.units_frame, padding="sm")
        card.pack(fill="x", pady=(0, 10))
        body = card.body_frame
        body.grid_columnconfigure((0, 1), weight=1, uniform="pair")
        height = min(300, max(64, 26 * (1 + len(unit.source) // 55)))

        source = self._text(body, height)
        self._fill(source, unit.source, self.project.get("source_lang"))
        source.configure(state="disabled", fg_color="transparent")
        source.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        target = self._text(body, height)
        self._fill(target, unit.text, self.project.get("target_lang"))
        target.grid(row=0, column=1, sticky="ew", padx=(6, 0))

        notes = "\n".join(
            f"• {i.get('type', '')}: {i.get('note', '')}"
            for i in unit.issues)
        major = any(i.get("severity") == "major" for i in unit.issues)
        ctk.CTkLabel(body, text=notes or (t("review_edited") if unit.status == "edited" else ""),
                     font=theme.ctk_font("small"), anchor="w", justify="left", wraplength=460,
                     text_color=token_pair("danger" if major else "warning" if notes else "success")
                     ).grid(row=1, column=0, sticky="ew", pady=(6, 0))

        buttons = ctk.CTkFrame(body, fg_color="transparent")
        buttons.grid(row=1, column=1, sticky="e", pady=(6, 0))
        suggestion = next((i["suggestion"] for i in unit.issues if i.get("suggestion")), "")
        if suggestion:
            GhostButton(buttons, text=t("review_suggestion"), height=30, width=130, icon_name="swap",
                        command=lambda: self._set_text(unit.idx, suggestion)).pack(side="left", padx=(0, 6))
        again = GhostButton(buttons, text=t("review_retranslate"), height=30, width=120, icon_name="refresh",
                            command=lambda: self.retranslate(unit.idx))
        again.pack(side="left", padx=(0, 6))
        SecondaryButton(buttons, text=t("review_accept"), height=30, width=90, icon_name="check",
                        command=lambda: self.accept(unit.idx)).pack(side="left")
        self._unit_rows[unit.idx] = {"box": target, "text": unit.text, "again": again}

    def _box_text(self, idx: int) -> str:
        return self._unit_rows[idx]["box"].get("0.0", "end").strip()

    def _set_text(self, idx: int, text: str) -> None:
        box = self._unit_rows[idx]["box"]
        box.delete("0.0", "end")
        self._fill(box, text, self.project.get("target_lang"))

    def accept(self, idx: int) -> None:
        """Approve the paragraph as it stands in the editor."""
        text = self._box_text(idx)
        if not text:
            self._toast.show(t("toast_warning"), t("glossary_translation_required"), "warning")
            return
        self._save_open_units(quiet=True, skip=idx)
        self.project.save_human_edit(idx, text)
        self._render_status()
        self._render_units()

    def _save_open_units(self, quiet: bool = False, skip: int | None = None) -> None:
        """Typed corrections are never lost when the page changes."""
        saved = 0
        for idx, row in self._unit_rows.items():
            text = self._box_text(idx)
            if idx != skip and text and text != row["text"].strip():
                self.project.save_human_edit(idx, text)
                row["text"] = text
                saved += 1
        if saved:
            self._render_status()
        if not quiet:
            self._toast.show(t("toast_success"), t("review_saved", count=saved), "success")

    def retranslate(self, idx: int) -> None:
        if self._busy or self._engine_running():
            return
        values = FormDialog.ask(self, t("review_retranslate"), t("review_retranslate_hint"),
                                [{"key": "note", "label": t("review_retranslate_note")}],
                                confirm_text=t("review_retranslate_go"), icon_name="refresh")
        if values is None:
            return
        self._busy = True
        project = self.project
        self._unit_rows[idx]["again"].configure(state="disabled", text=t("review_working"))

        def work() -> None:
            try:
                self._events.put(("text", project, idx, retranslate_unit(
                    project, idx, self.config_manager, values["note"])))
            except Exception as exc:  # noqa: BLE001 - shown to the user
                self._events.put(("error", project, idx, str(exc)))

        threading.Thread(target=work, daemon=True).start()

    def _drain_events(self) -> None:
        try:
            while True:
                kind, project, idx, value = self._events.get_nowait()
                self._busy = False
                row = self._unit_rows.get(idx) if project is self.project else None
                if row:
                    row["again"].configure(state="normal", text=t("review_retranslate"))
                if kind == "error":
                    self._toast.show(t("toast_error"), value, "error")
                elif row:
                    self._set_text(idx, value)   # stored only when the editor accepts it
                    self._toast.show(t("toast_success"), t("review_retranslated"), "success")
        except queue.Empty:
            pass
        try:
            if self.winfo_exists():
                self.after(120, self._drain_events)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Book actions
    # ------------------------------------------------------------------
    def approve_and_continue(self) -> None:
        if self.project is None or self._engine_running() or not self.save_names(quiet=True):
            return
        self._save_open_units(quiet=True)
        path = self.project.get("source_path") or ""
        if not os.path.exists(path):
            self._toast.show(t("toast_error"), t("trans_file_missing"), "error")
            return
        waiting = self.project.get("waiting", "")
        if waiting:
            self.project.set("memory_approved", True)
            if waiting == REVIEW_SAMPLE:
                self.project.set("sample_approved", True)
            self.project.set("waiting", "")
        window = self.winfo_toplevel()
        window.set_languages(self.project.get("source_lang"), self.project.get("target_lang"))
        window.select_tab("translation")
        window.tabs["translation"].continue_with(path)

    def export(self) -> None:
        if self.project is None or self._engine_running():
            return
        self._save_open_units(quiet=True)
        try:
            path = export_project(self.project, self._output_dir(), self.config_manager.get_config())
        except Exception as exc:  # noqa: BLE001 - e.g. the folder is read-only
            self._toast.show(t("toast_error"), str(exc), "error")
            return
        self._render_status()
        self._toast.show(t("toast_success"), t("review_exported", name=os.path.basename(path)), "success")

    def open_report(self) -> None:
        path = os.path.join(self.project.directory, "quality_report.html") if self.project else ""
        if os.path.exists(path):
            open_in_explorer(path)
        else:
            self._toast.show(t("toast_info"), t("review_no_report"), "info")

    def start_over(self) -> None:
        if self.project is None or self._busy or self._engine_running():
            return
        if ConfirmDialog.ask(self, t("review_start_over"), t("review_start_over_body"),
                             confirm_text=t("review_start_over"), danger=True, icon_name="warning"):
            try:
                self.project.archive()
            except OSError as exc:
                self._toast.show(t("toast_error"), str(exc), "error")
                return
            self.project = None
            self.reload_projects()


__all__ = ["ReviewTab"]

"""Modal dialogs styled to match the application.

``ConfirmDialog`` replaces the raw tkinter message boxes, and ``FormDialog`` is
a small validated form used for glossary editing.
"""

from __future__ import annotations

import customtkinter as ctk

from ui.components.button import DangerButton, GhostButton, PrimaryButton
from ui.components.icon import icon_image
from ui.strings import t
from ui.theme import ThemeManager, token_pair

theme = ThemeManager.get_instance()


class BaseDialog(ctk.CTkToplevel):
    """A borderless-looking modal window centred over its parent."""

    WIDTH = 460

    def __init__(self, parent, title: str, subtitle: str | None = None,
                 width: int | None = None, icon_name: str = "info"):
        super().__init__(parent)
        self.withdraw()
        self._parent = parent
        self._result = None
        self._width = width or self.WIDTH

        self.title(title)
        self.resizable(False, False)
        self.configure(fg_color=token_pair("bg"))
        self.transient(parent.winfo_toplevel())
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.bind("<Escape>", lambda _e: self.cancel())

        self.grid_columnconfigure(0, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(22, 0))
        header.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            header, text="", image=icon_image(icon_name, "primary", 22), width=28
        ).grid(row=0, column=0, rowspan=2, sticky="n", padx=(0, 12))

        ctk.CTkLabel(
            header,
            text=title,
            font=theme.ctk_font("subhead"),
            text_color=token_pair("text"),
            anchor="w",
        ).grid(row=0, column=1, sticky="ew")

        if subtitle:
            ctk.CTkLabel(
                header,
                text=subtitle,
                font=theme.ctk_font("small"),
                text_color=token_pair("text_muted"),
                anchor="w",
                justify="left",
                wraplength=self._width - 90,
            ).grid(row=1, column=1, sticky="ew", pady=(2, 0))

        self.body_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.body_frame.grid(row=1, column=0, sticky="nsew", padx=24, pady=(16, 0))

        self.footer = ctk.CTkFrame(self, fg_color="transparent")
        self.footer.grid(row=2, column=0, sticky="ew", padx=24, pady=(18, 20))
        self.footer.grid_columnconfigure(0, weight=1)

        self.after(20, self._reveal)

    # ------------------------------------------------------------------
    def _reveal(self) -> None:
        try:
            self.update_idletasks()
            parent = self._parent.winfo_toplevel()
            parent.update_idletasks()
            width = self._width
            height = max(self.winfo_reqheight(), 160)
            px = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
            py = parent.winfo_rooty() + max(60, (parent.winfo_height() - height) // 3)
            self.geometry(f"{width}x{height}+{max(0, px)}+{max(0, py)}")
            self.deiconify()
            self.lift()
            self.grab_set()
            self.focus_force()
        except Exception:
            self.deiconify()

    def add_button(self, text: str, command, variant: str = "secondary",
                   icon_name: str | None = None):
        cls = {"primary": PrimaryButton, "danger": DangerButton}.get(variant, GhostButton)
        button = cls(self.footer, text=text, command=command, height=36, width=118,
                     icon_name=icon_name)
        button.pack(side="right", padx=(8, 0))
        return button

    def close(self, result=None) -> None:
        self._result = result
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()

    def cancel(self) -> None:
        self.close(None)

    def show(self, wait: bool = True):
        if wait:
            self.wait_window(self)
            return self._result
        return self


class ConfirmDialog(BaseDialog):
    """A yes/no confirmation dialog."""

    @classmethod
    def ask(cls, parent, title: str, message: str, confirm_text: str = "Confirm",
            cancel_text: str = "Cancel", danger: bool = False,
            icon_name: str = "info") -> bool:
        dialog = cls(parent, title, message, danger=danger, icon_name=icon_name,
                     confirm_text=confirm_text, cancel_text=cancel_text)
        return bool(dialog.show())

    def __init__(self, parent, title, message, danger=False, icon_name="info",
                 confirm_text="Confirm", cancel_text="Cancel"):
        super().__init__(parent, title, icon_name=icon_name)
        self.add_button(cancel_text, self.cancel, "ghost", "x")
        self.add_button(confirm_text, lambda: self.close(True),
                        "danger" if danger else "primary",
                        "trash" if danger else "check")
        self.bind("<Return>", lambda _e: self.close(True))


class FormDialog(BaseDialog):
    """A small validated form: one text field per ``fields`` item."""

    @classmethod
    def ask(cls, parent, title: str, subtitle: str | None, fields: list[dict],
            confirm_text: str = "Save", icon_name: str = "edit"):
        dialog = cls(parent, title, subtitle, fields, confirm_text=confirm_text,
                     icon_name=icon_name)
        return dialog.show()

    def __init__(self, parent, title, subtitle, fields, confirm_text="Save", icon_name="edit"):
        super().__init__(parent, title, subtitle, icon_name=icon_name)
        self._fields = fields
        self._vars: dict[str, ctk.StringVar] = {}
        self._error = ctk.CTkLabel(
            self.body_frame, text="", font=theme.ctk_font("small"),
            text_color=token_pair("danger"), anchor="w", wraplength=self._width - 48,
        )

        for index, field in enumerate(fields):
            ctk.CTkLabel(
                self.body_frame,
                text=field["label"],
                font=theme.ctk_font("small_bold"),
                text_color=token_pair("text_secondary"),
                anchor="w",
            ).grid(row=index * 2, column=0, sticky="ew", pady=(0 if index == 0 else 12, 4))

            var = ctk.StringVar(value=field.get("value", ""))
            self._vars[field["key"]] = var
            entry = ctk.CTkEntry(
                self.body_frame,
                textvariable=var,
                placeholder_text=field.get("placeholder", ""),
                font=theme.ctk_font("body"),
                height=40,
                corner_radius=theme.radius("sm"),
                border_width=1,
                fg_color=token_pair("input"),
                border_color=token_pair("border"),
                text_color=token_pair("text"),
            )
            entry.grid(row=index * 2 + 1, column=0, sticky="ew")
            field["_entry"] = entry

        self._error.grid(row=len(fields) * 2, column=0, sticky="ew", pady=(10, 0))

        self.add_button(t("glossary_cancel"), self.cancel, "ghost", "x")
        self.add_button(confirm_text, self._submit, "primary", "check")
        for field in fields:
            field["_entry"].bind("<Return>", lambda _e: self._submit())
        self.bind("<Return>", lambda _e: self._submit())
        first = fields[0]["_entry"] if fields else None
        if first is not None:
            self.after(120, first.focus_set)

    def _submit(self) -> None:
        values = {key: var.get().strip() for key, var in self._vars.items()}
        for field in self._fields:
            if field.get("required") and not values.get(field["key"]):
                self._error.configure(text=field.get("required_message", "This field is required."))
                field["_entry"].focus_set()
                return
        self.close(values)


__all__ = ["BaseDialog", "ConfirmDialog", "FormDialog"]

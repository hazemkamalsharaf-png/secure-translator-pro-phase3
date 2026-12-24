"""SQLite glossary storage with import/export and safe backups."""

from __future__ import annotations

import csv
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime


@contextmanager
def _connect(db_path: str):
    connection = sqlite3.connect(db_path, timeout=10)
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA foreign_keys=ON")
        yield connection
        connection.commit()
    finally:
        connection.close()


class GlossaryManager:
    """Stores source/target term pairs in a local SQLite database."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._initialize_db()

    # ------------------------------------------------------------------
    def _initialize_db(self) -> None:
        os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        with _connect(self.db_path) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS glossary (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_term TEXT NOT NULL,
                    target_term TEXT NOT NULL,
                    context_notes TEXT
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_glossary_source ON glossary(source_term COLLATE NOCASE)"
            )

    # ------------------------------------------------------------------
    # Core API
    # ------------------------------------------------------------------
    def add_term(self, source: str, target: str, notes: str = "") -> bool:
        source = (source or "").strip()
        target = (target or "").strip()
        if not source or not target:
            return False
        with _connect(self.db_path) as connection:
            connection.execute(
                "INSERT INTO glossary (source_term, target_term, context_notes) VALUES (?, ?, ?)",
                (source, target, notes or ""),
            )
        return True

    def add_or_update(self, source: str, target: str, notes: str = "") -> str:
        """Add a term, or update the translation if the source already exists.

        Returns ``"added"`` or ``"updated"``.
        """
        source = (source or "").strip()
        target = (target or "").strip()
        if not source or not target:
            raise ValueError("Source and target terms are required.")
        with _connect(self.db_path) as connection:
            row = connection.execute(
                "SELECT id FROM glossary WHERE source_term = ? COLLATE NOCASE", (source,)
            ).fetchone()
            if row:
                connection.execute(
                    "UPDATE glossary SET target_term = ?, context_notes = COALESCE(NULLIF(?, ''), context_notes) "
                    "WHERE id = ?",
                    (target, notes or "", row["id"]),
                )
                return "updated"
            connection.execute(
                "INSERT INTO glossary (source_term, target_term, context_notes) VALUES (?, ?, ?)",
                (source, target, notes or ""),
            )
            return "added"

    def add_entry(self, source: str, target: str) -> bool:
        """Alias kept for the glossary tab and older callers."""
        return self.add_term(source, target)

    def update_entry(self, term_id: int, source: str, target: str) -> bool:
        source = (source or "").strip()
        target = (target or "").strip()
        if not source or not target:
            return False
        with _connect(self.db_path) as connection:
            connection.execute(
                "UPDATE glossary SET source_term = ?, target_term = ? WHERE id = ?",
                (source, target, term_id),
            )
        return True

    def delete_term(self, term_id: int) -> None:
        with _connect(self.db_path) as connection:
            connection.execute("DELETE FROM glossary WHERE id = ?", (term_id,))

    def delete_entry(self, term_id: int) -> bool:
        self.delete_term(term_id)
        return True

    def get_all_terms(self) -> list[dict]:
        with _connect(self.db_path) as connection:
            rows = connection.execute(
                "SELECT id, source_term, target_term, context_notes FROM glossary "
                "ORDER BY source_term COLLATE NOCASE, id"
            ).fetchall()
        return [
            {
                "id": row["id"],
                "source": row["source_term"],
                "target": row["target_term"],
                "notes": row["context_notes"],
            }
            for row in rows
        ]

    def get_all_entries(self) -> list[dict]:
        return self.get_all_terms()

    def get_entry(self, term_id: int) -> dict | None:
        with _connect(self.db_path) as connection:
            row = connection.execute(
                "SELECT id, source_term, target_term FROM glossary WHERE id = ?", (term_id,)
            ).fetchone()
        if row is None:
            return None
        return {"id": row["id"], "source": row["source_term"], "target": row["target_term"]}

    def find_by_source(self, source: str) -> dict | None:
        with _connect(self.db_path) as connection:
            row = connection.execute(
                "SELECT id, source_term, target_term FROM glossary "
                "WHERE source_term = ? COLLATE NOCASE",
                ((source or "").strip(),),
            ).fetchone()
        if row is None:
            return None
        return {"id": row["id"], "source": row["source_term"], "target": row["target_term"]}

    def count(self) -> int:
        with _connect(self.db_path) as connection:
            row = connection.execute("SELECT COUNT(*) AS total FROM glossary").fetchone()
        return int(row["total"]) if row else 0

    def search(self, query: str) -> list[dict]:
        query = (query or "").strip()
        if not query:
            return self.get_all_terms()
        pattern = f"%{query}%"
        with _connect(self.db_path) as connection:
            rows = connection.execute(
                "SELECT id, source_term, target_term, context_notes FROM glossary "
                "WHERE source_term LIKE ? COLLATE NOCASE OR target_term LIKE ? COLLATE NOCASE "
                "ORDER BY source_term COLLATE NOCASE, id",
                (pattern, pattern),
            ).fetchall()
        return [
            {"id": row["id"], "source": row["source_term"], "target": row["target_term"],
             "notes": row["context_notes"]}
            for row in rows
        ]

    def format_for_prompt(self, terms) -> str:
        """Format terms for injection into an agent prompt."""
        if not terms:
            return ""
        lines = ["Glossary constraints (use these renderings exactly):"]
        for term in terms:
            if isinstance(term, dict):
                notes = (term.get("notes") or "").strip()
                lines.append(f"- {term['source']} -> {term['target']}" + (f" ({notes})" if notes else ""))
            else:
                lines.append(f"- {term[0]} -> {term[1]}")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # CSV import / export
    # ------------------------------------------------------------------
    def import_csv(self, path: str) -> tuple[int, int]:
        """Import ``source,target`` rows. Returns ``(added_or_updated, skipped)``."""
        added = skipped = 0
        with open(path, "r", encoding="utf-8-sig", newline="") as handle:
            sample = handle.read(2048)
            handle.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
            except csv.Error:
                dialect = csv.excel
            reader = csv.reader(handle, dialect)
            for index, row in enumerate(reader):
                if not row or len(row) < 2:
                    skipped += 1
                    continue
                source, target = row[0].strip(), row[1].strip()
                if index == 0 and source.lower() in {"source", "term", "source_term", "المصطلح"}:
                    continue
                if not source or not target:
                    skipped += 1
                    continue
                try:
                    self.add_or_update(source, target)
                    added += 1
                except (sqlite3.Error, ValueError):
                    skipped += 1
        return added, skipped

    def export_csv(self, path: str) -> int:
        entries = self.get_all_terms()
        with open(path, "w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["source", "translation"])
            for entry in entries:
                writer.writerow([entry["source"], entry["target"]])
        return len(entries)

    # ------------------------------------------------------------------
    def backup(self, directory: str | None = None) -> str:
        """Copy the database with SQLite's online backup API."""
        directory = directory or os.path.join(os.path.dirname(self.db_path), "backups")
        os.makedirs(directory, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        destination = os.path.join(directory, f"glossary_{stamp}.db")
        source_connection = sqlite3.connect(self.db_path)
        target_connection = sqlite3.connect(destination)
        try:
            source_connection.backup(target_connection)
        finally:
            target_connection.close()
            source_connection.close()
        return destination


__all__ = ["GlossaryManager"]

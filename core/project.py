"""Per-book project store (one SQLite file next to the translated output).

A project keeps everything the translator must remember about ONE book: its
structure, the approved names and terms, chapter summaries, every translated
paragraph with its open issues, and the human edits. It survives restarts, so a
run can be paused for approval, resumed, reviewed and exported again.
"""

from __future__ import annotations

import glob
import json
import os
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import datetime

from core.book import Block, Unit, build_units, text_hash

DB_NAME = "project.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS blocks (idx INTEGER PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS assets (name TEXT PRIMARY KEY, data BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS sections (
    idx INTEGER PRIMARY KEY, title TEXT, hash TEXT, summary TEXT DEFAULT '',
    analysed INTEGER DEFAULT 0, edited INTEGER DEFAULT 0, verified INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS units (
    idx INTEGER PRIMARY KEY, section INTEGER, block INTEGER, part INTEGER, kind TEXT,
    source TEXT, hash TEXT, text TEXT DEFAULT '', status TEXT DEFAULT '', issues TEXT DEFAULT '[]'
);
CREATE INDEX IF NOT EXISTS idx_units_section ON units(section);
CREATE TABLE IF NOT EXISTS terms (
    id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT DEFAULT 'term', source TEXT NOT NULL,
    target TEXT NOT NULL, gender TEXT DEFAULT '', note TEXT DEFAULT '',
    origin TEXT DEFAULT 'analysis', locked INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS edits (
    id INTEGER PRIMARY KEY AUTOINCREMENT, unit INTEGER, source TEXT, before TEXT, after TEXT
);
"""


@dataclass
class ProjectUnit(Unit):
    idx: int = 0
    text: str = ""
    status: str = ""          # "" | translated | edited (= changed by a human, never overwritten)
    issues: list = field(default_factory=list)


@dataclass
class Section:
    idx: int
    title: str
    summary: str = ""
    analysed: bool = False
    edited: bool = False
    verified: bool = False


def project_dir_for(output_dir: str, base_name: str, source_lang: str, target_lang: str) -> str:
    # The language pair is part of the name: two directions never share progress.
    return os.path.join(output_dir, f"{base_name}_{source_lang}-{target_lang}_project")


class BookProject:
    def __init__(self, directory: str):
        self.directory = directory
        self.db_path = os.path.join(directory, DB_NAME)
        os.makedirs(directory, exist_ok=True)
        with self._connect() as db:
            db.executescript(_SCHEMA)

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.db_path, timeout=20)
        try:
            db.row_factory = sqlite3.Row
            yield db
            db.commit()
        finally:
            db.close()

    # ── Opening ─────────────────────────────────────────────────────────────
    @staticmethod
    def exists(directory: str) -> bool:
        return os.path.isfile(os.path.join(directory, DB_NAME))

    @classmethod
    def open_for(cls, document, output_dir: str, base_name: str, source_lang: str,
                 target_lang: str, section_words: int) -> "BookProject":
        """Open the project of this book, or create one.

        A different book that happens to have the same file name gets its own
        folder: a project is reused only if it shares most paragraphs.
        """
        base = project_dir_for(output_dir, base_name, source_lang, target_lang)
        hashes = {text_hash(block.text) for block in document.blocks if block.text.strip()}
        directory, number = base, 1
        while cls.exists(directory):
            project = cls(directory)
            known = {text_hash(block.text) for block in project.blocks() if block.text.strip()}
            if not known or len(hashes & known) >= 0.5 * min(len(hashes), len(known)):
                break
            number += 1
            directory = f"{base} ({number})"
        project = cls(directory)
        if not project.get("section_words"):
            project.set("section_words", section_words)
            project.set("created", datetime.now().isoformat(timespec="seconds"))
        project.set("name", base_name)
        project.set("source_lang", source_lang)
        project.set("target_lang", target_lang)
        project.sync(document)
        return project

    @staticmethod
    def list_projects(output_dir: str) -> list[str]:
        pattern = os.path.join(glob.escape(output_dir), "*", DB_NAME)
        found = sorted(glob.glob(pattern), key=os.path.getmtime, reverse=True)
        return [os.path.dirname(path) for path in found]

    def archive(self) -> str:
        """Set this project aside (rename, never delete) so the book can start over."""
        destination = f"{self.directory}_old_{datetime.now():%Y%m%d_%H%M%S}"
        os.rename(self.directory, destination)
        # Archived projects must not be picked up by list_projects().
        os.rename(os.path.join(destination, DB_NAME), os.path.join(destination, "project_old.db"))
        return destination

    # ── Meta ────────────────────────────────────────────────────────────────
    def get(self, key: str, default=None):
        with self._connect() as db:
            row = db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return json.loads(row["value"]) if row else default

    def set(self, key: str, value) -> None:
        with self._connect() as db:
            db.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (key, json.dumps(value, ensure_ascii=False)))

    # ── Structure ───────────────────────────────────────────────────────────
    def sync(self, document) -> None:
        """Store the structure, carrying finished work over by paragraph content."""
        fingerprint = text_hash("\x1f".join(f"{b.kind}|{b.level}|{b.text}" for b in document.blocks))
        if self.get("fingerprint") == fingerprint:
            return
        units, titles = build_units(document.blocks, int(self.get("section_words") or 3000))
        section_hashes = {
            index: text_hash("\x1f".join(u.source for u in units if u.section == index))
            for index in range(len(titles))
        }
        with self._connect() as db:
            finished: dict[str, list] = {}
            for row in db.execute("SELECT hash, text, status, issues FROM units WHERE text != '' ORDER BY idx"):
                finished.setdefault(row["hash"], []).append(row)
            old_sections = {row["hash"]: row for row in db.execute("SELECT * FROM sections")}

            for table in ("blocks", "units", "sections", "assets"):
                db.execute(f"DELETE FROM {table}")
            db.executemany("INSERT INTO blocks VALUES (?, ?)", [
                (index, json.dumps(asdict(block), ensure_ascii=False))
                for index, block in enumerate(document.blocks)])
            db.executemany("INSERT INTO assets VALUES (?, ?)", list(document.assets.items()))
            for index, unit in enumerate(units):
                digest = text_hash(unit.source)
                matches = finished.get(digest)
                old = matches.pop(0) if matches else None
                db.execute("INSERT INTO units VALUES (?,?,?,?,?,?,?,?,?,?)", (
                    index, unit.section, unit.block, unit.part, unit.kind, unit.source, digest,
                    old["text"] if old else "", old["status"] if old else "",
                    old["issues"] if old else "[]"))
            for index, title in enumerate(titles):
                old = old_sections.get(section_hashes[index])
                db.execute("INSERT INTO sections VALUES (?,?,?,?,?,?,?)", (
                    index, title, section_hashes[index], old["summary"] if old else "",
                    old["analysed"] if old else 0, old["edited"] if old else 0,
                    old["verified"] if old else 0))
        self.set("fingerprint", fingerprint)
        self.set("complete", False)

    def blocks(self) -> list[Block]:
        with self._connect() as db:
            rows = db.execute("SELECT data FROM blocks ORDER BY idx").fetchall()
        return [Block(**json.loads(row["data"])) for row in rows]

    def asset(self, name: str) -> bytes | None:
        with self._connect() as db:
            row = db.execute("SELECT data FROM assets WHERE name = ?", (name,)).fetchone()
        return row["data"] if row else None

    def sections(self) -> list[Section]:
        with self._connect() as db:
            rows = db.execute("SELECT * FROM sections ORDER BY idx").fetchall()
        return [Section(r["idx"], r["title"] or "", r["summary"] or "", bool(r["analysed"]),
                        bool(r["edited"]), bool(r["verified"])) for r in rows]

    def update_section(self, idx: int, **values) -> None:
        allowed = {"summary", "analysed", "edited", "verified"}
        with self._connect() as db:
            for key, value in values.items():
                if key not in allowed:
                    raise KeyError(key)
                db.execute(f"UPDATE sections SET {key} = ? WHERE idx = ?", (value, idx))

    # ── Units ───────────────────────────────────────────────────────────────
    @staticmethod
    def _unit(row) -> ProjectUnit:
        return ProjectUnit(block=row["block"], part=row["part"], kind=row["kind"], source=row["source"],
                           section=row["section"], idx=row["idx"], text=row["text"] or "",
                           status=row["status"] or "", issues=json.loads(row["issues"] or "[]"))

    def units(self, section: int | None = None) -> list[ProjectUnit]:
        query, values = "SELECT * FROM units", ()
        if section is not None:
            query, values = query + " WHERE section = ?", (section,)
        with self._connect() as db:
            return [self._unit(row) for row in db.execute(query + " ORDER BY idx", values)]

    def unit(self, idx: int) -> ProjectUnit | None:
        with self._connect() as db:
            row = db.execute("SELECT * FROM units WHERE idx = ?", (idx,)).fetchone()
        return self._unit(row) if row else None

    def save_units(self, items: list[tuple[int, str, list]]) -> None:
        """Store model output as ``(idx, text, issues)``; human edits are never replaced."""
        with self._connect() as db:
            db.executemany(
                "UPDATE units SET text = ?, issues = ?, status = 'translated' "
                "WHERE idx = ? AND status != 'edited'",
                [(text, json.dumps(issues, ensure_ascii=False), idx) for idx, text, issues in items])

    def set_issues(self, idx: int, issues: list) -> None:
        with self._connect() as db:
            db.execute("UPDATE units SET issues = ? WHERE idx = ?",
                       (json.dumps(issues, ensure_ascii=False), idx))

    def save_human_edit(self, idx: int, text: str) -> None:
        """Store an editor's version, clear its issues and remember the correction."""
        text = (text or "").strip()
        unit = self.unit(idx)
        if unit is None or not text:
            raise ValueError("The translation cannot be empty.")
        with self._connect() as db:
            db.execute("UPDATE units SET text = ?, status = 'edited', issues = '[]' WHERE idx = ?", (text, idx))
            if unit.text and unit.text != text:
                db.execute("INSERT INTO edits (unit, source, before, after) VALUES (?,?,?,?)",
                           (idx, unit.source, unit.text, text))

    def recent_edits(self, limit: int = 3) -> list[dict]:
        with self._connect() as db:
            rows = db.execute("SELECT source, before, after FROM edits ORDER BY id DESC LIMIT ?",
                              (limit,)).fetchall()
        return [dict(row) for row in rows]

    # ── Terms (the book's own glossary) ─────────────────────────────────────
    def terms(self) -> list[dict]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT * FROM terms ORDER BY CASE kind WHEN 'character' THEN 0 WHEN 'place' THEN 1 ELSE 2 END, id"
            ).fetchall()
        return [dict(row) for row in rows]

    def add_term(self, source: str, target: str, kind: str = "term", gender: str = "",
                 note: str = "", origin: str = "analysis", locked: bool = False) -> bool:
        """Add a term. The first rendering wins, so the book stays consistent."""
        from core.memory import normalize

        source, target = (source or "").strip(), (target or "").strip()
        if not source or not target:
            return False
        key = normalize(source)
        with self._connect() as db:
            for row in db.execute("SELECT id, source, gender, note FROM terms").fetchall():
                if normalize(row["source"]) == key:
                    db.execute("UPDATE terms SET gender = ?, note = ? WHERE id = ? AND locked = 0",
                               (row["gender"] or gender, row["note"] or note, row["id"]))
                    return False
            db.execute(
                "INSERT INTO terms (kind, source, target, gender, note, origin, locked) VALUES (?,?,?,?,?,?,?)",
                (kind if kind in ("character", "place", "term") else "term", source, target, gender,
                 note, origin, int(locked)))
        return True

    def update_term(self, term_id: int, target: str, gender: str = "", note: str = "") -> None:
        """An editor's decision: the term becomes locked."""
        if not (target or "").strip():
            raise ValueError("The translation is required.")
        with self._connect() as db:
            db.execute("UPDATE terms SET target = ?, gender = ?, note = ?, locked = 1 WHERE id = ?",
                       (target.strip(), gender, (note or "").strip(), term_id))

    def audit_term(self, term_id: int, **values) -> None:
        """Correct a term that no editor has approved; it stays open for approval."""
        with self._connect() as db:
            for key in ("target", "kind", "gender", "note"):
                if key in values:
                    db.execute(f"UPDATE terms SET {key} = ? WHERE id = ? AND locked = 0", (values[key], term_id))

    def delete_term(self, term_id: int) -> None:
        with self._connect() as db:
            db.execute("DELETE FROM terms WHERE id = ?", (term_id,))

    def replace_in_text(self, old: str, new: str, dry_run: bool = False) -> int:
        """Apply a changed rendering to paragraphs that are already translated."""
        from core.memory import whole_word_pattern

        pattern = whole_word_pattern(old)
        changed = 0
        with self._connect() as db:
            for row in db.execute("SELECT idx, text FROM units WHERE text != ''").fetchall():
                text, count = pattern.subn(lambda _m: new, row["text"])
                if count:
                    changed += 1
                    if not dry_run:
                        db.execute("UPDATE units SET text = ? WHERE idx = ?", (text, row["idx"]))
        return changed

    # ── Status ──────────────────────────────────────────────────────────────
    def counts(self) -> dict:
        with self._connect() as db:
            row = db.execute(
                "SELECT COUNT(*) AS total, SUM(text != '') AS done, SUM(issues != '[]') AS flagged, "
                "SUM(status = 'edited') AS edited FROM units").fetchone()
        return {key: int(row[key] or 0) for key in ("total", "done", "flagged", "edited")}


__all__ = ["BookProject", "ProjectUnit", "Section", "project_dir_for"]

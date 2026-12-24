"""Book memory: which names, events and passages the model sees with each chunk."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from core.book import plain

_TASHKEEL = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u0640]")
_ARABIC = re.compile(r"[\u0600-\u06FF]")
# "ى" is deliberately not folded into "ي": the name علي must not match the word على.
_FOLD = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ة": "ه", "ؤ": "و", "ئ": "ي"})

STORY_WORDS = 600   # budget for "the story so far"


def normalize(text: str) -> str:
    """Fold case, Arabic vowel marks and spelling variants for comparisons."""
    text = _TASHKEEL.sub("", plain(text)).translate(_FOLD).casefold()
    return re.sub(r"\s+", " ", text.replace("’", "'")).strip()


@lru_cache(maxsize=8192)
def _term_pattern(term: str, name: bool = False) -> re.Pattern:
    key = normalize(term)
    body = re.escape(key).replace(r"\ ", r"\s+")
    if _ARABIC.search(key):
        # Attached conjunctions/prepositions/article before, pronouns/plurals after.
        if key.endswith("ه"):
            body = body[:-1] + "[هت]"
        # Names take no attached pronoun, and very short words would match others (علي / عليه).
        suffix = "" if name or len(key) <= 3 else "(?:ه|ها|هم|هن|هما|ك|كم|نا|ي|ين|ون|ان|ات)?"
        article = "" if key.startswith("ال") else "(?:ال)?"
        if key.startswith("ال"):
            body = "(?:ال|لل)" + body[2:]
            return re.compile(rf"(?<!\w)[وف]?[بكل]?{body}{suffix}(?!\w)")
        return re.compile(rf"(?<!\w)[وف]?(?:لل|[بكل]?{article}){body}{suffix}(?!\w)")
    return re.compile(rf"(?<!\w){body}(?:'s|s'|es|s|en|e|n)?(?!\w)")


def is_name(term: dict) -> bool:
    return term.get("kind") in ("character", "place")


def term_in(term: str, normalized_text: str, name: bool = False) -> bool:
    """Whole-word match of ``term`` in text already passed through ``normalize``."""
    return bool(term and term.strip()) and bool(_term_pattern(term, name).search(normalized_text))


def whole_word_pattern(text: str) -> re.Pattern:
    """Exact-spelling pattern used to replace a rendering in translated text."""
    if _ARABIC.search(text):
        # Keep an attached و/ف/ب/ك/ل in place: "ويوسف" becomes "و" + the new name.
        return re.compile(rf"(?:(?<!\w)|(?<=\b[وفبكل])){re.escape(text)}(?!\w)")
    return re.compile(rf"(?<!\w){re.escape(text)}(?!\w)")


def tail_words(text: str, limit: int) -> str:
    words = text.split()
    return text if len(words) <= limit else "… " + " ".join(words[-limit:])


def head_words(text: str, limit: int) -> str:
    words = text.split()
    return text if len(words) <= limit else " ".join(words[:limit]) + " …"


@dataclass
class ContextPacket:
    """``book`` is the same for the whole run (cacheable); ``passage`` changes per chunk."""

    book: str = ""
    passage: str = ""
    terms: str = ""


class BookMemory:
    """Builds the context of any passage from the project and the house glossary."""

    def __init__(self, project, house_terms=(), context_words: int = 400):
        self.project = project
        self.context_words = context_words
        self.house_terms = [dict(term) for term in house_terms]
        self.refresh()

    def refresh(self) -> None:
        """Reload terms and summaries (the editor may change them during a run)."""
        self.synopsis = self.project.get("synopsis", "") or ""
        self.style = self.project.get("style", "") or ""
        self.sections = self.project.sections()
        self.terms = self._merge_terms()
        self._section_text: dict[int, str] = {}

    def _merge_terms(self) -> list[dict]:
        """Precedence: editor-approved book term > house glossary > analysis/learned."""
        merged: dict[str, dict] = {}
        for term in self.project.terms():
            merged[normalize(term["source"])] = term
        for term in self.house_terms:
            key = normalize(term.get("source", ""))
            current = merged.get(key)
            if not key or (current and current["locked"]):
                continue
            merged[key] = {
                "kind": current["kind"] if current else "term",
                "source": term["source"], "target": term["target"],
                "gender": current["gender"] if current else "",
                "note": term.get("notes") or (current["note"] if current else ""),
                "origin": "house", "locked": 1,
            }
        # Longest first, so "Abu Yusuf" is listed before "Yusuf".
        return sorted(merged.values(), key=lambda term: -len(term["source"]))

    # ── Selection ───────────────────────────────────────────────────────────
    def terms_in(self, source_text: str) -> list[dict]:
        text = normalize(source_text)
        return [term for term in self.terms if term_in(term["source"], text, is_name(term))]

    def _characters_in_section(self, section: int) -> list[dict]:
        """People present in the chapter: Arabic often says only 'he' or 'she'."""
        if section not in self._section_text:
            self._section_text[section] = normalize(" ".join(u.source for u in self.project.units(section)))
        text = self._section_text[section]
        present = []
        for term in self.terms:
            if term["kind"] == "character":
                hits = len(_term_pattern(term["source"], True).findall(text))
                if hits:
                    present.append((hits, term))
        return [term for _hits, term in sorted(present, key=lambda pair: -pair[0])[:12]]

    @staticmethod
    def _describe(term: dict) -> str:
        details = "; ".join(x for x in (term.get("gender") or "", term.get("note") or "") if x)
        return f"- {term['source']} -> {term['target']}" + (f" ({details})" if details else "")

    def story_so_far(self, section: int) -> str:
        """Earlier chapter summaries, most recent kept when the budget is full."""
        lines, budget = [], STORY_WORDS
        for item in reversed(self.sections[:section]):
            if not item.summary:
                continue
            line = f"- {item.title or 'Opening'}: {item.summary}"
            cost = len(line.split())
            if cost > budget and lines:
                line = f"- {item.title or 'Opening'}: " + re.split(r"(?<=[.!?])\s", item.summary)[0]
                cost = len(line.split())
                if cost > budget:
                    break
            lines.append(line)
            budget -= cost
        return "\n".join(reversed(lines))

    # ── Packets ─────────────────────────────────────────────────────────────
    def book_block(self) -> str:
        parts = []
        if self.style:
            parts.append(f"STYLE GUIDE FOR THIS BOOK\n{self.style}")
        if self.synopsis:
            parts.append("BOOK SYNOPSIS (background only: never reveal or hint at later events in the "
                         f"translation)\n{self.synopsis}")
        return "\n\n".join(parts)

    def packet(self, units: list, with_neighbours: bool = True, for_editor: bool = False) -> ContextPacket:
        """``for_editor`` leaves out the source and this chapter's summary, which a model may copy as the edit."""
        section = units[0].section
        source = " ".join(unit.source for unit in units)
        terms = self.terms_in(source)
        listed = {normalize(term["source"]) for term in terms}
        people = [term for term in self._characters_in_section(section)
                  if normalize(term["source"]) not in listed]

        parts = []
        story = self.story_so_far(section)
        if story:
            parts.append(f"[STORY SO FAR]\n{story}")
        if section < len(self.sections):
            here = self.sections[section]
            if here.summary and not for_editor:
                parts.append(f"[THIS CHAPTER — {here.title or 'Opening'}]\n{here.summary}")
        if people:
            parts.append("[OTHER PEOPLE PRESENT IN THIS CHAPTER — use to resolve he/she/they]\n"
                         + "\n".join(self._describe(term) for term in people))
        edits = self.project.recent_edits(3)
        if edits:
            parts.append("[THE EDITOR'S OWN CORRECTIONS — follow the same preferences]\n" + "\n".join(
                f"- before: {head_words(plain(e['before']), 45)}\n  after: {head_words(plain(e['after']), 45)}"
                for e in edits))
        if with_neighbours:
            parts.extend(self._neighbours(units, for_editor))
        return ContextPacket(
            book=self.book_block(),
            passage="\n\n".join(parts),
            terms="\n".join(self._describe(term) for term in terms) or "None in this passage.",
        )

    def _neighbours(self, units: list, for_editor: bool = False) -> list[str]:
        first, last = units[0].idx, units[-1].idx
        everything = self.project.units()
        before, words = [], 0
        for unit in reversed([u for u in everything if u.idx < first and u.text]):
            before.insert(0, unit)
            words += len(unit.text.split())
            if words >= self.context_words:
                break
        parts = []
        if before:
            source = tail_words(" ".join(plain(u.source) for u in before), self.context_words)
            target = tail_words("\n".join(plain(u.text) for u in before), self.context_words)
            if not for_editor:
                parts.append(f"[PREVIOUS PASSAGE — SOURCE]\n{source}")
            parts.append("[PREVIOUS PASSAGE — APPROVED TRANSLATION. Continue its voice, tense, names and "
                         f"forms of address; do NOT repeat it]\n{target}")
        following = " ".join(plain(u.source) for u in everything if last < u.idx <= last + 6)
        if following and not for_editor:
            parts.append("[NEXT PASSAGE — for understanding only, do NOT translate it]\n"
                         + head_words(following, max(40, self.context_words // 4)))
        return parts


__all__ = ["BookMemory", "ContextPacket", "normalize", "term_in", "is_name", "whole_word_pattern",
           "tail_words", "head_words"]

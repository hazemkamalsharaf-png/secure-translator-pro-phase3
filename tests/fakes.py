"""Fake publishing team used by the engine and UI tests (no network)."""

from __future__ import annotations

import re

from core.agents import OutputTruncatedError

ARABIC = "كلمة"


def translate_marked(text: str) -> str:
    """Numbered paragraphs → the same paragraphs with Arabic words."""
    out = []
    for number, body in re.findall(r"\[\[(\d+)\]\] (.*?)(?=\n\n\[\[|\Z)", text, re.S):
        words = [w if w == "|" else re.sub(r"[A-Za-z']+", ARABIC, w) for w in re.sub(r"</?[ib]>", " ", body).split()]
        out.append(f"[[{number}]] " + " ".join(words))
    return "\n\n".join(out)


class FakeAgent:
    temperature_offset = 0.0
    calls: list = []           # (agent, packet, text)
    max_words = 0              # simulate truncation above this size

    def __init__(self, config_manager, stop_event=None):
        self.stop_event = stop_event

    @classmethod
    def reset(cls):
        FakeAgent.calls = []
        FakeAgent.max_words = 0

    @classmethod
    def count(cls, name):
        return sum(1 for call in FakeAgent.calls if call[0] == name)

    def run_analysis_agent(self, text, title="", known=""):
        self.calls.append(("analysis", None, text))
        return {"summary": f"Summary of {title or 'the opening'}.",
                "characters": [{"source": "Omar", "target": "عمر", "gender": "male"},
                               {"source": "Invented", "target": "مختلق"}],
                "places": [], "terms": []}

    def run_term_audit_agent(self, entries, summaries=""):
        self.calls.append(("audit", None, entries))
        return {"fix": [], "remove": []}

    def run_brief_agent(self, summaries, sample, persona=""):
        self.calls.append(("brief", None, summaries))
        return "A synopsis.", "- plain prose"

    def run_drafting_agent(self, text, packet=None, persona="", note=""):
        self.calls.append(("draft", packet, text))
        if self.max_words and len(text.split()) > self.max_words:
            raise OutputTruncatedError("cut")
        return translate_marked(text)

    def run_review_agent(self, source, draft, packet=None, persona=""):
        self.calls.append(("review", packet, source))
        return draft, []

    def run_literary_edit_agent(self, text, packet=None, persona=""):
        self.calls.append(("edit", packet, text))
        return text

    def run_check_agent(self, source, translation, packet=None):
        self.calls.append(("check", packet, source))
        return []

    def close(self):
        pass

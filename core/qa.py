"""Quality control: paragraph checks, book-wide consistency and the HTML report."""

from __future__ import annotations

import html
import re
from collections import Counter

from core.book import plain
from core.memory import is_name, normalize, term_in

SEVERITY_ORDER = {"major": 0, "minor": 1}
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def issue(severity: str, kind: str, note: str, **extra) -> dict:
    return {"severity": severity, "type": kind, "note": note, **extra}


def numbers(text: str) -> Counter:
    text = plain(text).translate(_DIGITS).replace("٫", ".").replace("٬", ",")
    return Counter(re.sub(r"[.,]", "", n) for n in re.findall(r"\d+(?:[.,]\d+)*", text))


def word_ratio(before: str, after: str) -> float:
    return len(plain(after).split()) / max(1, len(plain(before).split()))


def edit_is_safe(before: str, after: str, targets: list[str]) -> tuple[bool, str]:
    """Guard for edits made without the source: facts must survive the polish."""
    if not plain(after):
        return False, "empty"
    count = len(plain(before).split())
    low, high = (0.4, 2.5) if count < 12 else (0.7, 1.4)
    if not low <= word_ratio(before, after) <= high:
        return False, "length changed"
    if numbers(before) != numbers(after):
        return False, "numbers changed"
    old, new = normalize(before), normalize(after)
    for target in targets:
        if term_in(target, old) and not term_in(target, new):
            return False, f"'{target}' disappeared"
    return True, ""


def paragraph_issues(source: str, text: str, source_lang: str, target_lang: str) -> list[dict]:
    """Cheap checks that need no model."""
    found = []
    missing = numbers(source) - numbers(text)
    if missing:
        found.append(issue("minor", "number", "Number not found as digits (check that it is written out): "
                           + ", ".join(sorted(missing))))
    count = len(plain(source).split())
    if count >= 25:
        ratio = word_ratio(source, text)
        low, high = {("ar", "en"): (0.8, 2.6), ("en", "ar"): (0.4, 1.35)}.get(
            (source_lang, target_lang), (0.55, 1.9))
        if ratio < low:
            found.append(issue("major", "omission", f"Much shorter than expected (word ratio {ratio:.2f})"))
        elif ratio > high:
            found.append(issue("minor", "addition", f"Much longer than expected (word ratio {ratio:.2f})"))
    if target_lang != "ar" and re.search(r"[\u0621-\u064A]{2,}", plain(text)):
        found.append(issue("major", "language", "Arabic text left in the translation"))
    if target_lang == "ar" and source_lang != "ar" and count >= 6:
        leftovers = [w for w in re.findall(r"[A-Za-z]{3,}", plain(text)) if w.lower() in plain(source).lower()]
        if len(leftovers) >= 3:
            found.append(issue("minor", "language", "Untranslated words: " + ", ".join(leftovers[:6])))
    return found


def book_findings(units: list, terms: list[dict]) -> list[str]:
    """Consistency across the whole book."""
    findings = []
    prepared = [(normalize(u.source), normalize(u.text)) for u in units if u.text]
    for term in terms:
        if term["kind"] == "term" and not term.get("locked"):
            continue
        hits = [(target, term_in(term["target"], target)) for source, target in prepared
                if term_in(term["source"], source, is_name(term))]
        good = sum(1 for _target, ok in hits if ok)
        if len(hits) >= 3 and good < 0.6 * len(hits):
            findings.append(f"“{term['source']}” should be “{term['target']}”, but it appears so in only "
                            f"{good} of {len(hits)} paragraphs that mention it.")
    seen: dict[str, str] = {}
    for source, target in prepared:
        if len(target.split()) < 12:
            continue
        if target in seen and seen[target] != source:
            findings.append(f"The same translation is used for two different paragraphs: “{target[:90]}…”")
        seen[target] = source
    return findings


def write_report(project, path: str, findings: list[str]) -> None:
    units = project.units()
    titles = {section.idx: section.title for section in project.sections()}
    flagged = [u for u in units if u.issues]
    flagged.sort(key=lambda u: (min(SEVERITY_ORDER.get(i.get("severity"), 1) for i in u.issues), u.idx))
    counts = project.counts()
    major = sum(1 for u in flagged if any(i.get("severity") == "major" for i in u.issues))
    source_dir = "rtl" if project.get("source_lang") == "ar" else "ltr"
    target_dir = "rtl" if project.get("target_lang") == "ar" else "ltr"
    esc = html.escape

    def suggestion(item) -> str:
        text = item.get("suggestion")
        return f"<br><em>Suggested:</em> <span dir='{target_dir}'>{esc(plain(text))}</span>" if text else ""

    rows = []
    for unit in flagged:
        notes = "".join(
            f"<li class='{esc(str(i.get('severity', 'minor')))}'><b>{esc(str(i.get('type', '')))}</b> "
            f"{esc(str(i.get('note', '')))}{suggestion(i)}</li>"
            for i in unit.issues)
        rows.append(
            f"<section><h3>Paragraph {unit.idx + 1} · {esc(titles.get(unit.section) or 'Opening')}</h3><ul>{notes}</ul>"
            f"<div class='pair'><p dir='{source_dir}'>{esc(plain(unit.source))}</p>"
            f"<p dir='{target_dir}'>{esc(plain(unit.text))}</p></div></section>")
    book = "".join(f"<li>{esc(item)}</li>" for item in findings) or "<li>No book-wide inconsistency found.</li>"
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Quality report: {esc(project.get('name') or '')}</title><style>
body{{font:16px/1.6 Georgia,'Times New Roman',serif;max-width:960px;margin:40px auto;padding:0 20px;color:#1c2430;background:#fff}}
h1{{font-size:26px;margin-bottom:4px}} h3{{font-size:15px;margin:0 0 6px}} section{{border-top:1px solid #d8dde6;padding:18px 0}}
.pair{{display:grid;grid-template-columns:1fr 1fr;gap:24px}} .pair p{{margin:0}} ul{{margin:0 0 10px;padding-inline-start:20px}}
.major b{{color:#b42318}} .minor b{{color:#8a5a00}} @media(max-width:700px){{.pair{{grid-template-columns:1fr}}}}
</style></head><body><h1>Quality report: {esc(project.get('name') or '')}</h1>
<p>{counts['done']} of {counts['total']} paragraphs translated, {counts['edited']} edited by hand,
{len(flagged)} flagged, {major} with an unresolved major issue.</p>
<p>These checks point to places worth reading. They do not replace a human proofreader.</p>
<h2>Whole book</h2><ul>{book}</ul><h2>Paragraphs to review</h2>{''.join(rows) or '<p>None.</p>'}</body></html>"""
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(page)


__all__ = ["issue", "edit_is_safe", "paragraph_issues", "book_findings", "write_report"]

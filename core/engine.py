"""Publishing pipeline: analyse the book → translate and revise → edit → check → export."""

from __future__ import annotations

import filecmp
import os
import shutil
import threading
from dataclasses import dataclass
from datetime import datetime

from core import qa
from core.agents import AgentOrchestrator, OutputTruncatedError, TransportError
from core.book import build_chunks, mark, parse_marked, plain, repair_inline, scene_starts, split_sentences
from core.document import read_document
from core.export import write_docx, write_epub, write_txt
from core.logging_helper import AppLogger
from core.memory import BookMemory, head_words, is_name, normalize, term_in, whole_word_pattern
from core.project import BookProject
from core.text_utils import build_style_sample, strip_markdown, validate_chunk
from data.database import GlossaryManager
from paths import database_path

logger = AppLogger.get_instance()

_MAX_ATTEMPTS = 3            # full passes per chunk (temperature rises on each retry)
_RETRY_TEMP_STEP = 0.15
_AUDIT_BATCH = 25            # names per terminology check
_SAMPLE_MIN_WORDS = 300      # the sample for approval must contain real prose

REVIEW_MEMORY = "memory"     # names and style guide are waiting for approval
REVIEW_SAMPLE = "sample"     # the sample chapter is waiting for approval


@dataclass(frozen=True)
class Sizes:
    """How much text goes into each kind of request, in words."""

    section: int    # chapter slice for analysis, editing and checking
    chunk: int      # translated at once
    edit: int       # edited / checked at once
    context: int    # previous passage shown with every chunk


_SIZES = {"local": Sizes(1500, 450, 900, 250), "cloud": Sizes(3000, 900, 1800, 400)}


def sizes_for(config: dict) -> Sizes:
    base = _SIZES["cloud" if config.get("engine_mode") == "cloud" else "local"]
    chunk = int(config.get("chunk_words") or 0) or base.chunk
    context = int(config.get("context_words") or 0) or base.context
    return Sizes(base.section, chunk, max(base.edit, chunk), context)


def _unique_path(path: str) -> str:
    """Return ``path`` or ``name (2).ext`` / ``name (3).ext`` if it exists."""
    if not os.path.exists(path):
        return path
    base, extension = os.path.splitext(path)
    index = 2
    while os.path.exists(f"{base} ({index}){extension}"):
        index += 1
    return f"{base} ({index}){extension}"


class PassageTranslator:
    """Translates passages of a project with full book memory.

    Shared by the engine and by "Translate again" on the review page.
    """

    def __init__(self, project, agent, memory, persona, stop_event, log=None, status=None):
        self.project = project
        self.agent = agent
        self.memory = memory
        self.persona = persona
        self.stop_event = stop_event
        self.log = log or (lambda message: None)
        self.status = status or (lambda message: None)
        self.source_lang = project.get("source_lang") or "en"
        self.target_lang = project.get("target_lang") or "ar"

    # ── Output checks ───────────────────────────────────────────────────────
    def _align(self, units, raw):
        """Return ``(texts, issues, reason)``; ``texts`` is None when unusable."""
        parts = parse_marked(raw, len(units))
        if parts is None:
            return None, [], "Paragraphs are missing or merged in the output"
        texts, issues = [], []
        for unit, part in zip(units, parts):
            text, problems = repair_inline(unit.source, strip_markdown(part))
            if not plain(text) and plain(unit.source):
                return None, [], "Empty paragraph in the output"
            found = []
            if "footnote" in problems:
                found.append(qa.issue("minor", "footnote", "A note mark was missing and was put at the end"))
            if unit.kind == "row" and text.count("|") != unit.source.count("|"):
                return None, [], "Table cells were merged or split"
            if "formatting" in problems:
                found.append(qa.issue("minor", "formatting", "Italic or bold was lost"))
            texts.append(text)
            issues.append(found)
        source = "\n".join(plain(unit.source) for unit in units)
        ok, reason = validate_chunk(source, "\n".join(map(plain, texts)),
                                    self.source_lang, self.target_lang, aligned="[[" in raw)
        if ok:
            for unit, text in zip(units, texts):
                if unit.words >= 6 and plain(text) == plain(unit.source):
                    return None, [], "A paragraph was returned untranslated"
            return texts, issues, ""
        if len(units) == 1 and "word ratio" in reason:
            # Length is only a hint; for one paragraph the editor decides.
            return texts, [issues[0] + [qa.issue("major", "length", reason)]], reason
        return None, [], reason

    # ── Draft + revision ────────────────────────────────────────────────────
    def translate(self, units, label, note="") -> tuple[list | None, list, str]:
        """Return ``(texts, issues, reason)``. Splits the passage when it keeps failing."""
        packet = self.memory.packet(units)
        source = mark([unit.source for unit in units])
        reason, fallback = "unknown", None
        for attempt in range(_MAX_ATTEMPTS):
            if self.stop_event.is_set():
                return None, [], "stopped"
            self.agent.temperature_offset = _RETRY_TEMP_STEP * attempt
            suffix = f" (retry {attempt})" if attempt else ""
            try:
                self.status(f"{label}: translating{suffix}…")
                draft_raw = self.agent.run_drafting_agent(source, packet, self.persona, note)
                draft, draft_issues, reason = self._align(units, draft_raw)
                if draft is None:
                    self.log(f"{label}: draft rejected ({reason})")
                    continue
                if self.stop_event.is_set():
                    return None, [], "stopped"
                self.status(f"{label}: revising against the source…")
                final, issues, new_terms = draft, draft_issues, []
                try:
                    reviewed_raw, new_terms = self.agent.run_review_agent(source, mark(draft), packet, self.persona)
                    reviewed, review_issues, review_reason = self._align(units, reviewed_raw)
                    if reviewed is not None:
                        final, issues, reason = reviewed, review_issues, review_reason
                    else:
                        self.log(f"{label}: revision rejected ({review_reason}); keeping the draft")
                        issues = [found + [qa.issue("minor", "revision", "Not revised against the source")]
                                  for found in draft_issues]
                except TransportError:
                    raise
                except (OutputTruncatedError, RuntimeError, ValueError) as exc:
                    self.log(f"{label}: revision unusable ({exc}); keeping the draft")
                if reason and attempt + 1 < _MAX_ATTEMPTS:   # suspicious length: try once more
                    fallback = (final, issues)
                    continue
                self._learn(units, final, new_terms)
                return final, issues, ""
            except TransportError:
                raise
            except (OutputTruncatedError, RuntimeError, ValueError) as exc:
                reason = str(exc)
                self.log(f"{label}: {reason}")
            finally:
                self.agent.temperature_offset = 0.0

        if fallback is not None:
            return fallback[0], fallback[1], ""
        if len(units) > 1:
            middle = self._middle(units)
            self.log(f"{label}: continuing in two smaller parts")
            texts, issues = [], []
            for number, half in enumerate((units[:middle], units[middle:]), 1):
                part, found, reason = self.translate(half, f"{label}.{number}", note)
                if part is None:
                    return None, [], reason
                # Store at once so the second half sees the first one as context.
                self.store(half, part, found)
                texts += part
                issues += found
            return texts, issues, ""
        return None, [], reason

    @staticmethod
    def _middle(units) -> int:
        total, running = sum(unit.words for unit in units), 0
        for index, unit in enumerate(units[:-1], 1):
            running += unit.words
            if running >= total / 2:
                return index
        return len(units) - 1

    def _learn(self, units, texts, new_terms) -> None:
        """Remember names met for the first time, if they really occur on both sides."""
        if not new_terms:
            return
        source = normalize(" ".join(unit.source for unit in units))
        target = normalize(" ".join(texts))
        added = [f"{s} → {t}" for s, t in new_terms
                 if term_in(s, source) and term_in(t, target)
                 and self.project.add_term(s, t, "term", origin="learned")]
        if added:
            self.memory.refresh()
            self.log("Remembered: " + ", ".join(added))

    def store(self, units, texts, issues) -> None:
        self.project.save_units([
            (unit.idx, text, found + qa.paragraph_issues(unit.source, text, self.source_lang, self.target_lang))
            for unit, text, found in zip(units, texts, issues)])


class TranslationEngine(threading.Thread):
    """Runs a complete book on a background thread."""

    def __init__(self, input_file, output_dir, archive_dir, config_manager,
                 progress_callback, error_callback, completion_callback=None,
                 cancelled_callback=None, log_callback=None,
                 persona="You are an elite translator.", approve_first=False, review_callback=None):
        super().__init__(daemon=True)
        self.input_file = input_file
        self.output_dir = output_dir
        self.archive_dir = archive_dir
        self.config_manager = config_manager
        self.progress_callback = progress_callback
        self.error_callback = error_callback
        self.completion_callback = completion_callback
        self.cancelled_callback = cancelled_callback
        self.log_callback = log_callback
        self.persona = persona
        self.approve_first = approve_first
        self.review_callback = review_callback   # (stage, project_directory)
        self._stop_event = threading.Event()
        self._step = 0
        self._steps = 1

    # ── Safe callback helpers ───────────────────────────────────────────────
    @staticmethod
    def _call(callback, *values) -> None:
        try:
            if callback:
                callback(*values)
        except Exception:  # noqa: BLE001 - a UI problem must not stop the book
            logger.exception("Engine callback failed")

    def _status(self, status: str) -> None:
        self._call(self.progress_callback, self._step, self._steps, status)

    def _advance(self, status: str) -> None:
        self._step = min(self._steps, self._step + 1)
        self._status(status)

    def _error(self, message: str) -> None:
        self._call(self.error_callback, message)

    def _log(self, message: str) -> None:
        logger.info(message)
        self._call(self.log_callback, message)

    def stop(self) -> None:
        self._stop_event.set()

    # ── Main run ────────────────────────────────────────────────────────────
    def run(self) -> None:
        agent = project = None
        try:
            if self._stop_event.is_set():
                self._call(self.cancelled_callback, "")
                return
            self._status("Reading the source document…")
            try:
                document = read_document(self.input_file)
            except FileNotFoundError:
                self._error("The source file no longer exists.")
                return
            except ValueError as exc:
                self._error(f"Could not read the document: {exc}")
                return
            if not document.text.strip():
                self._error("The source document is empty.")
                return
            self._log(f"Loaded {document.name} ({document.words:,} words, {document.paragraphs:,} paragraphs, "
                      f"encoding: {document.encoding})")

            for warning in document.warnings:
                self._log(f"Warning: {warning}")

            config = self.config_manager.get_config()
            sizes = sizes_for(config)
            out_dir = os.path.abspath(self.output_dir or os.path.dirname(self.input_file))
            os.makedirs(out_dir, exist_ok=True)
            name = os.path.splitext(os.path.basename(self.input_file))[0]
            source_lang = (config.get("source_lang") or "en").strip().lower()
            target_lang = (config.get("target_lang") or "ar").strip().lower()

            project = BookProject.open_for(document, out_dir, name, source_lang, target_lang, sizes.section)
            project.set("persona", self.persona)
            project.set("source_path", os.path.abspath(self.input_file))
            counts = project.counts()
            if counts["done"]:
                self._log(f"Resuming: {counts['done']}/{counts['total']} paragraph(s) already translated")

            agent = AgentOrchestrator(self.config_manager, stop_event=self._stop_event)
            finished = self._produce(project, agent, config, sizes)
            if self._stop_event.is_set():
                self._save_partial(project, out_dir, name)
                return
            if finished:
                self._finish(project, out_dir, name, config)
        except TransportError as exc:
            if self._stop_event.is_set():
                self._save_partial(project, out_dir, name)
            else:
                logger.error(f"Model unavailable: {exc}")
                self._error(f"{exc} Finished work is saved; start the same file again to continue.")
        except Exception as exc:  # noqa: BLE001 - never kill the thread silently
            logger.exception("Engine failed")
            self._error(f"Engine error: {exc}")
        finally:
            if agent is not None:
                agent.close()

    def _produce(self, project, agent, config, sizes) -> bool:
        """Analysis → translation → editing → checking. False = paused or failed."""
        house = GlossaryManager(database_path()).get_all_terms()
        memory = BookMemory(project, house, sizes.context)
        breaks = scene_starts(project.blocks())
        sections = project.sections()
        by_section = {section.idx: project.units(section.idx) for section in sections}
        edit_on, check_on = bool(config.get("literary_edit")), bool(config.get("final_check"))

        chunks = {idx: self._pending_chunks(units, sizes.chunk, breaks) for idx, units in by_section.items()}
        self._steps = max(1, 1 + sum(not s.analysed for s in sections) + sum(len(c) for c in chunks.values())
                          + sum((edit_on and not s.edited) + (check_on and not s.verified) for s in sections))
        self._log(f"{len(sections)} chapter section(s), {sum(len(c) for c in chunks.values())} passage(s) to translate")

        if not self._analyse(project, agent, memory, sections, by_section):
            return False
        if self.approve_first and not project.get("memory_approved"):
            return self._pause(project, REVIEW_MEMORY)

        worker = PassageTranslator(project, agent, memory, self.persona, self._stop_event, self._log, self._status)
        words_done = 0
        for position, section in enumerate(sections):
            label = section.title or f"Part {section.idx + 1}"
            for number, chunk in enumerate(chunks[section.idx], 1):
                if self._stop_event.is_set():
                    return False
                tag = f"{label[:40]} {number}/{len(chunks[section.idx])}"
                texts, issues, reason = worker.translate(chunk, tag)
                if texts is None:
                    if self._stop_event.is_set():
                        return False
                    paragraph = next((u.idx for u in chunk if not project.unit(u.idx).text), chunk[0].idx) + 1
                    self._error(
                        f"Paragraph {paragraph} ({label}) could not be translated: {reason}. Finished work is saved. "
                        "Start the same file again to retry, or type its translation in Book review and continue.")
                    return False
                worker.store(chunk, texts, issues)
                self._advance(f"{tag}: done")
                self._log(f"{tag}: done ({sum(u.words for u in chunk)} words)")
            if edit_on and not section.edited:
                self._edit_section(project, agent, memory, section, sizes)
            if check_on and not section.verified and not self._stop_event.is_set():
                self._check_section(project, agent, memory, section, sizes)
            if self._stop_event.is_set():
                return False
            words_done += sum(u.words for u in by_section[section.idx])
            if (self.approve_first and not project.get("sample_approved") and words_done >= _SAMPLE_MIN_WORDS
                    and position < len(sections) - 1):
                return self._pause(project, REVIEW_SAMPLE)
        return True

    @staticmethod
    def _pending_chunks(units, target, breaks):
        chunks, run = [], []
        for unit in units:
            if unit.text:
                if run:
                    chunks += build_chunks(run, target, breaks)
                    run = []
            else:
                run.append(unit)
        return chunks + (build_chunks(run, target, breaks) if run else [])

    def _pause(self, project, stage) -> bool:
        project.set("waiting", stage)
        self._log("Waiting for your approval in Book review")
        self._call(self.review_callback, stage, project.directory)
        return False

    # ── Stage 1: read the whole book ────────────────────────────────────────
    def _analyse(self, project, agent, memory, sections, by_section) -> bool:
        pending = [section for section in sections if not section.analysed]
        for section in pending:
            if self._stop_event.is_set():
                return False
            label = section.title or f"Part {section.idx + 1}"
            self._status(f"Reading the book: {label}…")
            text = "\n\n".join(plain(unit.source) for unit in by_section[section.idx])
            known = "\n".join(BookMemory._describe(term) for term in memory.terms[:200])
            for attempt in range(2):
                try:
                    data = agent.run_analysis_agent(text, section.title, known)
                except TransportError:
                    raise
                except (OutputTruncatedError, RuntimeError, ValueError) as exc:
                    self._log(f"{label}: analysis attempt {attempt + 1} failed ({exc})")
                    continue
                added = self._record(project, data, text)
                project.update_section(section.idx, summary=data["summary"], analysed=1)
                self._log(f"{label}: read, {added} name(s)/term(s) recorded")
                memory.refresh()
                break
            else:
                # Not marked as analysed: a later run tries again.
                self._log(f"{label}: continuing without a summary")
            self._advance(f"{label}: read")

        if not project.get("terms_audited") and not self._stop_event.is_set():
            self._audit_terms(project, agent, by_section)
        if not project.get("style") and not self._stop_event.is_set():
            self._status("Writing the synopsis and style guide…")
            units = [unit for group in by_section.values() for unit in group]
            sample = build_style_sample("\n".join(plain(unit.source) for unit in units))
            summaries = "\n".join(f"- {s.title or 'Opening'}: {s.summary}" for s in project.sections() if s.summary)
            try:
                synopsis, style = agent.run_brief_agent(summaries, sample, self.persona)
                project.set("synopsis", synopsis)
                project.set("style", style)
                self._log("Synopsis and style guide ready")
            except TransportError:
                raise
            except (OutputTruncatedError, RuntimeError, ValueError) as exc:
                self._log(f"Style guide skipped: {exc}")
        memory.refresh()
        self._advance("Book memory ready")
        return not self._stop_event.is_set()

    def _audit_terms(self, project, agent, by_section) -> None:
        """Check every recorded name against the whole book before it becomes binding."""
        terms = [term for term in project.terms() if not term["locked"]]
        sentences = [(sentence, normalize(sentence)) for units in by_section.values() for unit in units
                     for sentence in split_sentences(plain(unit.source))]
        fixed = removed = 0
        complete = True
        for start in range(0, len(terms), _AUDIT_BATCH):
            batch = terms[start:start + _AUDIT_BATCH]
            self._status(f"Checking names and terms {start + 1}–{start + len(batch)} of {len(terms)}…")
            entries = []
            for term in batch:
                hits = [i for i, (_s, folded) in enumerate(sentences) if term_in(term["source"], folded, is_name(term))]
                # Spread over the book; neighbouring sentences show the meaning.
                chosen = hits if len(hits) <= 4 else [hits[k * (len(hits) - 1) // 3] for k in range(4)]
                quotes = [head_words(" ".join(s for s, _f in sentences[max(0, i - 1):i + 2]), 60) for i in chosen]
                entries.append(f"- {term['source']} -> {term['target']} ({term['kind']}; {term['gender'] or 'unknown'}; "
                               f"{term['note']})\n" + "\n".join(f'    "{quote}"' for quote in quotes))
            summaries = "\n".join(f"- {s.title or 'Opening'}: {s.summary}" for s in project.sections() if s.summary)
            result = self._attempt("Book memory", "terminology check",
                                   lambda: agent.run_term_audit_agent("\n".join(entries), head_words(summaries, 1500)))
            if result is None:
                complete = False
                continue
            known = {normalize(term["source"]): term for term in batch}
            for source in result["remove"]:
                # People and places stay: losing one loses its gender and spelling for the whole book.
                term = known.get(normalize(source))
                if term and term["kind"] == "term":
                    del known[normalize(source)]
                    project.delete_term(term["id"])
                    removed += 1
            for item in result["fix"]:
                term = known.get(normalize(str(item.get("source") or "")))
                if not term:
                    continue
                target = str(item.get("target") or "").strip() or term["target"]
                if target != term["target"] and self._clashes(project, term, target):
                    self._log(f"Kept: {term['source']} → {term['target']} ({target} is already another name)")
                    continue
                kind = item.get("kind") if item.get("kind") in ("character", "place", "term") else term["kind"]
                gender = str(item.get("gender") or "").lower()
                project.audit_term(term["id"], target=target, kind=kind,
                                   gender=gender if gender in ("male", "female", "plural") else "",
                                   note=str(item.get("note") or term["note"]).strip()[:160])
                fixed += 1
                if target != term["target"]:
                    self._log(f"Corrected: {term['source']} → {target} (was {term['target']})")
                    pattern = whole_word_pattern(term["target"])
                    for section in project.sections():
                        summary = pattern.sub(lambda _m: target, section.summary)
                        if summary != section.summary:
                            project.update_section(section.idx, summary=summary)
        if complete:
            project.set("terms_audited", True)
        self._log(f"Names and terms checked against the whole book: {fixed} corrected, {removed} removed")

    @staticmethod
    def _clashes(project, term, target) -> bool:
        """True when a new rendering would give two different names the same word."""
        source, folded = normalize(term["source"]), normalize(target)
        for other in project.terms():
            if other["id"] == term["id"] or not is_name(other) or not other["target"]:
                continue
            if normalize(other["source"]) in source or source in normalize(other["source"]):
                continue   # "Omar" inside "Omar Salem": the same name, sharing a word is right
            if term_in(other["target"], folded, True) or term_in(target, normalize(other["target"]), True):
                return True
        return False

    @staticmethod
    def _record(project, data, text) -> int:
        """Store analysed names, dropping any the model invented."""
        normalized = normalize(text)
        added = 0
        for key, kind in (("characters", "character"), ("places", "place"), ("terms", "term")):
            for item in data[key]:
                source, target = str(item.get("source") or "").strip(), str(item.get("target") or "").strip()
                if not source or not target or len(source.split()) > 8 or not term_in(source, normalized):
                    continue
                gender = str(item.get("gender") or "").strip().lower()
                added += project.add_term(source, target, kind, gender if gender in ("male", "female", "plural") else "",
                                          str(item.get("note") or "").strip()[:160])
        return added

    # ── Stage 3: literary edit ──────────────────────────────────────────────
    def _edit_section(self, project, agent, memory, section, sizes) -> None:
        label = section.title or f"Part {section.idx + 1}"
        memory.refresh()
        changed = rejected = 0
        complete = True
        for group in self._windows(project.units(section.idx), sizes.edit):
            if self._stop_event.is_set():
                return
            self._status(f"{label}: literary edit…")
            parts = self._attempt(label, "literary edit", lambda: self._numbered(agent.run_literary_edit_agent(
                mark([unit.text for unit in group]), memory.packet(group, for_editor=True), self.persona), len(group)))
            if parts is None:
                complete = False
                continue
            targets = [term["target"] for term in memory.terms_in(" ".join(unit.source for unit in group))]
            updates = []
            for unit, part in zip(group, parts):
                text, _problems = repair_inline(unit.text, strip_markdown(part))
                if unit.status == "edited" or text == unit.text:
                    continue
                safe, _reason = qa.edit_is_safe(unit.text, text, targets)
                safe = safe and text.count("|") == unit.text.count("|")
                if not safe:
                    rejected += 1
                    continue
                updates.append((unit.idx, text, unit.issues))
                changed += 1
            project.save_units(updates)
        if complete:
            project.update_section(section.idx, edited=1)
        self._log(f"{label}: literary edit improved {changed} paragraph(s)"
                  + (f", rejected {rejected} risky change(s)" if rejected else "")
                  + ("" if complete else "; part of the chapter was left as translated"))
        self._advance(f"{label}: edited")

    # ── Stage 4: final check against the source ─────────────────────────────
    def _check_section(self, project, agent, memory, section, sizes) -> None:
        label = section.title or f"Part {section.idx + 1}"
        source_lang, target_lang = project.get("source_lang"), project.get("target_lang")
        suggested = flagged = 0
        complete = True
        for group in self._windows(project.units(section.idx), sizes.edit):
            if self._stop_event.is_set():
                return
            self._status(f"{label}: final check…")
            found = self._attempt(label, "final check", lambda: agent.run_check_agent(
                mark([unit.source for unit in group]), mark([unit.text for unit in group]), memory.packet(group, False)))
            if found is None:
                complete = False
                continue
            # A chapter that was only partly checked is checked again: replace, never repeat.
            for unit in map(project.unit, [unit.idx for unit in group]):
                kept = [entry for entry in unit.issues if entry.get("origin") != "check"]
                if len(kept) != len(unit.issues):
                    project.set_issues(unit.idx, kept)
            for item in found:
                try:
                    unit = project.unit(group[int(item.get("p")) - 1].idx) if int(item.get("p")) > 0 else None
                except (TypeError, ValueError, IndexError):
                    continue
                note = str(item.get("note") or "").strip()
                if unit is None or unit.status == "edited" or not note:
                    continue
                severity = "major" if str(item.get("severity")).lower() == "major" else "minor"
                entry = qa.issue(severity, str(item.get("type") or "meaning")[:20], note[:400],
                                 origin="check")
                fix = str(item.get("fix") or "").strip()
                if fix:
                    fix, _problems = repair_inline(unit.source, strip_markdown(fix.split("]]", 1)[-1]
                                                                              if fix.startswith("[[") else fix))
                    ok, _reason = validate_chunk(plain(unit.source), plain(fix), source_lang, target_lang, aligned=True)
                    # Only offered: a checker can misread a correct sentence and reverse it.
                    if ok and fix != unit.text and 0.6 <= qa.word_ratio(unit.text, fix) <= 1.8:
                        entry["suggestion"] = fix
                        suggested += 1
                project.save_units([(unit.idx, unit.text, unit.issues + [entry])])
                flagged += 1
        if complete:
            project.update_section(section.idx, verified=1)
        self._log(f"{label}: final check reported {flagged} issue(s), {suggested} with a suggested correction"
                  + ("" if complete else "; part of the chapter could not be checked"))
        self._advance(f"{label}: checked")

    def _attempt(self, label, stage, action):
        """Optional stages retry once and then give way; the translation is already safe."""
        for attempt in range(2):
            try:
                return action()
            except TransportError:
                raise
            except (OutputTruncatedError, RuntimeError, ValueError) as exc:
                self._log(f"{label}: {stage} attempt {attempt + 1} failed ({exc})")
        return None

    @staticmethod
    def _numbered(raw, count) -> list[str]:
        parts = parse_marked(raw, count) if count == 1 or "[[" in raw else None
        if parts is None:
            raise ValueError("paragraphs were merged or lost their numbers")
        return parts

    @staticmethod
    def _windows(units, target):
        return build_chunks([unit for unit in units if unit.text], target)

    # ── Output ──────────────────────────────────────────────────────────────
    def _save_partial(self, project, out_dir, name) -> None:
        path = ""
        if project is not None and project.counts()["done"]:
            path = os.path.join(out_dir, f"{name}_PARTIAL.docx")
            write_docx(project, path)
            self._log(f"Partial document saved: {os.path.basename(path)}")
        self._call(self.cancelled_callback, path)

    def _finish(self, project, out_dir, name, config) -> None:
        self._status("Writing the book…")
        output_path = export_project(project, out_dir, config, self._log)
        project.set("complete", True)
        project.set("waiting", "")

        partial = os.path.join(out_dir, f"{name}_PARTIAL.docx")
        try:
            if os.path.exists(partial):
                os.remove(partial)
        except OSError:
            pass
        if self.archive_dir:
            self._archive_source(name)
        self._step = self._steps
        self._log(f"Translation finished: {os.path.basename(output_path)}")
        self._status(f"Complete — saved as {os.path.basename(output_path)}")
        self._call(self.completion_callback, output_path)

    def _archive_source(self, name) -> None:
        try:
            # A copy: the user's own file stays where it is.
            os.makedirs(self.archive_dir, exist_ok=True)
            destination = os.path.join(self.archive_dir, os.path.basename(self.input_file))
            if os.path.exists(destination):
                if filecmp.cmp(self.input_file, destination, shallow=False):
                    return
                extension = os.path.splitext(self.input_file)[1] or ".txt"
                destination = os.path.join(self.archive_dir, f"{name}_{datetime.now():%Y%m%d_%H%M%S}{extension}")
            shutil.copy2(self.input_file, destination)
            self._log(f"Source copied to the archive: {destination}")
        except OSError as exc:
            self._log(f"Could not archive the source file: {exc}")


def export_project(project, out_dir, config, log=lambda message: None) -> str:
    """Write every output format and the quality report; returns the Word path."""
    name = project.get("name") or "book"
    output_path = _unique_path(os.path.join(out_dir, f"{name}_translated.docx"))
    base = os.path.splitext(output_path)[0]
    write_docx(project, output_path)
    if config.get("export_epub"):
        write_epub(project, base + ".epub")
        log(f"EPUB saved: {os.path.basename(base)}.epub")
    if config.get("save_txt_copy"):
        write_txt(project, base + ".txt")
        log(f"Plain-text copy saved: {os.path.basename(base)}.txt")
    findings = qa.book_findings(project.units(), project.terms())
    report = os.path.join(project.directory, "quality_report.html")
    qa.write_report(project, report, findings)
    counts = project.counts()
    log(f"Quality report: {counts['flagged']} paragraph(s) to review, {len(findings)} book-wide finding(s)")
    return output_path


def retranslate_unit(project, idx, config_manager, note="", stop_event=None) -> str:
    """Translate one paragraph again with full context; returns the new text (not saved)."""
    unit = project.unit(idx)
    if unit is None:
        raise ValueError("The paragraph no longer exists.")
    stop_event = stop_event or threading.Event()
    agent = AgentOrchestrator(config_manager, stop_event=stop_event)
    # The project's direction wins over whatever is selected in Settings now.
    agent.languages = (project.get("source_lang"), project.get("target_lang"))
    try:
        memory = BookMemory(project, GlossaryManager(database_path()).get_all_terms(),
                            sizes_for(config_manager.get_config()).context)
        worker = PassageTranslator(project, agent, memory, project.get("persona") or "", stop_event)
        texts, _issues, reason = worker.translate([unit], f"Paragraph {idx + 1}", note)
    finally:
        agent.close()
    if texts is None:
        raise RuntimeError(reason)
    return texts[0]


__all__ = ["TranslationEngine", "export_project", "retranslate_unit", "REVIEW_MEMORY", "REVIEW_SAMPLE"]

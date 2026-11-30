"""Translation engine: document parsing, chunking, retries and Word output."""

from __future__ import annotations

import os
import re
import shutil
import threading
from datetime import datetime

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.shared import Pt

from core.agents import AgentOrchestrator, OutputTruncatedError
from core.document import read_document
from core.logging_helper import AppLogger
from core.text_utils import (
    append_progress,
    build_style_sample,
    chunk_hash,
    load_progress,
    validate_chunk,
)
from data.database import GlossaryManager
from paths import database_path

logger = AppLogger.get_instance()

# ── Run constants ───────────────────────────────────────────────────────────
_MAX_ATTEMPTS = 3            # full passes per chunk (temperature rises on each retry)
_RETRY_TEMP_STEP = 0.15      # temperature added per retry
_MAX_SPLIT_DEPTH = 3         # a failing chunk is split in half up to this many times
_WORDS_PER_CHUNK = 400


def _apply_rtl_to_paragraph(paragraph) -> None:
    """Configure a python-docx paragraph for Right-to-Left (Arabic) display."""
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_pr = paragraph._p.get_or_add_pPr()
    if p_pr.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}bidi") is None:
        p_pr.append(OxmlElement("w:bidi"))


def _filter_glossary_for_chunk(glossary_manager, all_terms, chunk_text: str) -> str:
    """Inject only glossary terms that actually occur in this chunk."""
    if not all_terms:
        return ""
    chunk_lower = chunk_text.lower()
    matched = [term for term in all_terms if term.get("source") and term["source"].lower() in chunk_lower]
    if not matched:
        return ""
    return glossary_manager.format_for_prompt(matched)


def _tail_context(text: str) -> str:
    """Last two sentences of a translated chunk, used for continuity."""
    sentences = re.split(r"(?<=[.!?؟؛])\s+", text)
    return " ".join(sentences[-2:]) if len(sentences) > 1 else text[-300:]


def _unique_path(path: str) -> str:
    """Return ``path`` or ``name (2).ext`` / ``name (3).ext`` if it exists."""
    if not os.path.exists(path):
        return path
    base, extension = os.path.splitext(path)
    index = 2
    while os.path.exists(f"{base} ({index}){extension}"):
        index += 1
    return f"{base} ({index}){extension}"


class TranslationEngine(threading.Thread):
    """Runs a complete document translation on a background thread."""

    def __init__(self, input_file, output_dir, archive_dir, config_manager,
                 progress_callback, error_callback, completion_callback=None,
                 cancelled_callback=None, log_callback=None,
                 persona="You are an elite translator."):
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
        self._stop_event = threading.Event()
        self.persona = persona

    # ── Safe callback helpers ───────────────────────────────────────────────
    def _progress(self, current, total, status="") -> None:
        try:
            if self.progress_callback:
                self.progress_callback(current, total, status)
        except Exception:
            pass

    def _error(self, message: str) -> None:
        try:
            if self.error_callback:
                self.error_callback(message)
        except Exception:
            pass

    def _log(self, message: str) -> None:
        logger.info(message)
        try:
            if self.log_callback:
                self.log_callback(message)
        except Exception:
            pass

    # ── Chunking ────────────────────────────────────────────────────────────
    def _split_long_paragraph(self, paragraph_text: str, words_per_chunk: int = _WORDS_PER_CHUNK):
        """Split one oversized paragraph at sentence boundaries."""
        words = paragraph_text.split()
        if not words:
            return []
        chunks = []
        current_words: list[str] = []
        for word in words:
            current_words.append(word)
            if len(current_words) >= words_per_chunk:
                split_at = -1
                for index in range(len(current_words) - 1, -1, -1):
                    if re.search(r"[.!?؟؛…]", current_words[index]):
                        split_at = index + 1
                        break
                if split_at != -1:
                    chunks.append(" ".join(current_words[:split_at]))
                    current_words = current_words[split_at:]
                else:
                    chunks.append(" ".join(current_words))
                    current_words = []
        if current_words:
            chunks.append(" ".join(current_words))
        return chunks

    def _split_into_word_chunks(self, text: str, words_per_chunk: int = _WORDS_PER_CHUNK):
        """Split text into word-bounded chunks while preserving paragraph breaks."""
        if not text or not text.strip():
            return []

        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        paragraphs = [p.strip() for p in re.split(r"\n+", normalized) if p.strip()]
        if not paragraphs:
            return []

        chunks = []
        current_paragraphs: list[str] = []
        current_word_count = 0

        for paragraph in paragraphs:
            paragraph_words = len(paragraph.split())
            if paragraph_words >= words_per_chunk:
                if current_paragraphs:
                    chunks.append("\n\n".join(current_paragraphs))
                    current_paragraphs, current_word_count = [], 0
                chunks.extend(self._split_long_paragraph(paragraph, words_per_chunk))
                continue

            if current_word_count + paragraph_words > words_per_chunk and current_paragraphs:
                chunks.append("\n\n".join(current_paragraphs))
                current_paragraphs = [paragraph]
                current_word_count = paragraph_words
            else:
                current_paragraphs.append(paragraph)
                current_word_count += paragraph_words

        if current_paragraphs:
            chunks.append("\n\n".join(current_paragraphs))
        return chunks

    def _split_in_half(self, chunk: str):
        """Split a chunk at a paragraph boundary, else a sentence boundary."""
        paragraphs = [p for p in chunk.split("\n\n") if p.strip()]
        if len(paragraphs) >= 2:
            total = sum(len(p.split()) for p in paragraphs)
            accumulated = 0
            for index, paragraph in enumerate(paragraphs[:-1]):
                accumulated += len(paragraph.split())
                if accumulated >= total / 2:
                    return ["\n\n".join(paragraphs[:index + 1]), "\n\n".join(paragraphs[index + 1:])]
            return ["\n\n".join(paragraphs[:-1]), paragraphs[-1]]
        words = chunk.split()
        if len(words) < 40:
            return None
        parts = self._split_long_paragraph(chunk, words_per_chunk=max(20, len(words) // 2))
        return parts if len(parts) >= 2 else None

    # ── Chunk translation with retry → split fallback ───────────────────────
    def _dump_debug(self, out_dir, base_name, label, attempt, text, debug_files) -> None:
        if not text:
            return
        try:
            path = os.path.join(out_dir, f"{base_name}.debug.chunk{label}.attempt{attempt}.txt")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)
            debug_files.append(path)
        except OSError:
            pass

    def _translate_chunk(self, agent, chunk, label, total_chunks, progress_idx, prev_context,
                         glossary_manager, all_terms, tone_info, target_lang,
                         out_dir, base_name, debug_files, depth=0):
        """Translate one chunk → ``(text, "")`` or ``(None, reason)``."""
        glossary_rules = _filter_glossary_for_chunk(glossary_manager, all_terms, chunk)
        reason = "unknown"

        for attempt in range(_MAX_ATTEMPTS):
            if self._stop_event.is_set():
                return None, "stopped"
            agent.temperature_offset = _RETRY_TEMP_STEP * attempt
            suffix = f" (retry {attempt})" if attempt > 0 else ""
            prefix = f"Chunk {label}/{total_chunks}"
            try:
                self._progress(progress_idx, total_chunks, f"{prefix}: drafting{suffix}…")
                draft = agent.run_drafting_agent(chunk, prev_context, glossary_rules, tone_info, self.persona)
                if self._stop_event.is_set():
                    return None, "stopped"

                self._progress(progress_idx, total_chunks, f"{prefix}: critique & verification{suffix}…")
                criticized = agent.run_critic_agent(
                    draft, source_text=chunk, glossary_rules=glossary_rules, tone_info=tone_info)
                if self._stop_event.is_set():
                    return None, "stopped"

                self._progress(progress_idx, total_chunks, f"{prefix}: voice & idiom polish{suffix}…")
                final = agent.run_cultural_expert_agent(
                    criticized, source_text=chunk, glossary_rules=glossary_rules, tone_info=tone_info)
            except OutputTruncatedError as exc:
                reason = f"Output truncated: {exc}"
                logger.warning(f"Chunk {label} attempt {attempt + 1}: {reason}")
                self._log(f"Chunk {label}: output truncated, retrying")
                self._dump_debug(out_dir, base_name, label, attempt + 1,
                                 getattr(exc, "partial", ""), debug_files)
                continue
            except RuntimeError as exc:
                reason = str(exc)
                logger.warning(f"Chunk {label} attempt {attempt + 1}: {reason}")
                self._log(f"Chunk {label}: {reason}")
                continue

            ok, reason = self._validate_chunk(chunk, final, target_lang)
            if ok:
                agent.temperature_offset = 0.0
                return final, ""

            # Stage-level recovery: an earlier stage may be valid even if the last one is not.
            for name, candidate in (("critic", criticized), ("draft", draft)):
                if self._validate_chunk(chunk, candidate, target_lang)[0]:
                    self._log(f"Chunk {label}: recovered a valid result from the {name} stage")
                    agent.temperature_offset = 0.0
                    return candidate, ""
            logger.warning(f"Chunk {label} failed validation on attempt {attempt + 1}: {reason}")
            self._log(f"Chunk {label}: validation failed ({reason})")
            self._dump_debug(out_dir, base_name, label, attempt + 1, final, debug_files)

        agent.temperature_offset = 0.0

        if depth < _MAX_SPLIT_DEPTH:
            halves = self._split_in_half(chunk)
            if halves:
                self._log(f"Chunk {label}: splitting into {len(halves)} smaller parts after failure")
                self._progress(
                    progress_idx, total_chunks,
                    f"Chunk {label}/{total_chunks}: failed ({reason[:70]}) — retrying in smaller parts")
                texts = []
                context = prev_context
                for number, half in enumerate(halves, 1):
                    text, sub_reason = self._translate_chunk(
                        agent, half, f"{label}.{number}", total_chunks, progress_idx, context,
                        glossary_manager, all_terms, tone_info, target_lang,
                        out_dir, base_name, debug_files, depth + 1)
                    if text is None:
                        return None, sub_reason
                    texts.append(text)
                    context = _tail_context(text)
                return "\n\n".join(texts), ""
        return None, reason

    # ── Output ──────────────────────────────────────────────────────────────
    @staticmethod
    def _write_docx(parts, output_path, is_rtl, title=None) -> None:
        """Write translated parts to a Word document (paragraphs preserved)."""
        document = Document()
        style = document.styles["Normal"]
        style.font.name = "IBM Plex Sans Arabic" if is_rtl else "Calibri"
        style.font.size = Pt(12)

        for part in parts:
            for line in part.splitlines():
                cleaned = line.strip()
                if not cleaned:
                    continue
                paragraph = document.add_paragraph(cleaned)
                if cleaned == "* * *":
                    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                elif is_rtl:
                    _apply_rtl_to_paragraph(paragraph)

        try:
            if title:
                document.core_properties.title = title
            document.core_properties.comments = "Translated with Secure Translator Pro"
        except Exception:
            pass
        document.save(output_path)

    @staticmethod
    def _write_txt(parts, output_path) -> None:
        with open(output_path, "w", encoding="utf-8") as handle:
            handle.write("\n\n".join(part.strip() for part in parts if part and part.strip()))

    # ── Main run ────────────────────────────────────────────────────────────
    def run(self) -> None:
        agent_orchestrator = None
        progress_path = None
        try:
            glossary_manager = GlossaryManager(database_path())
            all_terms = glossary_manager.get_all_terms()

            for directory in (self.output_dir, self.archive_dir):
                if directory:
                    os.makedirs(directory, exist_ok=True)

            # ── Read the source (TXT or DOCX) ───────────────────────────────
            self._progress(0, 1, "Reading the source document…")
            try:
                document = read_document(self.input_file)
            except FileNotFoundError:
                self._error("The source file no longer exists.")
                return
            except ValueError as exc:
                self._error(f"Could not read the document: {exc}")
                return

            content = document.text
            self._log(
                f"Loaded {document.name} ({document.words:,} words, {document.paragraphs:,} paragraphs, "
                f"encoding: {document.encoding})"
            )

            chunks = self._split_into_word_chunks(content)
            total_chunks = len(chunks)
            if total_chunks == 0:
                self._error("The source document is empty.")
                return

            self._log(f"Split into {total_chunks} chunk(s)")
            self._progress(0, total_chunks, "Preparing the translation engine…")
            agent_orchestrator = AgentOrchestrator(self.config_manager, stop_event=self._stop_event)
            source_lang = (self.config_manager.get("source_lang") or "en").strip().lower()
            target_lang = (self.config_manager.get("target_lang") or "ar").strip().lower()
            is_rtl = target_lang == "ar"

            # ── Output / progress locations ────────────────────────────────
            target_out_dir = self.output_dir if self.output_dir else os.path.dirname(self.input_file)
            os.makedirs(target_out_dir, exist_ok=True)
            base_name = os.path.splitext(os.path.basename(self.input_file))[0]
            output_path = _unique_path(os.path.abspath(os.path.join(target_out_dir, f"{base_name}_translated.docx")))
            partial_path = os.path.abspath(os.path.join(target_out_dir, f"{base_name}_PARTIAL.docx"))
            progress_path = os.path.join(target_out_dir, f"{base_name}.progress.jsonl")

            done = load_progress(progress_path)
            resumed = sum(
                1 for index, chunk in enumerate(chunks)
                if done.get(index, {}).get("validated") and done[index].get("hash") == chunk_hash(chunk)
            )
            if resumed:
                self._log(f"Resuming: {resumed}/{total_chunks} chunk(s) already translated")
                self._progress(resumed, total_chunks, f"Resuming from chunk {resumed + 1}…")

            # ── Stage 0: Style & Voice Profiler (once per document) ────────
            tone_info = {"instruction": ""}
            if not self._stop_event.is_set():
                style_sample = build_style_sample(content)
                saved_style = done.get(-1)
                if saved_style and saved_style.get("hash") == chunk_hash(style_sample):
                    tone_info = {"instruction": saved_style["text"]}
                    self._log("Reusing the saved style blueprint")
                else:
                    try:
                        self._progress(0, total_chunks, "Analysing document style & narrative voice…")
                        self._log("Analysing document style & narrative voice…")
                        blueprint = agent_orchestrator.run_style_profiler_agent(style_sample, self.persona)
                        tone_info = {"instruction": blueprint}
                        append_progress(progress_path, -1, style_sample, blueprint, True)
                        self._log("Style blueprint ready")
                    except Exception as style_error:  # noqa: BLE001 - profiling is optional
                        logger.warning(f"Style profiler skipped: {style_error}")
                        self._log("Style profiler skipped; continuing with the persona only")

            translated_parts: list[str] = []
            previous_context = ""
            debug_files: list[str] = []
            ok_count = 0
            failure = None
            current_index = 0

            for index, chunk in enumerate(chunks):
                if self._stop_event.is_set():
                    break
                current_index = index + 1

                record = done.get(index)
                if record and record.get("validated") and record.get("hash") == chunk_hash(chunk):
                    translated_parts.append(record["text"])
                    previous_context = _tail_context(record["text"])
                    ok_count += 1
                    self._progress(current_index, total_chunks,
                                   f"Chunk {current_index}/{total_chunks}: reused from an earlier run")
                    continue

                self._log(f"Chunk {current_index}/{total_chunks}: translating ({len(chunk.split())} words)")
                text, reason = self._translate_chunk(
                    agent_orchestrator, chunk, str(current_index), total_chunks, current_index,
                    previous_context, glossary_manager, all_terms, tone_info, target_lang,
                    target_out_dir, base_name, debug_files)

                if text is not None:
                    ok_count += 1
                    translated_parts.append(text)
                    append_progress(progress_path, index, chunk, text, True)
                    previous_context = _tail_context(text)
                    self._progress(current_index, total_chunks,
                                   f"Chunk {current_index}/{total_chunks} complete")
                    self._log(f"Chunk {current_index}/{total_chunks} complete ({len(text):,} chars)")
                    continue

                if self._stop_event.is_set():
                    break

                # Never silently skip a chunk: stop and let the user resume.
                failure = (current_index, reason)
                logger.error(f"Chunk {current_index} could not be translated: {reason}")
                break

            # ── Stopped or failed: keep what we have ────────────────────────
            if self._stop_event.is_set() or failure:
                saved_partial = False
                if ok_count > 0:
                    self._write_docx(translated_parts, partial_path, is_rtl, title=base_name)
                    saved_partial = True
                    self._log(f"Partial document saved: {os.path.basename(partial_path)}")
                if failure:
                    note = (
                        f" Chunk {failure[0]} failed after {_MAX_ATTEMPTS} attempts and splitting. "
                        f"Reason: {failure[1]}."
                    )
                    if saved_partial:
                        note += (
                            f" Partial output saved as {os.path.basename(partial_path)}; "
                            "run the same file again to continue."
                        )
                    self._error(note.strip())
                else:
                    if self.cancelled_callback:
                        try:
                            self.cancelled_callback(partial_path if saved_partial else "")
                        except Exception:
                            pass
                return

            # ── Finished ───────────────────────────────────────────────────
            self._write_docx(translated_parts, output_path, is_rtl, title=base_name)
            text_copy = ""
            if self.config_manager.get("save_txt_copy"):
                text_copy = _unique_path(os.path.splitext(output_path)[0] + ".txt")
                self._write_txt(translated_parts, text_copy)

            for leftover in [partial_path] + debug_files:
                try:
                    if os.path.exists(leftover):
                        os.remove(leftover)
                except OSError:
                    pass

            if self.archive_dir:
                try:
                    archive_dest = os.path.join(self.archive_dir, os.path.basename(self.input_file))
                    if os.path.exists(archive_dest):
                        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                        extension = os.path.splitext(self.input_file)[1] or ".txt"
                        archive_dest = os.path.join(self.archive_dir, f"{base_name}_{stamp}{extension}")
                    shutil.move(self.input_file, archive_dest)
                    self._log(f"Source archived: {archive_dest}")
                except OSError as exc:
                    self._log(f"Could not archive the source file: {exc}")

            try:
                os.remove(progress_path)
            except OSError:
                pass

            self._log(f"Translation finished: {os.path.basename(output_path)}")
            if text_copy:
                self._log(f"Plain-text copy saved: {os.path.basename(text_copy)}")
            self._progress(total_chunks, total_chunks,
                           f"Complete — saved as {os.path.basename(output_path)}")
            if self.completion_callback:
                try:
                    self.completion_callback(output_path)
                except Exception:
                    pass

        except Exception as exc:  # noqa: BLE001 - never kill the thread silently
            logger.exception("Engine failed")
            self._error(f"Engine error: {exc}")
        finally:
            if agent_orchestrator is not None:
                agent_orchestrator.close()

    def stop(self) -> None:
        self._stop_event.set()

    # ── Chunk validation ────────────────────────────────────────────────────
    def _validate_chunk(self, original_chunk, translated, target_lang=None):
        """Return ``(is_valid, reason)`` — direction-aware."""
        source_lang = (self.config_manager.get("source_lang") or "en").strip().lower()
        target = (target_lang or self.config_manager.get("target_lang") or "ar").strip().lower()
        return validate_chunk(original_chunk, translated, source_lang, target)


__all__ = ["TranslationEngine"]

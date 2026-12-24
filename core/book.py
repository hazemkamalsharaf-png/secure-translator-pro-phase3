"""Book structure: blocks, translation units, sections and chunks.

- Block   : one paragraph / heading / table row / image / scene break of the source.
- Unit    : the smallest translatable piece (a block, or part of a very long one).
- Section : a chapter, or a slice of a long chapter. Summaries, editing and
            verification work per section.
- Chunk   : consecutive units sent to the model together.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

MAX_UNIT_WORDS = 350          # longer paragraphs are cut at sentence boundaries
TRANSLATABLE = {"paragraph", "heading", "row", "footnote"}


@dataclass
class Block:
    kind: str                  # paragraph | heading | row | footnote | break | image
    text: str = ""             # may contain <i>/<b> tags and {{fnN}} note markers
    level: int = 0             # heading level
    style: str = ""            # Word list / quote style name
    align: str = ""            # "" | center | right
    data: dict = field(default_factory=dict)  # table id, note id, image name...


@dataclass
class Unit:
    block: int
    part: int
    kind: str
    source: str
    section: int = 0

    @property
    def words(self) -> int:
        return len(self.source.split())


def text_hash(text: str) -> str:
    return hashlib.sha1((text or "").encode("utf-8")).hexdigest()[:16]


# ── Headings and scene breaks ───────────────────────────────────────────────
_ORDINAL_AR = (
    r"(?:ال)?(?:أول|اول|أولى|اولى|ثاني|ثانية|ثالث|ثالثة|رابع|رابعة|خامس|خامسة|سادس|سادسة|سابع|سابعة|"
    r"ثامن|ثامنة|تاسع|تاسعة|عاشر|عاشرة|حادي|حادية|أخير|اخير|أخيرة|اخيرة|عشرون|ثلاثون)"
)
_HEADING = re.compile(
    r"^(?:"
    r"(?:chapter|part|book|section|volume|chapitre|partie|livre|kapitel|teil|buch|cap[ií]tulo|parte|libro)"
    r"\s+(?:[\divxlc]+\b|the\s+\w+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|"
    r"first|second|third|un|une|premier|première|deux|eins|zwei|drei|uno|dos|tres|primer[oa]?)\b.*"
    r"|(?:prologue|epilogue|preface|foreword|introduction|afterword|acknowledge?ments|dedication|"
    r"pr[oó]logo|ep[ií]logo|épilogue|prolog|epilog|vorwort|nachwort)\s*(?:[:.\-–—].*)?"
    r"|(?:ال)?(?:فصل|باب|جزء|قسم|كتاب|مشهد)\s+(?:[\d٠-٩]+|" + _ORDINAL_AR + r")\b.*"
    r"|(?:ال)?(?:مقدمة|مقدّمة|تمهيد|خاتمة|إهداء|اهداء|استهلال|توطئة|تقديم)\s*(?:[:.\-–—].*)?"
    r")$",
    re.I,
)
_BARE_NUMBER = re.compile(r"^(?:[\d٠-٩]{1,3}|[IVXLC]{1,7})[.)]?$")
_SCENE_BREAK = re.compile(r"^\s*(?:[*_\-=~#•⁂]\s*){3,}$|^\s*⁂\s*$")
_SENTENCE_END = (".", "!", "?", "؟", "،", "؛", ",", ";", "…", "\"", "”", "»")


def is_scene_break(text: str) -> bool:
    return bool(_SCENE_BREAK.match(text or ""))


def looks_like_heading(text: str) -> bool:
    """True for a stand-alone chapter line such as 'Chapter 3' or 'الفصل الأول: العودة'."""
    text = re.sub(r"</?[ib]>", "", text or "").strip()
    if not text or len(text.split()) > 12 or len(text) > 90:
        return False
    if _BARE_NUMBER.match(text):
        return True
    return bool(_HEADING.match(text)) and (len(text.split()) <= 3 or not text.endswith(_SENTENCE_END))


# ── Sentence splitting ──────────────────────────────────────────────────────
_ABBREVIATIONS = {
    "mr", "mrs", "ms", "dr", "prof", "st", "sr", "jr", "vs", "etc", "no", "vol", "ch", "fig", "gen",
    "col", "capt", "lt", "sgt", "rev", "hon", "e.g", "i.e", "a.m", "p.m", "m", "mme", "mlle", "hr",
    "fr", "z.b", "d.h", "u.a", "usw", "bzw", "sra", "srta", "ud", "uds", "د", "أ", "م", "ص", "ج", "ت", "هـ",
}
_BOUNDARY = re.compile(r"[.!?؟؛…]+[\"'”’»)\]]*(?:</[ib]>)*(?:\{\{fn\w+\}\})*\s+")


def split_sentences(text: str) -> list[str]:
    """Split on sentence ends, ignoring abbreviations, initials and decimals."""
    sentences, start = [], 0
    for match in _BOUNDARY.finditer(text):
        if match.group().lstrip().startswith(".") and not match.group().startswith(".."):
            before = text[start:match.start()].split()
            last = re.sub(r"^[^\w]+", "", before[-1]).lower() if before else ""
            last = re.sub(r"<[^>]*>", "", last)
            if last in _ABBREVIATIONS or (len(last) == 1 and last.isalpha()):
                continue
        sentences.append(text[start:match.end()].strip())
        start = match.end()
    tail = text[start:].strip()
    if tail:
        sentences.append(tail)
    return sentences


def _balance_tags(parts: list[str]) -> list[str]:
    """Close a tag left open at the end of a part and reopen it in the next one."""
    result, carry = [], ""
    for part in parts:
        part = carry + part
        open_tags: list[str] = []
        for closing, name in re.findall(r"<(/?)([ib])>", part):
            if not closing:
                open_tags.append(name)
            elif name in open_tags:
                open_tags.remove(name)
        carry = "".join(f"<{name}>" for name in open_tags)
        result.append(part + "".join(f"</{name}>" for name in reversed(open_tags)))
    return result


def split_long_text(text: str, max_words: int = MAX_UNIT_WORDS) -> list[str]:
    """Cut an oversized paragraph into parts of at most about ``max_words``."""
    if len(text.split()) <= max_words:
        return [text]
    parts: list[str] = []
    current: list[str] = []
    count = 0
    for sentence in split_sentences(text):
        words = sentence.split()
        while len(words) > max_words:  # a single endless sentence: cut at a comma if possible
            if current:
                parts.append(" ".join(current))
                current, count = [], 0
            cut = max_words
            for index in range(max_words - 1, max_words // 2, -1):
                if words[index].endswith(("،", ",", ":", ";", "؛")):
                    cut = index + 1
                    break
            parts.append(" ".join(words[:cut]))
            words = words[cut:]
        if not words:
            continue
        if current and count + len(words) > max_words:
            parts.append(" ".join(current))
            current, count = [], 0
        current.append(" ".join(words))
        count += len(words)
    if current:
        parts.append(" ".join(current))
    return _balance_tags(parts)


# ── Units, sections, chunks ─────────────────────────────────────────────────
def build_units(blocks: list[Block], section_words: int = 3000) -> tuple[list[Unit], list[str]]:
    """Return ``(units, section_titles)``; every unit carries its section index."""
    units: list[Unit] = []
    titles: list[str] = [""]
    section, body_words, chapter, slice_number = 0, 0, "", 1

    remaining = [0] * (len(blocks) + 1)  # words left in the chapter, from each block
    for index in range(len(blocks) - 1, -1, -1):
        block = blocks[index]
        words = len(block.text.split()) if block.kind in TRANSLATABLE else 0
        remaining[index] = words + (0 if block.kind == "heading" and block.level <= 2 else remaining[index + 1])

    def new_section(title: str) -> None:
        nonlocal section, body_words
        titles.append(title)
        section += 1
        body_words = 0

    for index, block in enumerate(blocks):
        if block.kind not in TRANSLATABLE or not block.text.strip():
            continue
        is_chapter = block.kind == "heading" and block.level <= 2
        if is_chapter:
            chapter, slice_number = re.sub(r"<[^>]*>|\{\{fn\w+\}\}", "", block.text).strip(), 1
            if body_words:
                new_section(chapter)
            else:  # "Part One" directly followed by "Chapter One" stays together
                titles[section] = " — ".join(x for x in (titles[section], chapter) if x)
        elif body_words >= section_words and remaining[index] > section_words * 0.35 \
                and block.kind != "footnote":
            slice_number += 1
            new_section(f"{chapter or 'Text'} ({slice_number})")
        for part, text in enumerate(split_long_text(block.text)):
            units.append(Unit(index, part, block.kind, text, section))
        if not is_chapter:
            body_words += len(block.text.split())
    return units, titles


def build_chunks(units: list, target_words: int, breaks: set[int] | None = None) -> list[list]:
    """Group consecutive units of one section up to ``target_words``.

    ``breaks`` holds block indexes that follow a scene break; once a chunk is
    reasonably full it ends at a scene break rather than in mid-scene.
    """
    breaks = breaks or set()
    chunks: list[list] = []
    current: list = []
    count = 0
    for unit in units:
        full = count + unit.words > target_words
        scene = unit.block in breaks and count >= target_words * 0.5
        # A heading must never be stranded at the end of the previous chunk.
        heading = unit.kind == "heading" and count >= target_words * 0.5
        if current and (full or scene or heading) and current[-1].kind != "heading":
            chunks.append(current)
            current, count = [], 0
        current.append(unit)
        count += unit.words
    if current:
        chunks.append(current)
    return chunks


def scene_starts(blocks: list[Block]) -> set[int]:
    return {index + 1 for index, block in enumerate(blocks) if block.kind == "break"}


# ── Paragraph markers used in prompts ───────────────────────────────────────
_MARK = re.compile(r"\[\[\s*(\d+)\s*\]\]")


def mark(texts: list[str]) -> str:
    """Number paragraphs so the model's output can be aligned one to one."""
    return "\n\n".join(f"[[{index}]] {text}" for index, text in enumerate(texts, 1))


def parse_marked(text: str, count: int) -> list[str] | None:
    """Return exactly ``count`` paragraphs, or ``None`` when they do not line up."""
    text = text or ""
    matches = list(_MARK.finditer(text))
    if matches:
        found: dict[int, str] = {}
        for position, match in enumerate(matches):
            end = matches[position + 1].start() if position + 1 < len(matches) else len(text)
            number = int(match.group(1))
            if number in found:
                return None
            found[number] = text[match.end():end].strip()
        if set(found) != set(range(1, count + 1)) or not all(found.values()):
            return None
        return [found[number] for number in range(1, count + 1)]
    if count == 1:
        return [text.strip()] if text.strip() else None
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    if len(paragraphs) != count:
        paragraphs = [line.strip() for line in text.splitlines() if line.strip()]
    return paragraphs if len(paragraphs) == count else None


# ── Inline markup ───────────────────────────────────────────────────────────
_NOTE = re.compile(r"\{\{fn(\w+)\}\}")
_TAG = re.compile(r"</?[ib]>")


def note_ids(text: str) -> list[str]:
    return _NOTE.findall(text or "")


def plain(text: str) -> str:
    """Text without formatting tags or note markers."""
    return re.sub(r"[ \t]{2,}", " ", _NOTE.sub("", _TAG.sub("", text or ""))).strip()


def repair_inline(source: str, translated: str) -> tuple[str, list[str]]:
    """Keep formatting tags valid and never lose a footnote reference."""
    problems = []
    if not _TAG.search(source):
        translated = _TAG.sub("", translated)
    else:
        for name in "ib":
            opened, closed = translated.count(f"<{name}>"), translated.count(f"</{name}>")
            if opened != closed:
                translated = re.sub(f"</?{name}>", "", translated)
                opened = 0
            if source.count(f"<{name}>") and not opened:
                problems.append("formatting")
    wanted = note_ids(source)
    present = note_ids(translated)
    for note in set(present) - set(wanted):
        translated = translated.replace(f"{{{{fn{note}}}}}", "")
    missing = [note for note in wanted if note not in present]
    if missing:
        translated = translated.rstrip() + "".join(f"{{{{fn{note}}}}}" for note in missing)
        problems.append("footnote")
    return translated.strip(), problems


def inline_runs(text: str) -> list[tuple[str, bool, bool, str]]:
    """Parse to ``(text, bold, italic, note_id)`` runs."""
    runs, bold, italic = [], 0, 0
    for piece in re.split(r"(</?[ib]>|\{\{fn\w+\}\})", text or ""):
        if not piece:
            continue
        note = _NOTE.fullmatch(piece)
        if note:
            runs.append(("", bold > 0, italic > 0, note.group(1)))
        elif piece == "<b>":
            bold += 1
        elif piece == "</b>":
            bold = max(0, bold - 1)
        elif piece == "<i>":
            italic += 1
        elif piece == "</i>":
            italic = max(0, italic - 1)
        else:
            runs.append((piece, bold > 0, italic > 0, ""))
    return runs

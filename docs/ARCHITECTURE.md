# Architecture — Secure Translator Pro 2.1.2

This document describes how the application is put together today, as implemented in the repository.
It is meant for contributors who need to change behaviour without breaking the translation pipeline or
the UI contract.

```
┌──────────────────────────────── main.py ────────────────────────────────┐
│ sys.path bootstrap → ensure_data_dirs() → exception hook                 │
│ ConfigManager(config_path()) → ThemeManager.set_mode / set_scale        │
│ MainWindow(config_manager).mainloop()                                   │
└───────────────────────────────────┬─────────────────────────────────────┘
                                    │
              ┌─────────────────────┴──────────────────────┐
              │                 ui/main_window.py          │
              │  sidebar ◄──► top bar ──► body ──► tab      │
              └───────┬───────────────────────────┬────────┘
                      │                           │
        ┌─────────────▼───────────┐     ┌─────────▼──────────────┐
        │ ui/sidebar.py           │     │ ui/tabs/*.py           │
        │ ThemeManager tokens     │     │ translation / glossary │
        │ NavItem active state    │     │ settings / about       │
        └─────────────────────────┘     └───────┬────────────────┘
                                                │ callbacks + queue
                                    ┌───────────▼────────────────┐
                                    │ core/engine.py             │
                                    │ chunk → agent → validate   │
                                    │ retry / split / resume     │
                                    └───────┬───────────┬────────┘
                                            │           │
                              ┌─────────────▼──┐   ┌────▼──────────────┐
                              │ core/agents.py │   │ core/document.py  │
                              │ 4 agents +     │   │ TXT / DOCX reader │
                              │ local + Gemini │   └───────────────────┘
                              └───────┬────────┘
                     ┌────────────────┴─────────────────┐
          ┌──────────▼──────────┐          ┌────────────▼────────────┐
          │ LM Studio / any     │          │ Google Gemini           │
          │ OpenAI-compatible   │          │ (lazy SDK import)       │
          │ /v1/chat/completions│          └─────────────────────────┘
          └─────────────────────┘
```

## 1. Entry point

`main.py` is deliberately small:

1. Inserts the project root into `sys.path`, so `core`, `data` and `ui` import identically in a source
   checkout and inside a PyInstaller bundle.
2. Calls `paths.ensure_data_dirs()` before anything can write a log line.
3. Installs a `sys.excepthook` that logs the full traceback through `AppLogger` and shows a Tk error
   box. `KeyboardInterrupt` is passed through untouched.
4. Imports the config, theme and window modules *after* the directories exist (importing
   `core.logging_helper` creates the log file immediately).
5. Reads `theme_mode` and `ui_scale` from the config, applies them to `ThemeManager`, and mirrors the
   mode into CustomTkinter with `ctk.set_appearance_mode`.
6. Constructs `MainWindow(config_manager=config)` and enters `mainloop()`.

## 2. Path resolution: source vs frozen

`paths.py` is the only module that decides where files live. Every other module asks it.

| Function | Source run | PyInstaller bundle |
|---|---|---|
| `is_frozen()` | `False` | `True` (`sys.frozen`) |
| `bundle_dir()` | directory of `paths.py` | `sys._MEIPASS`, else the executable's directory |
| `data_dir()` | `<project>\data` | `%LOCALAPPDATA%\SecureTranslatorPro\data` |
| `assets_dir()` | `<project>\data\assets` | `<bundle>\data\assets` |
| `logs_dir()` | `<data>\logs` | `<data>\logs` |
| `output_dir()` | `<data>\translated` | `<data>\translated` |
| `archive_dir()` | `<data>\archived` | `<data>\archived` |
| `config_path()` | `<data>\config.json` | `<data>\config.json` |
| `database_path()` | `<data>\glossary.db` | `<data>\glossary.db` |

The split exists because an installed build sits under `Program Files`, which a standard user cannot
write to. Assets stay read-only inside the bundle; user data moves to a writable per-user location.
Non-Windows fallbacks are `~/Library/Application Support/SecureTranslatorPro` on macOS and
`$XDG_DATA_HOME/SecureTranslatorPro` (or `~/.local/share/…`) on Linux.

`open_in_explorer()` opens a file with the platform handler, or its parent folder when given a
directory, and is the only place that touches `os.startfile` / `open` / `xdg-open`.

`ui/asset_path.py` re-exports these helpers so older imports keep working.

## 3. Configuration flow

```
config.json ──load()──► deep merge over DEFAULT_CONFIG ──validate(save=False)──► self.config
                                    │
             widgets mutate get_config() and call save()
                                    │
                        validate() ──► write .tmp ──► fsync ──► os.replace
```

- `DEFAULT_CONFIG` in `data/config.py` is the single schema; unknown keys survive a merge but every
  known key is normalised.
- `load()` never raises: a missing, non-object or invalid JSON file falls back to defaults.
- `save()` validates a deep copy, writes UTF-8 JSON to `<path>.tmp`, flushes and `fsync`s it, then
  atomically replaces the target. A failed write removes the temporary file and returns `False`; the
  in-memory config only changes on success. A lock makes it safe from the UI thread and engine
  threads.
- `validate()` clamps `engine_mode` and `theme_mode` to known values, keeps `source_lang` and
  `target_lang` in `{en, ar, fr, de, es}` and forces them to differ, bounds `ui_scale` to
  0.85–1.35, strips folder/persona strings, coerces booleans, keeps at most eight string paths in
  `recent_files`, and bounds the numeric model settings (timeout 5–3600, retries 0–10, tokens
  0–200000).
- Tabs read `config_manager.get(...)` / `get_config()` and write by mutating the live dict and
  calling `save(cfg)` — the Settings tab does this in one batch, the Translation tab for individual
  options and the persona.
- Both engine sections exist in the config and are saved together: the Settings tab saves
  `local_settings` and `cloud_settings` regardless of `engine_mode`, so switching the selected type
  does not discard the other engine's URL, key or model. `engine_mode` only selects which settings
  the orchestrator reads at run time (`_call_llm` dispatches on it per request).

## 4. Translation pipeline

`TranslationEngine` is a `daemon` `threading.Thread`. Its constructor takes the input path, output and
archive folders, the config manager, five callbacks (`progress`, `error`, `completion`, `cancelled`,
`log`) and the persona. `run()` does the work; `stop()` sets an event checked between model calls.

### 4.1 Read and chunk

`core/document.py:read_document()` returns a `Document` with text, encoding and a metadata dict
(words, characters, paragraphs, extension). TXT decoding order is UTF-16 when a BOM is present, then
UTF-8 with BOM, UTF-8, CP1256 and Latin-1; DOCX is read via python-docx by walking the body children
so paragraphs and tables keep their document order.

`_split_into_word_chunks()` targets **400 words** per chunk. It normalises line endings, splits on
blank lines, packs whole paragraphs while they fit, and splits an oversized paragraph at the nearest
sentence terminator (`. ! ? ؟ ؛ …`) going backwards. `_split_in_half()` first tries a paragraph
boundary and falls back to a sentence split; chunks under 40 words are not split further.

### 4.2 Per-run setup

1. Open the glossary (`GlossaryManager(database_path())`) and load all terms once.
2. Create the output and archive folders if needed.
3. Compute `output_path` as `<name>_translated.docx`, made unique with ` (2)`, ` (3)`… if it exists;
   `partial_path` as `<name>_PARTIAL.docx`; `progress_path` as `<name>.progress.jsonl`. All three
   live in the output folder.
4. `load_progress()` reads the checkpoint and counts chunks whose stored hash still matches the
   current text.
5. Start the `AgentOrchestrator` with the same stop event.
6. Resolve `is_rtl = target_lang == "ar"`.

### 4.3 Stage 0 — style profiler, once per document

`build_style_sample()` takes up to 6000 characters from the start, 45 % and 80 % positions, snapped
to line breaks, and joins them with `[…]`. `run_style_profiler_agent()` returns a five-point English
blueprint prefixed with `DOCUMENT STYLE & VOICE BLUEPRINT:`. The blueprint is cached in the
checkpoint under index `-1`, keyed by the sample hash, and reused on resume. Profiling is optional:
any exception logs "Style profiler skipped" and the run continues with the persona only. The
blueprint is injected into all three translation agents through `tone_info["instruction"]`.

### 4.4 Per-chunk translation

For each chunk, in order:

1. **Resume check** — if the checkpoint has this index with `validated: true` and a matching hash,
   append the stored text and skip.
2. **Glossary filtering** — `_filter_glossary_for_chunk()` keeps only terms whose source string
   occurs (case-insensitively) in the chunk, then formats them with
   `GlossaryManager.format_for_prompt()`.
3. **Three attempts** (`_MAX_ATTEMPTS = 3`). Attempt *n* adds `0.15 * n` to the agents' temperature
   through `AgentOrchestrator.temperature_offset`, so a retry is not an identical request.
   - `run_drafting_agent(chunk, prev_context, glossary_rules, tone_info, persona)`
   - `run_critic_agent(draft, source_text=chunk, …)` — source-aware, minimal edits
   - `run_cultural_expert_agent(criticized, source_text=chunk, …)` — voice and idiom only
4. **Exceptions** — `OutputTruncatedError` dumps the partial text to
   `<name>.debug.chunk<label>.attempt<n>.txt` and retries; `RuntimeError` (server refusal, bad JSON,
   connection failure) also retries and keeps the reason.
5. **Validation** — `validate_chunk()` (below). A valid result is written to the checkpoint with
   `append_progress()` and the last two sentences become the next chunk's context.
6. **Staged recovery** — if the final text fails validation, the critic result and then the draft
   result are validated in turn. The first valid one is accepted, so one bad polish pass does not
   cost a whole chunk.
7. **Split fallback** — after all attempts fail, if `depth < 3`, the chunk is split in half and each
   half is translated recursively (labels like `3.1`, `3.2`), carrying context between halves.

If a chunk still fails, the run stops rather than silently skipping text: finished chunks are written
to the partial document, the checkpoint is kept, and `error_callback` receives a message naming the
chunk and the reason.

### 4.5 Validation rules

`core/text_utils.py:validate_chunk(source, translated, src_lang, tgt_lang)` returns `(ok, reason)`:

- Rejects empty output and any leaked `<think>` / `<translation>` tags.
- Word-ratio window: `ar→en` 0.85–2.4, `en→ar` 0.40–1.3, otherwise 0.60–1.8. Too short means
  omissions; too long means additions or commentary.
- Arabic letter share: when the target is Arabic, at least 30 % of letters must be Arabic; when the
  target is not Arabic, at most 10 % Arabic letters may remain.
- Rejects a refusal or commentary preamble ("I can't…", "Here is the translation…", "عذراً…",
  "إليك الترجمة…") at the start of the output, unless the source itself starts with dialogue
  punctuation.

Output cleaning happens first: `strip_thinking()` removes ` thinking…</think>` blocks, `extract_translation()`
takes the longest `<translation>…</translation>` block, and `strip_markdown()` converts markdown to
plain prose for Word, turning a line of three or more `* - _ = ~ #` characters into a centred
`* * *` scene break.

### 4.6 Word output

`_write_docx()` creates a python-docx document, sets the `Normal` style to IBM Plex Sans Arabic (RTL
target) or Calibri at 12 pt, writes one paragraph per non-empty source line, centres `* * *`, and for
RTL applies right alignment plus a `w:bidi` element to every paragraph. Document properties get a
title and the comment "Translated with Secure Translator Pro". `_write_txt()` writes the plain-text
copy when `save_txt_copy` is on.

On success the engine deletes the partial document and debug files, moves the source into the archive
folder (adding a timestamp on a name clash), removes the checkpoint, reports progress as complete and
calls `completion_callback(output_path)`.

### 4.7 Checkpoint format

`<name>.progress.jsonl`, one JSON object per line:

```json
{"idx": 3, "hash": "6f1c2ab9d0e4", "text": "…", "validated": true}
```

`idx` is the zero-based chunk index, or `-1` for the style blueprint. `hash` is the first 12 hex
characters of the SHA-1 of the source chunk (`chunk_hash`). `load_progress()` ignores blank and
corrupt lines, so a truncated write cannot break a resume. The file is deleted after a successful
run; it survives cancellation and failure.

## 5. Agents and model transport

`core/agents.py` exposes `AgentOrchestrator`, `LANG_NAMES` and `OutputTruncatedError`.

- **Language guidance** — three prompt preambles: Arabic→English, English→Arabic, and a generic one
  for any other pair. They cover register, syntax, ambiguous readings, names, forms of address,
  dialogue punctuation and idiom handling.
- **Prompt shape** — every agent sends a system prompt built from: the persona, the style blueprint,
  the pair guidance, the task protocol, the filtered glossary and a fixed output contract
  (`<translation>` tags, plain text only, no markdown). The user prompt carries the previous
  translation for continuity (drafting), or the source plus current translation (critic and polish).
- **Local transport** — `requests.Session` with keep-alive. The URL is normalised so a base URL
  without `/chat/completions` still works. Payload: `model`, `messages`, `temperature` (capped at
  1.0 after the retry offset), `top_p: 0.9`, `stream: False`, and `max_tokens` when configured.
  When `local_settings.api_key` is non-empty it is sent per request as
  `Authorization: Bearer <token>`; LM Studio ignores the header, but authenticated
  OpenAI-compatible servers need it. Timeouts and connection errors retry immediately; 5xx
  responses and non-JSON bodies retry after `2 * (attempt + 1)` seconds of backoff.
  `finish_reason == "length"` raises `OutputTruncatedError` with the partial content (plus reasoning
  content when the server returns it).
- **Cloud transport** — `_call_llm()` dispatches on `cloud_settings.provider`: `gemini`/`google`
  go to `_call_cloud_gemini()`, everything else is treated as an OpenAI-compatible service by
  `_call_cloud_openai()`. The latter calls `<base_url>/chat/completions` with
  `Authorization: Bearer <api_key>`, retries timeouts/connection errors/5xx with backoff, explains
  401/403 as a rejected key and turns `finish_reason == "length"` into `OutputTruncatedError`.
  Gemini's path uses `_load_gemini()`, which imports `google.genai` first and falls back to
  `google.generativeai`, so no cloud package is imported at startup; the client is cached per API
  key. The legacy SDK's `MAX_TOKENS` finish reason becomes `OutputTruncatedError`; `429`, `5xx`,
  `UNAVAILABLE`, `ResourceExhausted` and deadline messages retry with backoff.
- The orchestrator exposes `close()` to release the HTTP session; the engine calls it in `finally`.

## 6. UI structure

`MainWindow` is a `CTk` window with a two-column grid: the 248 px sidebar (column 0) and a content
area (column 1) holding a 72 px top bar (page title and subtitle, an `F1` button and a version pill),
a 1 px divider, and the body where every tab is gridded and shown/hidden with `grid_remove()`.

- **Sidebar** — brand block, Workspace group (Translation, Glossary), System group (Settings, About),
  spacer, footer with the theme switch, version and a GitHub button. `NavItem` handles hover, an
  accent bar and bold label when active; `set_active()` highlights without firing navigation.
- **Theme** — `ThemeManager` is a singleton holding the active mode, a scale and caches for fonts and
  icons. Widgets take colours from `token_pair(name)`, a `(light, dark)` tuple CustomTkinter swaps
  automatically, so a mode switch needs no per-widget restyling.
- **Translation tab** — stat strip, then two columns (3:2) that stack into one column below 980 px.
  Left: document card, persona card, options card. Right: run card, activity card.
- **Glossary tab** — toolbar (search, import, export, add) and a card containing a header row, a
  scrollable row list and a footer count. Rows are rebuilt on every refresh; search is debounced by
  160 ms.
- **Settings tab** — stacked cards inside a scroll frame, plus a fixed save bar. The engine card is
  first, followed immediately by the connection panel for the selected type: **Local server
  connection** (`Connection link (API URL)`, `Password / API key`, `Model`, Detect models) or
  **Cloud API connection** (provider selector, editable `Connection link (API URL)` for
  OpenAI-compatible providers, `Password / API key`, `Model`). Language, folders
  and appearance come after. `_update_engine_state()` grids the active card, removes the other, sets
  the **● Active connection** badge/border and scrolls the page back to the connection section.
  The local panel includes the bearer key, and both the local header helper (`_local_headers()`) and
  the save routine read it, so "Detect models", "Test connection" and the engine itself use the same
  token. The inactive engine's values remain in memory and are saved with the active one.
- **About tab** — a scroll frame whose content is centred and capped at 860 px: hero, features,
  environment, updates, footer.
- **Dialogs** — `BaseDialog` is a transient `CTkToplevel` that withdraws, sizes itself over the parent,
  then `deiconify()`s and grabs focus. `ConfirmDialog.ask()` returns a bool; `FormDialog.ask()`
  returns a dict of values and validates required fields inline. `Esc` cancels, `Enter` confirms.
- **Toasts** — in-window frames placed in the top-right corner and restacked as they appear, with a
  4.2 s default lifetime; they never steal focus.
- **Icons** — `ui/icon_factory.py` draws line icons with Pillow at 8× and downsamples; `ui/components/icon.py`
  caches one `CTkImage` per (name, light colour, dark colour, size). Missing icons return `None`, and
  `NavItem` falls back to a unicode glyph.

### Thread-safe event queue

The engine runs on a worker thread and must never call Tk. `TranslationTab` bridges them:

```
engine thread                          Tk main thread
─────────────                          ──────────────
progress_callback ─┐
error_callback     ├─► _post(kind, …) ─► queue.Queue ─► _drain_events() every 60 ms
completion_callback│                                     ├─ "doc"       → _handle_document_loaded
cancelled_callback │                                     ├─ "progress"  → _apply_progress
log_callback ──────┘                                     ├─ "log"       → _append_log
                                                          ├─ "error"     → _apply_error
                                                          ├─ "complete"  → _apply_complete
                                                          └─ "cancelled" → _apply_cancelled
```

The drain loop catches per-event exceptions (logged as "UI event failed") so one malformed event
cannot kill the loop, and reschedules itself only while the widget still exists. Document reading
uses the same mechanism and a monotonically increasing token, so a slow read for an old selection is
discarded when the user has already picked another file.

The ETA is computed in `_apply_progress()` as `elapsed / current * (total - current)`; a separate
1 s ticker updates the elapsed clock. Both stop in `_finish()`. Long-running side tasks in the
Settings and About tabs (model discovery, connection tests, update check) use their own daemon
threads and poll a result field with `after(...)`.

## 7. Data schema

### `config.json`

| Key | Type | Default |
|---|---|---|
| `engine_mode` | `"local"` or `"cloud"` | `"local"` |
| `theme_mode` | `"light"` or `"dark"` | `"dark"` |
| `ui_scale` | float, 0.85–1.35 | `1.0` |
| `source_lang`, `target_lang` | language code | `"en"`, `"ar"` |
| `output_dir`, `archive_dir` | string path | `""` (falls back to `paths.output_dir()` / `archive_dir()`) |
| `open_when_done`, `save_txt_copy` | bool | `false` |
| `translator_persona` | string | `""` |
| `recent_files` | list of up to 8 strings | `[]` |
| `window_geometry` | Tk geometry string | `""` |
| `local_settings` | object | URL, empty API key, `local-model`, 300 s, 2 retries, 12000 tokens |
| `cloud_settings` | object | provider `gemini`, empty `base_url`, `gemini-2.5-flash`, empty key, 2 retries, 0 max tokens |

### `glossary.db` (SQLite)

```sql
CREATE TABLE glossary (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    source_term   TEXT NOT NULL,
    target_term   TEXT NOT NULL,
    context_notes TEXT
);
CREATE INDEX idx_glossary_source ON glossary(source_term COLLATE NOCASE);
```

Connections set `PRAGMA journal_mode=WAL` and `PRAGMA foreign_keys=ON`, commit on exit and close in a
`finally` block. Reads are ordered by `source_term COLLATE NOCASE, id`; duplicate detection uses a
case-insensitive equality match. `backup()` copies the database with SQLite's online backup API to
`<db dir>\backups\glossary_YYYYMMDD_HHMMSS.db` (not currently triggered from the UI).

### Other files

| File | Written by | Notes |
|---|---|---|
| `logs\app.log` | `AppLogger` | rotating handler, 5 MB × 3, UTF-8, console only when not frozen |
| `<name>.progress.jsonl` | `text_utils.append_progress` | checkpoint, deleted on success |
| `<name>_translated.docx` | `engine._write_docx` | unique name if it already exists |
| `<name>_PARTIAL.docx` | `engine._write_docx` | only after cancel/failure with ≥ 1 chunk |
| `*.debug.chunk*.txt` | `engine._dump_debug` | only for failed attempts, removed on success |
| `data\assets\app.ico` | `generate_icons.py` | window icon; `app.png` is the same artwork |

## 8. Build and release pipeline

```
build_app.py ──► PyInstaller (--onedir --windowed, excludes torch & co.) ──► dist/SecureTranslatorPro/
      │                                                                             │
      └─ cleans build/, dist/ and the generated .spec                                ▼
build_release.py ──► build_app.py ──► ISCC installer.iss ──► output/SecureTranslatorPro_2.1.2_Setup.exe
                          │                    │
                          └─ verifies the exe   └─ Inno Setup: {autopf}\SecureTranslatorPro,
                                                  admin, x64, lzma2, English + Arabic
                          └─ portable ZIP ──► output/SecureTranslatorPro_2.1.2_portable.zip
                          └─ --github ──► gh release create/upload (tag v2.1.2)
```

- `build_app.py` builds the PyInstaller command line instead of shipping a spec: `--onedir`,
  `--windowed`, `--name SecureTranslatorPro`, `--paths <root>`, `--collect-submodules` for `ui`,
  `core` and `data`, `--collect-all customtkinter`, `--add-data <root>\data\assets;data/assets`, the
  app icon and a generated Windows version resource. It also passes `--exclude-module` for
  `torch`, `transformers`, `sentence_transformers`, `faiss`, `scikit-learn`, `scipy`, `pandas`,
  `matplotlib`, `googleapiclient` and other packages this app never imports; without those
  exclusions PyInstaller pulled several gigabytes of unrelated libraries into the distribution.
- `build_release.py` runs `build_app.py`, verifies the executable, locates `ISCC.exe` (per-user
  install, `Program Files`, or `PATH`), builds the installer and a portable ZIP, and with `--github`
  creates/updates the release and uploads both assets. Release notes are extracted from
  `CHANGELOG.md`.
- `.github/workflows/ci.yml` runs on `windows-latest` with Python 3.11: installs
  `requirements.txt` plus `pytest`, compiles the packages as a syntax check, and runs
  `python -m pytest -q`.

## 9. Current constraints

These are known, and worth knowing before changing related code:

- **No drag-and-drop.** The document panel opens a file dialog; there is no DnD dependency.
- **Validation tuning is Arabic↔English.** Other language pairs use the default word-ratio window and
  the generic prompt guidance.
- **Glossary backups are API-only.** `GlossaryManager.backup()` has no button in the UI yet.
- **The 20 MB limit is UI-only.** `MAX_FILE_BYTES` lives in `ui/tabs/translation_tab.py`; the engine
  does not repeat the check.
- **Cloud mode needs the optional Gemini SDK only for the Gemini provider.** It is imported lazily,
  so a local-only installation runs without it; OpenAI-compatible providers use plain `requests`.
- **Version strings** are centralised in `version.py`; `installer.iss` keeps a `2.1.2` fallback for
  manual `ISCC` runs and `build_release.py` passes `/DMyAppVersion=…`.

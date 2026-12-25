# Architecture — Secure Translator Pro 3.0.0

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
- API keys: `ConfigManager` takes a `SecretStore` (`data/secret_store.py`, backed by `keyring`). Keys live in
  memory and in the store; `save()` leaves them out of the JSON file unless the store fails.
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

`TranslationEngine` is a daemon thread. `run()` reads the document, opens the book project and runs
`_produce()`; `stop()` sets an event checked between model calls. All state lives in the project, so
every stage can be interrupted and resumed.

```
read_document ─► BookProject.open_for ─► analyse every section ─► check names ─► synopsis + style guide
   ─► [pause: names] ─► per section: translate + revise passages ─► literary edit ─► final check
   ─► [pause: sample] ─► next section … ─► Word / EPUB / TXT + quality report
```

### 4.1 Structure (`core/document.py`, `core/book.py`)

- `Document.blocks` holds `Block`s in reading order: heading, paragraph, table row, footnote, image or
  scene break. Italic and bold are inline `<i>`/`<b>` tags; a note reference is `{{fnN}}`.
- `build_units()` turns blocks into `Unit`s (a paragraph, or part of one longer than 350 words) and
  groups them into sections: a chapter, or a slice of a long chapter. Text files get headings from
  `looks_like_heading()`; text wrapped at a fixed width is joined first.
- `build_chunks()` groups consecutive units of one section and prefers to stop at a scene break.
- `mark()` numbers paragraphs as `[[1]]`, and `parse_marked()` requires every number back exactly
  once. This is what detects dropped or merged paragraphs and keeps the source aligned.

Sizes (`engine._SIZES`, in words): cloud 3000 per section, 900 per passage, 1800 per edit, 400 of
previous text; local 1500 / 450 / 900 / 250. `chunk_words` and `context_words` override two of them.

### 4.2 Project (`core/project.py`)

One SQLite file per book **and language pair**: `<output>/<name>_<src>-<tgt>_project/project.db`.
`open_for()` reuses a project only if it shares at least half of its paragraphs with the document.
`sync()` carries finished paragraphs over by content hash when the source was edited. A unit with
status `edited` belongs to the human editor and `save_units()` never overwrites it.

### 4.3 Memory (`core/memory.py`)

`BookMemory.packet(units)` builds what a request sees:

- `book`: style guide and synopsis. Identical for the whole run, so providers can cache it.
- `passage`: the story so far, this chapter's summary, other people present in the chapter, the
  editor's last corrections, the previous source and translation, and a preview of what follows.
- `terms`: names and terms that occur in the passage. Precedence: editor-approved, then house
  glossary, then analysis and learned names.

Term matching is whole-word and knows Arabic prefixes, suffixes and vowel marks. Names take no
suffixes, so علي does not match عليه.

Because these terms are binding, `_audit_terms()` first checks each unapproved one against quotations
from the whole book, since one chapter is often not enough to read an ambiguous word. It can correct
entries and remove ordinary words, but never removes a person or place, or touches approved entries.

### 4.4 Translation and revision (`PassageTranslator`)

Draft and revision get the same packet. Output is aligned, inline marks are repaired, and
`validate_chunk()` checks length ratio and script. After three attempts the passage is split in two,
down to one paragraph. A single paragraph that fails only on length is kept and flagged. New names
reported by the reviser are stored only if they occur in both texts. `TransportError` (offline, bad
key, exhausted rate limit) stops the run at once, because retrying the text cannot help.

### 4.5 Editing, checking and report (`core/qa.py`)

The literary editor sees neither the source nor the chapter summary, which a small model may return in
place of the edited text. `edit_is_safe()` rejects a changed paragraph when its
length, numbers or names moved. The final checker compares with the source and returns JSON issues.
A valid fix is stored as `suggestion` and never applied: a checker can misread a correct sentence.
`write_report()` adds book-wide term consistency and duplicate checks. Both optional stages retry once
and then give way, since the translation is already stored.

### 4.6 Output (`core/export.py`)

Word (6×9 inches, real heading styles, page numbers), EPUB 3 and TXT are built from the project.
Footnotes become numbered notes at the end of the chapter. Arabic paragraphs are justified: with
`w:bidi`, Word swaps left and right, so "right" would push them to the left edge.

## 5. Agents and model transport

`core/agents.py` exposes `AgentOrchestrator`, `LANG_NAMES`, `OutputTruncatedError`, `BlockedError` and
`TransportError`. `stage_models` in the config can name a different model for each stage. HTTP 429 from
an OpenAI-compatible service is waited out (`Retry-After`, else 5–60 s, up to 8 times).

- **Language guidance** — three prompt preambles: Arabic→English, English→Arabic, and a generic one
  for any other pair. They cover register, syntax, ambiguous readings, names, forms of address,
  dialogue punctuation and idiom handling.
- **Prompt shape** — the system prompt holds the role, the persona, the pair guidance, the style guide,
  the synopsis, the task rules and the output contract. The user prompt holds the passage context, the
  mandatory terms and the numbered text.
- **Local transport** — `requests.Session` with keep-alive. The URL is normalised so a base URL
  without `/chat/completions` still works. Payload: `model`, `messages`, `temperature` (capped at
  1.0 after the retry offset), `top_p: 0.9`, `stream: True`, and `max_tokens` when configured.
  When `local_settings.api_key` is non-empty it is sent per request as
  `Authorization: Bearer <token>`; LM Studio ignores the header, but authenticated
  OpenAI-compatible servers need it. `_post()` runs the request on a helper thread and joins the
  streamed events, so Stop takes effect at once and closes the connection; a stream that ends without
  `[DONE]` or a finish reason is an error. Connection errors retry after `3 * (attempt + 1)` seconds; 5xx
  responses and non-JSON bodies retry after `2 * (attempt + 1)` seconds of backoff.
  `finish_reason == "length"` raises `OutputTruncatedError` with the partial content (plus reasoning
  content when the server returns it).
- **Cloud transport** — `_call_llm()` dispatches on `cloud_settings.provider`: `gemini`/`google`
  go to `_call_cloud_gemini()`, everything else is treated as an OpenAI-compatible service by
  `_call_cloud_openai()`. The latter calls `<base_url>/chat/completions` with
  `Authorization: Bearer <api_key>`, retries timeouts/connection errors/5xx with backoff, explains
  401/403 as a rejected key and turns `finish_reason == "length"` into `OutputTruncatedError`.
  Gemini's path uses `_load_gemini()`, which imports `google.genai` on first use, so no cloud package is
  imported at startup; the client is cached per API
  key. The `MAX_TOKENS` finish reason becomes `OutputTruncatedError`; `429`, `5xx`,
  `UNAVAILABLE`, `ResourceExhausted` and deadline messages retry with backoff.
- The orchestrator exposes `close()` to release the HTTP session; the engine calls it in `finally`.

## 6. UI structure

`MainWindow` is a `CTk` window with a two-column grid: the 248 px sidebar (column 0) and a content
area (column 1) holding a 72 px top bar (page title and subtitle, an `F1` button and a version pill),
a 1 px divider, and the body where every tab is gridded and shown/hidden with `grid_remove()`.

- **Sidebar** — brand block, Workspace group (Translation, Book review, House glossary), System group (Settings, About),
  spacer, footer with the theme switch, version and a GitHub button. `NavItem` handles hover, an
  accent bar and bold label when active; `set_active()` highlights without firing navigation.
- **Theme** — `ThemeManager` is a singleton holding the active mode, a scale and caches for fonts and
  icons. Widgets take colours from `token_pair(name)`, a `(light, dark)` tuple CustomTkinter swaps
  automatically, so a mode switch needs no per-widget restyling.
- **Translation tab** — stat strip, then two columns (3:2) that stack into one column below 980 px.
  Left: document card, persona card, options card. Right: run card, activity card.
- **Book review tab** — project selector and actions; a names page (synopsis, style guide, terms) and a
  text page (source beside translation, six paragraphs per page). Re-translation runs on a worker thread
  and reports through a queue; its result is stored only when the editor accepts it.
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
                                                          ├─ "review"    → _apply_review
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
| `approve_first`, `export_epub`, `literary_edit`, `final_check` | bool | `true` |
| `chunk_words`, `context_words` | int, 0 = automatic | `0` |
| `stage_models` | object: `analysis`, `draft`, `review`, `edit`, `check` | all empty |
| `recent_files` | list of up to 8 strings | `[]` |
| `window_geometry` | Tk geometry string | `""` |
| `local_settings` | object | URL, empty API key, `local-model`, 300 s, 2 retries, 12000 tokens |
| `cloud_settings` | object | provider `gemini`, empty `base_url`, `gemini-3.8-flash`, empty key, 2 retries, 0 max tokens |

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
| `<name>_<src>-<tgt>_project\` | `core.project`, `core.qa` | `project.db` and `quality_report.html`; kept after the run |
| `<name>_translated.docx` / `.epub` / `.txt` | `core.export` | unique name if it already exists |
| `<name>_PARTIAL.docx` | `core.export` | written when a run is cancelled |
| `data\assets\app.ico` | `generate_icons.py` | window icon; `app.png` is the same artwork |

## 8. Build and release pipeline

```
build_app.py ──► PyInstaller (--onedir --windowed, excludes torch & co.) ──► dist/SecureTranslatorPro/
      │                                                                             │
      └─ cleans build/, dist/ and the generated .spec                                ▼
build_release.py ──► build_app.py ──► ISCC installer.iss ──► output/SecureTranslatorPro_3.0.0_Setup.exe
                          │                    │
                          └─ verifies the exe   └─ Inno Setup: {autopf}\SecureTranslatorPro,
                                                  admin, x64, lzma2, English + Arabic
                          └─ portable ZIP ──► output/SecureTranslatorPro_3.0.0_portable.zip
                          └─ --github ──► gh release create/upload (tag v3.0.0)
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
- **A wrong name in the memory is repeated through the book.** The terminology check and the editor's
  approval exist for this. The check never drops a person or place, nor gives two names the same word.
- **Automatic checks depend on the model.** A small model misses errors and reports false ones, so the
  final checker only suggests.
- **Validation tuning is Arabic↔English.** Other language pairs use the default word-ratio window and
  the generic prompt guidance.
- **Glossary backups are API-only.** `GlossaryManager.backup()` has no button in the UI yet.
- **The 20 MB limit is UI-only.** `MAX_FILE_BYTES` lives in `ui/tabs/translation_tab.py`; the engine
  does not repeat the check.
- **Cloud mode needs the optional Gemini SDK only for the Gemini provider.** It is imported lazily,
  so a local-only installation runs without it; OpenAI-compatible providers use plain `requests`.
- **Version strings** are centralised in `version.py`; `installer.iss` keeps a `3.0.0` fallback for
  manual `ISCC` runs and `build_release.py` passes `/DMyAppVersion=…`.

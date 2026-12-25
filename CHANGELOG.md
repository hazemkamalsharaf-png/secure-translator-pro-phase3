# Changelog

All notable changes to **Secure Translator Pro** are recorded here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

No unreleased changes yet.

## [3.1.0] - 2026-12-25

### Added

- Endnotes, notes inside tables, and text boxes of Word files are read and translated.
- A warning when a document holds text that cannot be read, or page headers and footers.
- API keys are kept in the Windows Credential Manager. Keys already in `config.json` move there on the
  first start; the file is still used on systems without a credential store.

### Changed

- Gemini uses the current `google-genai` SDK; the retired `google-generativeai` package is no longer used.
  Run `pip install -r requirements.txt` after updating.
- The default Gemini model is `gemini-3.8-flash`. A saved 1.x or 2.0 model, which Google has shut down, is
  replaced by it; other choices are kept. Gemini 3 and later run at their default temperature.
- Answers are streamed. **Timeout** now limits how long the model may stay silent, not the whole answer.
- The source file is copied to the archive folder instead of being moved.

### Fixed

- **Text missing from the translation without notice:** content controls and tracked insertions in Word files
  were skipped. Generated tables of contents are left out on purpose.
- Stop waited for the current request, which could take minutes. It now takes effect at once, and the local
  server is disconnected so that it stops generating.
- All retries were used up at once when the model server was not reachable.
- An answer whose connection broke half-way is retried and never accepted as complete.
- Repeating a partly failed final check listed its notes twice.

## [3.0.0] - 2026-12-24

### Added

- **Book memory.** The whole book is read before translation. Characters with their gender, places,
  terms, chapter summaries, a synopsis and a style guide are stored per book and reach every stage.
- **Terminology check**: recorded names and terms are compared with quotations from the whole book before
  they become binding.
- **Full context for every stage**: the story so far, the previous source and translation, the people
  present in the chapter, a preview of what follows and the editor's own corrections. Before, only the
  draft saw the last two sentences.
- **Approval workflow**: approve the names, then a sample chapter, before the whole book is translated.
- **Book review page**: source beside translation, editing, re-translation of one paragraph with a note,
  flagged paragraphs, name changes applied to finished text, and export.
- **Literary edit** of each chapter without the source, and a **final check** against it.
  The checker flags problems and suggests corrections; it never rewrites the text. A quality report lists them.
- **EPUB 3 export**, and Word output at 6×9 inches that keeps headings, italics, bold, lists, tables,
  images and footnotes (as notes at the end of each chapter).
- A different model per stage, and adjustable passage and context sizes.

### Changed

- Progress is stored in a project folder per book and language pair. `.progress.jsonl` files from
  earlier versions are not used.
- Passages follow chapters and scenes. Paragraphs are numbered, so a dropped or merged one is detected.

### Fixed

- Changing the language pair and resuming mixed two languages in one document.
- Glossary terms matched inside other words ("art" in "heart"), and term notes never reached the model.
- Paragraphs could be cut after abbreviations such as "Mr.".
- Arabic paragraphs were aligned to the left edge in Word.
- HTTP 429 from OpenAI-compatible services was not retried, and a rejected key was retried 12 times.
- The persona reached only the draft and the style analysis.
- Persona presets showed internal names, and Reset did nothing.
- The Browse button was cut off, and text-only buttons were blank.

## [2.1.3] - 2026-12-04

### Fixed

- **Invisible connection inputs in Settings.** The `API provider`, `Connection link (API URL)`,
  `Model` and `Password / API key` widgets were created with the card body as their Tk parent and then
  packed into a sibling row with `pack(in_=row)`. On some DPI/screen configurations Tk did not render
  them inside the row, while the normally-parented `Retries` and `Max output tokens` entries stayed
  visible. `_row()` now builds each control **inside its own row**, so all four widgets are packed,
  mapped, editable and styled exactly like the working numeric fields.
- The UI smoke test now asserts that every cloud connection widget is packed, mapped and wider than
  100 px, preventing a silent regression.

## [2.1.2] - 2026-12-04

### Added

- **Manual OpenAI-compatible cloud API.** The cloud connection now has an **API provider** selector
  (`Google Gemini` or `OpenAI-compatible API`). For the latter you enter the full **Connection link
  (API URL)**, **Password / API key** and **Model** yourself, so OpenAI, OpenRouter, Groq, DeepSeek,
  Together and any other compatible service work without code changes.
- `cloud_settings.base_url` stores the manual endpoint; `_call_cloud_openai()` uses the same
  retry/truncation/error handling as the local transport and gives actionable messages for a missing
  URL, missing model, rejected key or connection failure.

### Changed

- The Gemini endpoint is no longer shown as a fixed, read-only field. It is used only when the
  Gemini provider is selected; choosing OpenAI-compatible makes the URL field editable.
- The engine refuses to start a cloud run with a clear warning when the manual URL or model is
  missing.
- Docs, config defaults, installer fallback and release pipeline bumped to 2.1.2.

## [2.1.1] - 2026-12-04

### Fixed

- **Settings connection fields were below the fold.** The engine type, language, folders and
  appearance cards were stacked in a way that pushed the actual API URL / password / model fields
  off-screen. The settings page is reordered: engine type first, then the connection panel for the
  selected type, then advanced options, language, folders and appearance.
- **Only the selected connection panel is shown.** Choosing *Local* reveals the local panel with
  **Connection link (API URL)**, **Password / API key** (masked, with Show), **Model** and model
  detection. Choosing *Cloud* reveals the fixed Gemini **API endpoint**, **Password / API key** and
  **Model**.
- Switching the connection type scrolls the settings page back to the connection section, so the
  link and credentials are always visible without manual scrolling.

## [2.1.0] - 2026-11-30

A full UI rebuild on a new design system, plus a set of correctness and packaging fixes carried
over from the 1.0.x line.

### Added

- **New design system** in `ui/theme.py`: light and dark colour tokens (`THEMES`), the
  `token_pair()` helper, spacing/radius/padding scales, a font scale with the bundled
  IBM Plex Sans Arabic family and per-platform fallbacks, and an interface-size multiplier.
- **Component library** in `ui/components/`: `Card` (header, subtitle, trailing action slot),
  `StatTile`, `StatusBadge`/`StatusIndicator`/`Pill`, in-window `Toast` notifications,
  `BaseDialog`/`ConfirmDialog`/`FormDialog`, `SectionHeader`, `NavItem` with hover and active
  states, `StyledButton` variants (primary, secondary, subtle, ghost, danger, danger-ghost,
  success) with a loading state, and a cached `CTkImage` icon helper.
- **Sidebar** (`ui/sidebar.py`): brand block with PRO badge, a *Workspace* group (Translation,
  Glossary), a *System* group (Settings, About), light/dark switch, version label and a GitHub
  button.
- **Stat strip** on the workspace: active engine, language pair and glossary term count, refreshed
  whenever the tab is shown.
- **Translation workspace rebuild**: document panel with size/word/paragraph metadata, a Recent
  list (four entries), persona presets (Literary, Technical, Faithful, Conversational) with a
  character counter and reset, the two run options, a run card with status badge, percentage,
  progress bar, chunk/elapsed/remaining metrics and Start/Cancel, and an activity card with Copy
  and Clear.
- **Live progress with an ETA estimate**: remaining time is extrapolated from elapsed time divided
  by finished chunks, refreshed once per second.
- **Glossary rebuild**: debounced search, a real row-per-term table with edit and delete actions,
  duplicate detection, and CSV import/export (delimiter sniffing across `,`, `;` and tab; optional
  `source`/`term`/`المصطلح` header is skipped; UTF-8 with BOM on export).
- **Settings rebuild**: appearance card (theme plus interface size), language pair with a swap
  button, workspace folders with browse/open, engine-mode selector, and two always-visible engine
  panels. "Local server & model" holds the API URL, an optional API key and model detection over
  `<base>/models`; "Cloud API & model" holds the provider, model and masked key. Both have retry and
  max-token fields (the local panel adds a timeout), plus connection tests, an unsaved-changes
  indicator and restore-defaults.
- **Optional local bearer token**: `local_settings.api_key` is sent as
  `Authorization: Bearer <token>` on every request to the OpenAI-compatible server, including
  "Detect models" and "Test connection". LM Studio ignores it; authenticated servers can require it.
- **About page** (`ui/tabs/about_tab.py`): identity card with repository, release-notes and issues
  links, a feature summary, an environment block (Python, platform, CustomTkinter, data and log
  folders), and a **Check for updates** button that queries the GitHub releases API.
- **Keyboard shortcut sheet** on `F1` (`ui/help_dialog.py`), and `Esc` closes any styled dialog.
- **Application icon**: `data/assets/app.ico` (with `app.png`), generated by `generate_icons.py` and
  applied as the window icon, falling back to a rendered icon when the file is missing.

### Changed

- **User data moved out of the install directory.** `paths.py` now resolves assets from the bundle
  (`sys._MEIPASS`) and writable data to `%LOCALAPPDATA%\SecureTranslatorPro\data` for frozen
  builds, while source runs keep using `<project>\data`. This fixes failed saves for standard
  users when the app is installed under `Program Files`.
- **Configuration rewritten** (`data/config.py`): UTF-8 JSON, atomic writes through a temporary file
  and `os.replace`, fsync before renaming, deep-merge with defaults, and validation that clamps or
  repairs every field (engine mode, theme, languages, UI scale, folders, numbers, recent files) so a
  bad config can no longer crash the app.
- **Logging** (`core/logging_helper.py`): a shared rotating file handler (5 MB × 3 backups,
  UTF-8) in `data/logs/app.log`, a console handler only when a real stdout exists and the app is
  not frozen, plus a `tail()` helper for the UI.
- **SQLite glossary** (`data/database.py`): WAL journal mode, a case-insensitive index on the source
  term, ordered reads, `add_or_update`, update/delete by id, CSV import/export and an online-backup
  helper.
- **Both engine panels stay visible.** Settings no longer hides the inactive engine: "Local server &
  model" and "Cloud API & model" are always shown, the active one with a "● Active engine" badge and
  an accent border, the other with "○ Available — not selected". The radio selects which engine a run
  uses, while both panels remain editable and both are persisted by **Save settings**.
- **Engine** (`core/engine.py`): chunking at paragraph and sentence boundaries around a 400-word
  target, per-chunk glossary filtering, three attempts with a rising temperature offset,
  stage-level recovery (a valid critic or draft result is accepted when the final pass fails),
  chunk splitting in half up to three levels, `<name>_translated.docx` output with RTL alignment
  and paragraph preservation, an optional plain-text copy, and archiving of the source file with a
  timestamp on name clashes.
- **Resume support**: a JSONL checkpoint (`<name>.progress.jsonl`) stores each validated chunk with
  a short SHA-1 hash; a re-run of the same file reuses matching chunks and can continue from a
  `<name>_PARTIAL.docx`.
- **Gemini import made lazy** (`core/agents.py`): `_load_gemini()` imports the SDK only when the
  cloud engine is actually used, preferring `google.genai` and falling back to
  `google-generativeai`, so the app starts without any cloud package installed.
- **DOCX input support** through `core/document.py`: paragraphs and tables are read in document
  order; TXT decoding tries UTF-16 (BOM), UTF-8 with/without BOM, CP1256 and Latin-1.
- **Unique output names**: an existing `<name>_translated.docx` becomes `<name>_translated (2).docx`
  instead of being overwritten.
- **Thread-safe UI updates** (`ui/tabs/translation_tab.py`): engine callbacks push events onto a
  `queue.Queue` that the Tk main thread drains every 60 ms, so worker threads never touch widgets.
- **Engine log callback**: `log_callback` carries progress messages from the engine into the
  activity log while a translation is running.
- **Version identity centralised** in `version.py` (`APP_NAME`, `APP_VERSION = "2.1.0"`, repository
  URLs, author, description); the sidebar, top bar, shortcut sheet and About page read it.
- **Better error messages and retries**: local requests retry on timeouts, connection errors, 5xx
  responses and non-JSON bodies with backoff; Gemini retries on `429`/`5xx`/`UNAVAILABLE`/
  `ResourceExhausted`/timeout messages; user-facing text explains the next action.

### Fixed

- A corrupted or partially written `config.json` no longer prevents the app from starting.
- Installed builds no longer fail to save settings, the glossary or logs under `Program Files`.
- The app no longer imports a cloud SDK at startup, so a missing Gemini package cannot block launch.
- Translations no longer overwrite an earlier output with the same name.
- Deleting a glossary entry removes the selected row by id rather than by source text.
- Output validation rejects empty results, refusal/commentary preambles, leaked reasoning or
  `<translation>` tags, word-count outliers and untranslated Arabic when the target is not Arabic.
- A failing chunk stops the run with an actionable message instead of being silently skipped; the
  partial document and checkpoint are kept so the run can be resumed.
- "Test connection" and "Detect models" no longer read Tk variables from a worker thread, so they
  actually reach the local server; the two test buttons are mutually exclusive while a check runs.
- Toast notifications keep their intended 372 px width and stack without overlapping.
- `Esc` stops a running translation without silently switching the current page.
- Selecting a document whose file disappears mid-read now fails cleanly instead of leaving the card
  stuck on "Reading document…".
- Restoring a maximised window no longer comes back as a huge normal window.

### Removed

- The old "for internal use, all rights reserved" notice. Secure Translator Pro 2.1.0 is released
  under the MIT License.
- The unused `openpyxl` dependency and the stale `PROBLEMS.md` audit file.

### Notes

- `version.py` is the single source of truth: `build_app.py`, `build_release.py`, the UI and the
  installer all derive the version from it. `installer.iss` keeps a `2.1.0` fallback only for manual
  runs.
- The PyInstaller distribution now excludes `torch`, `transformers`, `sentence-transformers`,
  `faiss`, `scikit-learn`, `scipy`, `pandas`, `matplotlib` and unrelated Google API packages that
  happened to be installed on the build machine. The 2.1.0 installer is ~40 MB and the portable ZIP
  ~56 MB, down from a 1.4 GB installer.
- `build_release.py --github` publishes the release (installer + portable ZIP) with notes extracted
  from this changelog.

## [1.0.3] - 2026-11-25

### Changed

- Installer version bumped to 1.0.3 for a new release build.

## [1.0.2] - 2026-11-17

### Fixed

- Added the missing `OutputTruncatedError` class in `core/agents.py`, which the engine raises and
  catches when a model response is cut off by the token limit.

## [1.0.1] - 2026-11-17

### Added

- Major refactor: language-pair style guidance injected into the agents, shared text utilities
  (`core/text_utils.py`), build automation and an Inno Setup installer script.

## [1.0.0] - 2026-11-24

### Added

- First tagged stable release: the four-agent pipeline (style profiler, drafting, critic, cultural
  expert), glossary-aware prompting with per-chunk filtering, RTL output, cloud model selection,
  automatic recovery, dark/light theming and the CustomTkinter interface.
- A build release that resolved the issues tracked up to that point and produced the first
  installer.

---

Dates are taken from the repository tags. In this repository the `v1.0.1` and `v1.0.2` tags were
created before the `v1.0.0` tag.

[Unreleased]: https://github.com/hazemkamalsharaf-png/secure-translator-pro-phase3/compare/v2.1.3...HEAD
[3.0.0]: https://github.com/hazemkamalsharaf-png/secure-translator-pro-phase3/compare/v2.1.3...master
[2.1.3]: https://github.com/hazemkamalsharaf-png/secure-translator-pro-phase3/releases/tag/v2.1.3
[2.1.2]: https://github.com/hazemkamalsharaf-png/secure-translator-pro-phase3/releases/tag/v2.1.2
[2.1.1]: https://github.com/hazemkamalsharaf-png/secure-translator-pro-phase3/releases/tag/v2.1.1
[2.1.0]: https://github.com/hazemkamalsharaf-png/secure-translator-pro-phase3/releases/tag/v2.1.0
[1.0.3]: https://github.com/hazemkamalsharaf-png/secure-translator-pro-phase3/releases/tag/v1.0.3
[1.0.2]: https://github.com/hazemkamalsharaf-png/secure-translator-pro-phase3/releases/tag/v1.0.2
[1.0.1]: https://github.com/hazemkamalsharaf-png/secure-translator-pro-phase3/releases/tag/v1.0.1
[1.0.0]: https://github.com/hazemkamalsharaf-png/secure-translator-pro-phase3/releases/tag/v1.0.0

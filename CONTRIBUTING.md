# Contributing to Secure Translator Pro

Thanks for helping. This project is a small desktop application, so the fastest way to contribute is
to keep changes narrow, run the tests, and describe the behaviour you changed.

By contributing you agree that your work is released under the [MIT License](LICENSE).

## Setup

Python 3.10 or newer is required; CI and the author use 3.11 on Windows.

```powershell
git clone https://github.com/hazemkamalsharaf-png/secure-translator-pro-phase3.git
cd secure-translator-pro-phase3

python -m venv .venv
.venv\Scripts\Activate.ps1

pip install -r requirements.txt
pip install pytest          # test runner only; not a runtime dependency
```

The Gemini package in `requirements.txt` is only used by the cloud engine. It is imported lazily, so
you can develop and test the local engine without a Google account.

## Running

```powershell
python main.py
```

The app creates `data\config.json`, `data\glossary.db`, `data\logs\` and `data\translated\` on first
use. These runtime files are ignored by git — never commit them, and never commit a real API key.
When running from source, user data stays inside the project's `data\` folder (installed builds use
`%LOCALAPPDATA%\SecureTranslatorPro\data`).

## Tests

```powershell
python -m pytest -q
```

Tests live in `tests/` and do not open a window: they cover `data/config.py`, `data/database.py`,
`core/document.py` and `core/text_utils.validate_chunk` (through `TranslationEngine._validate_chunk`).

Two failures are currently expected on a clean checkout and should be fixed before CI can go green:

- `tests/test_database.py::TestGlossaryManager::test_add_and_list_sorted` calls
  `GlossaryManager.add_entry`, which does not exist — the manager exposes `add_term` and
  `add_or_update`.
- `tests/test_database.py::TestGlossaryManager::test_backup_creates_file` leaves the backup database
  open, so `TemporaryDirectory.cleanup()` raises `PermissionError` on Windows. `GlossaryManager.backup`
  should close both SQLite connections explicitly instead of relying on the connection context
  manager.

If you touch the engine, add a test that exercises the pure logic (chunking, validation, checkpoint
round-trip) rather than the network calls.

## Code style

- PEP 8, four-space indentation, `snake_case` functions, `_private` helpers, module docstrings, and
  `from __future__ import annotations` in new modules.
- Type hints on public functions; keep them honest rather than exhaustive.
- Comments explain *why*, not *what*. Non-obvious prompt rules and recovery branches deserve a line;
  trivial assignments do not.
- Never touch Tk widgets from a worker thread. The engine calls back through
  `progress_callback` / `error_callback` / `completion_callback` / `cancelled_callback` /
  `log_callback`, and `TranslationTab` turns those into queue events consumed on the main thread.
- Wrap engine and dialog failures so one bad request cannot kill a run or a UI loop, and write the
  detail to `core.logging_helper.AppLogger`.

## UI strings and theme tokens

- **Every visible string** belongs in `ui/strings.py` (`STRINGS`) and is read with `t("key")`.
  Group keys by page with a prefix (`trans_`, `glossary_`, `settings_`, `about_`, `shortcut_`,
  `btn_`). Format placeholders with `t("key", count=…)`.
- **Every colour** belongs in `THEMES` in `ui/theme.py`, with both a light and a dark value, and is
  applied through `token_pair("token_name")`. Do not hard-code hex values in widgets; white text on
  a filled primary button is the one intentional exception.
- Spacing, radii and typography come from `theme.spacing()`, `theme.radius()` and
  `theme.ctk_font()`. Adding a size means adding it to `FONTS`, not passing a raw font tuple.
- To add a page: create the frame in `ui/tabs/`, register it in `MainWindow._init_tabs` and
  `TAB_TITLE_KEYS`, add it to `Sidebar.WORKSPACE_ITEMS` or `SYSTEM_ITEMS`, and add its strings.

## Building

```powershell
python generate_icons.py           # optional, only when the icon changes
python build_app.py                # PyInstaller → dist\SecureTranslatorPro\SecureTranslatorPro.exe
python build_release.py            # the above, then installer + portable ZIP → output\
python build_release.py --github   # build and publish the GitHub release
```

`build_app.py` cleans `build\` and `dist\`, regenerates the PyInstaller spec, ships the app icon and
a Windows version resource, and excludes heavy libraries the app never imports (torch, transformers,
scipy, pandas, …). `build_release.py` locates Inno Setup 6 (per-user install, `Program Files`, or
`PATH`) and skips the installer step with a warning when the compiler is missing. Build output
(`dist\`, `build\`, `output\`, `*.spec`) is ignored by git.

Bumping a release means editing `APP_VERSION` in `version.py` and adding a `CHANGELOG.md` section.
`build_release.py` passes the version to Inno Setup; `installer.iss` only carries a `2.1.0` fallback
for manual runs.

## Pull requests

- Branch from `master` and keep one PR to one topic; unrelated clean-ups belong in a separate PR.
- Say what the user-visible behaviour was before and after. Screenshots are welcome but are not
  required, and none are stored in the repository.
- Add or update a `CHANGELOG.md` entry under `[Unreleased]`. Do not bump the version yourself.
- Make sure `python -m pytest -q` passes for the code you touched, and that
  `python -m compileall -q main.py paths.py version.py core data ui` reports no syntax errors.
- Never include API keys, `data/config.json`, `data/glossary.db`, logs or build artefacts.
- Describe manual testing where tests cannot reach — anything that needs a running LM Studio, a
  Gemini key, or a real `.docx` file.

## Reporting issues

Include the app version (About tab), your OS and Python version, the exact error text from the
activity log, and the relevant tail of `data\logs\app.log`. For translation-quality problems, say
which engine and model you used and whether a glossary entry was involved.

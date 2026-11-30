"""Build the installer, a portable ZIP and (optionally) publish a GitHub release.

Usage:
    python build_release.py               # build EXE + installer + portable ZIP
    python build_release.py --github      # …and publish the GitHub release
    python build_release.py --skip-build  # reuse the existing dist/ folder
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime

from version import APP_NAME, APP_SLUG, APP_VERSION, APP_VERSION_TAG, REPO_OWNER, REPO_NAME

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
DIST_DIR = os.path.join(PROJECT_ROOT, "dist", APP_SLUG)
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "output")
SETUP_NAME = f"{APP_SLUG}_{APP_VERSION}_Setup"
SETUP_PATH = os.path.join(OUTPUT_DIR, f"{SETUP_NAME}.exe")
PORTABLE_PATH = os.path.join(OUTPUT_DIR, f"{APP_SLUG}_{APP_VERSION}_portable.zip")
ISCC_CANDIDATES = [
    os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Inno Setup 6", "ISCC.exe"),
    r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    r"C:\Program Files\Inno Setup 6\ISCC.exe",
    "/usr/bin/iscc",
]


def _run(command: list[str], cwd: str | None = None) -> None:
    print("\n>>>", " ".join(command))
    subprocess.run(command, check=True, cwd=cwd or PROJECT_ROOT)


def find_iscc() -> str | None:
    for path in ISCC_CANDIDATES:
        if path and os.path.exists(path):
            return path
    found = shutil.which("iscc") or shutil.which("ISCC")
    return found


def build_app() -> None:
    from build_app import build

    build(clean_first=True)


def build_installer() -> str | None:
    iscc = find_iscc()
    if not iscc:
        print("Inno Setup (ISCC.exe) was not found — skipping the installer.")
        print("Install it from https://jrsoftware.org/isdl.php and run this script again.")
        return None

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    _run([
        iscc,
        f"/DMyAppVersion={APP_VERSION}",
        f"/DMyOutputBaseFilename={SETUP_NAME}",
        os.path.join(PROJECT_ROOT, "installer.iss"),
    ])
    return SETUP_PATH if os.path.exists(SETUP_PATH) else None


def build_portable() -> str:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    if os.path.exists(PORTABLE_PATH):
        os.remove(PORTABLE_PATH)
    base = PORTABLE_PATH[:-4]
    shutil.make_archive(base, "zip", root_dir=os.path.dirname(DIST_DIR),
                        base_dir=APP_SLUG)
    return PORTABLE_PATH


def release_notes() -> str:
    """Extract the current version's section from CHANGELOG.md."""
    changelog = os.path.join(PROJECT_ROOT, "CHANGELOG.md")
    fallback = (
        f"{APP_NAME} {APP_VERSION_TAG}\n\n"
        "Modernised interface, safer configuration handling, DOCX input, "
        "thread-safe UI updates and a much smaller installer."
    )
    if not os.path.exists(changelog):
        return fallback
    with open(changelog, encoding="utf-8") as handle:
        text = handle.read()
    pattern = re.compile(
        r"^##\s*\[?" + re.escape(APP_VERSION) + r"\]?.*?$(.*?)(?=^##\s)",
        re.MULTILINE | re.DOTALL,
    )
    match = pattern.search(text)
    if not match:
        return fallback
    body = match.group(1).strip()
    header = f"{APP_NAME} {APP_VERSION_TAG}\n\n"
    return header + body


def publish_release(assets: list[str]) -> None:
    tag = APP_VERSION_TAG
    title = f"{APP_NAME} {APP_VERSION_TAG}"
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as handle:
        handle.write(release_notes())
        notes_path = handle.name

    try:
        existing = subprocess.run(
            ["gh", "release", "view", tag, "-R", f"{REPO_OWNER}/{REPO_NAME}"],
            capture_output=True, text=True,
        )
        if existing.returncode == 0:
            print(f"Release {tag} exists — updating notes and assets.")
            _run(["gh", "release", "edit", tag, "-R", f"{REPO_OWNER}/{REPO_NAME}",
                  "--title", title, "--notes-file", notes_path])
        else:
            _run(["gh", "release", "create", tag, "-R", f"{REPO_OWNER}/{REPO_NAME}",
                  "--title", title, "--notes-file", notes_path, "--target", "master"])

        if assets:
            _run(["gh", "release", "upload", tag, "-R", f"{REPO_OWNER}/{REPO_NAME}",
                  "--clobber", *assets])
        print(f"Release: https://github.com/{REPO_OWNER}/{REPO_NAME}/releases/tag/{tag}")
    finally:
        try:
            os.remove(notes_path)
        except OSError:
            pass


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--github", action="store_true", help="publish the GitHub release")
    parser.add_argument("--skip-build", action="store_true", help="reuse dist/")
    args = parser.parse_args()

    started = datetime.now()
    print(f"Building {APP_NAME} {APP_VERSION} at {started:%Y-%m-%d %H:%M}")

    if not args.skip_build:
        build_app()
    if not os.path.exists(os.path.join(DIST_DIR, f"{APP_SLUG}.exe")):
        raise FileNotFoundError("No build found in dist/. Run without --skip-build.")

    installer = build_installer()
    portable = build_portable()
    print(f"\nPortable ZIP: {portable} ({os.path.getsize(portable) / 1048576:.1f} MB)")
    if installer:
        print(f"Installer:    {installer} ({os.path.getsize(installer) / 1048576:.1f} MB)")

    if args.github:
        assets = [path for path in (installer, portable) if path]
        publish_release(assets)

    print(f"Done in {(datetime.now() - started).seconds}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())

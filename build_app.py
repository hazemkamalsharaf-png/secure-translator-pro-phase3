"""Build a standalone Windows application with PyInstaller.

The build intentionally excludes the heavy machine-learning packages that may
be installed globally (torch, transformers, scipy, ...). Without these
exclusions PyInstaller pulls several gigabytes of unrelated libraries into the
distribution, which also made the previous installer ~1.4 GB.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

from version import APP_AUTHOR, APP_NAME, APP_SLUG, APP_VERSION

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
DIST_DIR = os.path.join(PROJECT_ROOT, "dist")
BUILD_DIR = os.path.join(PROJECT_ROOT, "build")
ASSETS_DIR = os.path.join(PROJECT_ROOT, "data", "assets")
ICON_PATH = os.path.join(ASSETS_DIR, "app.ico")
SPEC_PATH = os.path.join(PROJECT_ROOT, f"{APP_SLUG}.spec")
APP_PATH = os.path.join(DIST_DIR, APP_SLUG, f"{APP_SLUG}.exe")

EXCLUDED_MODULES = [
    # Machine-learning stacks that are never imported by this app.
    "torch",
    "torchaudio",
    "torchvision",
    "transformers",
    "sentence_transformers",
    "faiss",
    "sklearn",
    "scipy",
    "pandas",
    "matplotlib",
    "numba",
    "llvmlite",
    # Other unrelated Google APIs installed on dev machines.
    "googleapiclient",
    "google_auth_oauthlib",
    # Notebook / IDE helpers and test runners.
    "IPython",
    "jupyter",
    "notebook",
    "jedi",
    "pytest",
    "sphinx",
    "setuptools",
    "pip",
    # GUI toolkits that are not used.
    "PyQt5",
    "PyQt6",
    "PySide2",
    "PySide6",
    "wx",
]


def _version_file() -> str:
    """Generate the Windows version resource for the executable."""
    os.makedirs(BUILD_DIR, exist_ok=True)
    path = os.path.join(BUILD_DIR, "version_info.txt")
    version_tuple = tuple(int(part) for part in APP_VERSION.split(".")) + (0,)
    content = f"""VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={version_tuple},
    prodvers={version_tuple},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '040904B0',
        [StringStruct('CompanyName', '{APP_AUTHOR}'),
         StringStruct('FileDescription', '{APP_NAME}'),
         StringStruct('FileVersion', '{APP_VERSION}'),
         StringStruct('InternalName', '{APP_SLUG}'),
         StringStruct('LegalCopyright', 'Copyright (c) 2026 {APP_AUTHOR}'),
         StringStruct('OriginalFilename', '{APP_SLUG}.exe'),
         StringStruct('ProductName', '{APP_NAME}'),
         StringStruct('ProductVersion', '{APP_VERSION}')]
      )
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(content)
    return path


def clean() -> None:
    for path in (DIST_DIR, BUILD_DIR, SPEC_PATH):
        if os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
        elif os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass


def build(clean_first: bool = True) -> str:
    if clean_first:
        clean()
    if not os.path.exists(ICON_PATH):
        print("Icon missing; generating it…")
        subprocess.run([sys.executable, os.path.join(PROJECT_ROOT, "generate_icons.py")],
                       check=True, cwd=PROJECT_ROOT)

    add_data = f"{ASSETS_DIR}{os.pathsep}data/assets"
    command = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--noupx",
        f"--name={APP_SLUG}",
        f"--icon={ICON_PATH}",
        f"--version-file={_version_file()}",
        "--paths", PROJECT_ROOT,
        "--collect-submodules", "ui",
        "--collect-submodules", "core",
        "--collect-submodules", "data",
        "--collect-all", "customtkinter",
        "--add-data", add_data,
        "--hidden-import", "PIL._tkinter_finder",
        # keyring finds its backends through package metadata.
        "--collect-submodules", "keyring.backends",
        "--copy-metadata", "keyring",
    ]
    for module in EXCLUDED_MODULES:
        command += ["--exclude-module", module]
    command.append(os.path.join(PROJECT_ROOT, "main.py"))

    print("Building", APP_NAME, APP_VERSION)
    print(" ".join(command))
    subprocess.run(command, check=True, cwd=PROJECT_ROOT)

    if not os.path.exists(APP_PATH):
        raise FileNotFoundError(f"Build finished but {APP_PATH} was not created")

    size_mb = os.path.getsize(APP_PATH) / (1024 * 1024)
    total_mb = sum(
        os.path.getsize(os.path.join(root, name))
        for root, _dirs, files in os.walk(os.path.join(DIST_DIR, APP_SLUG))
        for name in files
    ) / (1024 * 1024)
    print(f"Executable: {APP_PATH} ({size_mb:.1f} MB)")
    print(f"Distribution: {os.path.join(DIST_DIR, APP_SLUG)} ({total_mb:.1f} MB)")
    return APP_PATH


if __name__ == "__main__":
    build()

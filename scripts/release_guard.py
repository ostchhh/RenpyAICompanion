#!/usr/bin/env python3
"""Release guard for the portable Windows build.

Why this exists
---------------
PySide6 ships a handful of Qt modules that are *not* available under the LGPL.
The worst offender is Qt Virtual Keyboard (``Qt6VirtualKeyboard.dll`` plus
``plugins/platforminputcontexts/qtvirtualkeyboardplugin.dll``): Qt licenses that
module under **GPL-3.0 or commercial only**.  Shipping it inside an MIT-licensed
application makes the combined work subject to the GPL, which is exactly what
this project does not want.

Passing ``--exclude-module PySide6.QtVirtualKeyboard`` to PyInstaller does *not*
help: the DLLs are collected as Qt plugins / binary dependencies, not as Python
modules.  The only reliable fix is to remove them from the build output and then
prove they are gone.

This script never imports the application.  It only reads and rewrites files
under ``dist/``.  If anything goes wrong the build fails; it can never change the
behaviour of the shipped program.

Usage
-----
    python scripts/release_guard.py              # prune + repack + verify
    python scripts/release_guard.py --check      # verify an existing build only
    python scripts/release_guard.py --check --dir dist/RenpyAICompanion

Exit code 0 means the build is clean; 1 means a violation was found (and, in
prune mode, nothing was published).
"""

from __future__ import annotations

import argparse
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_NAME = "RenpyAICompanion"
DEFAULT_DIST = ROOT / "dist"
DEFAULT_ZIP = DEFAULT_DIST / f"{APP_NAME}-Windows-Portable.zip"

# --- Compliance rules -------------------------------------------------------
# Anything whose file name contains one of these substrings is treated as
# GPL-only Qt code that must never ship.  Matching is case-insensitive and
# happens on the file name alone, so it also catches renamed future builds.
GPL_ONLY_PATTERNS = (
    "virtualkeyboard",  # Qt Virtual Keyboard: GPL-3.0 / commercial only
)

# Not a licensing requirement, but we do not need these and dropping them keeps
# PDFium, Chromium, FreeType and friends out of the third-party notice burden.
UNUSED_QT_PATTERNS = (
    "qt6pdf",  # Qt PDF (LGPL-3.0 / GPL-2.0), unused by this app
    "qpdf",    # Qt PDF image-format plugin, unused by this app
)

# The portable build must carry the licence texts; a link is not a copy.
LICENSE_FILE = "THIRD_PARTY_LICENSES.txt"
REQUIRED_LICENSE_MARKERS = (
    "GNU LESSER GENERAL PUBLIC LICENSE",
    "GNU GENERAL PUBLIC LICENSE",
    "Apache License",
    "PYTHON SOFTWARE FOUNDATION LICENSE",
    "Mozilla Public License Version 2.0",
    "BSD 3-Clause",
)


class Violation(Exception):
    """Raised when the build output would violate a licence obligation."""


def _iter_files(root: Path):
    for path in sorted(root.rglob("*")):
        if path.is_file():
            yield path


def _matches(name: str, patterns: tuple[str, ...]) -> bool:
    lowered = name.lower()
    return any(pattern in lowered for pattern in patterns)


def scan(folder: Path) -> list[Path]:
    """Return every file that must not be part of a release."""
    return [p for p in _iter_files(folder) if _matches(p.name, GPL_ONLY_PATTERNS)]


def check_licenses(folder: Path) -> None:
    license_path = folder / LICENSE_FILE
    if not license_path.is_file():
        raise Violation(f"{LICENSE_FILE} is missing from {folder}")
    text = license_path.read_text(encoding="utf-8", errors="replace")
    missing = [m for m in REQUIRED_LICENSE_MARKERS if m not in text]
    if missing:
        raise Violation(
            f"{LICENSE_FILE} is missing required licence text: {', '.join(missing)}"
        )


def verify(folder: Path) -> None:
    """Fail closed: any GPL-only file or missing licence text aborts the build."""
    offenders = scan(folder)
    if offenders:
        listing = "\n  ".join(str(p.relative_to(folder)) for p in offenders)
        raise Violation(
            "GPL-only Qt component found in the portable build. "
            "This would relicense the whole package under the GPL:\n  " + listing
        )
    check_licenses(folder)


def prune(folder: Path) -> list[Path]:
    """Delete GPL-only and unused Qt binaries, plus directories they leave empty."""
    removed: list[Path] = []
    rules = GPL_ONLY_PATTERNS + UNUSED_QT_PATTERNS
    for path in list(_iter_files(folder)):
        if _matches(path.name, rules):
            removed.append(path)
            path.unlink()

    # Drop directories that became empty (e.g. plugins/platforminputcontexts).
    for directory in sorted(
        (p for p in folder.rglob("*") if p.is_dir()),
        key=lambda p: len(p.parts),
        reverse=True,
    ):
        if not any(directory.iterdir()):
            directory.rmdir()

    return removed


def repack(folder: Path, zip_path: Path) -> None:
    """Rebuild the release zip from the pruned folder, mirroring build_portable.py."""
    if zip_path.exists():
        zip_path.unlink()
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for file_path in sorted(folder.rglob("*")):
            if file_path.is_file():
                rel = file_path.relative_to(folder)
                zf.write(file_path, str(Path(APP_NAME) / rel))


def verify_zip(zip_path: Path) -> None:
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        offenders = [n for n in names if _matches(Path(n).name, GPL_ONLY_PATTERNS)]
        if offenders:
            raise Violation(
                "GPL-only Qt component found inside the release zip:\n  " + "\n  ".join(offenders)
            )
        if not any(n.endswith("/" + LICENSE_FILE) for n in names):
            raise Violation(f"{LICENSE_FILE} is missing from the release zip")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Remove GPL-only Qt modules from the portable build and verify the result.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify an existing build without modifying anything",
    )
    parser.add_argument(
        "--dir",
        default=str(DEFAULT_DIST / APP_NAME),
        help="portable build folder to inspect (default: dist/RenpyAICompanion)",
    )
    parser.add_argument(
        "--no-repack",
        action="store_true",
        help="prune the folder but leave the zip untouched",
    )
    parser.add_argument(
        "--zip",
        default=str(DEFAULT_ZIP),
        help="release zip to rebuild/verify (default: dist/RenpyAICompanion-Windows-Portable.zip)",
    )
    args = parser.parse_args(argv)

    folder = Path(args.dir).resolve()
    zip_path = Path(args.zip).resolve()

    try:
        if not folder.is_dir():
            raise Violation(
                f"build folder not found: {folder}\n"
                "Run scripts/build_portable.py first, or pass --dir."
            )

        if args.check:
            verify(folder)
            if zip_path.is_file():
                verify_zip(zip_path)
            print(f"[OK] {folder} contains no GPL-only Qt components")
            if zip_path.is_file():
                print(f"[OK] {zip_path} contains no GPL-only Qt components")
            return 0

        removed = prune(folder)
        if removed:
            print(f"[1/3] Removed {len(removed)} file(s):")
            for path in removed:
                print(f"      - {path.relative_to(folder)}")
        else:
            print("[1/3] Nothing to remove (build already clean)")

        verify(folder)
        print("[2/3] Compliance check passed")

        if args.no_repack:
            print("[3/3] Skipped repack (--no-repack)")
        else:
            repack(folder, zip_path)
            verify_zip(zip_path)
            size_mb = zip_path.stat().st_size / (1024 * 1024)
            print(f"[3/3] Repacked {zip_path.name} ({size_mb:.1f} MB) and re-verified")
        return 0
    except Violation as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

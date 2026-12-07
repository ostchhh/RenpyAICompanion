import argparse
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_DIR = ROOT / "app"
DIST_DIR = ROOT / "dist"
BUILD_DIR = ROOT / "build"
APP_NAME = "RenpyAICompanion"
TARGET_FOLDER = DIST_DIR / APP_NAME
ZIP_PATH = DIST_DIR / f"{APP_NAME}-Windows-Portable.zip"

EXCLUDED_MODULES = [
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic",
    "PySide6.Qt3DAnimation",
    "PySide6.Qt3DExtras",
    "PySide6.QtQuick",
    "PySide6.QtQuickWidgets",
    "PySide6.QtQml",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtSql",
    "PySide6.QtTest",
    "PySide6.QtBluetooth",
    "PySide6.QtNfc",
    "PySide6.QtPositioning",
    "PySide6.QtLocation",
    "PySide6.QtSensors",
    "PySide6.QtSerialPort",
    "PySide6.QtWebChannel",
    "PySide6.QtWebSockets",
]


def ensure_pyinstaller(python_exe: str) -> None:
    check = subprocess.run([python_exe, "-m", "PyInstaller", "--version"], capture_output=True)
    if check.returncode == 0:
        return
    print("[1/4] Installing PyInstaller...")
    res = subprocess.run([python_exe, "-m", "pip", "install", "pyinstaller"])
    if res.returncode != 0:
        print("[1/4] Retrying PyInstaller install via Tsinghua mirror...")
        res = subprocess.run(
            [python_exe, "-m", "pip", "install", "pyinstaller", "-i", "https://pypi.tuna.tsinghua.edu.cn/simple"]
        )
        if res.returncode != 0:
            raise RuntimeError("Failed to install PyInstaller.")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--nopause", action="store_true", help="Unused CLI flag for batch wrapper compatibility")
    parser.add_argument("--no-pip", action="store_true", help="Skip pip check for PyInstaller")
    args = parser.parse_args()

    python_exe = sys.executable
    if not args.no_pip:
        ensure_pyinstaller(python_exe)

    print("[2/4] Cleaning previous build/dist artifacts...")
    for path in (BUILD_DIR, TARGET_FOLDER, ROOT / f"{APP_NAME}.spec"):
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        elif path.exists():
            path.unlink()
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()

    sep = ";" if os.name == "nt" else ":"
    cmd = [
        python_exe,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--name",
        APP_NAME,
        "--paths",
        str(APP_DIR),
        "--add-data",
        f"{APP_DIR / 'assets'}{sep}assets",
        "--add-data",
        f"{ROOT / 'renpy_patch'}{sep}renpy_patch",
        "--hidden-import",
        "markdown.extensions.fenced_code",
        "--hidden-import",
        "markdown.extensions.tables",
        "--hidden-import",
        "markdown.extensions.nl2br",
        "--copy-metadata",
        "httpx",
        "--copy-metadata",
        "httpcore",
        "--copy-metadata",
        "h11",
        "--copy-metadata",
        "anyio",
        "--copy-metadata",
        "idna",
        "--copy-metadata",
        "certifi",
        "--copy-metadata",
        "typing_extensions",
    ]
    for mod in EXCLUDED_MODULES:
        cmd.extend(["--exclude-module", mod])
    cmd.append(str(APP_DIR / "main.py"))

    print("[3/4] Running PyInstaller...")
    res = subprocess.run(cmd, cwd=str(ROOT))
    if res.returncode != 0:
        print("[Error] PyInstaller failed.")
        return res.returncode

    print("[4/4] Preparing clean portable folder & creating ZIP (excluding data/)...")
    patch_dst = TARGET_FOLDER / "renpy_patch"
    if patch_dst.exists():
        shutil.rmtree(patch_dst, ignore_errors=True)
    shutil.copytree(ROOT / "renpy_patch", patch_dst)

    for doc_name in ("README.md", "README_EN.md", "LICENSE", "THIRD_PARTY_LICENSES.txt"):
        src_doc = ROOT / doc_name
        if src_doc.exists():
            shutil.copy2(src_doc, TARGET_FOLDER / doc_name)

    # Strip GPL-only Qt modules (Qt Virtual Keyboard) before the zip is created
    # and fail the build if anything non-distributable survives. Sharing the
    # same code path as CI means a local build cannot accidentally ship a
    # non-compliant package either.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from release_guard import prune, verify

    removed = prune(TARGET_FOLDER)
    if removed:
        print(f"      stripped {len(removed)} non-distributable file(s)")
    verify(TARGET_FOLDER)

    DIST_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for file_path in sorted(TARGET_FOLDER.rglob("*")):
            if file_path.is_file():
                rel = file_path.relative_to(TARGET_FOLDER)
                zf.write(file_path, str(Path(APP_NAME) / rel))

    size_mb = ZIP_PATH.stat().st_size / (1024 * 1024)
    print("[5/5] Cleaning temporary build cache (build/ and .spec)...")
    for tmp_path in (BUILD_DIR, ROOT / f"{APP_NAME}.spec"):
        if tmp_path.is_dir():
            shutil.rmtree(tmp_path, ignore_errors=True)
        elif tmp_path.exists():
            tmp_path.unlink()
    print(f"[Done] Portable ZIP created: {ZIP_PATH} ({size_mb:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

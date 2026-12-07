<div align="center">

# Ren'Py AI Companion

**Language:** [简体中文](README.md) | **English**

A lightweight desktop AI reading companion built with PySide6 for **Ren'Py** visual novels.  
Designed primarily to make playing untranslated / raw Ren'Py games much easier—instead of manually copying unfamiliar words or screenshotting lines into an AI chat window, it automatically captures in-game dialogue and log context so you can ask questions anytime.

> This is an **unofficial third-party tool** built by an individual. It is not affiliated with, endorsed by, or connected to the Ren'Py engine, its developers, or any game publisher.
>
> **Platform:** Windows 10 / 11 (64-bit); the portable build needs no Python, the source build needs Python 3.11+.

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/UI-PySide6-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Vibe Coded](https://img.shields.io/badge/Built%20with-Google%20Antigravity%20%7C%20DeepSeek%20Harness-4285F4)](https://deepmind.google/)

</div>

---

## Preview

<p align="center">
  <img src="docs/images/preview_en.jpg" alt="Ren'Py AI Companion Preview" width="720">
</p>

---

## Why This Tool?

When reading a foreign-language Ren'Py visual novel, it's common to pause and wonder:
- What does this slang phrase, idiom, or tone actually mean in context?
- What is the real-world cultural, historical, or everyday background behind this reference or setting?
- How do the last few lines connect together in the story?

This companion pairs **automatic local Ren'Py text capture** with a **customizable AI chat client**, letting you ask anything naturally right alongside your game without tedious manual copy-pasting.

---

## Core Features

- **Automatic Dialogue & Log Sync**: Click **`🧩 Install Patch`** and drop or select your game's `.exe`, desktop shortcut (`.lnk`), Steam shortcut (`.url`), or root folder. While playing, the app syncs the active line and in-game dialogue log (including rollback and save/load state) automatically over a local loopback HTTP bridge (`127.0.0.1:18765`).
- **Flexible OpenAI-Compatible API Settings**: Use any OpenAI-compatible provider—freely configure Base URL, API Key, Model (with one-click model list fetch), multiple API presets, and custom system prompts.
- **Ask Anything Anytime**: Paste screenshots (`Ctrl+V`) or drag & drop images/files, optionally route images through a dedicated OCR model first, or use quick-fill chips (`Explain Line`, `Grammar & Idioms`).
- **Context Summaries, Worldbooks & Prompt Inspector**: Preview the exact dry-run prompt before sending (`🔍 Prompt Inspector`), organize Worldbooks (with SillyTavern JSON import), manually or optionally auto-summarize older floors (auto-summary is **off by default**), and press `Ctrl+K` to search and jump straight to any message floor.
- **Comfortable Companion UX**:
  - Clean light mode by default (`13px` font size, `✨` icon), instant live theme switching across 8 color palettes in Settings (no need to click Save), and custom app icon/emoji categories;
  - Switch between Chinese and English UI anytime (untouched default prompts switch automatically while user-edited prompts stay unchanged);
  - Custom frameless title bar with **📌 Always-on-Top** pin button right next to the window controls, 8-direction border resizing, and narrow floating companion mode (down to `260×360`);
  - Collapse the left sidebar via `☰` or simply drag its divider all the way left; drag the vertical dividers to freely resize both the extracted dialogue box and bottom input area (toggling `⚙` collapses options while keeping input box height unchanged);
  - Zoom fonts smoothly with touchpad pinch or `Ctrl + Wheel` / `Ctrl + +` / `Ctrl + -` / `Ctrl + 0` (can be toggled in Settings).

---

## Current Limitations

- **In-game choice menus are not captured yet**: Currently only dialogue lines and the dialogue log are synced. If you want to ask AI about on-screen choice buttons, simply paste a screenshot (`Ctrl+V`) into the input box.

---

## Disclaimer & Scope

1. **Built via Vibecoding**: The core features and codebase were developed with **Google Antigravity (Gemini 4 Hydrogen)** via **Vibecoding**, and further audited, refined, and compliance-hardened using **DeepSeek Harness**.
2. **Offline Single-Player Ren'Py Text Companion Only (No DLL Injection)**: This software is strictly an AI reading & discussion companion for offline **Ren'Py** visual novels. The [`.rpy`](renpy_patch/ai_companion_hook_v0.1.0.rpy) file is a plain-text Ren'Py script that reads displayed dialogue and `_history_list` via Ren'Py's built-in callbacks and forwards them over local loopback (`127.0.0.1:18765`). **It performs zero DLL injection or process memory tampering, is intended solely for single-player visual novel reading/language study, and must not be used with any online multiplayer or anti-cheat-protected games.**
3. **No Cracking, Cheating, or Tampering**: It does **not** modify the game's original asset files, alter gameplay logic or saves, bypass DRM/paywalls, or collect/upload any data anywhere other than the AI API endpoints you explicitly configure. Deleting chats or image messages also automatically deletes unused local attachment files.  
   To be precise: installing the patch **adds** a hook script (`.rpy`) to the game's `game/` folder, and the first run generates a matching `.rpyc` plus `ai_hook_status.txt`. Nothing pre-existing is rewritten; see "Uninstall / Restore the Game" below.
4. **Compliance & Privacy**: Intended solely for personal language learning, reading comprehension, and story discussion. Please respect the terms/copyright of your games and your AI API providers. API keys you enter are stored locally in `data/config.json`—never share your `data/` folder with others (use `https://` for remote endpoints and `http://` only for local loopback).

---

## Installation & Quick Start

### Option 1: Portable ZIP (Recommended — No Python Required)

1. Download `RenpyAICompanion-Windows-Portable.zip` from **Releases**.
2. **Extract the entire archive** to a writable folder (avoid read-only locations like `C:\Program Files\`) and double-click **`RenpyAICompanion.exe`**. All settings, worldbooks, chats, and attachments stay portable inside the `data/` folder right next to the `.exe`.
3. If Windows Defender / antivirus flags the unsigned `.exe`, or an older stripped-down Windows install lacks runtime DLLs, use **Option 2** below instead.

### Option 2: One-Click Run from Source

1. Click **Code → Download ZIP** on GitHub and extract it (or `git clone`; personal `data/` is excluded automatically).
2. Make sure **Python 3.11+** is installed (with `Add Python to PATH` checked).
3. Double-click **[`启动AI伴读.bat`](启动AI伴读.bat)** (the filename is Chinese; if it looks garbled on a non-Chinese system, use the equivalent [`start.bat`](start.bat)):
   - On the first run, it automatically creates `.venv`, installs dependencies from [`requirements.txt`](requirements.txt) (with automatic mirror fallback if PyPI is unreachable), and launches the app;
   - Subsequent runs launch directly in the background.

---

## 3-Step Setup: Connect Your Game & API

1. **Configure Your API**: Open **Settings (`⚙ 设置`) → 主 API / Main API**, enter your own `Base URL`, `API Key`, and model name, then click Save.
2. **Install the In-Game Hook**: Click **`🧩 加入补丁` (`Install Patch`)** in the sidebar and drop/select your game `.exe`, `.lnk` shortcut, Steam `.url` shortcut, or game root folder (copies [`ai_companion_hook_v0.1.0.rpy`](renpy_patch/ai_companion_hook_v0.1.0.rpy) into the game's `game/` folder).
3. **Launch / Restart the Game**: Once dialogue appears, the top status turns green and syncs the active line and history automatically.

> **Language Tip:** On first launch the app starts in Simplified Chinese Light Mode. To switch to English, open **设置 (`⚙ 设置`) → 外观与常规 → 界面语言 (Language)**, choose **English**, and click **保存**.

---

## Uninstall / Restore the Game

The tool does not stay attached to the game process and writes no registry keys. Three steps:

1. Close the companion app and the game.
2. **Delete the hook files from the game folder**: `<game root>/game/ai_companion_hook_v0.1.0.rpy`, plus the `.rpyc` and `ai_hook_status.txt` generated on first launch.
   - For Steam games you can instead use **Properties → Installed Files → Verify integrity of game files**, which removes these extra files.
3. Delete the app folder when you no longer need it (note that `data/` holds your API key and chat history — back it up first if you care about it).

---

## Project Layout

```text
.
├── app/                              # PySide6 desktop app source code
├── renpy_patch/                      # Ren'Py text-capture hook script (ai_companion_hook_v0.1.0.rpy)
├── scripts/                          # Setup/packaging scripts plus release_guard.py (licence gate)
├── docs/                             # Screenshots for README
├── .github/workflows/                # GitHub Actions release build workflow
├── data/                             # Runtime data (config, worldbooks, chat logs, attachments; not committed)
├── LICENSE                           # MIT License
├── THIRD_PARTY_LICENSES.txt          # Third-party notices + full LGPL/GPL/MPL/BSD/PSF/Apache texts
├── CHANGELOG.md                      # Release changelog
├── requirements.txt                  # Python dependencies
├── .gitignore                        # Excludes data/, .venv/, build/, and dist/
├── .gitattributes                    # Line-ending & binary normalization rules
├── start.bat                         # One-click setup & launcher (ASCII alias)
└── 启动AI伴读.bat                    # One-click environment setup & launcher
```

The extracted portable build (`RenpyAICompanion/`) has a different, runtime-only layout — no source and no scripts:

```text
RenpyAICompanion/
├── RenpyAICompanion.exe              # the application
├── README.md / README_EN.md / LICENSE / THIRD_PARTY_LICENSES.txt
├── renpy_patch/                      # the hook script, ready to copy into a game's game/
├── data/                             # created on first run (config, chats, attachments)
└── _internal/                        # Python runtime, Qt/PySide6 DLLs and plugins
```

---

## License

The source code of this project is released under the **[MIT License](LICENSE)** (a personal vibecoded utility provided as-is without warranty; free to use, modify, and redistribute with the license notice preserved).  
Runtime and dynamically linked third-party libraries bundled in the portable distribution (such as `PySide6` under `LGPL-3.0`, `httpx` / `Markdown` under `BSD-3-Clause`, and `certifi` under `MPL-2.0`) retain their respective licenses—see **[THIRD_PARTY_LICENSES.txt](THIRD_PARTY_LICENSES.txt)**.

The portable build also bundles the CPython runtime (PSF-2.0), OpenSSL (Apache-2.0) and the PyInstaller bootloader (GPLv2 + Bootloader Exception). Their **full licence texts, exact versions and source locations** all live in that same `THIRD_PARTY_LICENSES.txt`; **keep it with the ZIP if you redistribute the build**, otherwise the LGPL copy-of-licence requirement is not met.

Qt Virtual Keyboard is **not** included: Qt licenses that module under GPL-3.0 / commercial only, which is incompatible with this project's MIT license. [`scripts/release_guard.py`](scripts/release_guard.py) strips it during packaging and aborts the build if it ever reappears. `build_portable.py` calls it directly and CI runs it again, so a local build and an automated release take the same compliance path.

Verify a release build from the repository (pass the path to the built or extracted `RenpyAICompanion` directory):

```bash
python scripts/release_guard.py --check --dir dist/RenpyAICompanion
```

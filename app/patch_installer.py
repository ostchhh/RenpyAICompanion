import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

PATCH_VERSION = "v0.1.0"
PATCH_FILENAME = f"ai_companion_hook_{PATCH_VERSION}.rpy"


def _resolve_patch_source() -> Path:
    if getattr(sys, "frozen", False):
        exe_patch = Path(sys.executable).resolve().parent / "renpy_patch" / PATCH_FILENAME
        if exe_patch.exists():
            return exe_patch
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass) / "renpy_patch" / PATCH_FILENAME
    return Path(__file__).resolve().parent.parent / "renpy_patch" / PATCH_FILENAME


PATCH_SOURCE = _resolve_patch_source()


def resolve_shortcut_target(path: Path) -> Path:
    """Resolve a Windows .lnk shortcut to its target executable path."""
    if path.suffix.lower() != ".lnk":
        return path
    try:
        cmd = (
            "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:RENPY_LNK_PATH);"
            "Write-Output $s.TargetPath"
        )
        env = dict(os.environ)
        env["RENPY_LNK_PATH"] = str(path)
        kwargs: dict = {"text": True, "timeout": 5, "env": env}
        if hasattr(subprocess, "CREATE_NO_WINDOW"):
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", cmd],
            **kwargs,
        ).strip()
        if out and Path(out).exists():
            return Path(out)
    except Exception:
        pass
    return path


def resolve_steam_url_game_dir(url_path: Path) -> Path | None:
    """Resolve a Steam .url desktop shortcut (steam://rungameid/<id>) to its local install folder."""
    try:
        content = url_path.read_text(encoding="utf-8", errors="ignore")
        m = re.search(r"steam://rungameid/(\d+)", content, re.IGNORECASE)
        if not m:
            return None
        appid = m.group(1)

        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            steam_path_str, _ = winreg.QueryValueEx(key, "SteamPath")
        steam_root = Path(steam_path_str)

        lib_paths = [steam_root]
        vdf_path = steam_root / "steamapps" / "libraryfolders.vdf"
        if vdf_path.exists():
            vdf_text = vdf_path.read_text(encoding="utf-8", errors="ignore")
            for p_match in re.finditer(r'"path"\s+"([^"]+)"', vdf_text):
                lib = Path(p_match.group(1).replace("\\\\", "\\"))
                if lib.exists() and lib not in lib_paths:
                    lib_paths.append(lib)

        for lib in lib_paths:
            acf = lib / "steamapps" / f"appmanifest_{appid}.acf"
            if acf.exists():
                acf_text = acf.read_text(encoding="utf-8", errors="ignore")
                dir_m = re.search(r'"installdir"\s+"([^"]+)"', acf_text)
                if dir_m:
                    install_dir = dir_m.group(1).strip()
                    if (
                        not install_dir
                        or any(sep in install_dir for sep in ("/", "\\", ":"))
                        or install_dir in (".", "..")
                    ):
                        continue
                    common_dir = (lib / "steamapps" / "common").resolve()
                    game_root = (common_dir / install_dir).resolve()
                    if game_root.is_relative_to(common_dir) and game_root != common_dir and game_root.exists():
                        return game_root
    except Exception:
        pass
    return None


def find_renpy_game_dir(selected: Path) -> Path | None:
    """Locate the Ren'Py game/ directory from an .exe, .lnk, .url, or folder."""
    if selected.suffix.lower() == ".url":
        steam_root = resolve_steam_url_game_dir(selected)
        if steam_root and (steam_root / "game").is_dir():
            return steam_root / "game"
        return None

    target = resolve_shortcut_target(selected)
    if target.is_dir():
        if (target / "game").is_dir():
            return target / "game"
        if target.name.lower() == "game":
            return target
        return None

    parent = target.parent
    if (parent / "game").is_dir():
        return parent / "game"
    if parent.name.lower() == "game":
        return parent
    if (parent.parent / "game").is_dir():
        return parent.parent / "game"
    return None


def install_or_update_patch(selected_path: str, lang: str = "zh") -> tuple[str, str]:
    """Install or update ai_companion_hook_vX.Y.Z.rpy into the game's game/ directory."""
    if not PATCH_SOURCE.exists():
        msg = f"Patch source not found: {PATCH_SOURCE}" if lang == "en" else f"未找到补丁源文件：{PATCH_SOURCE}"
        return "error", msg

    sel = Path(selected_path)
    game_dir = find_renpy_game_dir(sel)
    if game_dir is None or not game_dir.is_dir():
        msg = (
            "Could not locate Ren'Py 'game/' folder.\nPlease drop or select the game executable (.exe / shortcut) or root folder."
            if lang == "en"
            else "未能识别到 Ren'Py 的 game/ 文件夹。\n请拖入或选择游戏图标（.exe / .lnk / Steam 快捷方式）或游戏根目录。"
        )
        return "error", msg

    target_file = game_dir / PATCH_FILENAME
    existing_rpy = list(game_dir.glob("ai_companion_hook*.rpy"))

    if target_file.exists():
        msg = (
            f"Latest patch ({PATCH_FILENAME}) is already installed! You can launch the game directly.\nDir: {game_dir}"
            if lang == "en"
            else f"此游戏已加入当前版本补丁（{PATCH_FILENAME}），无需重复操作，可以直接打开游戏了！\n目录：{game_dir}"
        )
        return "already_latest", msg

    # Write next to the target first: if the copy fails (read-only install,
    # antivirus lock, full disk) the previously installed patch is left intact
    # instead of being deleted before the replacement exists.
    had_old = len(existing_rpy) > 0
    tmp_file = target_file.with_name(target_file.name + ".tmp")
    try:
        shutil.copy2(PATCH_SOURCE, tmp_file)
        os.replace(tmp_file, target_file)
    except OSError as exc:
        try:
            tmp_file.unlink()
        except OSError:
            pass
        if lang == "en":
            msg = (
                f"Could not write the patch into:\n{game_dir}\n\n{exc}\n\n"
                "If the game is installed under Program Files or a protected Steam library, "
                "run this app as administrator, or copy the file there manually."
            )
        else:
            msg = (
                f"写入补丁失败：\n{game_dir}\n\n{exc}\n\n"
                "如果游戏安装在 Program Files 或受保护的 Steam 库目录，请以管理员身份运行本软件，"
                "或手动把补丁文件复制过去。"
            )
        return "error", msg

    for old_f in existing_rpy:
        if old_f.name == PATCH_FILENAME:
            continue
        try:
            old_f.unlink()
        except OSError:
            pass
    for old_rpyc in game_dir.glob("ai_companion_hook*.rpyc"):
        try:
            old_rpyc.unlink()
        except OSError:
            pass

    if had_old:
        msg = (
            f"Old patch removed and updated to {PATCH_FILENAME}!\nDir: {game_dir}\n\nYou can launch the game now."
            if lang == "en"
            else f"检测到旧版本补丁，已删除旧版并更新为 {PATCH_FILENAME}！\n目录：{game_dir}\n\n现在可以打开游戏了。"
        )
        return "updated", msg

    msg = (
        f"Patch {PATCH_FILENAME} installed successfully!\nDir: {game_dir}\n\nYou can launch the game now."
        if lang == "en"
        else f"已成功将补丁 {PATCH_FILENAME} 加入游戏！\n目录：{game_dir}\n\n现在可以打开游戏了。"
    )
    return "installed", msg

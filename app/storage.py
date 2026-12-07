import json
import os
import re
import shutil
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

# 所有数据均保存在程序目录 data/ 下，方便整体打包迁移
BASE_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent.parent
)
DATA_DIR = BASE_DIR / "data"
CHATS_DIR = DATA_DIR / "chats"
ATTACHMENTS_DIR = DATA_DIR / "attachments"
CONFIG_PATH = DATA_DIR / "config.json"
WORLDBOOKS_PATH = DATA_DIR / "worldbooks.json"

DEFAULT_SYSTEM_PROMPT = (
    "你是一个 Ren'Py 视觉小说伴读助手。"
    "用户平时自己阅读游戏原文，遇到看不懂的句子、俚语、文化背景或剧情细节时向你提问。"
    "请用自然、准确的中文解答，必要时结合游戏上下文解释语气、双关、文化典故或语法结构。"
    "回答请简洁清晰，重点突出。"
)

DEFAULT_SYSTEM_PROMPT_EN = (
    "You are an AI reading companion for Ren'Py visual novels. "
    "The user reads the original game script and asks you about unfamiliar sentences, idioms, cultural references, or story details. "
    "Please give clear, accurate explanations—referring to the game context when helpful to explain tone, wordplay, cultural allusions, or grammar. "
    "Keep your answers concise and well-structured."
)

DEFAULT_PRESET: dict[str, Any] = {
    "name": "默认预设",
    "api_base_url": "https://api.openai.com/v1",
    "api_key": "",
    "model": "gpt-4o-mini",
    "system_prompt": DEFAULT_SYSTEM_PROMPT,
}

DEFAULT_OCR_PROMPT = ""

DEFAULT_OCR_PRESET: dict[str, Any] = {
    "name": "默认 OCR 预设",
    "api_base_url": "https://api.openai.com/v1",
    "api_key": "",
    "model": "gpt-4o-mini",
    "prompt": DEFAULT_OCR_PROMPT,
}

DEFAULT_SUMMARY_PROMPT = (
    "请将以下对话记录精炼地总结为一段「前情提要」，保留关键的英文生词解释、语法要点、"
    "剧情上下文以及用户的核心疑问与结论，方便后续对话继续参考。"
    "要求条理清晰、重点突出、尽量节省字数。"
)

DEFAULT_SUMMARY_PROMPT_EN = (
    "Concisely summarize the following conversation into a 'Previously on...' recap. "
    "Preserve key vocabulary explanations, grammar notes, story context, and the user's core questions and takeaways for future reference. "
    "Keep it well-structured, focused, and token-efficient."
)


def sync_default_prompts_for_language(config: dict[str, Any], target_lang: str) -> bool:
    """Switch untouched built-in default prompts to target_lang; keep user-edited prompts intact."""
    lang = "en" if target_lang == "en" else "zh"
    src_sys = DEFAULT_SYSTEM_PROMPT.strip() if lang == "en" else DEFAULT_SYSTEM_PROMPT_EN.strip()
    dst_sys = DEFAULT_SYSTEM_PROMPT_EN if lang == "en" else DEFAULT_SYSTEM_PROMPT
    src_sum = DEFAULT_SUMMARY_PROMPT.strip() if lang == "en" else DEFAULT_SUMMARY_PROMPT_EN.strip()
    dst_sum = DEFAULT_SUMMARY_PROMPT_EN if lang == "en" else DEFAULT_SUMMARY_PROMPT

    changed = False
    if str(config.get("system_prompt", "")).strip() == src_sys:
        config["system_prompt"] = dst_sys
        changed = True
    for p in config.get("presets", []):
        if isinstance(p, dict) and str(p.get("system_prompt", "")).strip() == src_sys:
            p["system_prompt"] = dst_sys
            changed = True

    if str(config.get("summary_prompt", "")).strip() == src_sum:
        config["summary_prompt"] = dst_sum
        changed = True
    for sp in config.get("summary_presets", []):
        if isinstance(sp, dict) and str(sp.get("prompt", "")).strip() == src_sum:
            sp["prompt"] = dst_sum
            changed = True

    src_name = "玩家" if lang == "en" else "Player"
    dst_name = "Player" if lang == "en" else "玩家"
    if str(config.get("user_display_name", "")).strip() == src_name:
        config["user_display_name"] = dst_name
        changed = True

    return changed

DEFAULT_SUMMARY_PRESET: dict[str, Any] = {
    "name": "默认总结预设",
    "prompt": DEFAULT_SUMMARY_PROMPT,
}

DEFAULT_CONFIG: dict[str, Any] = {
    "api_base_url": "https://api.openai.com/v1",
    "api_key": "",
    "model": "gpt-4o-mini",
    "system_prompt": DEFAULT_SYSTEM_PROMPT,
    "active_preset": "默认预设",
    "presets": [dict(DEFAULT_PRESET)],
    "ocr_enabled": False,
    "ocr_api_base_url": "https://api.openai.com/v1",
    "ocr_api_key": "",
    "ocr_model": "gpt-4o-mini",
    "ocr_prompt": DEFAULT_OCR_PROMPT,
    "ocr_active_preset": "默认 OCR 预设",
    "ocr_presets": [dict(DEFAULT_OCR_PRESET)],
    "summary_prompt": DEFAULT_SUMMARY_PROMPT,
    "summary_active_preset": "默认总结预设",
    "summary_presets": [dict(DEFAULT_SUMMARY_PRESET)],
    "summary_api_preset": "__follow_main__",
    "auto_summary_enabled": False,
    "auto_summary_trigger": 100,
    "auto_summary_count": 90,
    "font_size": 13,
    "ui_language": "zh",
    "app_icon_type": "emoji",
    "app_icon_emoji": "✨",
    "app_icon_image": "",
    "icon_categories": [
        {
            "name": "常用",
            "icons": [
                {"type": "emoji", "value": "✨"},
                {"type": "emoji", "value": "🍂"},
                {"type": "emoji", "value": "🍁"},
                {"type": "emoji", "value": "🌿"},
                {"type": "emoji", "value": "🌸"},
            ],
        },
        {
            "name": "学习与AI",
            "icons": [
                {"type": "emoji", "value": "📖"},
                {"type": "emoji", "value": "📝"},
                {"type": "emoji", "value": "🤖"},
                {"type": "emoji", "value": "💡"},
                {"type": "emoji", "value": "🔍"},
            ],
        },
        {
            "name": "日常萌宠",
            "icons": [
                {"type": "emoji", "value": "😊"},
                {"type": "emoji", "value": "🐱"},
                {"type": "emoji", "value": "🦊"},
                {"type": "emoji", "value": "☕"},
                {"type": "emoji", "value": "🌙"},
            ],
        },
    ],
    "show_options_bar": True,
    "user_display_name": "玩家",
    "theme": "light",
    "context_count": 8,
    "context_card_height": 110,
    "font_zoom_shortcuts_enabled": True,
    "port": 18765,
    "always_on_top": False,
    "include_current_dialogue": True,
    "include_context_history": True,
    "include_current_choices": False,
    "bottom_panel_height": 155,
}


def ensure_data_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CHATS_DIR.mkdir(parents=True, exist_ok=True)
    ATTACHMENTS_DIR.mkdir(parents=True, exist_ok=True)


def load_config() -> dict[str, Any]:
    ensure_data_dirs()
    if not CONFIG_PATH.exists():
        save_config(DEFAULT_CONFIG)
        return json.loads(json.dumps(DEFAULT_CONFIG))
    try:
        with CONFIG_PATH.open("r", encoding="utf-8") as f:
            data = json.load(f)
        merged = json.loads(json.dumps(DEFAULT_CONFIG))
        merged.update(data)
        if not merged.get("presets"):
            merged["presets"] = [dict(DEFAULT_PRESET)]
            merged["active_preset"] = "默认预设"
        if not merged.get("ocr_presets"):
            merged["ocr_presets"] = [dict(DEFAULT_OCR_PRESET)]
            merged["ocr_active_preset"] = "默认 OCR 预设"
        if not merged.get("summary_presets"):
            merged["summary_presets"] = [dict(DEFAULT_SUMMARY_PRESET)]
            merged["summary_active_preset"] = "默认总结预设"
        sync_default_prompts_for_language(merged, str(merged.get("ui_language", "zh")))
        return merged
    except Exception:
        return json.loads(json.dumps(DEFAULT_CONFIG))


def _atomic_write_json(path: Path, data: Any) -> None:
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex[:6]}.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _safe_session_path(session_id: str) -> Path:
    safe_id = re.sub(r"[^A-Za-z0-9_-]", "", str(session_id or ""))
    if not safe_id:
        safe_id = uuid.uuid4().hex[:12]
    return CHATS_DIR / f"{safe_id}.json"


def save_config(config: dict[str, Any]) -> None:
    ensure_data_dirs()
    _atomic_write_json(CONFIG_PATH, config)


def resolve_summary_api(config: dict[str, Any]) -> tuple[str, str, str, str]:
    """Return (base_url, api_key, model, preset_label) for summary generation."""
    choice = config.get("summary_api_preset", "__follow_main__")
    if choice and choice != "__follow_main__":
        for p in config.get("presets", []):
            if p.get("name") == choice:
                return (
                    p.get("api_base_url", ""),
                    p.get("api_key", ""),
                    p.get("model", ""),
                    choice,
                )
    lang = str(config.get("ui_language", "zh"))
    follow_prefix = "Follow Main API" if lang == "en" else "跟随主API"
    default_preset = "Default" if lang == "en" else "默认预设"
    return (
        config.get("api_base_url", ""),
        config.get("api_key", ""),
        config.get("model", ""),
        f"{follow_prefix} ({config.get('active_preset', default_preset)})",
    )


def load_worldbooks() -> list[dict[str, Any]]:
    ensure_data_dirs()
    if not WORLDBOOKS_PATH.exists():
        default_books = [
            {
                "id": "default_wb",
                "name": "我的伴读风格设定",
                "enabled": False,
                "entries": [
                    {
                        "id": "e1",
                        "name": "温柔口语化讲解",
                        "enabled": True,
                        "position": "after_system",
                        "content": "请用轻松自然的口语风格向我讲解英文句子，重点标注地道俚语和角色情绪。",
                    }
                ],
            }
        ]
        save_worldbooks(default_books)
        return default_books
    try:
        with WORLDBOOKS_PATH.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_worldbooks(books: list[dict[str, Any]]) -> None:
    ensure_data_dirs()
    _atomic_write_json(WORLDBOOKS_PATH, books)


def import_worldbook_from_file(file_path: str, lang: str = "zh") -> dict[str, Any]:
    p = Path(file_path)
    if p.stat().st_size > 20 * 1024 * 1024:
        raise ValueError("File is too large (over 20 MB)." if lang == "en" else "文件过大（超过 20 MB）。")
    raw = json.loads(p.read_text(encoding="utf-8"))
    book_id = uuid.uuid4().hex[:10]

    if isinstance(raw, dict) and isinstance(raw.get("entries"), list):
        return {
            "id": book_id,
            "name": str(raw.get("name") or p.stem),
            "enabled": bool(raw.get("enabled", True)),
            "entries": [
                {
                    "id": uuid.uuid4().hex[:8],
                    "name": str(e.get("name", "Untitled Entry" if lang == "en" else "未命名条目")),
                    "enabled": bool(e.get("enabled", True)),
                    "position": str(e.get("position", "after_system")),
                    "content": str(e.get("content", "")),
                }
                for e in raw["entries"]
                if isinstance(e, dict)
            ],
        }

    if isinstance(raw, dict) and isinstance(raw.get("entries"), dict):
        entries_list = []
        for k in sorted(raw["entries"].keys(), key=lambda x: int(x) if str(x).isdigit() else 999999):
            e = raw["entries"][k]
            if not isinstance(e, dict):
                continue
            fallback_name = f"Entry {k}" if lang == "en" else f"条目 {k}"
            title = e.get("comment") or (", ".join(e.get("key") or []) if isinstance(e.get("key"), list) else "") or fallback_name
            entries_list.append(
                {
                    "id": uuid.uuid4().hex[:8],
                    "name": str(title),
                    "enabled": not bool(e.get("disable", False)),
                    "position": "after_system",
                    "content": str(e.get("content", "")),
                }
            )
        return {
            "id": book_id,
            "name": str(raw.get("name") or p.stem),
            "enabled": True,
            "entries": entries_list,
        }

    raise ValueError("Unrecognized worldbook JSON format." if lang == "en" else "无法识别的世界书 JSON 格式。")


def get_message_text(msg: dict[str, Any]) -> str:
    variants = msg.get("variants")
    if isinstance(variants, list) and variants:
        idx = int(msg.get("active_index", len(variants) - 1))
        idx = max(0, min(idx, len(variants) - 1))
        return str(variants[idx])
    return str(msg.get("text", ""))


def new_chat_session(title: str = "新对话") -> dict[str, Any]:
    ensure_data_dirs()
    now = datetime.now().isoformat(timespec="seconds")
    session = {
        "id": uuid.uuid4().hex[:12],
        "title": title,
        "archived": False,
        "summary_pointer": 0,
        "created_at": now,
        "updated_at": now,
        "messages": [],
    }
    save_chat_session(session)
    return session


def save_chat_session(session: dict[str, Any]) -> None:
    ensure_data_dirs()
    session["updated_at"] = datetime.now().isoformat(timespec="seconds")
    path = _safe_session_path(session.get("id", ""))
    _atomic_write_json(path, session)


def load_chat_session(session_id: str) -> dict[str, Any] | None:
    path = _safe_session_path(session_id)
    if not path.exists():
        return None
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def list_chat_sessions(include_archived: bool = False) -> list[dict[str, Any]]:
    ensure_data_dirs()
    sessions: list[dict[str, Any]] = []
    for path in CHATS_DIR.glob("*.json"):
        try:
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)
            if not include_archived and data.get("archived", False):
                continue
            sessions.append(data)
        except Exception:
            continue
    sessions.sort(key=lambda s: s.get("updated_at", ""), reverse=True)
    return sessions


def _collect_referenced_attachments(extra_keep_paths: list[str] | None = None) -> set[Path]:
    refs: set[Path] = set()
    if CHATS_DIR.exists():
        for p in CHATS_DIR.glob("*.json"):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                for msg in data.get("messages", []):
                    for att in msg.get("attachments") or []:
                        if att:
                            refs.add(Path(att).resolve())
            except Exception:
                continue
    if CONFIG_PATH.exists():
        try:
            cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if cfg.get("app_icon_image"):
                refs.add(Path(str(cfg["app_icon_image"])).resolve())
            for cat in cfg.get("icon_categories", []):
                for ic in cat.get("icons", []):
                    if ic.get("type") == "image" and ic.get("value"):
                        refs.add(Path(str(ic["value"])).resolve())
        except Exception:
            pass
    for kp in extra_keep_paths or []:
        if kp:
            refs.add(Path(kp).resolve())
    return refs


def cleanup_unused_attachments(
    candidate_paths: list[str] | None = None,
    extra_keep_paths: list[str] | None = None,
) -> int:
    """Delete unreferenced files inside ATTACHMENTS_DIR."""
    if not ATTACHMENTS_DIR.exists():
        return 0
    att_root = ATTACHMENTS_DIR.resolve()
    refs = _collect_referenced_attachments(extra_keep_paths)

    targets = [Path(p) for p in candidate_paths if p] if candidate_paths is not None else list(ATTACHMENTS_DIR.iterdir())
    deleted = 0
    for t in targets:
        try:
            rt = t.resolve()
            if rt.parent != att_root or not rt.is_file():
                continue
            if rt not in refs:
                rt.unlink()
                deleted += 1
        except Exception:
            continue
    return deleted


def delete_chat_session(session_id: str) -> None:
    path = _safe_session_path(session_id)
    removed_atts: list[str] = []
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            for msg in data.get("messages", []):
                removed_atts.extend(msg.get("attachments") or [])
        except Exception:
            pass
        path.unlink()
    if removed_atts:
        cleanup_unused_attachments(removed_atts)


def copy_attachment_to_data(src_path: str) -> str:
    ensure_data_dirs()
    src = Path(src_path)
    ext = src.suffix.lower()
    dest_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}{ext}"
    dest = ATTACHMENTS_DIR / dest_name
    shutil.copy2(src, dest)
    return str(dest)


def save_png_bytes_to_attachments(data: bytes) -> str:
    ensure_data_dirs()
    dest_name = f"paste_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.png"
    dest = ATTACHMENTS_DIR / dest_name
    dest.write_bytes(data)
    return str(dest)

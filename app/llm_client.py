import base64
import json
import mimetypes
import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from PySide6.QtCore import QThread, Signal

from storage import get_message_text

MAX_IMAGE_BYTES = 20 * 1024 * 1024
_ORPHAN_WORKERS: list[QThread] = []


def _is_valid_http_url(url: str) -> bool:
    parsed = urlparse(url.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def _is_local_http_url(url: str) -> bool:
    parsed = urlparse(url.strip())
    return (parsed.hostname or "").lower() in ("127.0.0.1", "localhost", "::1")


def detach_running_worker(worker: QThread | None) -> None:
    """Safely detach a still-running QThread when its parent dialog/window closes."""
    if worker is None:
        return
    try:
        worker.disconnect()
    except Exception:
        pass
    if worker.isRunning():
        worker.setParent(None)
        _ORPHAN_WORKERS.append(worker)
        worker.finished.connect(lambda w=worker: _ORPHAN_WORKERS.remove(w) if w in _ORPHAN_WORKERS else None)
    else:
        worker.deleteLater()

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
TEXT_EXTS = {
    ".txt", ".md", ".rpy", ".json", ".py", ".csv", ".log",
    ".yaml", ".yml", ".ini", ".cfg", ".xml", ".html", ".srt", ".ass",
}


def estimate_tokens(text: str) -> int:
    """Rough token estimator (~1 token per 2 CJK chars or 4 ASCII chars)."""
    if not text:
        return 0
    cjk = len(re.findall(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]", text))
    other = len(text) - cjk
    return max(1, int(cjk * 0.65 + other * 0.28))


def count_words(text: str) -> int:
    if not text:
        return 0
    # Count English words + individual CJK characters
    en_words = re.findall(r"[A-Za-z0-9_'-]+", text)
    cjk_chars = re.findall(r"[\u4e00-\u9fff]", text)
    return len(en_words) + len(cjk_chars)


def format_dialogue_line(entry: dict[str, str]) -> str:
    speaker = entry.get("speaker", "").strip()
    text = entry.get("text", "").strip()
    return f"{speaker}: {text}" if speaker else text


def get_enabled_worldbook_entries(worldbooks: list[dict[str, Any]]) -> list[dict[str, str]]:
    active: list[dict[str, str]] = []
    for wb in worldbooks:
        if not wb.get("enabled"):
            continue
        wb_name = wb.get("name", "世界书")
        for entry in wb.get("entries", []):
            if not entry.get("enabled"):
                continue
            content = str(entry.get("content", "")).strip()
            if content:
                active.append({
                    "book": wb_name,
                    "name": str(entry.get("name", "条目")),
                    "position": str(entry.get("position", "after_system")),
                    "content": content,
                })
    return active


def build_prompt_sections(
    system_prompt: str,
    worldbooks: list[dict[str, Any]],
    snapshot: dict[str, Any],
    include_current: bool,
    include_history: bool,
    include_choices: bool,
    history_count: int,
    session_messages: list[dict[str, Any]],
    pending_user_text: str | None = None,
    lang: str = "zh",
) -> list[dict[str, Any]]:
    """Build categorized prompt sections for both Prompt Inspector and API submission."""
    is_en = lang == "en"
    sections: list[dict[str, Any]] = []

    if system_prompt.strip():
        sections.append({
            "category": "System Prompt" if is_en else "预设提示词",
            "role": "system",
            "title": "System Prompt" if is_en else "默认系统提示词",
            "content": system_prompt.strip(),
            "tokens": estimate_tokens(system_prompt),
        })

    wb_entries = get_enabled_worldbook_entries(worldbooks)
    for wb in [e for e in wb_entries if e["position"] == "after_system"]:
        sections.append({
            "category": "Worldbook" if is_en else "世界书",
            "role": "system",
            "title": f"{wb['book']} · {wb['name']}",
            "content": wb["content"],
            "tokens": estimate_tokens(wb["content"]),
        })

    if include_history:
        history = snapshot.get("history") or []
        recent = history[-history_count:] if history_count > 0 else []
        if recent:
            lines = [format_dialogue_line(item) for item in recent]
            content = "【前文上下文】\n" + "\n".join(lines)
            sections.append({
                "category": "Game Context" if is_en else "游戏上下文",
                "role": "system",
                "title": f"Previous Context ({len(recent)} lines)" if is_en else f"前文上下文 ({len(recent)} 句)",
                "content": content,
                "tokens": estimate_tokens(content),
            })

    if include_current:
        cur = snapshot.get("current_dialogue")
        if cur:
            content = "【当前页面对话】\n" + format_dialogue_line(cur)
            sections.append({
                "category": "Current Line" if is_en else "当前页面句子",
                "role": "system",
                "title": "Current Dialogue" if is_en else "当前页面对话",
                "content": content,
                "tokens": estimate_tokens(content),
            })

    if include_choices:
        ch = snapshot.get("current_choices")
        if ch and ch.get("choices"):
            lines = []
            if ch.get("prompt"):
                lines.append(f"提示语：{ch['prompt']}")
            for idx, opt in enumerate(ch["choices"], start=1):
                lines.append(f"{idx}. {opt}")
            content = "【当前页面选项】\n" + "\n".join(lines)
            sections.append({
                "category": "Current Choices" if is_en else "当前页面选项",
                "role": "system",
                "title": f"Current Choices ({len(ch['choices'])})" if is_en else f"当前选项 ({len(ch['choices'])} 项)",
                "content": content,
                "tokens": estimate_tokens(content),
            })

    for wb in [e for e in wb_entries if e["position"] == "after_context"]:
        sections.append({
            "category": "Worldbook" if is_en else "世界书",
            "role": "system",
            "title": f"{wb['book']} · {wb['name']}",
            "content": wb["content"],
            "tokens": estimate_tokens(wb["content"]),
        })

    for idx, msg in enumerate(session_messages):
        if msg.get("hidden", False):
            continue
        role = msg.get("role", "user")
        text = get_message_text(msg)
        atts = msg.get("attachments") or []
        ocr_text = str(msg.get("ocr_text", "")).strip()
        display_text = text
        if ocr_text:
            display_text += f"\n\n【图片 OCR 识别内容】\n{ocr_text}"
        elif atts:
            is_last = idx == len(session_messages) - 1
            if is_last:
                display_text += "\n" + "\n".join(f"[附件: {Path(a).name}]" for a in atts)
            else:
                display_text += "\n" + "\n".join(f"[历史图片/附件已略过以节省Token: {Path(a).name}]" for a in atts)
        if is_en:
            cat = "Summary" if msg.get("is_summary") else ("User Input" if role == "user" else "AI Reply")
            title_str = f"#{idx} ({cat})"
        else:
            cat = "前情总结" if msg.get("is_summary") else ("用户输入" if role == "user" else "AI 输出")
            title_str = f"#{idx} 楼 ({cat})"
        sections.append({
            "category": cat,
            "role": role,
            "title": title_str,
            "content": display_text.strip(),
            "tokens": estimate_tokens(display_text),
        })

    if pending_user_text is not None and pending_user_text.strip():
        sections.append({
            "category": "Pending Input" if is_en else "当前输入",
            "role": "user",
            "title": "Current Input to Send" if is_en else "本次待发送输入",
            "content": pending_user_text.strip(),
            "tokens": estimate_tokens(pending_user_text),
        })

    return sections


def encode_file_to_content_parts(file_path: str) -> list[dict[str, Any]]:
    path = Path(file_path)
    if not path.exists():
        return [{"type": "text", "text": f"[附件缺失: {path.name}]"}]

    ext = path.suffix.lower()
    if ext in IMAGE_EXTS:
        if path.stat().st_size > MAX_IMAGE_BYTES:
            return [{"type": "text", "text": f"[图片过大（超过 20 MB），已跳过: {path.name}]"}]
        mime, _ = mimetypes.guess_type(str(path))
        if not mime:
            mime = "image/png"
        b64 = base64.b64encode(path.read_bytes()).decode("ascii")
        return [{"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]

    if ext in TEXT_EXTS or path.stat().st_size < 200_000:
        try:
            content = path.read_text(encoding="utf-8")
            if len(content) > 30_000:
                content = content[:30_000] + "\n...[文件内容过长，已截断]"
            return [{"type": "text", "text": f"【附件文件: {path.name}】\n```\n{content}\n```"}]
        except Exception:
            pass

    return [{"type": "text", "text": f"[不支持直接读取二进制文件: {path.name} ({path.stat().st_size} bytes)]"}]


def build_api_messages(
    system_prompt: str,
    worldbooks: list[dict[str, Any]],
    snapshot: dict[str, Any],
    include_current: bool,
    include_history: bool,
    include_choices: bool,
    history_count: int,
    session_messages: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    sections = build_prompt_sections(
        system_prompt=system_prompt,
        worldbooks=worldbooks,
        snapshot=snapshot,
        include_current=include_current,
        include_history=include_history,
        include_choices=include_choices,
        history_count=history_count,
        session_messages=[],
    )
    sys_parts = [s["content"] for s in sections if s["role"] == "system" and s["content"]]
    api_msgs: list[dict[str, Any]] = []
    if sys_parts:
        api_msgs.append({"role": "system", "content": "\n\n".join(sys_parts)})

    for idx, msg in enumerate(session_messages):
        if msg.get("hidden", False):
            continue
        role = msg["role"]
        text = get_message_text(msg)
        attachments = msg.get("attachments") or []
        ocr_text = str(msg.get("ocr_text", "")).strip()

        if role == "user" and ocr_text:
            # Already OCR'd: send pure text only, never re-send image_url
            combined = f"{text}\n\n【图片 OCR 识别内容】\n{ocr_text}".strip()
            api_msgs.append({"role": "user", "content": combined})
        elif role == "user" and attachments:
            is_latest_msg = idx == len(session_messages) - 1
            parts: list[dict[str, Any]] = []
            if text.strip():
                parts.append({"type": "text", "text": text})
            for att_path in attachments:
                p = Path(att_path)
                if p.suffix.lower() in IMAGE_EXTS and not is_latest_msg:
                    # Past turn image without OCR text: never re-upload image_url to save tokens
                    parts.append({"type": "text", "text": f"[历史图片已略过重复上传: {p.name}]"})
                else:
                    parts.extend(encode_file_to_content_parts(att_path))
            api_msgs.append({"role": "user", "content": parts})
        else:
            api_msgs.append({"role": role, "content": text})

    return api_msgs


class OcrWorker(QThread):
    """Calls dedicated OCR vision model to extract text from image attachments."""

    ocr_done = Signal(str)
    ocr_failed = Signal(str)

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        ocr_prompt: str,
        image_paths: list[str],
        lang: str = "zh",
    ) -> None:
        super().__init__()
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key.strip()
        self.model = model.strip()
        self.ocr_prompt = ocr_prompt.strip()
        self.image_paths = image_paths
        self.lang = lang

    def run(self) -> None:
        is_en = self.lang == "en"
        if not _is_valid_http_url(self.base_url) or (not self.api_key and not _is_local_http_url(self.base_url)):
            self.ocr_failed.emit(
                "Please configure a valid OCR API Base URL and API Key."
                if is_en
                else "OCR 模型未配置有效的 API Base URL 或 API Key。"
            )
            return

        parts: list[dict[str, Any]] = []
        if self.ocr_prompt:
            parts.append({"type": "text", "text": self.ocr_prompt})
        for p in self.image_paths:
            parts.extend(encode_file_to_content_parts(p))

        endpoint = f"{self.base_url}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": parts}],
            "stream": False,
        }
        try:
            with httpx.Client(timeout=httpx.Timeout(60.0, connect=15.0)) as client:
                resp = client.post(endpoint, headers=headers, json=payload)
                if resp.status_code >= 400:
                    prefix = "OCR request failed" if is_en else "OCR 请求失败"
                    self.ocr_failed.emit(f"{prefix} (HTTP {resp.status_code}): {resp.text[:300]}")
                    return
                data = resp.json()
                choices = data.get("choices") or []
                if not choices:
                    self.ocr_failed.emit("OCR returned an empty response." if is_en else "OCR 返回为空。")
                    return
                content = (choices[0].get("message") or {}).get("content", "")
                self.ocr_done.emit(str(content).strip())
        except Exception as exc:
            self.ocr_failed.emit(f"OCR request error: {exc}" if is_en else f"OCR 请求出错：{exc}")


class FetchModelsWorker(QThread):
    models_loaded = Signal(list)
    failed = Signal(str)

    def __init__(self, base_url: str, api_key: str, lang: str = "zh") -> None:
        super().__init__()
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key.strip()
        self.lang = lang

    def run(self) -> None:
        is_en = self.lang == "en"
        if not _is_valid_http_url(self.base_url):
            self.failed.emit(
                "Please enter a valid API Base URL (http:// or https://)."
                if is_en
                else "请先填写有效的 API Base URL（http:// 或 https://）。"
            )
            return
        endpoint = f"{self.base_url}/models"
        headers = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        try:
            with httpx.Client(timeout=httpx.Timeout(15.0, connect=10.0)) as client:
                resp = client.get(endpoint, headers=headers)
                if resp.status_code >= 400:
                    prefix = "Failed to fetch models" if is_en else "获取模型列表失败"
                    self.failed.emit(f"{prefix} (HTTP {resp.status_code}): {resp.text[:300]}")
                    return
                data = resp.json()
                items = data.get("data") if isinstance(data, dict) else None
                if not isinstance(items, list):
                    self.failed.emit(
                        "Response does not contain a 'data' model list."
                        if is_en
                        else "接口返回格式不包含 models data 列表。"
                    )
                    return
                ids = sorted({str(m.get("id", "")).strip() for m in items if isinstance(m, dict) and m.get("id")})
                if not ids:
                    self.failed.emit("Model list is empty." if is_en else "模型列表为空。")
                    return
                self.models_loaded.emit(ids)
        except Exception as exc:
            self.failed.emit(f"Error fetching models: {exc}" if is_en else f"获取模型列表出错：{exc}")


class ChatStreamWorker(QThread):
    chunk_received = Signal(str)
    finished_ok = Signal(str, dict, float)  # full_text, usage_dict, elapsed_sec
    failed = Signal(str, float)

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        messages: list[dict[str, Any]],
        lang: str = "zh",
    ) -> None:
        super().__init__()
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key.strip()
        self.model = model.strip()
        self.messages = messages
        self.lang = lang
        self._cancelled = False
        self._active_client: httpx.Client | None = None

    def cancel(self) -> None:
        self._cancelled = True
        client = self._active_client
        if client is not None:
            try:
                client.close()
            except Exception:
                pass

    def run(self) -> None:
        t0 = time.perf_counter()
        is_en = self.lang == "en"
        if not _is_valid_http_url(self.base_url):
            self.failed.emit(
                "Please configure a valid API Base URL (http:// or https://) in Settings."
                if is_en
                else "请先在「⚙ 设置」中填写有效的 API Base URL（http:// 或 https://）。",
                0.0,
            )
            return
        if not self.api_key and not _is_local_http_url(self.base_url):
            self.failed.emit(
                "Please enter your API Key in Settings (bottom-left)."
                if is_en
                else "请先在左下角「⚙ 设置」中填写 API Key。",
                0.0,
            )
            return

        endpoint = f"{self.base_url}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": self.messages,
            "stream": True,
            "stream_options": {"include_usage": True},
        }

        collected: list[str] = []
        usage_info: dict[str, int] = {}
        try:
            with httpx.Client(timeout=httpx.Timeout(60.0, connect=15.0)) as client:
                self._active_client = client
                with client.stream("POST", endpoint, headers=headers, json=payload) as resp:
                    if resp.status_code == 400:
                        # Retry without stream_options if provider rejects it
                        body_err = resp.read().decode("utf-8", errors="replace")
                        if "stream_options" in body_err:
                            payload.pop("stream_options", None)
                            with client.stream("POST", endpoint, headers=headers, json=payload) as resp2:
                                if resp2.status_code >= 400:
                                    err2 = resp2.read().decode("utf-8", errors="replace")
                                    prefix = "API request failed" if is_en else "API 请求失败"
                                    self.failed.emit(
                                        f"{prefix} (HTTP {resp2.status_code}):\n{err2[:500]}",
                                        round(time.perf_counter() - t0, 1),
                                    )
                                    return
                                self._consume_stream(resp2, collected, usage_info)
                            elapsed = round(time.perf_counter() - t0, 1)
                            self.finished_ok.emit("".join(collected), usage_info, elapsed)
                            return
                        prefix = "API request failed" if is_en else "API 请求失败"
                        self.failed.emit(f"{prefix} (HTTP 400):\n{body_err[:500]}", round(time.perf_counter() - t0, 1))
                        return

                    if resp.status_code >= 400:
                        body = resp.read().decode("utf-8", errors="replace")
                        prefix = "API request failed" if is_en else "API 请求失败"
                        self.failed.emit(
                            f"{prefix} (HTTP {resp.status_code}):\n{body[:500]}",
                            round(time.perf_counter() - t0, 1),
                        )
                        return

                    self._consume_stream(resp, collected, usage_info)

            elapsed = round(time.perf_counter() - t0, 1)
            self.finished_ok.emit("".join(collected), usage_info, elapsed)
        except Exception as exc:
            elapsed = round(time.perf_counter() - t0, 1)
            if self._cancelled:
                self.finished_ok.emit("".join(collected), usage_info, elapsed)
            else:
                prefix = "Request error: " if is_en else "请求出错："
                self.failed.emit(f"{prefix}{exc}", elapsed)
        finally:
            self._active_client = None

    def _consume_stream(self, resp: httpx.Response, collected: list[str], usage_info: dict[str, int]) -> None:
        ctype = resp.headers.get("content-type", "").lower()
        if "application/json" in ctype and "text/event-stream" not in ctype:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                obj = json.loads(raw)
                u = obj.get("usage")
                if isinstance(u, dict):
                    for k in ("prompt_tokens", "completion_tokens", "total_tokens"):
                        if u.get(k) is not None:
                            usage_info[k] = int(u[k])
                choices = obj.get("choices") or []
                if choices:
                    content = (choices[0].get("message") or {}).get("content", "")
                    if content:
                        collected.append(str(content))
                        self.chunk_received.emit(str(content))
            except Exception:
                pass
            return

        for line in resp.iter_lines():
            if self._cancelled:
                break
            if not line or not line.startswith("data:"):
                continue
            data_str = line[5:].strip()
            if data_str == "[DONE]":
                break
            try:
                chunk_obj = json.loads(data_str)
            except Exception:
                continue

            if isinstance(chunk_obj.get("usage"), dict):
                u = chunk_obj["usage"]
                if u.get("prompt_tokens") is not None:
                    usage_info["prompt_tokens"] = int(u["prompt_tokens"])
                if u.get("completion_tokens") is not None:
                    usage_info["completion_tokens"] = int(u["completion_tokens"])
                if u.get("total_tokens") is not None:
                    usage_info["total_tokens"] = int(u["total_tokens"])

            choices = chunk_obj.get("choices") or []
            if not choices:
                continue
            delta = choices[0].get("delta") or {}
            content = delta.get("content")
            if content:
                collected.append(content)
                self.chunk_received.emit(content)

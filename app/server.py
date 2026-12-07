import json
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from PySide6.QtCore import QObject, Signal


class GameStateStore:
    """Thread-safe store preserving full session history while syncing rollback & S/L with Ren'Py log."""

    def __init__(self, max_history: int = 5000) -> None:
        self._lock = threading.RLock()
        self.max_history = max_history
        self.current_dialogue: dict[str, str] | None = None
        self.history: list[dict[str, str]] = []
        self.current_choices: dict[str, Any] | None = None
        self.last_event_type: str | None = None

    def _now_str(self) -> str:
        return datetime.now().strftime("%m-%d %H:%M:%S")

    def _full_timeline(self) -> list[dict[str, str]]:
        tl = list(self.history)
        if self.current_dialogue is not None:
            tl.append(self.current_dialogue)
        return tl

    def _set_timeline(self, timeline: list[dict[str, str]]) -> None:
        if not timeline:
            self.history = []
            self.current_dialogue = None
        else:
            trimmed = timeline[-self.max_history :]
            self.history = trimmed[:-1]
            self.current_dialogue = trimmed[-1]

    def _sync_with_in_game_history(
        self,
        in_game_history: list[dict[str, Any]] | None,
        cur_speaker: str,
        cur_text: str,
        reset_all: bool = False,
    ) -> bool:
        """Merge in_game_history with stored timeline:
        - If reset_all (S/L load_reset), replace timeline completely with the loaded save's log.
        - Otherwise, find anchor overlap so earlier pages (e.g. 60..179) are preserved,
          while rollback/branching from anchor onwards (e.g. 90_opt2..100) replaces abandoned lines!
        """
        if not isinstance(in_game_history, list):
            return False
        if not in_game_history and not reset_all:
            return False

        now = self._now_str()
        existing_tl = self._full_timeline()
        existing_times: dict[tuple[str, str], str] = {
            (e.get("speaker", ""), e.get("text", "")): e.get("time", now) for e in existing_tl
        }

        incoming: list[dict[str, str]] = []
        for item in in_game_history:
            sp = str(item.get("speaker") or "").strip()
            tx = str(item.get("text") or "").strip()
            if not tx:
                continue
            incoming.append({
                "speaker": sp,
                "text": tx,
                "time": existing_times.get((sp, tx), now),
            })

        if cur_text and (
            not incoming or incoming[-1]["speaker"] != cur_speaker or incoming[-1]["text"] != cur_text
        ):
            incoming.append({
                "speaker": cur_speaker,
                "text": cur_text,
                "time": existing_times.get((cur_speaker, cur_text), now),
            })

        if reset_all or not existing_tl or not incoming:
            self._set_timeline(incoming)
            return True

        # Find where incoming[0] (or a 2-line prefix) aligns in existing_tl
        existing_keys = [(e.get("speaker", ""), e.get("text", "")) for e in existing_tl]
        incoming_keys = [(e["speaker"], e["text"]) for e in incoming]

        anchor_idx = None
        if len(incoming_keys) >= 2:
            pair = (incoming_keys[0], incoming_keys[1])
            for i in range(len(existing_keys) - 1, 0, -1):
                if (existing_keys[i - 1], existing_keys[i]) == pair:
                    anchor_idx = i - 1
                    break

        if anchor_idx is None:
            first_key = incoming_keys[0]
            for i in range(len(existing_keys) - 1, -1, -1):
                if existing_keys[i] == first_key:
                    anchor_idx = i
                    break

        if anchor_idx is not None:
            merged = existing_tl[:anchor_idx] + incoming
        else:
            # No overlap found (e.g. jumped far or fresh log): keep incoming
            merged = incoming

        self._set_timeline(merged)
        return True

    def load_reset(
        self,
        speaker: str,
        text: str,
        in_game_history: list[dict[str, Any]] | None,
    ) -> dict[str, Any]:
        with self._lock:
            self._sync_with_in_game_history(
                in_game_history if isinstance(in_game_history, list) else [],
                speaker.strip(),
                text.strip(),
                reset_all=True,
            )
            self.current_choices = None
            self.last_event_type = "load_reset"
            return self.snapshot()

    def update_dialogue(
        self,
        speaker: str,
        text: str,
        in_game_history: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            sp = speaker.strip()
            tx = text.strip()
            if not self._sync_with_in_game_history(in_game_history, sp, tx, reset_all=False):
                entry = {"speaker": sp, "text": tx, "time": self._now_str()}
                if (
                    not self.current_dialogue
                    or self.current_dialogue["speaker"] != entry["speaker"]
                    or self.current_dialogue["text"] != entry["text"]
                ):
                    if self.current_dialogue is not None:
                        self.history.append(self.current_dialogue)
                        if len(self.history) > self.max_history:
                            self.history = self.history[-self.max_history :]
                    self.current_dialogue = entry
            self.last_event_type = "dialogue"
            return self.snapshot()

    def sync_history(
        self,
        speaker: str,
        text: str,
        in_game_history: list[dict[str, Any]] | None,
    ) -> dict[str, Any]:
        with self._lock:
            self._sync_with_in_game_history(in_game_history, speaker.strip(), text.strip(), reset_all=False)
            self.last_event_type = "history_sync"
            return self.snapshot()

    def update_choices(self, prompt: str, choices: list[str]) -> dict[str, Any]:
        with self._lock:
            self.current_choices = {
                "prompt": prompt.strip(),
                "choices": [c.strip() for c in choices if c.strip()],
            }
            self.last_event_type = "choice"
            return self.snapshot()

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "current_dialogue": dict(self.current_dialogue) if self.current_dialogue else None,
                "history": list(self.history),
                "current_choices": (
                    {
                        "prompt": self.current_choices["prompt"],
                        "choices": list(self.current_choices["choices"]),
                    }
                    if self.current_choices
                    else None
                ),
                "last_event_type": self.last_event_type,
            }


class GameEventBridge(QObject):
    state_updated = Signal(dict)
    server_error = Signal(str)


class _QuietThreadingHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class RenpyHTTPServer:
    """Local HTTP server listening for events from ai_companion_hook.rpy."""

    def __init__(self, port: int, store: GameStateStore, bridge: GameEventBridge, lang: str = "zh") -> None:
        self.port = port
        self.store = store
        self.bridge = bridge
        self.lang = lang
        self._httpd: _QuietThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        store = self.store
        bridge = self.bridge

        class Handler(BaseHTTPRequestHandler):
            MAX_BODY_BYTES = 4 * 1024 * 1024

            def do_POST(self) -> None:
                if self.path != "/renpy_event":
                    self.send_response(404)
                    self.end_headers()
                    return
                if self.headers.get("Origin") or self.headers.get("Sec-Fetch-Site"):
                    self.send_response(403)
                    self.end_headers()
                    return
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError:
                    self.send_response(400)
                    self.end_headers()
                    return
                if length < 0 or length > self.MAX_BODY_BYTES:
                    self.send_response(413 if length > self.MAX_BODY_BYTES else 400)
                    self.end_headers()
                    return
                try:
                    raw = self.rfile.read(length)
                    payload = json.loads(raw.decode("utf-8"))
                    if not isinstance(payload, dict):
                        raise ValueError("Payload must be a JSON object")
                    event = payload.get("event")
                    raw_hist = payload.get("in_game_history")
                    hist_list = [x for x in raw_hist if isinstance(x, dict)] if isinstance(raw_hist, list) else None
                    if event == "dialogue":
                        snap = store.update_dialogue(
                            str(payload.get("speaker") or ""),
                            str(payload.get("text") or ""),
                            hist_list,
                        )
                        bridge.state_updated.emit(snap)
                    elif event == "history_sync":
                        snap = store.sync_history(
                            str(payload.get("speaker") or ""),
                            str(payload.get("text") or ""),
                            hist_list,
                        )
                        bridge.state_updated.emit(snap)
                    elif event == "load_reset":
                        snap = store.load_reset(
                            str(payload.get("speaker") or ""),
                            str(payload.get("text") or ""),
                            hist_list,
                        )
                        bridge.state_updated.emit(snap)
                    elif event == "choice":
                        raw_choices = payload.get("choices")
                        choices_list = [str(c) for c in raw_choices] if isinstance(raw_choices, list) else []
                        snap = store.update_choices(
                            str(payload.get("prompt") or ""),
                            choices_list,
                        )
                        bridge.state_updated.emit(snap)
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"ok":true}')
                except Exception as exc:
                    self.send_response(400)
                    self.end_headers()
                    self.wfile.write(str(exc).encode("utf-8", errors="ignore"))

            def do_GET(self) -> None:
                if self.path == "/health":
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"status":"ok"}')
                    return
                self.send_response(404)
                self.end_headers()

            def log_message(self, format: str, *args: Any) -> None:
                return

        try:
            self._httpd = _QuietThreadingHTTPServer(("127.0.0.1", self.port), Handler)
            self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
            self._thread.start()
        except Exception as exc:
            err_msg = (
                f"Failed to listen on local port {self.port}: {exc}"
                if self.lang == "en"
                else f"本地监听端口 {self.port} 启动失败：{exc}"
            )
            self.bridge.server_error.emit(err_msg)

    def stop(self, wait: bool = False) -> None:
        httpd = self._httpd
        thread = self._thread
        self._httpd = None
        self._thread = None
        if httpd is not None:
            def _close_bg():
                try:
                    httpd.shutdown()
                    httpd.server_close()
                except Exception:
                    pass
            if wait:
                _close_bg()
                if thread is not None and thread.is_alive():
                    thread.join(timeout=1.0)
            else:
                threading.Thread(target=_close_bg, daemon=True).start()

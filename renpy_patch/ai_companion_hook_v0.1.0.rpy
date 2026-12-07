# AI Companion Hook for Ren'Py (适用于所有 Ren'Py 视觉小说)
# 使用方法：通过软件「加入补丁」安装，或将本文件复制到游戏目录下的 game/ 文件夹中即可
# 会在 game/ 下生成 ai_hook_status.txt 用于确认补丁是否成功加载。

init 999 python:
    import codecs
    import json
    import os
    import re
    import threading

    try:
        import urllib.request as _ai_urllib
    except ImportError:
        import urllib2 as _ai_urllib

    _AI_COMPANION_URL = "http://127.0.0.1:18765/renpy_event"
    _AI_TAG_RE = re.compile(r"\{/?[^}]*\}")
    _AI_LAST_SENT = {"type": None, "speaker": None, "text": None, "history_sig": None}
    _AI_LAST_RAW_SIG = None
    _AI_STATUS_LOGGED = {"sent": False, "err": False}
    try:
        _AI_STR_TYPES = (basestring,)
    except NameError:
        _AI_STR_TYPES = (str,)

    def _ai_write_status(msg):
        try:
            log_path = os.path.join(renpy.config.gamedir, "ai_hook_status.txt")
            with codecs.open(log_path, "a", encoding="utf-8") as f:
                f.write(msg + "\n")
        except Exception:
            pass

    def _ai_clean_text(raw_text):
        if raw_text is None:
            return ""
        try:
            text = renpy.substitute(raw_text)
        except Exception:
            text = raw_text if isinstance(raw_text, _AI_STR_TYPES) else str(raw_text)

        text = text.replace("{{", "\x00LBRACE\x00").replace("}}", "\x00RBRACE\x00")
        text = _AI_TAG_RE.sub("", text)
        text = text.replace("\x00LBRACE\x00", "{").replace("\x00RBRACE\x00", "}")
        text = re.sub(r"[ \t]+", " ", text).strip()
        return text

    def _ai_extract_speaker(who):
        if who is None:
            return ""
        try:
            if isinstance(who, _AI_STR_TYPES):
                return _ai_clean_text(who)
        except Exception:
            pass
        name = getattr(who, "name", None)
        if name:
            return _ai_clean_text(name)
        return ""

    def _ai_get_in_game_history(limit=300):
        """Read Ren'Py's built-in _history_list so rollback & load match the in-game Log."""
        items = []
        try:
            hl = getattr(renpy.store, "_history_list", None)
            if not hl:
                return items
            for entry in hl[-limit:]:
                who = getattr(entry, "who", None)
                what = getattr(entry, "what", None)
                sp = _ai_clean_text(who) if who else ""
                tx = _ai_clean_text(what) if what else ""
                if tx:
                    items.append({"speaker": sp, "text": tx})
        except Exception:
            pass
        return items

    def _ai_post_async(payload):
        def _worker():
            try:
                data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                req = _ai_urllib.Request(
                    _AI_COMPANION_URL,
                    data=data,
                    headers={"Content-Type": "application/json; charset=utf-8"},
                )
                opener = _ai_urllib.build_opener(_ai_urllib.ProxyHandler({}))
                opener.open(req, timeout=0.8).close()
                if not _AI_STATUS_LOGGED["sent"]:
                    _AI_STATUS_LOGGED["sent"] = True
                    _ai_write_status("[OK] First event sent successfully to " + _AI_COMPANION_URL)
            except Exception as exc:
                if not _AI_STATUS_LOGGED["err"]:
                    _AI_STATUS_LOGGED["err"] = True
                    _ai_write_status("[WARN] Send failed (is AI companion running?): " + repr(exc))

        t = threading.Thread(target=_worker)
        t.daemon = True
        t.start()

    def _ai_emit_dialogue(who, what, interact=True):
        if not interact:
            return
        speaker = _ai_extract_speaker(who)
        text = _ai_clean_text(what)
        if text and (
            _AI_LAST_SENT["type"] != "dialogue"
            or _AI_LAST_SENT["speaker"] != speaker
            or _AI_LAST_SENT["text"] != text
        ):
            _AI_LAST_SENT["type"] = "dialogue"
            _AI_LAST_SENT["speaker"] = speaker
            _AI_LAST_SENT["text"] = text
            history = _ai_get_in_game_history()
            _AI_LAST_SENT["history_sig"] = (len(history), history[-1]["text"] if history else "")
            _ai_post_async({
                "event": "dialogue",
                "speaker": speaker,
                "text": text,
                "in_game_history": history,
            })

    def _ai_interact_sync():
        """Detect rollback changes in _history_list and sync immediately."""
        global _AI_LAST_RAW_SIG
        try:
            hl = getattr(renpy.store, "_history_list", None)
            if not hl:
                return
            last_raw = hl[-1]
            raw_sig = (len(hl), getattr(last_raw, "who", None), getattr(last_raw, "what", None))
            if raw_sig == _AI_LAST_RAW_SIG:
                return
            _AI_LAST_RAW_SIG = raw_sig
            history = _ai_get_in_game_history()
            if not history:
                return
            sig = (len(history), history[-1]["text"])
            if sig != _AI_LAST_SENT["history_sig"]:
                _AI_LAST_SENT["history_sig"] = sig
                last = history[-1]
                _AI_LAST_SENT["speaker"] = last["speaker"]
                _AI_LAST_SENT["text"] = last["text"]
                _ai_post_async({
                    "event": "history_sync",
                    "speaker": last["speaker"],
                    "text": last["text"],
                    "in_game_history": history,
                })
        except Exception:
            pass

    def _ai_on_load():
        """Triggered on S/L (loading a save file): reset companion context to the new file's log."""
        try:
            history = _ai_get_in_game_history()
            last = history[-1] if history else {"speaker": "", "text": ""}
            _AI_LAST_SENT["type"] = "load_reset"
            _AI_LAST_SENT["speaker"] = last["speaker"]
            _AI_LAST_SENT["text"] = last["text"]
            _AI_LAST_SENT["history_sig"] = (len(history), last["text"])
            _ai_post_async({
                "event": "load_reset",
                "speaker": last["speaker"],
                "text": last["text"],
                "in_game_history": history,
            })
        except Exception:
            pass

    try:
        config.interact_callbacks.append(_ai_interact_sync)
        config.after_load_callbacks.append(_ai_on_load)
    except Exception:
        pass

    # 1. Hook ADVCharacter.__call__
    try:
        _ai_orig_char_call = ADVCharacter.__call__

        def _ai_hooked_char_call(self, what, interact=True, *args, **kwargs):
            try:
                _ai_emit_dialogue(self, what, interact=interact)
            except Exception:
                pass
            return _ai_orig_char_call(self, what, interact=interact, *args, **kwargs)

        ADVCharacter.__call__ = _ai_hooked_char_call
    except Exception as exc:
        _ai_write_status("[ERR] Hook ADVCharacter.__call__ failed: " + repr(exc))

    # 2. Hook renpy.say / renpy.exports.say
    try:
        _ai_orig_say = renpy.say

        def _ai_hooked_say(who, what, *args, **kwargs):
            try:
                _ai_emit_dialogue(who, what, interact=kwargs.get("interact", True))
            except Exception:
                pass
            return _ai_orig_say(who, what, *args, **kwargs)

        renpy.say = _ai_hooked_say
        if hasattr(renpy, "exports"):
            renpy.exports.say = _ai_hooked_say
    except Exception as exc:
        _ai_write_status("[ERR] Hook renpy.say failed: " + repr(exc))

    # 3. Hook renpy.display_menu / renpy.exports.display_menu
    try:
        _ai_orig_display_menu = renpy.display_menu

        def _ai_hooked_display_menu(items, *args, **kwargs):
            try:
                prompt_lines = []
                choices = []
                for item in items:
                    if not item:
                        continue
                    caption = item[0]
                    val = item[1] if len(item) > 1 else None
                    cleaned = _ai_clean_text(caption)
                    if not cleaned:
                        continue
                    if val is None:
                        prompt_lines.append(cleaned)
                    else:
                        choices.append(cleaned)

                if choices:
                    _AI_LAST_SENT["type"] = "choice"
                    _ai_post_async({
                        "event": "choice",
                        "prompt": "\n".join(prompt_lines),
                        "choices": choices,
                    })
            except Exception:
                pass
            return _ai_orig_display_menu(items, *args, **kwargs)

        renpy.display_menu = _ai_hooked_display_menu
        if hasattr(renpy, "exports"):
            renpy.exports.display_menu = _ai_hooked_display_menu
    except Exception as exc:
        _ai_write_status("[ERR] Hook display_menu failed: " + repr(exc))

    try:
        log_path = os.path.join(renpy.config.gamedir, "ai_hook_status.txt")
        with codecs.open(log_path, "w", encoding="utf-8") as f:
            f.write("[INIT] ai_companion_hook.rpy loaded successfully.\n")
    except Exception:
        pass

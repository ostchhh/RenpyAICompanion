import time
from datetime import datetime
from typing import Any

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from i18n import tr
from llm_client import ChatStreamWorker, FetchModelsWorker, detach_running_worker, estimate_tokens
from storage import get_message_text, resolve_summary_api, save_config


class SummaryDialog(QDialog):
    """Manual & Automatic floor summary dialog with summary_pointer tracking, streaming, and live timer."""

    summary_applied = Signal(int, int, str, dict)  # start_floor, end_floor, summary_text, meta
    pointer_changed = Signal(int)
    disable_auto_requested = Signal()

    def __init__(
        self,
        config: dict[str, Any],
        messages: list[dict[str, Any]],
        summary_pointer: int = 0,
        auto_range: tuple[int, int] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.config = config
        self.lang = str(config.get("ui_language", "zh"))
        self.messages = messages
        self.summary_pointer = max(0, min(int(summary_pointer), max(0, len(messages) - 1)))
        self.auto_range = auto_range
        self.summary_presets: list[dict[str, Any]] = [dict(p) for p in config.get("summary_presets", [])]
        self.worker: ChatStreamWorker | None = None
        self.fetch_worker: FetchModelsWorker | None = None
        self.t0: float = 0.0
        self.collected_text: str = ""
        self.last_meta: dict[str, Any] = {}

        max_floor = max(0, len(messages) - 1)
        self.setWindowTitle(tr(self.lang, "sum_title_auto") if auto_range else tr(self.lang, "sum_title_manual"))
        self.resize(720, 600)

        lay = QVBoxLayout(self)
        lay.setSpacing(8)

        # Pointer status row
        ptr_row = QHBoxLayout()
        self.last_floor_lbl = QLabel(tr(self.lang, "lbl_last_floor", max_f=max_floor, total=len(messages)))
        self.last_floor_lbl.setStyleSheet("font-weight: bold;")
        ptr_row.addWidget(self.last_floor_lbl)
        ptr_row.addSpacing(16)

        self.ptr_lbl = QLabel(tr(self.lang, "sum_ptr_lbl", ptr=self.summary_pointer))
        self.ptr_lbl.setStyleSheet("font-weight: bold;")
        ptr_row.addWidget(self.ptr_lbl)

        edit_ptr_btn = QPushButton("✏️")
        edit_ptr_btn.setObjectName("msgActionBtn")
        edit_ptr_btn.clicked.connect(self._edit_pointer)
        if auto_range:
            edit_ptr_btn.setEnabled(False)
        ptr_row.addWidget(edit_ptr_btn)
        ptr_row.addStretch()
        lay.addLayout(ptr_row)

        # Range row
        range_row = QHBoxLayout()
        range_row.addWidget(QLabel(tr(self.lang, "sum_range")))
        self.start_spin = QSpinBox()
        self.start_spin.setRange(0, max_floor)
        range_row.addWidget(self.start_spin)
        range_row.addWidget(QLabel(tr(self.lang, "sum_to")))
        self.end_spin = QSpinBox()
        self.end_spin.setRange(0, max_floor)
        range_row.addWidget(self.end_spin)
        range_row.addWidget(QLabel(tr(self.lang, "sum_incl")))
        range_row.addStretch()

        if auto_range:
            self.start_spin.setValue(auto_range[0])
            self.end_spin.setValue(auto_range[1])
            self.start_spin.setEnabled(False)
            self.end_spin.setEnabled(False)
        else:
            self.start_spin.setValue(self.summary_pointer)
            self.end_spin.setValue(max_floor)

        lay.addLayout(range_row)

        # Summary API selector + full shared preset editor
        api_row = QHBoxLayout()
        api_row.addWidget(QLabel(tr(self.lang, "lbl_sum_api_preset")))
        self.api_combo = QComboBox()
        self.api_combo.currentIndexChanged.connect(self._on_api_preset_changed)
        api_row.addWidget(self.api_combo, 1)

        add_api_btn = QPushButton(tr(self.lang, "btn_new"))
        add_api_btn.clicked.connect(self._add_api_preset)
        upd_api_btn = QPushButton(tr(self.lang, "btn_upd"))
        upd_api_btn.clicked.connect(self._update_api_preset)
        del_api_btn = QPushButton(tr(self.lang, "btn_del"))
        del_api_btn.clicked.connect(self._delete_api_preset)
        api_row.addWidget(add_api_btn)
        api_row.addWidget(upd_api_btn)
        api_row.addWidget(del_api_btn)
        lay.addLayout(api_row)

        api_form = QFormLayout()
        self.api_url_edit = QLineEdit()
        self.api_key_edit = QLineEdit()
        self.api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        model_row = QHBoxLayout()
        self.api_model_combo = QComboBox()
        self.api_model_combo.setEditable(True)
        model_row.addWidget(self.api_model_combo, 1)
        self.api_fetch_btn = QPushButton(tr(self.lang, "btn_fetch_models"))
        self.api_fetch_btn.clicked.connect(self._fetch_models)
        model_row.addWidget(self.api_fetch_btn)
        api_form.addRow(tr(self.lang, "lbl_sum_url"), self.api_url_edit)
        api_form.addRow(tr(self.lang, "lbl_sum_key"), self.api_key_edit)
        api_form.addRow(tr(self.lang, "lbl_sum_model"), model_row)
        lay.addLayout(api_form)

        # Preset row
        preset_row = QHBoxLayout()
        preset_row.addWidget(QLabel(tr(self.lang, "lbl_sum_prompt_preset")))
        self.preset_combo = QComboBox()
        self.preset_combo.currentIndexChanged.connect(self._on_preset_changed)
        preset_row.addWidget(self.preset_combo, 1)

        save_p_btn = QPushButton(tr(self.lang, "btn_save_cur_preset"))
        save_p_btn.clicked.connect(self._save_preset)
        new_p_btn = QPushButton(tr(self.lang, "btn_save_as_preset"))
        new_p_btn.clicked.connect(self._new_preset)
        preset_row.addWidget(save_p_btn)
        preset_row.addWidget(new_p_btn)
        lay.addLayout(preset_row)

        self.prompt_edit = QTextEdit()
        self.prompt_edit.setFixedHeight(85)
        lay.addWidget(self.prompt_edit)

        # Status & timer bar
        status_row = QHBoxLayout()
        _, _, model_name, _ = resolve_summary_api(self.config)
        self.status_lbl = QLabel(
            tr(self.lang, "sum_status_auto", s=auto_range[0], e=auto_range[1])
            if auto_range
            else tr(self.lang, "sum_status_ready")
        )
        self.status_lbl.setStyleSheet("font-weight: bold;")
        status_row.addWidget(self.status_lbl, 1)

        self.meta_lbl = QLabel(tr(self.lang, "sum_meta_idle", model=model_name))
        status_row.addWidget(self.meta_lbl)
        lay.addLayout(status_row)

        # Streaming / editable result box
        lay.addWidget(QLabel(tr(self.lang, "sum_result_lbl")))
        self.result_edit = QTextEdit()
        lay.addWidget(self.result_edit, 1)

        # Bottom buttons
        btn_row = QHBoxLayout()
        self.start_btn = QPushButton(tr(self.lang, "btn_start_sum"))
        self.start_btn.setObjectName("primaryBtn")
        self.start_btn.clicked.connect(self._start_summary)
        btn_row.addWidget(self.start_btn)

        btn_row.addStretch()

        self.apply_btn = QPushButton(tr(self.lang, "btn_confirm_sum"))
        self.apply_btn.setObjectName("primaryBtn")
        self.apply_btn.setEnabled(False)
        self.apply_btn.clicked.connect(self._apply_summary)
        btn_row.addWidget(self.apply_btn)

        if auto_range:
            self.disable_auto_btn = QPushButton(tr(self.lang, "btn_disable_auto"))
            self.disable_auto_btn.clicked.connect(self._disable_auto_and_close)
            btn_row.addWidget(self.disable_auto_btn)

        close_btn = QPushButton(tr(self.lang, "btn_close"))
        close_btn.clicked.connect(self.reject)
        btn_row.addWidget(close_btn)
        lay.addLayout(btn_row)

        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self._tick_timer)

        self._reload_api_combo(self.config.get("summary_api_preset", "__follow_main__"))
        self._reload_presets(self.config.get("summary_active_preset", ""))

        if auto_range:
            QTimer.singleShot(100, self._start_summary)

    def _edit_pointer(self) -> None:
        max_floor = max(0, len(self.messages) - 1)
        val, ok = QInputDialog.getInt(
            self,
            tr(self.lang, "dlg_ptr_edit_t"),
            tr(self.lang, "dlg_ptr_edit_p", max_f=max_floor),
            value=self.summary_pointer,
            minValue=0,
            maxValue=max_floor,
        )
        if ok:
            self.summary_pointer = val
            self.ptr_lbl.setText(tr(self.lang, "sum_ptr_lbl", ptr=val))
            self.start_spin.setValue(val)
            self.pointer_changed.emit(val)

    def _reload_presets(self, target_name: str = "") -> None:
        self.preset_combo.blockSignals(True)
        self.preset_combo.clear()
        t_idx = 0
        for i, p in enumerate(self.summary_presets):
            self.preset_combo.addItem(p.get("name", f"预设 {i + 1}"))
            if p.get("name") == target_name:
                t_idx = i
        if self.summary_presets:
            self.preset_combo.setCurrentIndex(t_idx)
        self.preset_combo.blockSignals(False)
        self._on_preset_changed(t_idx)

    def _on_preset_changed(self, idx: int) -> None:
        if 0 <= idx < len(self.summary_presets):
            self.prompt_edit.setPlainText(self.summary_presets[idx].get("prompt", ""))

    def _save_preset(self) -> None:
        idx = self.preset_combo.currentIndex()
        if 0 <= idx < len(self.summary_presets):
            name = self.summary_presets[idx]["name"]
            self.summary_presets[idx]["prompt"] = self.prompt_edit.toPlainText().strip()
            self.config["summary_presets"] = self.summary_presets
            self.config["summary_active_preset"] = name
            save_config(self.config)
            QMessageBox.information(self, tr(self.lang, "dlg_saved"), tr(self.lang, "dlg_preset_updated", name=name))

    def _new_preset(self) -> None:
        name, ok = QInputDialog.getText(
            self, tr(self.lang, "dlg_sum_preset_as_t"), tr(self.lang, "dlg_sum_preset_new_p")
        )
        name = name.strip()
        if ok and name:
            self.summary_presets.append({"name": name, "prompt": self.prompt_edit.toPlainText().strip()})
            self.config["summary_presets"] = self.summary_presets
            self.config["summary_active_preset"] = name
            save_config(self.config)
            self._reload_presets(name)

    def _reload_api_combo(self, target_choice: str = "__follow_main__") -> None:
        self.api_combo.blockSignals(True)
        self.api_combo.clear()
        self.api_combo.addItem(tr(self.lang, "follow_main_api"), "__follow_main__")
        for p in self.config.get("presets", []):
            name = p.get("name", "")
            model = p.get("model", "")
            self.api_combo.addItem(f"{name} ({model})" if model else name, name)
        idx = self.api_combo.findData(target_choice)
        self.api_combo.setCurrentIndex(max(0, idx))
        self.api_combo.blockSignals(False)
        self._load_api_fields(self.api_combo.currentData() or "__follow_main__")

    def _load_api_fields(self, choice: str) -> None:
        if choice == "__follow_main__":
            self.api_url_edit.setText(self.config.get("api_base_url", ""))
            self.api_key_edit.setText(self.config.get("api_key", ""))
            self.api_model_combo.setEditText(self.config.get("model", ""))
            self.api_url_edit.setReadOnly(True)
            self.api_key_edit.setReadOnly(True)
            self.api_model_combo.setEnabled(False)
            self.api_fetch_btn.setEnabled(False)
        else:
            self.api_url_edit.setReadOnly(False)
            self.api_key_edit.setReadOnly(False)
            self.api_model_combo.setEnabled(True)
            self.api_fetch_btn.setEnabled(True)
            for p in self.config.get("presets", []):
                if p.get("name") == choice:
                    self.api_url_edit.setText(p.get("api_base_url", ""))
                    self.api_key_edit.setText(p.get("api_key", ""))
                    self.api_model_combo.setEditText(p.get("model", ""))
                    break

    def _on_api_preset_changed(self) -> None:
        choice = self.api_combo.currentData() or "__follow_main__"
        self.config["summary_api_preset"] = choice
        save_config(self.config)
        self._load_api_fields(choice)
        _, _, model_name, _ = resolve_summary_api(self.config)
        self.meta_lbl.setText(tr(self.lang, "sum_meta_idle", model=model_name))

    def _add_api_preset(self) -> None:
        name, ok = QInputDialog.getText(
            self, tr(self.lang, "dlg_preset_shared_new_t"), tr(self.lang, "dlg_preset_shared_new_p")
        )
        name = name.strip()
        if ok and name:
            presets = self.config.setdefault("presets", [])
            if any(p.get("name") == name for p in presets):
                QMessageBox.warning(self, tr(self.lang, "tip_title"), tr(self.lang, "dlg_preset_dup"))
                return
            presets.append({
                "name": name,
                "api_base_url": self.api_url_edit.text().strip(),
                "api_key": self.api_key_edit.text().strip(),
                "model": self.api_model_combo.currentText().strip(),
                "system_prompt": self.config.get("system_prompt", ""),
            })
            self.config["summary_api_preset"] = name
            save_config(self.config)
            self._reload_api_combo(name)

    def _update_api_preset(self) -> None:
        choice = self.api_combo.currentData() or "__follow_main__"
        if choice == "__follow_main__":
            QMessageBox.information(self, tr(self.lang, "tip_title"), tr(self.lang, "dlg_preset_follow_tip"))
            return
        for p in self.config.get("presets", []):
            if p.get("name") == choice:
                p["api_base_url"] = self.api_url_edit.text().strip()
                p["api_key"] = self.api_key_edit.text().strip()
                p["model"] = self.api_model_combo.currentText().strip()
                if self.config.get("active_preset") == choice:
                    self.config["api_base_url"] = p["api_base_url"]
                    self.config["api_key"] = p["api_key"]
                    self.config["model"] = p["model"]
                break
        save_config(self.config)
        self._reload_api_combo(choice)
        QMessageBox.information(self, tr(self.lang, "dlg_updated"), tr(self.lang, "dlg_preset_shared_upd", name=choice))

    def _delete_api_preset(self) -> None:
        choice = self.api_combo.currentData() or "__follow_main__"
        if choice == "__follow_main__":
            return
        presets = self.config.get("presets", [])
        if len(presets) <= 1:
            QMessageBox.warning(self, tr(self.lang, "tip_title"), tr(self.lang, "dlg_preset_min"))
            return
        self.config["presets"] = [p for p in presets if p.get("name") != choice]
        self.config["summary_api_preset"] = "__follow_main__"
        save_config(self.config)
        self._reload_api_combo("__follow_main__")

    def _fetch_models(self) -> None:
        if self.fetch_worker is not None:
            detach_running_worker(self.fetch_worker)
        self.api_fetch_btn.setEnabled(False)
        self.api_fetch_btn.setText(tr(self.lang, "btn_fetching"))
        self.fetch_worker = FetchModelsWorker(self.api_url_edit.text(), self.api_key_edit.text(), lang=self.lang)
        self.fetch_worker.models_loaded.connect(self._on_models_loaded)
        self.fetch_worker.failed.connect(self._on_models_failed)
        self.fetch_worker.start()

    def _on_models_loaded(self, models: list[str]) -> None:
        self.api_fetch_btn.setEnabled(True)
        self.api_fetch_btn.setText(tr(self.lang, "btn_fetch_models"))
        cur = self.api_model_combo.currentText().strip()
        self.api_model_combo.clear()
        self.api_model_combo.addItems(models)
        if cur:
            self.api_model_combo.setEditText(cur)
        QMessageBox.information(self, tr(self.lang, "dlg_success"), tr(self.lang, "dlg_fetched_models", n=len(models)))

    def _on_models_failed(self, err: str) -> None:
        self.api_fetch_btn.setEnabled(True)
        self.api_fetch_btn.setText(tr(self.lang, "btn_fetch_models"))
        QMessageBox.warning(self, tr(self.lang, "dlg_fetch_failed"), err)

    def _current_api_config(self) -> tuple[str, str, str, str]:
        choice = self.api_combo.currentData() or "__follow_main__"
        if choice != "__follow_main__":
            return (
                self.api_url_edit.text().strip(),
                self.api_key_edit.text().strip(),
                self.api_model_combo.currentText().strip(),
                str(choice),
            )
        return resolve_summary_api(self.config)

    def _tick_timer(self) -> None:
        elapsed = time.perf_counter() - self.t0
        _, _, model, _ = self._current_api_config()
        est = estimate_tokens(self.collected_text)
        self.meta_lbl.setText(tr(self.lang, "sum_meta_fmt", model=model, est=est, elapsed=elapsed))

    def _start_summary(self) -> None:
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
            return

        s = self.start_spin.value()
        e = self.end_spin.value()
        if s > e:
            QMessageBox.warning(self, tr(self.lang, "sum_range_err_t"), tr(self.lang, "sum_range_err_m"))
            return

        lines = []
        for idx in range(s, e + 1):
            if idx >= len(self.messages):
                break
            m = self.messages[idx]
            if self.lang == "en":
                role_lbl = "User" if m.get("role") == "user" else "AI"
                lines.append(f"[#{idx} {role_lbl}]: {get_message_text(m)}")
            else:
                role_lbl = "用户" if m.get("role") == "user" else "AI"
                lines.append(f"[#{idx}楼 {role_lbl}]: {get_message_text(m)}")

        prompt = self.prompt_edit.toPlainText().strip()
        fallback_sys = (
            "Please concisely summarize the following conversation."
            if self.lang == "en"
            else "请简洁总结以下对话内容。"
        )
        user_prefix = (
            "Here is the conversation log to summarize:\n\n"
            if self.lang == "en"
            else "以下是需要总结的对话记录：\n\n"
        )
        api_msgs = [
            {"role": "system", "content": prompt or fallback_sys},
            {"role": "user", "content": user_prefix + "\n\n".join(lines)},
        ]

        self.collected_text = ""
        self.result_edit.clear()
        self.apply_btn.setEnabled(False)
        self.start_btn.setText(tr(self.lang, "btn_stop_gen"))
        self.status_lbl.setText(tr(self.lang, "sum_status_running", s=s, e=e))
        self.t0 = time.perf_counter()
        self.timer.start()

        base_url, api_key, model, _ = self._current_api_config()
        self.worker = ChatStreamWorker(
            base_url=base_url,
            api_key=api_key,
            model=model,
            messages=api_msgs,
            lang=self.lang,
        )
        self.worker.chunk_received.connect(self._on_chunk)
        self.worker.finished_ok.connect(self._on_done)
        self.worker.failed.connect(self._on_failed)
        self.worker.start()

    def _on_chunk(self, chunk: str) -> None:
        self.collected_text += chunk
        self.result_edit.setPlainText(self.collected_text)

    def _on_done(self, full_text: str, usage: dict[str, int], elapsed: float) -> None:
        self.timer.stop()
        self.start_btn.setText(tr(self.lang, "btn_resum"))
        text = full_text.strip()
        self.collected_text = text
        self.result_edit.setPlainText(text)
        self.apply_btn.setEnabled(bool(text))

        _, _, model, preset_label = self._current_api_config()
        tot = usage.get("total_tokens") or estimate_tokens(text)
        self.meta_lbl.setText(f"{model}  |  {tot} tokens  |  {elapsed:.1f}s")
        self.last_meta = {
            "preset": preset_label,
            "model": model,
            "timestamp": datetime.now().strftime("%m-%d %H:%M"),
            **usage,
            "elapsed_sec": elapsed,
        }

        s, e = self.start_spin.value(), self.end_spin.value()
        self.status_lbl.setText(tr(self.lang, "sum_status_done", s=s, e=e))

    def _on_failed(self, err: str, elapsed: float) -> None:
        self.timer.stop()
        self.start_btn.setText(tr(self.lang, "btn_start_sum"))
        self.status_lbl.setText(tr(self.lang, "sum_status_fail"))
        self.result_edit.setPlainText(err)

    def _apply_summary(self) -> None:
        text = self.result_edit.toPlainText().strip()
        if not text:
            return
        self.summary_applied.emit(self.start_spin.value(), self.end_spin.value(), text, self.last_meta)
        self.accept()

    def _disable_auto_and_close(self) -> None:
        self.disable_auto_requested.emit()
        self.reject()

    def done(self, r: int) -> None:
        self.timer.stop()
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
        detach_running_worker(self.worker)
        detach_running_worker(self.fetch_worker)
        self.worker = None
        self.fetch_worker = None
        super().done(r)

    def closeEvent(self, event) -> None:
        self.timer.stop()
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
        detach_running_worker(self.worker)
        detach_running_worker(self.fetch_worker)
        self.worker = None
        self.fetch_worker = None
        super().closeEvent(event)

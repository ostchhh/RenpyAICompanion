from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from flow_layout import FlowLayout
from i18n import get_theme_display_name, tr
from llm_client import FetchModelsWorker, detach_running_worker
from storage import (
    DEFAULT_SUMMARY_PROMPT,
    DEFAULT_SUMMARY_PROMPT_EN,
    DEFAULT_SYSTEM_PROMPT,
    DEFAULT_SYSTEM_PROMPT_EN,
    copy_attachment_to_data,
    sync_default_prompts_for_language,
)
from themes import THEME_PALETTES


def build_icon_from_values(icon_type: str, emoji: str, img_path: str) -> QIcon:
    if icon_type == "image" and img_path and Path(img_path).exists():
        return QIcon(img_path)
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setFont(QFont("Segoe UI Emoji", 42))
    painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, emoji or "✨")
    painter.end()
    return QIcon(pix)


def _wrap_in_scroll(page: QWidget) -> QScrollArea:
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    page.setObjectName("scrollContainer")
    scroll.setWidget(page)
    return scroll


class SettingsDialog(QDialog):
    """Chatbox-style split-pane settings dialog with scrollable pages (smooth resize down to 380x280)."""

    theme_changed = Signal(str)

    def __init__(
        self,
        config: dict[str, Any],
        current_session: dict[str, Any] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.config = dict(config)
        self.lang = str(config.get("ui_language", "zh"))
        self.setWindowTitle(tr(self.lang, "set_title"))
        self.setMinimumSize(380, 280)
        self.resize(680, 500)
        self.current_session = current_session
        self.edited_pointer: int | None = (
            int(current_session.get("summary_pointer", 0)) if current_session is not None else None
        )
        self.presets: list[dict[str, Any]] = [dict(p) for p in config.get("presets", [])]
        self.ocr_presets: list[dict[str, Any]] = [dict(p) for p in config.get("ocr_presets", [])]
        self.summary_presets: list[dict[str, Any]] = [dict(p) for p in config.get("summary_presets", [])]
        self.fetch_worker: FetchModelsWorker | None = None
        self.ocr_fetch_worker: FetchModelsWorker | None = None
        self.sum_fetch_worker: FetchModelsWorker | None = None

        self.icon_type = str(config.get("app_icon_type", "emoji"))
        self.icon_emoji = str(config.get("app_icon_emoji", "✨"))
        self.icon_image = str(config.get("app_icon_image", ""))
        self.icon_categories: list[dict[str, Any]] = [
            {"name": c.get("name", "分类"), "icons": [dict(ic) for ic in c.get("icons", [])]}
            for c in config.get("icon_categories", [])
        ]
        if not self.icon_categories:
            self.icon_categories = [{"name": "常用", "icons": [{"type": "emoji", "value": "✨"}]}]
        self.active_icon_cat_idx = 0

        root = QVBoxLayout(self)
        root.setSpacing(8)

        body = QHBoxLayout()
        body.setSpacing(10)

        self.nav_list = QListWidget()
        self.nav_list.setFixedWidth(120)
        self.nav_list.setSpacing(2)
        self.nav_list.setUniformItemSizes(True)
        self.nav_list.addItems([
            tr(self.lang, "set_nav_main"),
            tr(self.lang, "set_nav_ocr"),
            tr(self.lang, "set_nav_appear"),
            tr(self.lang, "set_nav_sum"),
        ])
        body.addWidget(self.nav_list)

        self.stack = QStackedWidget()
        self.stack.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        body.addWidget(self.stack, 1)
        root.addLayout(body, 1)

        self._build_main_api_page()
        self._build_ocr_page()
        self._build_appearance_page()
        self._build_summary_page()

        self.nav_list.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.stack.currentChanged.connect(self._on_stack_tab_changed)
        self.nav_list.setCurrentRow(0)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText(tr(self.lang, "btn_save"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(tr(self.lang, "btn_cancel"))
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self._reload_preset_combo(self.config.get("active_preset", ""))
        self._reload_ocr_preset_combo(self.config.get("ocr_active_preset", ""))
        self._reload_summary_preset_combo(self.config.get("summary_active_preset", ""))
        self._reload_summary_api_combo(self.config.get("summary_api_preset", "__follow_main__"))

    # --- Page 0: Main API ---
    def _build_main_api_page(self) -> None:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(8)

        preset_wrap = QWidget()
        preset_bar = FlowLayout(preset_wrap, margin=0, h_spacing=6, v_spacing=4)
        preset_bar.addWidget(QLabel(tr(self.lang, "lbl_main_preset")))
        self.preset_combo = QComboBox()
        self.preset_combo.setMinimumWidth(140)
        self.preset_combo.currentIndexChanged.connect(self._load_preset_fields)
        preset_bar.addWidget(self.preset_combo)

        add_btn = QPushButton(tr(self.lang, "btn_new"))
        add_btn.clicked.connect(self._add_preset)
        upd_btn = QPushButton(tr(self.lang, "btn_upd"))
        upd_btn.clicked.connect(self._save_current_preset)
        del_btn = QPushButton(tr(self.lang, "btn_del"))
        del_btn.clicked.connect(self._delete_current_preset)
        preset_bar.addWidget(add_btn)
        preset_bar.addWidget(upd_btn)
        preset_bar.addWidget(del_btn)
        lay.addWidget(preset_wrap)

        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        self.base_url_edit = QLineEdit()
        self.base_url_edit.setPlaceholderText("https://api.openai.com/v1")

        self.api_key_edit = QLineEdit()
        self.api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_edit.setPlaceholderText("sk-...")

        model_row = QHBoxLayout()
        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        model_row.addWidget(self.model_combo, 1)

        self.fetch_models_btn = QPushButton(tr(self.lang, "btn_fetch_models"))
        self.fetch_models_btn.clicked.connect(self._fetch_models)
        model_row.addWidget(self.fetch_models_btn)

        self.sys_prompt_edit = QTextEdit()
        self.sys_prompt_edit.setMinimumHeight(110)

        form.addRow(tr(self.lang, "lbl_url"), self.base_url_edit)
        form.addRow(tr(self.lang, "lbl_key"), self.api_key_edit)
        form.addRow(tr(self.lang, "lbl_model"), model_row)
        form.addRow(tr(self.lang, "lbl_sys_prompt"), self.sys_prompt_edit)
        lay.addLayout(form)
        lay.addStretch()
        self.stack.addWidget(_wrap_in_scroll(page))

    # --- Page 1: OCR ---
    def _build_ocr_page(self) -> None:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(8)

        ocr_wrap = QWidget()
        ocr_preset_bar = FlowLayout(ocr_wrap, margin=0, h_spacing=6, v_spacing=4)
        ocr_preset_bar.addWidget(QLabel(tr(self.lang, "lbl_ocr_preset")))
        self.ocr_preset_combo = QComboBox()
        self.ocr_preset_combo.setMinimumWidth(140)
        self.ocr_preset_combo.currentIndexChanged.connect(self._load_ocr_preset_fields)
        ocr_preset_bar.addWidget(self.ocr_preset_combo)

        add_btn = QPushButton(tr(self.lang, "btn_new"))
        add_btn.clicked.connect(self._add_ocr_preset)
        upd_btn = QPushButton(tr(self.lang, "btn_upd"))
        upd_btn.clicked.connect(self._save_current_ocr_preset)
        del_btn = QPushButton(tr(self.lang, "btn_del"))
        del_btn.clicked.connect(self._delete_current_ocr_preset)
        ocr_preset_bar.addWidget(add_btn)
        ocr_preset_bar.addWidget(upd_btn)
        ocr_preset_bar.addWidget(del_btn)
        lay.addWidget(ocr_wrap)

        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        self.ocr_base_url_edit = QLineEdit()
        self.ocr_api_key_edit = QLineEdit()
        self.ocr_api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)

        ocr_model_row = QHBoxLayout()
        self.ocr_model_combo = QComboBox()
        self.ocr_model_combo.setEditable(True)
        ocr_model_row.addWidget(self.ocr_model_combo, 1)

        self.ocr_fetch_btn = QPushButton(tr(self.lang, "btn_fetch_models"))
        self.ocr_fetch_btn.clicked.connect(self._fetch_ocr_models)
        ocr_model_row.addWidget(self.ocr_fetch_btn)

        self.ocr_prompt_edit = QTextEdit()
        self.ocr_prompt_edit.setMinimumHeight(100)
        self.ocr_prompt_edit.setPlaceholderText(tr(self.lang, "ph_ocr_prompt"))

        form.addRow(tr(self.lang, "lbl_ocr_url"), self.ocr_base_url_edit)
        form.addRow(tr(self.lang, "lbl_ocr_key"), self.ocr_api_key_edit)
        form.addRow(tr(self.lang, "lbl_ocr_model"), ocr_model_row)
        form.addRow(tr(self.lang, "lbl_ocr_prompt"), self.ocr_prompt_edit)
        lay.addLayout(form)

        tip = QLabel(tr(self.lang, "ocr_tip"))
        tip.setWordWrap(True)
        tip.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        tip.setStyleSheet("font-size: 12px;")
        lay.addWidget(tip)
        lay.addStretch()
        self.stack.addWidget(_wrap_in_scroll(page))

    # --- Page 2: Appearance & Categorized Emoji/Icon Picker ---
    def _build_appearance_page(self) -> None:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(10)

        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        self.lang_combo = QComboBox()
        self.lang_combo.addItem("简体中文", "zh")
        self.lang_combo.addItem("English", "en")
        l_idx = self.lang_combo.findData(self.lang)
        self.lang_combo.setCurrentIndex(max(0, l_idx))
        self.lang_combo.currentIndexChanged.connect(self._on_language_combo_changed)

        self.theme_combo = QComboBox()
        for tkey in THEME_PALETTES:
            self.theme_combo.addItem(get_theme_display_name(self.lang, tkey), tkey)
        t_idx = self.theme_combo.findData(self.config.get("theme", "light"))
        self.theme_combo.setCurrentIndex(max(0, t_idx))
        self.theme_combo.currentIndexChanged.connect(self._on_theme_combo_changed)

        font_group = QWidget()
        fg_lay = QVBoxLayout(font_group)
        fg_lay.setContentsMargins(0, 0, 0, 0)
        fg_lay.setSpacing(4)

        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(10, 26)
        self.font_size_spin.setSuffix(" px")
        self.font_size_spin.setValue(int(self.config.get("font_size", 13)))
        fg_lay.addWidget(self.font_size_spin)

        self.zoom_shortcuts_chk = QCheckBox(tr(self.lang, "chk_zoom_shortcuts"))
        self.zoom_shortcuts_chk.setChecked(bool(self.config.get("font_zoom_shortcuts_enabled", True)))
        fg_lay.addWidget(self.zoom_shortcuts_chk)

        zoom_note = QLabel(tr(self.lang, "zoom_shortcuts_note"))
        zoom_note.setWordWrap(True)
        zoom_note.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        zoom_note.setStyleSheet("font-size: 11px; opacity: 0.85;")
        fg_lay.addWidget(zoom_note)

        self.user_name_edit = QLineEdit(self.config.get("user_display_name", tr(self.lang, "default_player")))

        self.port_spin = QSpinBox()
        self.port_spin.setRange(1024, 65535)
        self.port_spin.setValue(int(self.config.get("port", 18765)))

        form.addRow(tr(self.lang, "lbl_lang"), self.lang_combo)
        form.addRow(tr(self.lang, "lbl_theme"), self.theme_combo)
        form.addRow(tr(self.lang, "lbl_font_size"), font_group)
        form.addRow(tr(self.lang, "lbl_user_name"), self.user_name_edit)
        form.addRow(tr(self.lang, "lbl_port"), self.port_spin)
        lay.addLayout(form)

        # Win+V / Mobile-style Categorized Icon Picker
        icon_hdr_w = QWidget()
        icon_hdr = FlowLayout(icon_hdr_w, margin=0, h_spacing=6, v_spacing=4)
        icon_hdr.addWidget(QLabel(tr(self.lang, "lbl_cur_icon")))
        self.icon_preview = QLabel()
        self.icon_preview.setFixedSize(32, 32)
        icon_hdr.addWidget(self.icon_preview)

        self.custom_emoji_edit = QLineEdit(self.icon_emoji)
        self.custom_emoji_edit.setFixedWidth(52)
        self.custom_emoji_edit.setPlaceholderText("✨")
        icon_hdr.addWidget(self.custom_emoji_edit)

        add_em_btn = QPushButton(tr(self.lang, "btn_add_emoji"))
        add_em_btn.clicked.connect(self._add_emoji_to_active_cat)
        icon_hdr.addWidget(add_em_btn)

        upload_icon_btn = QPushButton(tr(self.lang, "btn_upload_img"))
        upload_icon_btn.clicked.connect(self._upload_image_to_active_cat)
        icon_hdr.addWidget(upload_icon_btn)
        lay.addWidget(icon_hdr_w)

        self.cat_bar_widget = QWidget()
        self.cat_bar_flow = FlowLayout(self.cat_bar_widget, margin=0, h_spacing=4, v_spacing=4)
        lay.addWidget(self.cat_bar_widget)

        self.cat_icons_box = QWidget()
        self.cat_icons_box.setObjectName("contextCard")
        self.cat_icons_flow = FlowLayout(self.cat_icons_box, margin=8, h_spacing=6, v_spacing=6)
        lay.addWidget(self.cat_icons_box)

        cat_hint = QLabel(tr(self.lang, "icon_hint"))
        cat_hint.setWordWrap(True)
        cat_hint.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        cat_hint.setStyleSheet("font-size: 12px;")
        lay.addWidget(cat_hint)

        note = QLabel(tr(self.lang, "appear_note"))
        note.setWordWrap(True)
        note.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        note.setStyleSheet("font-size: 12px;")
        lay.addWidget(note)
        lay.addStretch()

        self._refresh_icon_categories()
        self._refresh_icon_preview()
        self.stack.addWidget(_wrap_in_scroll(page))

    # --- Page 3: Summary Settings ---
    def _build_summary_page(self) -> None:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(8)

        msgs = (self.current_session or {}).get("messages", [])
        max_floor = max(0, len(msgs) - 1)
        ptr_val = max(0, min(self.edited_pointer or 0, max_floor))
        ptr_wrap = QWidget()
        ptr_row = FlowLayout(ptr_wrap, margin=0, h_spacing=8, v_spacing=4)
        ptr_row.addWidget(QLabel(tr(self.lang, "lbl_last_floor", max_f=max_floor, total=len(msgs))))
        self.sum_ptr_lbl = QLabel(tr(self.lang, "lbl_cur_ptr", ptr=ptr_val))
        self.sum_ptr_lbl.setStyleSheet("font-weight: bold;")
        ptr_row.addWidget(self.sum_ptr_lbl)
        edit_ptr_btn = QPushButton("✏️")
        edit_ptr_btn.setObjectName("msgActionBtn")
        edit_ptr_btn.clicked.connect(self._edit_session_pointer)
        ptr_row.addWidget(edit_ptr_btn)
        lay.addWidget(ptr_wrap)

        self.auto_sum_chk = QCheckBox(tr(self.lang, "chk_auto_sum"))
        self.auto_sum_chk.setChecked(bool(self.config.get("auto_summary_enabled", False)))
        lay.addWidget(self.auto_sum_chk)

        rule_wrap = QWidget()
        rule_row = FlowLayout(rule_wrap, margin=0, h_spacing=6, v_spacing=4)
        rule_row.addWidget(QLabel(tr(self.lang, "lbl_every_n")))
        self.auto_trigger_spin = QSpinBox()
        self.auto_trigger_spin.setRange(2, 500)
        self.auto_trigger_spin.setValue(int(self.config.get("auto_summary_trigger", 100)))
        rule_row.addWidget(self.auto_trigger_spin)

        rule_row.addWidget(QLabel(tr(self.lang, "lbl_sum_first_m")))
        self.auto_count_spin = QSpinBox()
        self.auto_count_spin.setRange(1, 499)
        self.auto_count_spin.setValue(int(self.config.get("auto_summary_count", 90)))
        rule_row.addWidget(self.auto_count_spin)
        rule_row.addWidget(QLabel(tr(self.lang, "lbl_and_hide")))
        lay.addWidget(rule_wrap)

        sum_api_wrap = QWidget()
        sum_api_row = FlowLayout(sum_api_wrap, margin=0, h_spacing=6, v_spacing=4)
        sum_api_row.addWidget(QLabel(tr(self.lang, "lbl_sum_api_preset")))
        self.sum_api_combo = QComboBox()
        self.sum_api_combo.setMinimumWidth(140)
        self.sum_api_combo.currentIndexChanged.connect(self._on_sum_api_selected)
        sum_api_row.addWidget(self.sum_api_combo)

        add_sa = QPushButton(tr(self.lang, "btn_new"))
        add_sa.clicked.connect(self._add_sum_api_preset)
        upd_sa = QPushButton(tr(self.lang, "btn_upd"))
        upd_sa.clicked.connect(self._update_sum_api_preset)
        del_sa = QPushButton(tr(self.lang, "btn_del"))
        del_sa.clicked.connect(self._delete_sum_api_preset)
        sum_api_row.addWidget(add_sa)
        sum_api_row.addWidget(upd_sa)
        sum_api_row.addWidget(del_sa)
        lay.addWidget(sum_api_wrap)

        sum_api_form = QFormLayout()
        sum_api_form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        self.sum_base_url_edit = QLineEdit()
        self.sum_api_key_edit = QLineEdit()
        self.sum_api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        sum_model_row = QHBoxLayout()
        self.sum_model_combo = QComboBox()
        self.sum_model_combo.setEditable(True)
        sum_model_row.addWidget(self.sum_model_combo, 1)
        self.sum_fetch_btn = QPushButton(tr(self.lang, "btn_fetch_models"))
        self.sum_fetch_btn.clicked.connect(self._fetch_sum_models)
        sum_model_row.addWidget(self.sum_fetch_btn)
        sum_api_form.addRow(tr(self.lang, "lbl_sum_url"), self.sum_base_url_edit)
        sum_api_form.addRow(tr(self.lang, "lbl_sum_key"), self.sum_api_key_edit)
        sum_api_form.addRow(tr(self.lang, "lbl_sum_model"), sum_model_row)
        lay.addLayout(sum_api_form)

        sum_preset_wrap = QWidget()
        sum_preset_bar = FlowLayout(sum_preset_wrap, margin=0, h_spacing=6, v_spacing=4)
        sum_preset_bar.addWidget(QLabel(tr(self.lang, "lbl_sum_prompt_preset")))
        self.sum_preset_combo = QComboBox()
        self.sum_preset_combo.setMinimumWidth(140)
        self.sum_preset_combo.currentIndexChanged.connect(self._load_summary_preset_fields)
        sum_preset_bar.addWidget(self.sum_preset_combo)

        add_s = QPushButton(tr(self.lang, "btn_new"))
        add_s.clicked.connect(self._add_summary_preset)
        upd_s = QPushButton(tr(self.lang, "btn_upd"))
        upd_s.clicked.connect(self._save_current_summary_preset)
        del_s = QPushButton(tr(self.lang, "btn_del"))
        del_s.clicked.connect(self._delete_current_summary_preset)
        sum_preset_bar.addWidget(add_s)
        sum_preset_bar.addWidget(upd_s)
        sum_preset_bar.addWidget(del_s)
        lay.addWidget(sum_preset_wrap)

        lay.addWidget(QLabel(tr(self.lang, "lbl_sum_prompt")))
        self.sum_prompt_edit = QTextEdit()
        self.sum_prompt_edit.setMinimumHeight(100)
        lay.addWidget(self.sum_prompt_edit)
        lay.addStretch()
        self.stack.addWidget(_wrap_in_scroll(page))

    def _on_stack_tab_changed(self, index: int) -> None:
        if index == 3 and hasattr(self, "sum_api_combo"):
            if (self.sum_api_combo.currentData() or "__follow_main__") == "__follow_main__":
                self._on_sum_api_selected()

    def _on_theme_combo_changed(self, _index: int) -> None:
        tkey = self.theme_combo.currentData()
        if tkey:
            self.theme_changed.emit(str(tkey))

    def _on_language_combo_changed(self) -> None:
        new_lang = self.lang_combo.currentData() or "zh"
        target = "en" if new_lang == "en" else "zh"
        src_sys = DEFAULT_SYSTEM_PROMPT.strip() if target == "en" else DEFAULT_SYSTEM_PROMPT_EN.strip()
        dst_sys = DEFAULT_SYSTEM_PROMPT_EN if target == "en" else DEFAULT_SYSTEM_PROMPT
        src_sum = DEFAULT_SUMMARY_PROMPT.strip() if target == "en" else DEFAULT_SUMMARY_PROMPT_EN.strip()
        dst_sum = DEFAULT_SUMMARY_PROMPT_EN if target == "en" else DEFAULT_SUMMARY_PROMPT

        if self.sys_prompt_edit.toPlainText().strip() == src_sys:
            self.sys_prompt_edit.setPlainText(dst_sys)
        for p in self.presets:
            if str(p.get("system_prompt", "")).strip() == src_sys:
                p["system_prompt"] = dst_sys

        if self.sum_prompt_edit.toPlainText().strip() == src_sum:
            self.sum_prompt_edit.setPlainText(dst_sum)
        for sp in self.summary_presets:
            if str(sp.get("prompt", "")).strip() == src_sum:
                sp["prompt"] = dst_sum

        cur_name = self.user_name_edit.text().strip()
        if target == "en" and cur_name == "玩家":
            self.user_name_edit.setText("Player")
        elif target == "zh" and cur_name == "Player":
            self.user_name_edit.setText("玩家")

        if hasattr(self, "theme_combo"):
            self.theme_combo.blockSignals(True)
            for i in range(self.theme_combo.count()):
                tkey = self.theme_combo.itemData(i)
                if tkey:
                    self.theme_combo.setItemText(i, get_theme_display_name(target, str(tkey)))
            self.theme_combo.blockSignals(False)

    # --- Preset Helpers ---
    def _reload_preset_combo(self, target_name: str = "") -> None:
        self.preset_combo.blockSignals(True)
        self.preset_combo.clear()
        target_idx = 0
        for idx, p in enumerate(self.presets):
            self.preset_combo.addItem(p.get("name", f"预设 {idx + 1}"))
            if p.get("name") == target_name:
                target_idx = idx
        if self.presets:
            self.preset_combo.setCurrentIndex(target_idx)
        self.preset_combo.blockSignals(False)
        self._load_preset_fields(target_idx)
        if hasattr(self, "sum_api_combo"):
            cur_choice = self.sum_api_combo.currentData() or self.config.get("summary_api_preset", "__follow_main__")
            self._reload_summary_api_combo(cur_choice)

    def _reload_summary_api_combo(self, target_choice: str = "__follow_main__") -> None:
        self.sum_api_combo.blockSignals(True)
        self.sum_api_combo.clear()
        self.sum_api_combo.addItem(tr(self.lang, "follow_main_api"), "__follow_main__")
        for p in self.presets:
            name = p.get("name", "")
            model = p.get("model", "")
            self.sum_api_combo.addItem(f"{name} ({model})" if model else name, name)
        idx = self.sum_api_combo.findData(target_choice)
        self.sum_api_combo.setCurrentIndex(max(0, idx))
        self.sum_api_combo.blockSignals(False)
        self._on_sum_api_selected()

    def _on_sum_api_selected(self) -> None:
        choice = self.sum_api_combo.currentData() or "__follow_main__"
        if choice == "__follow_main__":
            self.sum_base_url_edit.setText(self.base_url_edit.text().strip())
            self.sum_api_key_edit.setText(self.api_key_edit.text().strip())
            self.sum_model_combo.setEditText(self.model_combo.currentText().strip())
            self.sum_base_url_edit.setReadOnly(True)
            self.sum_api_key_edit.setReadOnly(True)
            self.sum_model_combo.setEnabled(False)
            self.sum_fetch_btn.setEnabled(False)
        else:
            self.sum_base_url_edit.setReadOnly(False)
            self.sum_api_key_edit.setReadOnly(False)
            self.sum_model_combo.setEnabled(True)
            self.sum_fetch_btn.setEnabled(True)
            for p in self.presets:
                if p.get("name") == choice:
                    self.sum_base_url_edit.setText(p.get("api_base_url", ""))
                    self.sum_api_key_edit.setText(p.get("api_key", ""))
                    self.sum_model_combo.setEditText(p.get("model", ""))
                    break

    def _add_sum_api_preset(self) -> None:
        name, ok = QInputDialog.getText(
            self, tr(self.lang, "dlg_preset_shared_new_t"), tr(self.lang, "dlg_preset_shared_new_p")
        )
        name = name.strip()
        if ok and name:
            if any(p.get("name") == name for p in self.presets):
                QMessageBox.warning(self, tr(self.lang, "tip_title"), tr(self.lang, "dlg_preset_dup"))
                return
            self.presets.append({
                "name": name,
                "api_base_url": self.sum_base_url_edit.text().strip(),
                "api_key": self.sum_api_key_edit.text().strip(),
                "model": self.sum_model_combo.currentText().strip(),
                "system_prompt": self.sys_prompt_edit.toPlainText().strip(),
            })
            cur_main = self.preset_combo.currentText()
            self._reload_preset_combo(cur_main)
            self._reload_summary_api_combo(name)

    def _update_sum_api_preset(self) -> None:
        choice = self.sum_api_combo.currentData() or "__follow_main__"
        if choice == "__follow_main__":
            QMessageBox.information(self, tr(self.lang, "tip_title"), tr(self.lang, "dlg_preset_follow_tip"))
            return
        for p in self.presets:
            if p.get("name") == choice:
                p["api_base_url"] = self.sum_base_url_edit.text().strip()
                p["api_key"] = self.sum_api_key_edit.text().strip()
                p["model"] = self.sum_model_combo.currentText().strip()
                break
        cur_main = self.preset_combo.currentText()
        self._reload_preset_combo(cur_main)
        self._reload_summary_api_combo(choice)
        QMessageBox.information(self, tr(self.lang, "dlg_updated"), tr(self.lang, "dlg_preset_shared_upd", name=choice))

    def _delete_sum_api_preset(self) -> None:
        choice = self.sum_api_combo.currentData() or "__follow_main__"
        if choice == "__follow_main__":
            return
        if len(self.presets) <= 1:
            QMessageBox.warning(self, tr(self.lang, "tip_title"), tr(self.lang, "dlg_preset_min"))
            return
        self.presets = [p for p in self.presets if p.get("name") != choice]
        self._reload_preset_combo(self.presets[0]["name"])
        self._reload_summary_api_combo("__follow_main__")

    def _fetch_sum_models(self) -> None:
        if self.sum_fetch_worker is not None:
            detach_running_worker(self.sum_fetch_worker)
        self.sum_fetch_btn.setEnabled(False)
        self.sum_fetch_btn.setText(tr(self.lang, "btn_fetching"))
        self.sum_fetch_worker = FetchModelsWorker(self.sum_base_url_edit.text(), self.sum_api_key_edit.text(), lang=self.lang)
        self.sum_fetch_worker.models_loaded.connect(self._on_sum_models_loaded)
        self.sum_fetch_worker.failed.connect(self._on_sum_models_failed)
        self.sum_fetch_worker.start()

    def _on_sum_models_loaded(self, models: list[str]) -> None:
        self.sum_fetch_btn.setEnabled(True)
        self.sum_fetch_btn.setText(tr(self.lang, "btn_fetch_models"))
        cur = self.sum_model_combo.currentText().strip()
        self.sum_model_combo.clear()
        self.sum_model_combo.addItems(models)
        if cur:
            self.sum_model_combo.setEditText(cur)
        QMessageBox.information(self, tr(self.lang, "dlg_success"), tr(self.lang, "dlg_fetched_models", n=len(models)))

    def _on_sum_models_failed(self, err: str) -> None:
        self.sum_fetch_btn.setEnabled(True)
        self.sum_fetch_btn.setText(tr(self.lang, "btn_fetch_models"))
        QMessageBox.warning(self, tr(self.lang, "dlg_fetch_failed"), err)

    # --- Categorized Emoji & Icon Picker Helpers ---
    def _refresh_icon_categories(self) -> None:
        while self.cat_bar_flow.count():
            it = self.cat_bar_flow.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        self.active_icon_cat_idx = max(0, min(self.active_icon_cat_idx, len(self.icon_categories) - 1))
        for idx, cat in enumerate(self.icon_categories):
            btn = QPushButton(cat.get("name", f"分类{idx + 1}"))
            btn.setObjectName("chipBtn")
            btn.setCheckable(True)
            btn.setChecked(idx == self.active_icon_cat_idx)
            btn.clicked.connect(lambda _=False, i=idx: self._select_icon_category(i))
            btn.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            btn.customContextMenuRequested.connect(lambda pos, b=btn, i=idx: self._cat_context_menu(b, pos, i))
            self.cat_bar_flow.addWidget(btn)

        add_cat_btn = QPushButton(tr(self.lang, "btn_add_cat"))
        add_cat_btn.setObjectName("chipBtn")
        add_cat_btn.clicked.connect(self._add_icon_category)
        self.cat_bar_flow.addWidget(add_cat_btn)

        self._refresh_active_category_icons()

    def _select_icon_category(self, idx: int) -> None:
        self.active_icon_cat_idx = idx
        self._refresh_icon_categories()

    def _add_icon_category(self) -> None:
        name, ok = QInputDialog.getText(
            self, tr(self.lang, "dlg_icon_cat_new_t"), tr(self.lang, "dlg_icon_cat_new_p")
        )
        if ok and name.strip():
            self.icon_categories.append({"name": name.strip(), "icons": []})
            self.active_icon_cat_idx = len(self.icon_categories) - 1
            self._refresh_icon_categories()

    def _cat_context_menu(self, btn: QPushButton, pos, idx: int) -> None:
        menu = QMenu(self)
        ren_act = QAction(tr(self.lang, "dlg_icon_cat_ren_t"), self)
        ren_act.triggered.connect(lambda: self._rename_icon_category(idx))
        del_act = QAction(tr(self.lang, "dlg_icon_cat_del"), self)
        del_act.triggered.connect(lambda: self._delete_icon_category(idx))
        menu.addAction(ren_act)
        menu.addAction(del_act)
        menu.exec(btn.mapToGlobal(pos))

    def _rename_icon_category(self, idx: int) -> None:
        old = self.icon_categories[idx].get("name", "")
        name, ok = QInputDialog.getText(
            self, tr(self.lang, "dlg_icon_cat_ren_t"), tr(self.lang, "dlg_icon_cat_ren_p"), text=old
        )
        if ok and name.strip():
            self.icon_categories[idx]["name"] = name.strip()
            self._refresh_icon_categories()

    def _delete_icon_category(self, idx: int) -> None:
        if len(self.icon_categories) <= 1:
            QMessageBox.warning(self, tr(self.lang, "tip_title"), tr(self.lang, "dlg_icon_cat_min"))
            return
        self.icon_categories.pop(idx)
        self.active_icon_cat_idx = max(0, self.active_icon_cat_idx - 1)
        self._refresh_icon_categories()

    def _refresh_active_category_icons(self) -> None:
        while self.cat_icons_flow.count():
            it = self.cat_icons_flow.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        if not self.icon_categories:
            return
        icons = self.icon_categories[self.active_icon_cat_idx].get("icons", [])
        if not icons:
            lbl = QLabel(tr(self.lang, "dlg_icon_empty"))
            lbl.setStyleSheet("font-size: 12px;")
            self.cat_icons_flow.addWidget(lbl)
            return

        for idx, entry in enumerate(icons):
            itype = entry.get("type", "emoji")
            val = entry.get("value", "✨")
            btn = QPushButton()
            btn.setFixedSize(36, 36)
            if itype == "image":
                btn.setIcon(build_icon_from_values("image", "", val))
                btn.setIconSize(btn.size() * 0.75)
            else:
                btn.setText(val)
            btn.setCheckable(True)
            is_active = (itype == self.icon_type) and (
                (itype == "emoji" and val == self.icon_emoji) or (itype == "image" and val == self.icon_image)
            )
            btn.setChecked(is_active)
            btn.clicked.connect(lambda _=False, i=idx: self._select_icon_in_cat(i))
            btn.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            btn.customContextMenuRequested.connect(lambda pos, b=btn, i=idx: self._icon_context_menu(b, pos, i))
            self.cat_icons_flow.addWidget(btn)

    def _select_icon_in_cat(self, icon_idx: int) -> None:
        icons = self.icon_categories[self.active_icon_cat_idx].get("icons", [])
        if 0 <= icon_idx < len(icons):
            entry = icons[icon_idx]
            if entry.get("type") == "image":
                self.icon_type = "image"
                self.icon_image = entry.get("value", "")
            else:
                self.icon_type = "emoji"
                self.icon_emoji = entry.get("value", "✨")
                self.custom_emoji_edit.setText(self.icon_emoji)
            self._refresh_active_category_icons()
            self._refresh_icon_preview()

    def _icon_context_menu(self, btn: QPushButton, pos, icon_idx: int) -> None:
        menu = QMenu(self)
        act = QAction(tr(self.lang, "dlg_icon_remove"), self)
        act.triggered.connect(lambda: self._remove_icon_from_cat(icon_idx))
        menu.addAction(act)
        menu.exec(btn.mapToGlobal(pos))

    def _remove_icon_from_cat(self, icon_idx: int) -> None:
        icons = self.icon_categories[self.active_icon_cat_idx].get("icons", [])
        if 0 <= icon_idx < len(icons):
            icons.pop(icon_idx)
            self._refresh_active_category_icons()

    def _add_emoji_to_active_cat(self) -> None:
        em = self.custom_emoji_edit.text().strip()
        if not em:
            return
        cat = self.icon_categories[self.active_icon_cat_idx]
        item = {"type": "emoji", "value": em}
        if item not in cat.setdefault("icons", []):
            cat["icons"].append(item)
        self.icon_type = "emoji"
        self.icon_emoji = em
        self._refresh_active_category_icons()
        self._refresh_icon_preview()

    def _upload_image_to_active_cat(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, tr(self.lang, "dlg_icon_pick_t"), "", tr(self.lang, "dlg_icon_pick_f")
        )
        if path:
            stored = copy_attachment_to_data(path)
            cat = self.icon_categories[self.active_icon_cat_idx]
            cat.setdefault("icons", []).append({"type": "image", "value": stored})
            self.icon_type = "image"
            self.icon_image = stored
            self._refresh_active_category_icons()
            self._refresh_icon_preview()

    def _refresh_icon_preview(self) -> None:
        icon = build_icon_from_values(self.icon_type, self.icon_emoji, self.icon_image)
        self.icon_preview.setPixmap(icon.pixmap(28, 28))

    # --- Main / OCR / Summary Preset Helpers ---
    def _load_preset_fields(self, idx: int) -> None:
        if 0 <= idx < len(self.presets):
            p = self.presets[idx]
            self.base_url_edit.setText(p.get("api_base_url", ""))
            self.api_key_edit.setText(p.get("api_key", ""))
            self.model_combo.setEditText(p.get("model", ""))
            self.sys_prompt_edit.setPlainText(p.get("system_prompt", ""))

    def _collect_main_preset(self, name: str) -> dict[str, Any]:
        return {
            "name": name,
            "api_base_url": self.base_url_edit.text().strip(),
            "api_key": self.api_key_edit.text().strip(),
            "model": self.model_combo.currentText().strip(),
            "system_prompt": self.sys_prompt_edit.toPlainText().strip(),
        }

    def _add_preset(self) -> None:
        name, ok = QInputDialog.getText(
            self, tr(self.lang, "dlg_main_preset_new_t"), tr(self.lang, "dlg_main_preset_new_p")
        )
        name = name.strip()
        if ok and name:
            if any(p.get("name") == name for p in self.presets):
                QMessageBox.warning(self, tr(self.lang, "tip_title"), tr(self.lang, "dlg_preset_dup"))
                return
            self.presets.append(self._collect_main_preset(name))
            self._reload_preset_combo(name)

    def _save_current_preset(self) -> None:
        idx = self.preset_combo.currentIndex()
        if 0 <= idx < len(self.presets):
            name = self.presets[idx]["name"]
            self.presets[idx] = self._collect_main_preset(name)
            QMessageBox.information(self, tr(self.lang, "dlg_updated"), tr(self.lang, "dlg_preset_updated", name=name))

    def _delete_current_preset(self) -> None:
        if len(self.presets) <= 1:
            QMessageBox.warning(self, tr(self.lang, "tip_title"), tr(self.lang, "dlg_preset_min"))
            return
        idx = self.preset_combo.currentIndex()
        if 0 <= idx < len(self.presets):
            self.presets.pop(idx)
            self._reload_preset_combo()

    def _fetch_models(self) -> None:
        if self.fetch_worker is not None:
            detach_running_worker(self.fetch_worker)
        self.fetch_models_btn.setEnabled(False)
        self.fetch_models_btn.setText(tr(self.lang, "btn_fetching"))
        self.fetch_worker = FetchModelsWorker(self.base_url_edit.text(), self.api_key_edit.text(), lang=self.lang)
        self.fetch_worker.models_loaded.connect(self._on_models_loaded)
        self.fetch_worker.failed.connect(self._on_models_failed)
        self.fetch_worker.start()

    def _on_models_loaded(self, models: list[str]) -> None:
        self.fetch_models_btn.setEnabled(True)
        self.fetch_models_btn.setText(tr(self.lang, "btn_fetch_models"))
        cur_text = self.model_combo.currentText().strip()
        self.model_combo.clear()
        self.model_combo.addItems(models)
        if cur_text:
            self.model_combo.setEditText(cur_text)
        QMessageBox.information(self, tr(self.lang, "dlg_success"), tr(self.lang, "dlg_fetched_models", n=len(models)))

    def _on_models_failed(self, err: str) -> None:
        self.fetch_models_btn.setEnabled(True)
        self.fetch_models_btn.setText(tr(self.lang, "btn_fetch_models"))
        QMessageBox.warning(self, tr(self.lang, "dlg_fetch_failed"), err)

    def _reload_ocr_preset_combo(self, target_name: str = "") -> None:
        self.ocr_preset_combo.blockSignals(True)
        self.ocr_preset_combo.clear()
        target_idx = 0
        for idx, p in enumerate(self.ocr_presets):
            self.ocr_preset_combo.addItem(p.get("name", f"OCR 预设 {idx + 1}"))
            if p.get("name") == target_name:
                target_idx = idx
        if self.ocr_presets:
            self.ocr_preset_combo.setCurrentIndex(target_idx)
        self.ocr_preset_combo.blockSignals(False)
        self._load_ocr_preset_fields(target_idx)

    def _load_ocr_preset_fields(self, idx: int) -> None:
        if 0 <= idx < len(self.ocr_presets):
            p = self.ocr_presets[idx]
            self.ocr_base_url_edit.setText(p.get("api_base_url", ""))
            self.ocr_api_key_edit.setText(p.get("api_key", ""))
            self.ocr_model_combo.setEditText(p.get("model", ""))
            self.ocr_prompt_edit.setPlainText(p.get("prompt", ""))

    def _collect_ocr_preset(self, name: str) -> dict[str, Any]:
        return {
            "name": name,
            "api_base_url": self.ocr_base_url_edit.text().strip(),
            "api_key": self.ocr_api_key_edit.text().strip(),
            "model": self.ocr_model_combo.currentText().strip(),
            "prompt": self.ocr_prompt_edit.toPlainText().strip(),
        }

    def _add_ocr_preset(self) -> None:
        name, ok = QInputDialog.getText(
            self, tr(self.lang, "dlg_ocr_preset_new_t"), tr(self.lang, "dlg_ocr_preset_new_p")
        )
        name = name.strip()
        if ok and name:
            if any(p.get("name") == name for p in self.ocr_presets):
                QMessageBox.warning(self, tr(self.lang, "tip_title"), tr(self.lang, "dlg_preset_dup"))
                return
            self.ocr_presets.append(self._collect_ocr_preset(name))
            self._reload_ocr_preset_combo(name)

    def _save_current_ocr_preset(self) -> None:
        idx = self.ocr_preset_combo.currentIndex()
        if 0 <= idx < len(self.ocr_presets):
            name = self.ocr_presets[idx]["name"]
            self.ocr_presets[idx] = self._collect_ocr_preset(name)
            QMessageBox.information(self, tr(self.lang, "dlg_updated"), tr(self.lang, "dlg_preset_updated", name=name))

    def _delete_current_ocr_preset(self) -> None:
        if len(self.ocr_presets) <= 1:
            QMessageBox.warning(self, tr(self.lang, "tip_title"), tr(self.lang, "dlg_preset_min"))
            return
        idx = self.ocr_preset_combo.currentIndex()
        if 0 <= idx < len(self.ocr_presets):
            self.ocr_presets.pop(idx)
            self._reload_ocr_preset_combo()

    def _fetch_ocr_models(self) -> None:
        if self.ocr_fetch_worker is not None:
            detach_running_worker(self.ocr_fetch_worker)
        self.ocr_fetch_btn.setEnabled(False)
        self.ocr_fetch_btn.setText(tr(self.lang, "btn_fetching"))
        self.ocr_fetch_worker = FetchModelsWorker(self.ocr_base_url_edit.text(), self.ocr_api_key_edit.text(), lang=self.lang)
        self.ocr_fetch_worker.models_loaded.connect(self._on_ocr_models_loaded)
        self.ocr_fetch_worker.failed.connect(self._on_ocr_models_failed)
        self.ocr_fetch_worker.start()

    def _on_ocr_models_loaded(self, models: list[str]) -> None:
        self.ocr_fetch_btn.setEnabled(True)
        self.ocr_fetch_btn.setText(tr(self.lang, "btn_fetch_models"))
        cur_text = self.ocr_model_combo.currentText().strip()
        self.ocr_model_combo.clear()
        self.ocr_model_combo.addItems(models)
        if cur_text:
            self.ocr_model_combo.setEditText(cur_text)
        QMessageBox.information(self, tr(self.lang, "dlg_success"), tr(self.lang, "dlg_fetched_models", n=len(models)))

    def _on_ocr_models_failed(self, err: str) -> None:
        self.ocr_fetch_btn.setEnabled(True)
        self.ocr_fetch_btn.setText(tr(self.lang, "btn_fetch_models"))
        QMessageBox.warning(self, tr(self.lang, "dlg_fetch_failed"), err)

    def _reload_summary_preset_combo(self, target_name: str = "") -> None:
        self.sum_preset_combo.blockSignals(True)
        self.sum_preset_combo.clear()
        target_idx = 0
        for idx, p in enumerate(self.summary_presets):
            self.sum_preset_combo.addItem(p.get("name", f"总结预设 {idx + 1}"))
            if p.get("name") == target_name:
                target_idx = idx
        if self.summary_presets:
            self.sum_preset_combo.setCurrentIndex(target_idx)
        self.sum_preset_combo.blockSignals(False)
        self._load_summary_preset_fields(target_idx)

    def _load_summary_preset_fields(self, idx: int) -> None:
        if 0 <= idx < len(self.summary_presets):
            self.sum_prompt_edit.setPlainText(self.summary_presets[idx].get("prompt", ""))

    def _add_summary_preset(self) -> None:
        name, ok = QInputDialog.getText(
            self, tr(self.lang, "dlg_sum_preset_new_t"), tr(self.lang, "dlg_main_preset_new_p")
        )
        name = name.strip()
        if ok and name:
            if any(p.get("name") == name for p in self.summary_presets):
                QMessageBox.warning(self, tr(self.lang, "tip_title"), tr(self.lang, "dlg_preset_dup"))
                return
            self.summary_presets.append({"name": name, "prompt": self.sum_prompt_edit.toPlainText().strip()})
            self._reload_summary_preset_combo(name)

    def _save_current_summary_preset(self) -> None:
        idx = self.sum_preset_combo.currentIndex()
        if 0 <= idx < len(self.summary_presets):
            name = self.summary_presets[idx]["name"]
            self.summary_presets[idx] = {"name": name, "prompt": self.sum_prompt_edit.toPlainText().strip()}
            QMessageBox.information(self, tr(self.lang, "dlg_updated"), tr(self.lang, "dlg_preset_updated", name=name))

    def _delete_current_summary_preset(self) -> None:
        if len(self.summary_presets) <= 1:
            QMessageBox.warning(self, tr(self.lang, "tip_title"), tr(self.lang, "dlg_preset_min"))
            return
        idx = self.sum_preset_combo.currentIndex()
        if 0 <= idx < len(self.summary_presets):
            self.summary_presets.pop(idx)
            self._reload_summary_preset_combo()

    def _edit_session_pointer(self) -> None:
        msgs = (self.current_session or {}).get("messages", [])
        max_floor = max(0, len(msgs) - 1)
        cur = max(0, min(self.edited_pointer or 0, max_floor))
        val, ok = QInputDialog.getInt(
            self,
            tr(self.lang, "dlg_ptr_edit_t"),
            tr(self.lang, "dlg_ptr_edit_p", max_f=max_floor),
            value=cur,
            minValue=0,
            maxValue=max_floor,
        )
        if ok:
            self.edited_pointer = val
            self.sum_ptr_lbl.setText(tr(self.lang, "lbl_cur_ptr", ptr=val))

    def _on_accept(self) -> None:
        idx = self.preset_combo.currentIndex()
        if 0 <= idx < len(self.presets):
            name = self.presets[idx]["name"]
            self.presets[idx] = self._collect_main_preset(name)
            self.config["active_preset"] = name

        oidx = self.ocr_preset_combo.currentIndex()
        if 0 <= oidx < len(self.ocr_presets):
            oname = self.ocr_presets[oidx]["name"]
            self.ocr_presets[oidx] = self._collect_ocr_preset(oname)
            self.config["ocr_active_preset"] = oname

        sidx = self.sum_preset_combo.currentIndex()
        if 0 <= sidx < len(self.summary_presets):
            sname = self.summary_presets[sidx]["name"]
            self.summary_presets[sidx] = {"name": sname, "prompt": self.sum_prompt_edit.toPlainText().strip()}
            self.config["summary_active_preset"] = sname

        self.accept()

    def get_updated_config(self) -> dict[str, Any]:
        updated = dict(self.config)
        updated["presets"] = self.presets
        updated["api_base_url"] = self.base_url_edit.text().strip()
        updated["api_key"] = self.api_key_edit.text().strip()
        updated["model"] = self.model_combo.currentText().strip()
        updated["system_prompt"] = self.sys_prompt_edit.toPlainText().strip()

        updated["ocr_presets"] = self.ocr_presets
        updated["ocr_api_base_url"] = self.ocr_base_url_edit.text().strip()
        updated["ocr_api_key"] = self.ocr_api_key_edit.text().strip()
        updated["ocr_model"] = self.ocr_model_combo.currentText().strip()
        updated["ocr_prompt"] = self.ocr_prompt_edit.toPlainText().strip()

        updated["summary_presets"] = self.summary_presets
        updated["summary_prompt"] = self.sum_prompt_edit.toPlainText().strip()
        updated["summary_api_preset"] = self.sum_api_combo.currentData() or "__follow_main__"
        updated["auto_summary_enabled"] = self.auto_sum_chk.isChecked()
        updated["auto_summary_trigger"] = self.auto_trigger_spin.value()
        updated["auto_summary_count"] = min(self.auto_count_spin.value(), max(1, self.auto_trigger_spin.value() - 1))

        updated["ui_language"] = self.lang_combo.currentData() or "zh"
        updated["theme"] = self.theme_combo.currentData() or "light"
        updated["font_size"] = self.font_size_spin.value()
        updated["font_zoom_shortcuts_enabled"] = self.zoom_shortcuts_chk.isChecked()
        updated["app_icon_type"] = self.icon_type
        updated["app_icon_emoji"] = self.icon_emoji
        updated["app_icon_image"] = self.icon_image
        updated["icon_categories"] = self.icon_categories
        updated["user_display_name"] = self.user_name_edit.text().strip() or tr(updated["ui_language"], "default_player")
        updated["port"] = self.port_spin.value()
        sync_default_prompts_for_language(updated, str(updated["ui_language"]))
        return updated

    def done(self, r: int) -> None:
        for attr in ("fetch_worker", "ocr_fetch_worker", "sum_fetch_worker"):
            w = getattr(self, attr, None)
            if w is not None:
                detach_running_worker(w)
                setattr(self, attr, None)
        super().done(r)

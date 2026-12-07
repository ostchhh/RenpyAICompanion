from typing import Any

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


from i18n import tr


class PromptSectionCard(QFrame):
    def __init__(self, section: dict[str, Any], lang: str = "zh", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.section = section
        self.setObjectName("contextCard")
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self.expanded = True

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 6, 10, 8)
        lay.setSpacing(4)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        cat = section.get("category", "")
        role = section.get("role", "system")
        title = section.get("title", "")
        tokens = section.get("tokens", 0)

        badge = QLabel(f"[{cat}]  Role: {role}  |  {title}  |  Tokens: ~{tokens}")
        badge.setStyleSheet("font-weight: bold; font-size: 12px;")
        header.addWidget(badge, 1)

        copy_btn = QPushButton(tr(lang, "btn_copy"))
        copy_btn.setObjectName("msgActionBtn")
        copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(section.get("content", "")))
        header.addWidget(copy_btn)

        self.toggle_btn = QPushButton("▲")
        self.toggle_btn.setObjectName("msgActionBtn")
        self.toggle_btn.clicked.connect(self.toggle_expand)
        header.addWidget(self.toggle_btn)

        lay.addLayout(header)

        self.content_box = QTextEdit()
        self.content_box.setReadOnly(True)
        self.content_box.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.content_box.setPlainText(section.get("content", ""))
        self.content_box.setFixedHeight(44)
        lay.addWidget(self.content_box)
        QTimer.singleShot(0, self._sync_box_height)

    def _sync_box_height(self) -> None:
        doc = self.content_box.document()
        vw = max(200, self.content_box.viewport().width())
        doc.setTextWidth(float(vw))
        doc_h = doc.size().height()
        self.content_box.setFixedHeight(max(34, min(220, int(doc_h) + 10)))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._sync_box_height()

    def toggle_expand(self) -> None:
        self.set_expanded(not self.expanded)

    def set_expanded(self, state: bool) -> None:
        self.expanded = state
        self.content_box.setVisible(state)
        self.toggle_btn.setText("▲" if state else "▼")


class PromptInspectorDialog(QDialog):
    """SillyTavern-style Prompt Inspector (does not call API)."""

    def __init__(
        self,
        sections: list[dict[str, Any]],
        model_name: str,
        preset_name: str,
        lang: str = "zh",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.lang = lang
        self.setWindowTitle(tr(lang, "pi_title"))
        self.resize(820, 620)
        self.sections = sections
        self.cards: list[PromptSectionCard] = []

        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        total_tokens = sum(s.get("tokens", 0) for s in sections)
        top_info = QHBoxLayout()
        self.stats_lbl = QLabel(tr(lang, "pi_stats", tok=total_tokens, shown=len(sections), total=len(sections)))
        self.stats_lbl.setStyleSheet("font-weight: bold; font-size: 13px;")
        top_info.addWidget(self.stats_lbl)
        top_info.addStretch()

        expand_all_btn = QPushButton(tr(lang, "pi_expand_all"))
        expand_all_btn.setObjectName("chipBtn")
        expand_all_btn.clicked.connect(lambda: self._set_all_expanded(True))
        top_info.addWidget(expand_all_btn)

        collapse_all_btn = QPushButton(tr(lang, "pi_collapse_all"))
        collapse_all_btn.setObjectName("chipBtn")
        collapse_all_btn.clicked.connect(lambda: self._set_all_expanded(False))
        top_info.addWidget(collapse_all_btn)

        copy_all_btn = QPushButton(tr(lang, "pi_copy_all"))
        copy_all_btn.setObjectName("chipBtn")
        copy_all_btn.clicked.connect(self._copy_all)
        top_info.addWidget(copy_all_btn)
        layout.addLayout(top_info)

        meta_lbl = QLabel(tr(lang, "pi_meta", model=model_name, preset=preset_name))
        meta_lbl.setStyleSheet("font-size: 12px;")
        layout.addWidget(meta_lbl)

        search_row = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(tr(lang, "pi_search_ph"))
        self.search_edit.textChanged.connect(self._apply_filter)
        search_row.addWidget(self.search_edit, 1)

        self.only_match_chk = QCheckBox(tr(lang, "pi_only_match"))
        self.only_match_chk.setChecked(True)
        self.only_match_chk.toggled.connect(self._apply_filter)
        search_row.addWidget(self.only_match_chk)
        layout.addLayout(search_row)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.container = QWidget()
        self.cards_layout = QVBoxLayout(self.container)
        self.cards_layout.setContentsMargins(6, 6, 6, 6)
        self.cards_layout.setSpacing(8)

        for sec in sections:
            card = PromptSectionCard(sec, lang=lang)
            self.cards.append(card)
            self.cards_layout.addWidget(card)
        self.cards_layout.addStretch(1)

        self.scroll.setWidget(self.container)
        layout.addWidget(self.scroll, 1)

    def _set_all_expanded(self, state: bool) -> None:
        for c in self.cards:
            c.set_expanded(state)

    def _copy_all(self) -> None:
        parts = []
        for s in self.sections:
            parts.append(f"=== [{s['category']}] ({s['role']}) {s['title']} ===\n{s['content']}")
        QApplication.clipboard().setText("\n\n".join(parts))

    def _apply_filter(self) -> None:
        kw = self.search_edit.text().strip().lower()
        only_match = self.only_match_chk.isChecked()
        shown = 0
        for card in self.cards:
            sec = card.section
            haystack = f"{sec.get('category', '')} {sec.get('title', '')} {sec.get('content', '')}".lower()
            matched = (not kw) or (kw in haystack)
            if only_match:
                card.setVisible(matched)
            else:
                card.setVisible(True)
            if matched:
                shown += 1
        total_tokens = sum(s.get("tokens", 0) for s in self.sections)
        self.stats_lbl.setText(tr(self.lang, "pi_stats", tok=total_tokens, shown=shown, total=len(self.sections)))

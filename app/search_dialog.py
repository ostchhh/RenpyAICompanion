import html
import re
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from i18n import tr
from storage import get_message_text, list_chat_sessions


class SearchResultCard(QFrame):
    clicked = Signal(str, int)  # session_id, floor_index

    def __init__(
        self,
        session_id: str,
        session_title: str,
        floor_index: int,
        role: str,
        snippet_html: str,
        lang: str = "zh",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.session_id = session_id
        self.floor_index = floor_index
        self.setObjectName("contextCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(4)

        role_lbl = tr(lang, "role_user") if role == "user" else tr(lang, "role_ai")
        hdr = QLabel(tr(lang, "search_card_hdr", title=session_title, floor=floor_index, role=role_lbl))
        hdr.setTextFormat(Qt.TextFormat.PlainText)
        hdr.setStyleSheet("font-size: 12px; font-weight: bold;")
        lay.addWidget(hdr)

        body = QLabel()
        body.setWordWrap(True)
        body.setTextFormat(Qt.TextFormat.RichText)
        body.setText(snippet_html)
        lay.addWidget(body)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.session_id, self.floor_index)
        super().mousePressEvent(event)


class SearchDialog(QDialog):
    """Chatbox-style search across current or all chats with highlighted snippets & floor jump."""

    jump_requested = Signal(str, int)  # session_id, floor_index

    def __init__(self, current_session: dict[str, Any], lang: str = "zh", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.lang = lang
        self.setWindowTitle(tr(lang, "search_title"))
        self.resize(720, 560)
        self.current_session = current_session

        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        top_row = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(tr(lang, "search_ph"))
        self.search_edit.textChanged.connect(self._run_search)
        top_row.addWidget(self.search_edit, 1)
        lay.addLayout(top_row)

        scope_row = QHBoxLayout()
        self.rb_current = QRadioButton(tr(lang, "search_cur"))
        self.rb_all = QRadioButton(tr(lang, "search_all"))
        self.rb_all.setChecked(True)
        grp = QButtonGroup(self)
        grp.addButton(self.rb_current)
        grp.addButton(self.rb_all)
        self.rb_current.toggled.connect(self._run_search)
        self.rb_all.toggled.connect(self._run_search)

        scope_row.addWidget(self.rb_current)
        scope_row.addWidget(self.rb_all)
        scope_row.addStretch()
        self.count_lbl = QLabel(tr(lang, "search_idle"))
        self.count_lbl.setStyleSheet("font-size: 12px;")
        scope_row.addWidget(self.count_lbl)
        lay.addLayout(scope_row)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.container = QWidget()
        self.container.setObjectName("scrollContainer")
        self.cards_lay = QVBoxLayout(self.container)
        self.cards_lay.setSpacing(8)
        self.cards_lay.addStretch()
        self.scroll.setWidget(self.container)
        lay.addWidget(self.scroll, 1)

        self.search_edit.setFocus()

    def _clear_results(self) -> None:
        while self.cards_lay.count() > 1:
            item = self.cards_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _make_snippet_html(self, text: str, kw: str) -> str:
        lower = text.lower()
        pos = lower.find(kw.lower())
        if pos < 0:
            return html.escape(text[:160])
        start = max(0, pos - 45)
        end = min(len(text), pos + len(kw) + 90)
        snippet = ("..." if start > 0 else "") + text[start:end] + ("..." if end < len(text) else "")
        parts: list[str] = []
        last = 0
        for m in re.finditer(re.escape(kw), snippet, re.IGNORECASE):
            if m.start() > last:
                parts.append(html.escape(snippet[last : m.start()]))
            parts.append(
                f'<span style="background-color:#f5d90a; color:#111; font-weight:bold;">{html.escape(m.group(0))}</span>'
            )
            last = m.end()
        if last < len(snippet):
            parts.append(html.escape(snippet[last:]))
        return "".join(parts).replace("\n", "<br>")

    def _run_search(self) -> None:
        self._clear_results()
        kw = self.search_edit.text().strip()
        if not kw:
            self.count_lbl.setText(tr(self.lang, "search_idle"))
            return

        sessions = [self.current_session] if self.rb_current.isChecked() else list_chat_sessions(include_archived=False)
        kw_low = kw.lower()
        matches = 0
        insert_pos = 0

        for sess in sessions:
            sid = sess.get("id", "")
            title = sess.get("title", tr(self.lang, "new_chat"))
            for idx, msg in enumerate(sess.get("messages", [])):
                text = get_message_text(msg)
                ocr = str(msg.get("ocr_text", ""))
                combined = f"{text}\n{ocr}".strip() if ocr else text
                if kw_low in combined.lower():
                    snippet_html = self._make_snippet_html(combined, kw)
                    card = SearchResultCard(sid, title, idx, msg.get("role", "user"), snippet_html, lang=self.lang)
                    card.clicked.connect(self._on_card_clicked)
                    self.cards_lay.insertWidget(insert_pos, card)
                    insert_pos += 1
                    matches += 1
                    if matches >= 80:
                        break
            if matches >= 80:
                break

        self.count_lbl.setText(tr(self.lang, "search_found", n=matches))

    def _on_card_clicked(self, session_id: str, floor_index: int) -> None:
        self.jump_requested.emit(session_id, floor_index)
        self.accept()

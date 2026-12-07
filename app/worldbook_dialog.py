import uuid
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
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
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from i18n import tr
from storage import import_worldbook_from_file, load_worldbooks, save_worldbooks


class WorldbookDialog(QDialog):
    """SillyTavern-style Worldbook / Lorebook manager for custom style & rules."""

    def __init__(self, lang: str = "zh", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.lang = lang
        self.setWindowTitle(tr(lang, "wb_title"))
        self.resize(860, 560)
        self.books: list[dict[str, Any]] = load_worldbooks()
        self._loading = False

        layout = QVBoxLayout(self)

        tip = QLabel(tr(lang, "wb_tip"))
        tip.setWordWrap(True)
        tip.setStyleSheet("font-size: 12px;")
        layout.addWidget(tip)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(splitter, 1)

        # Left: Worldbooks list
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 6, 0)
        ll.addWidget(QLabel(tr(lang, "wb_books")))
        self.book_list = QListWidget()
        self.book_list.currentRowChanged.connect(self._on_book_selected)
        self.book_list.itemChanged.connect(self._on_book_checked)
        ll.addWidget(self.book_list, 1)

        b_btns = QHBoxLayout()
        new_b = QPushButton(tr(lang, "btn_new"))
        new_b.clicked.connect(self._new_book)
        imp_b = QPushButton(tr(lang, "wb_import"))
        imp_b.clicked.connect(self._import_book)
        del_b = QPushButton(tr(lang, "btn_del"))
        del_b.clicked.connect(self._delete_book)
        b_btns.addWidget(new_b)
        b_btns.addWidget(imp_b)
        b_btns.addWidget(del_b)
        ll.addLayout(b_btns)
        splitter.addWidget(left)

        # Middle: Entries list
        mid = QWidget()
        ml = QVBoxLayout(mid)
        ml.setContentsMargins(6, 0, 6, 0)
        ml.addWidget(QLabel(tr(lang, "wb_entries")))
        self.entry_list = QListWidget()
        self.entry_list.currentRowChanged.connect(self._on_entry_selected)
        self.entry_list.itemChanged.connect(self._on_entry_checked)
        ml.addWidget(self.entry_list, 1)

        e_btns = QHBoxLayout()
        new_e = QPushButton(tr(lang, "wb_add_entry"))
        new_e.clicked.connect(self._new_entry)
        del_e = QPushButton(tr(lang, "wb_del_entry"))
        del_e.clicked.connect(self._delete_entry)
        e_btns.addWidget(new_e)
        e_btns.addWidget(del_e)
        ml.addLayout(e_btns)
        splitter.addWidget(mid)

        # Right: Entry editor
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(6, 0, 0, 0)
        form = QFormLayout()
        self.entry_name_edit = QLineEdit()
        self.entry_name_edit.textChanged.connect(self._on_entry_fields_edited)

        self.entry_pos_combo = QComboBox()
        self.entry_pos_combo.addItem(tr(lang, "wb_pos_sys"), "after_system")
        self.entry_pos_combo.addItem(tr(lang, "wb_pos_ctx"), "after_context")
        self.entry_pos_combo.currentIndexChanged.connect(self._on_entry_fields_edited)

        form.addRow(tr(lang, "wb_entry_name"), self.entry_name_edit)
        form.addRow(tr(lang, "wb_entry_pos"), self.entry_pos_combo)
        rl.addLayout(form)

        rl.addWidget(QLabel(tr(lang, "wb_entry_content")))
        self.entry_content_edit = QTextEdit()
        self.entry_content_edit.textChanged.connect(self._on_entry_fields_edited)
        rl.addWidget(self.entry_content_edit, 1)
        splitter.addWidget(right)

        splitter.setSizes([210, 230, 420])

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText(tr(lang, "btn_save"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(tr(lang, "btn_cancel"))
        buttons.accepted.connect(self._save_and_close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._refresh_books()

    def _refresh_books(self, select_row: int = 0) -> None:
        self._loading = True
        self.book_list.clear()
        for b in self.books:
            item = QListWidgetItem(b.get("name", "未命名世界书"))
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if b.get("enabled") else Qt.CheckState.Unchecked)
            self.book_list.addItem(item)
        self._loading = False
        if self.books:
            self.book_list.setCurrentRow(max(0, min(select_row, len(self.books) - 1)))
        else:
            self._refresh_entries()

    def _on_book_checked(self, item: QListWidgetItem) -> None:
        if self._loading:
            return
        row = self.book_list.row(item)
        if 0 <= row < len(self.books):
            self.books[row]["enabled"] = item.checkState() == Qt.CheckState.Checked

    def _on_book_selected(self, row: int) -> None:
        self._refresh_entries(0)

    def _current_book(self) -> dict[str, Any] | None:
        r = self.book_list.currentRow()
        return self.books[r] if 0 <= r < len(self.books) else None

    def _refresh_entries(self, select_row: int = 0) -> None:
        self._loading = True
        self.entry_list.clear()
        book = self._current_book()
        if book:
            for e in book.get("entries", []):
                item = QListWidgetItem(e.get("name", "未命名条目"))
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Checked if e.get("enabled") else Qt.CheckState.Unchecked)
                self.entry_list.addItem(item)
        self._loading = False
        if book and book.get("entries"):
            self.entry_list.setCurrentRow(max(0, min(select_row, len(book["entries"]) - 1)))
        else:
            self._load_entry_editor(None)

    def _on_entry_checked(self, item: QListWidgetItem) -> None:
        if self._loading:
            return
        book = self._current_book()
        row = self.entry_list.row(item)
        if book and 0 <= row < len(book.get("entries", [])):
            book["entries"][row]["enabled"] = item.checkState() == Qt.CheckState.Checked

    def _on_entry_selected(self, row: int) -> None:
        book = self._current_book()
        if book and 0 <= row < len(book.get("entries", [])):
            self._load_entry_editor(book["entries"][row])
        else:
            self._load_entry_editor(None)

    def _load_entry_editor(self, entry: dict[str, Any] | None) -> None:
        self._loading = True
        if entry is None:
            self.entry_name_edit.setText("")
            self.entry_content_edit.setPlainText("")
            self.entry_name_edit.setEnabled(False)
            self.entry_pos_combo.setEnabled(False)
            self.entry_content_edit.setEnabled(False)
        else:
            self.entry_name_edit.setEnabled(True)
            self.entry_pos_combo.setEnabled(True)
            self.entry_content_edit.setEnabled(True)
            self.entry_name_edit.setText(entry.get("name", ""))
            pos_idx = self.entry_pos_combo.findData(entry.get("position", "after_system"))
            self.entry_pos_combo.setCurrentIndex(max(0, pos_idx))
            self.entry_content_edit.setPlainText(entry.get("content", ""))
        self._loading = False

    def _on_entry_fields_edited(self) -> None:
        if self._loading:
            return
        book = self._current_book()
        row = self.entry_list.currentRow()
        if book and 0 <= row < len(book.get("entries", [])):
            entry = book["entries"][row]
            entry["name"] = self.entry_name_edit.text().strip() or tr(self.lang, "wb_unnamed")
            entry["position"] = self.entry_pos_combo.currentData()
            entry["content"] = self.entry_content_edit.toPlainText()
            item = self.entry_list.item(row)
            if item:
                self._loading = True
                item.setText(entry["name"])
                self._loading = False

    def _new_book(self) -> None:
        name, ok = QInputDialog.getText(self, tr(self.lang, "wb_new_book_t"), tr(self.lang, "wb_new_book_p"))
        if ok and name.strip():
            self.books.append({
                "id": uuid.uuid4().hex[:10],
                "name": name.strip(),
                "enabled": True,
                "entries": [],
            })
            self._refresh_books(len(self.books) - 1)

    def _import_book(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, tr(self.lang, "wb_import_t"), "", tr(self.lang, "wb_import_f")
        )
        if not path:
            return
        try:
            book = import_worldbook_from_file(path, lang=self.lang)
            self.books.append(book)
            self._refresh_books(len(self.books) - 1)
            QMessageBox.information(
                self,
                tr(self.lang, "wb_import_ok_t"),
                tr(self.lang, "wb_import_ok_m", name=book["name"], cnt=len(book["entries"])),
            )
        except Exception as exc:
            QMessageBox.warning(self, tr(self.lang, "wb_import_err_t"), str(exc))

    def _delete_book(self) -> None:
        r = self.book_list.currentRow()
        if 0 <= r < len(self.books):
            self.books.pop(r)
            self._refresh_books(max(0, r - 1))

    def _new_entry(self) -> None:
        book = self._current_book()
        if not book:
            QMessageBox.information(self, tr(self.lang, "tip_title"), tr(self.lang, "wb_need_book"))
            return
        book.setdefault("entries", []).append({
            "id": uuid.uuid4().hex[:8],
            "name": tr(self.lang, "wb_new_entry_name"),
            "enabled": True,
            "position": "after_system",
            "content": "",
        })
        self._refresh_entries(len(book["entries"]) - 1)

    def _delete_entry(self) -> None:
        book = self._current_book()
        r = self.entry_list.currentRow()
        if book and 0 <= r < len(book.get("entries", [])):
            book["entries"].pop(r)
            self._refresh_entries(max(0, r - 1))

    def _save_and_close(self) -> None:
        save_worldbooks(self.books)
        self.accept()

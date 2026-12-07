from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtWidgets import QLabel, QLayout, QSizePolicy


class FlowLayout(QLayout):
    """Wrapping layout allowing toolbars and checkboxes to reflow when window is very narrow."""

    def __init__(self, parent=None, margin: int = 0, h_spacing: int = 6, v_spacing: int = 4) -> None:
        super().__init__(parent)
        self._items = []
        self._h_space = h_spacing
        self._v_space = v_spacing
        self.setContentsMargins(margin, margin, margin, margin)

    def addItem(self, item) -> None:
        self._items.append(item)

    def horizontalSpacing(self) -> int:
        return self._h_space

    def verticalSpacing(self) -> int:
        return self._v_space

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int):
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self) -> Qt.Orientation:
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize()
        for item in self._items:
            ms = item.minimumSize()
            if isinstance(item.widget(), QLabel):
                ms = QSize(0, ms.height())
            size = size.expandedTo(ms)
        m = self.contentsMargins()
        size += QSize(m.left() + m.right(), m.top() + m.bottom())
        return size

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        m = self.contentsMargins()
        effective = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x = effective.x()
        y = effective.y()
        line_height = 0
        avail_w = max(1, effective.width()) if effective.width() > 0 else 0
        row_items: list[tuple] = []

        def flush_row(row_y: int, row_h: int) -> None:
            if test_only:
                return
            for row_item, row_x, sz in row_items:
                offset_y = max(0, (row_h - sz.height()) // 2)
                row_item.setGeometry(QRect(QPoint(row_x, row_y + offset_y), sz))

        for item in self._items:
            if item.widget() and not item.widget().isVisibleTo(self.parentWidget()):
                continue
            hint = item.sizeHint()
            item_w = min(hint.width(), avail_w) if avail_w > 0 else hint.width()
            item_h = item.heightForWidth(item_w) if (item_w < hint.width() and item.hasHeightForWidth()) else hint.height()
            sz = QSize(item_w, item_h)
            next_x = x + sz.width() + self._h_space
            if next_x - self._h_space > effective.right() and line_height > 0:
                flush_row(y, line_height)
                row_items.clear()
                x = effective.x()
                y = y + line_height + self._v_space
                next_x = x + sz.width() + self._h_space
                line_height = 0

            row_items.append((item, x, sz))
            x = next_x
            line_height = max(line_height, sz.height())

        if row_items:
            flush_row(y, line_height)

        return y + line_height - rect.y() + m.bottom()

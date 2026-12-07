import ctypes
import ctypes.wintypes
import html
import os
import sys
import time
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import markdown
from PySide6.QtCore import QBuffer, QEvent, QFileInfo, QIODevice, QObject, QPointF, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QAction,
    QColor,
    QDesktopServices,
    QDragEnterEvent,
    QDropEvent,
    QFont,
    QFontMetrics,
    QIcon,
    QImage,
    QKeyEvent,
    QKeySequence,
    QNativeGestureEvent,
    QPainter,
    QPen,
    QPixmap,
    QShortcut,
    QTextOption,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFileIconProvider,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from flow_layout import FlowLayout
from i18n import tr
from llm_client import (
    IMAGE_EXTS,
    ChatStreamWorker,
    OcrWorker,
    build_api_messages,
    build_prompt_sections,
    count_words,
    detach_running_worker,
    estimate_tokens,
    format_dialogue_line,
)
from patch_installer import PATCH_FILENAME, install_or_update_patch
from prompt_inspector import PromptInspectorDialog
from search_dialog import SearchDialog
from server import GameEventBridge, GameStateStore, RenpyHTTPServer
from settings_dialog import SettingsDialog, build_icon_from_values
from storage import (
    DATA_DIR,
    cleanup_unused_attachments,
    copy_attachment_to_data,
    delete_chat_session,
    get_message_text,
    list_chat_sessions,
    load_chat_session,
    load_config,
    load_worldbooks,
    new_chat_session,
    save_chat_session,
    save_config,
    save_png_bytes_to_attachments,
    sync_default_prompts_for_language,
)
from summary_dialog import SummaryDialog
from themes import THEME_PALETTES, build_stylesheet, get_palette
from worldbook_dialog import WorldbookDialog


def create_app_icon(config: dict[str, Any] | None = None) -> QIcon:
    """Build application & taskbar icon from custom emoji or uploaded image."""
    if config:
        return build_icon_from_values(
            str(config.get("app_icon_type", "emoji")),
            str(config.get("app_icon_emoji", "✨")),
            str(config.get("app_icon_image", "")),
        )
    return build_icon_from_values("emoji", "✨", "")


def _hex_to_colorref(hex_color: str) -> int:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (b << 16) | (g << 8) | r


if sys.platform == "win32":
    class _Win32Margins(ctypes.Structure):
        _fields_ = [
            ("cxLeftWidth", ctypes.c_int),
            ("cxRightWidth", ctypes.c_int),
            ("cyTopHeight", ctypes.c_int),
            ("cyBottomHeight", ctypes.c_int),
        ]

    class _Win32MonitorInfo(ctypes.Structure):
        _fields_ = [
            ("cbSize", ctypes.wintypes.DWORD),
            ("rcMonitor", ctypes.wintypes.RECT),
            ("rcWork", ctypes.wintypes.RECT),
            ("dwFlags", ctypes.wintypes.DWORD),
        ]

    class _Win32NcCalcSizeParams(ctypes.Structure):
        _fields_ = [
            ("rgrc", ctypes.wintypes.RECT * 3),
            ("lppos", ctypes.c_void_p),
        ]

    _USER32 = ctypes.WinDLL("user32", use_last_error=True)
    _USER32.GetWindowLongW.argtypes = [ctypes.wintypes.HWND, ctypes.c_int]
    _USER32.GetWindowLongW.restype = ctypes.c_long
    _USER32.SetWindowLongW.argtypes = [ctypes.wintypes.HWND, ctypes.c_int, ctypes.c_long]
    _USER32.SetWindowLongW.restype = ctypes.c_long
    _USER32.SetWindowPos.argtypes = [
        ctypes.wintypes.HWND,
        ctypes.wintypes.HWND,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.wintypes.UINT,
    ]
    _USER32.SetWindowPos.restype = ctypes.wintypes.BOOL
    _USER32.GetWindowRect.argtypes = [ctypes.wintypes.HWND, ctypes.POINTER(ctypes.wintypes.RECT)]
    _USER32.GetWindowRect.restype = ctypes.wintypes.BOOL
    _USER32.IsZoomed.argtypes = [ctypes.wintypes.HWND]
    _USER32.IsZoomed.restype = ctypes.wintypes.BOOL
    _USER32.MonitorFromWindow.argtypes = [ctypes.wintypes.HWND, ctypes.wintypes.DWORD]
    _USER32.MonitorFromWindow.restype = ctypes.wintypes.HANDLE
    _USER32.GetMonitorInfoW.argtypes = [ctypes.wintypes.HANDLE, ctypes.c_void_p]
    _USER32.GetMonitorInfoW.restype = ctypes.wintypes.BOOL
    _USER32.LoadCursorW.argtypes = [ctypes.wintypes.HINSTANCE, ctypes.c_void_p]
    _USER32.LoadCursorW.restype = ctypes.wintypes.HANDLE
    _USER32.SetCursor.argtypes = [ctypes.wintypes.HANDLE]
    _USER32.SetCursor.restype = ctypes.wintypes.HANDLE
    _USER32.GetSystemMenu.argtypes = [ctypes.wintypes.HWND, ctypes.wintypes.BOOL]
    _USER32.GetSystemMenu.restype = ctypes.wintypes.HMENU
    _USER32.EnableMenuItem.argtypes = [ctypes.wintypes.HMENU, ctypes.wintypes.UINT, ctypes.wintypes.UINT]
    _USER32.EnableMenuItem.restype = ctypes.wintypes.BOOL

    _DWMAPI = ctypes.WinDLL("dwmapi", use_last_error=True)
    _DWMAPI.DwmSetWindowAttribute.argtypes = [
        ctypes.wintypes.HWND,
        ctypes.wintypes.DWORD,
        ctypes.c_void_p,
        ctypes.wintypes.DWORD,
    ]
    _DWMAPI.DwmSetWindowAttribute.restype = ctypes.c_long
    _DWMAPI.DwmExtendFrameIntoClientArea.argtypes = [ctypes.wintypes.HWND, ctypes.POINTER(_Win32Margins)]
    _DWMAPI.DwmExtendFrameIntoClientArea.restype = ctypes.c_long


def ensure_close_button_enabled(widget: QWidget) -> None:
    if sys.platform != "win32":
        return
    try:
        hwnd = int(widget.winId())
        hmenu = _USER32.GetSystemMenu(hwnd, False)
        if hmenu:
            _USER32.EnableMenuItem(hmenu, 0xF060, 0)  # SC_CLOSE, MF_BYCOMMAND | MF_ENABLED
    except Exception:
        pass


def apply_windows_titlebar_theme(widget: QWidget, theme_key: str) -> None:
    if sys.platform != "win32":
        return
    try:
        pal = get_palette(theme_key)
        is_light = pal.get("is_light") == "1"
        hwnd = int(widget.winId())
        use_dark = ctypes.c_int(0 if is_light else 1)
        _DWMAPI.DwmSetWindowAttribute(
            hwnd, 20, ctypes.byref(use_dark), ctypes.sizeof(use_dark)
        )
        caption_color = ctypes.c_int(_hex_to_colorref(pal["sidebar_bg"]))
        _DWMAPI.DwmSetWindowAttribute(
            hwnd, 35, ctypes.byref(caption_color), ctypes.sizeof(caption_color)
        )
        text_color = ctypes.c_int(_hex_to_colorref(pal["text"]))
        _DWMAPI.DwmSetWindowAttribute(
            hwnd, 36, ctypes.byref(text_color), ctypes.sizeof(text_color)
        )
    except Exception:
        pass


def apply_windows_rounded_corners(widget: QWidget) -> None:
    if sys.platform != "win32":
        return
    try:
        hwnd = int(widget.winId())
        pref = ctypes.c_int(2)  # DWMWCP_ROUND
        _DWMAPI.DwmSetWindowAttribute(
            hwnd, 33, ctypes.byref(pref), ctypes.sizeof(pref)
        )
    except Exception:
        pass


def _has_win32_borderless_styles(hwnd: int) -> bool:
    if sys.platform != "win32" or not hwnd:
        return False
    style = _USER32.GetWindowLongW(hwnd, -16) & 0xFFFFFFFF
    return (style & 0x80000000) == 0 and (style & 0x00040000) != 0 and (style & 0x00C00000) == 0x00C00000


def apply_win32_borderless_frame(widget: QWidget) -> None:
    """Ensure WS_OVERLAPPEDWINDOW styles (without WS_POPUP) exist so frameless Windows 11 supports resize & Snap."""
    if sys.platform != "win32":
        return
    try:
        hwnd = int(widget.winId())
        gwl_style = -16
        ws_popup = 0x80000000
        # WS_CAPTION | WS_SYSMENU | WS_THICKFRAME | WS_MINIMIZEBOX | WS_MAXIMIZEBOX
        ws_overlapped_bits = 0x00CF0000
        style = _USER32.GetWindowLongW(hwnd, gwl_style) & 0xFFFFFFFF
        new_style = (style & ~ws_popup) | ws_overlapped_bits
        if new_style != style:
            _USER32.SetWindowLongW(hwnd, gwl_style, ctypes.c_long(new_style).value)
        margins = _Win32Margins(1, 1, 1, 1)
        _DWMAPI.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))
        # SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED
        _USER32.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x0002 | 0x0001 | 0x0004 | 0x0020)
    except Exception:
        pass


class GlobalThemeEventFilter(QObject):
    """Automatically applies theme titlebar and close button state to popup dialogs."""

    def __init__(self, get_theme_fn) -> None:
        super().__init__()
        self.get_theme_fn = get_theme_fn

    def eventFilter(self, obj, event) -> bool:
        if event.type() == QEvent.Type.Show and isinstance(obj, QWidget) and obj.isWindow():
            if not isinstance(obj, MainWindow):
                apply_windows_titlebar_theme(obj, self.get_theme_fn())
                ensure_close_button_enabled(obj)
        return super().eventFilter(obj, event)


class _TitleBarGlyphButton(QPushButton):
    """Uniform vector glyph button for custom title bar window controls (min / max / restore / close)."""

    def __init__(self, kind: str, parent: QWidget | None = None) -> None:
        super().__init__("", parent)
        self._kind = kind
        self._glyph_color = QColor("#e6e7ec")
        self.setObjectName("titleBarCloseBtn" if kind == "close" else "titleBarBtn")
        self.setFixedSize(30, 24)

    def set_kind(self, kind: str) -> None:
        if self._kind != kind:
            self._kind = kind
            self.update()

    def set_glyph_color(self, hex_color: str) -> None:
        self._glyph_color = QColor(hex_color)
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        col = QColor("#ffffff") if (self._kind == "close" and (self.underMouse() or self.isDown())) else self._glyph_color
        p = QPainter(self)
        cx = self.width() / 2.0
        cy = self.height() / 2.0
        if self._kind == "min":
            p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
            p.setPen(QPen(col, 1.2))
            p.drawLine(QPointF(cx - 5.0, cy), QPointF(cx + 4.5, cy))
        elif self._kind == "max":
            p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
            p.setPen(QPen(col, 1.1))
            p.drawRect(QRectF(cx - 4.5, cy - 4.5, 9.0, 9.0))
        elif self._kind == "restore":
            p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
            p.setPen(QPen(col, 1.1))
            # Back top-right L frame + front 7x7 square inside the exact 10x10 bounding box
            p.drawRect(QRectF(cx - 4.5, cy - 2.5, 7.0, 7.0))
            p.drawLine(QPointF(cx - 2.5, cy - 2.5), QPointF(cx - 2.5, cy - 4.5))
            p.drawLine(QPointF(cx - 2.5, cy - 4.5), QPointF(cx + 4.5, cy - 4.5))
            p.drawLine(QPointF(cx + 4.5, cy - 4.5), QPointF(cx + 4.5, cy + 2.5))
            p.drawLine(QPointF(cx + 4.5, cy + 2.5), QPointF(cx + 2.5, cy + 2.5))
        elif self._kind == "close":
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            pen = QPen(col, 1.3)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLine(QPointF(cx - 4.5, cy - 4.5), QPointF(cx + 4.5, cy + 4.5))
            p.drawLine(QPointF(cx + 4.5, cy - 4.5), QPointF(cx - 4.5, cy + 4.5))


class _ElidedLabel(QLabel):
    """Single-line label that elides overflow text instead of clipping or inflating layout width."""

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self._full_text = text
        self.setMinimumWidth(0)
        self.setWordWrap(False)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setToolTip(text)

    def setText(self, text: str) -> None:
        self._full_text = text
        self.setToolTip(text)
        self._update_elision()

    def fullText(self) -> str:
        return self._full_text

    def _update_elision(self) -> None:
        w = self.width()
        if w > 0:
            fm = self.fontMetrics()
            super().setText(fm.elidedText(self._full_text, Qt.TextElideMode.ElideRight, max(16, w - 2)))
        else:
            super().setText(self._full_text)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_elision()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._update_elision()


class _FlowContainer(QWidget):
    """Host widget for FlowLayout that keeps vertical space exact at any width or font size."""

    def __init__(self, h_spacing: int = 6, v_spacing: int = 4, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.flow = FlowLayout(self, margin=0, h_spacing=h_spacing, v_spacing=v_spacing)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

    def sync_height_for_width(self, width: int) -> int:
        w = max(1, width)
        h = self.flow.heightForWidth(w)
        if h > 0 and (self.minimumHeight() != h or self.maximumHeight() != h):
            self.setFixedHeight(h)
            self.updateGeometry()
        return h

    def sizeHint(self) -> QSize:
        h = self.minimumHeight() if self.minimumHeight() > 0 else self.flow.heightForWidth(max(1, self.width()))
        return QSize(self.flow.minimumSize().width(), max(1, h))

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def _sync_height(self) -> None:
        self.sync_height_for_width(self.width())

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._sync_height()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            QTimer.singleShot(0, self._sync_height)


class CustomTitleBar(QWidget):
    """Frameless custom title bar with app icon, title, Pin button left of Min/Max/Close."""

    def __init__(self, icon: QIcon, title: str, lang: str = "zh", parent: QMainWindow | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("titleBar")
        self.setFixedHeight(34)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 5, 8, 3)
        lay.setSpacing(6)

        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(18, 18)
        self.icon_lbl.setScaledContents(True)
        self.set_icon(icon)
        lay.addWidget(self.icon_lbl)

        self.title_lbl = _ElidedLabel(title)
        self.title_lbl.setObjectName("titleBarLabel")
        lay.addWidget(self.title_lbl, 1)

        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(0, 0, 0, 0)
        btn_row.setSpacing(2)

        self.pin_btn = QPushButton("📌")
        self.pin_btn.setObjectName("titleBarPinBtn")
        self.pin_btn.setCheckable(True)
        self.pin_btn.setFixedSize(28, 24)
        btn_row.addWidget(self.pin_btn)

        self.min_btn = _TitleBarGlyphButton("min")
        btn_row.addWidget(self.min_btn)

        self.max_btn = _TitleBarGlyphButton("max")
        btn_row.addWidget(self.max_btn)

        self.close_btn = _TitleBarGlyphButton("close")
        btn_row.addWidget(self.close_btn)
        lay.addLayout(btn_row)

        self.set_language(lang, title)

    def update_palette(self, pal: dict[str, str]) -> None:
        txt = pal.get("text", "#e6e7ec")
        self.min_btn.set_glyph_color(txt)
        self.max_btn.set_glyph_color(txt)
        self.close_btn.set_glyph_color(txt)

    def set_icon(self, icon: QIcon) -> None:
        self.icon_lbl.setPixmap(icon.pixmap(18, 18))

    def set_title(self, title: str) -> None:
        self.title_lbl.setText(title)

    def set_language(self, lang: str, title: str) -> None:
        self.set_title(title)
        self.pin_btn.setToolTip(tr(lang, "title_pin_tip"))
        self.min_btn.setToolTip(tr(lang, "title_min_tip"))
        self.max_btn.setToolTip(tr(lang, "title_max_tip"))
        self.close_btn.setToolTip(tr(lang, "title_close_tip"))

    def update_max_icon(self, is_maximized: bool) -> None:
        self.max_btn.set_kind("restore" if is_maximized else "max")

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            win = self.window()
            if win and win.windowHandle():
                win.windowHandle().startSystemMove()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            win = self.window()
            if isinstance(win, MainWindow):
                win._toggle_maximize()
                event.accept()
                return
        super().mouseDoubleClickEvent(event)


class _SafeHtmlSanitizer(HTMLParser):
    """Strip unsafe tags/attributes/schemes from Markdown-rendered HTML before passing to Qt RichText."""

    _ALLOWED_TAGS = {
        "p", "br", "strong", "b", "em", "i", "code", "pre",
        "ul", "ol", "li", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6",
        "table", "thead", "tbody", "tr", "th", "td", "hr", "del", "a",
    }
    _VOID_TAGS = {"br", "hr"}
    _DROP_BODY_TAGS = {"script", "style"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._drop_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self._DROP_BODY_TAGS:
            self._drop_depth += 1
            return
        if self._drop_depth > 0 or t not in self._ALLOWED_TAGS:
            return
        if t == "a":
            href = ""
            for k, v in attrs:
                if k.lower() == "href" and v:
                    parsed = urlparse(v.strip())
                    if parsed.scheme.lower() in ("http", "https"):
                        href = html.escape(v.strip(), quote=True)
                    break
            if href:
                self._parts.append(f'<a href="{href}">')
            else:
                self._parts.append("<a>")
        elif t in self._VOID_TAGS:
            self._parts.append(f"<{t}/>")
        else:
            self._parts.append(f"<{t}>")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self._DROP_BODY_TAGS:
            if self._drop_depth > 0:
                self._drop_depth -= 1
            return
        if self._drop_depth > 0 or t not in self._ALLOWED_TAGS or t in self._VOID_TAGS:
            return
        self._parts.append(f"</{t}>")

    def handle_data(self, data: str) -> None:
        if self._drop_depth == 0:
            self._parts.append(html.escape(data, quote=False))

    def get_html(self) -> str:
        return "".join(self._parts)


def _open_safe_external_link(url_str: str) -> None:
    url = QUrl(url_str.strip())
    if url.scheme().lower() in ("http", "https"):
        QDesktopServices.openUrl(url)


def render_markdown_html(text: str, palette: dict[str, str], font_size: int = 13) -> str:
    raw_html = markdown.markdown(
        text or "",
        extensions=["fenced_code", "tables", "nl2br"],
    )
    sanitizer = _SafeHtmlSanitizer()
    sanitizer.feed(raw_html)
    sanitizer.close()
    body = sanitizer.get_html()
    return (
        "<style>"
        f"body, div, p, li, td, th {{ font-size: {font_size}px; color: {palette['text']}; line-height: 1.6; word-wrap: break-word; }}"
        f"code {{ background-color: {palette['code_bg']}; padding: 2px 4px; font-family: Consolas, monospace; }}"
        f"pre {{ background-color: {palette['pre_bg']}; padding: 8px; white-space: pre-wrap; word-wrap: break-word; }}"
        f"table {{ border-collapse: collapse; margin: 6px 0; }}"
        f"th, td {{ border: 1px solid {palette['card_border']}; padding: 4px 8px; }}"
        f"a {{ color: {palette['link']}; }}"
        "p { margin: 4px 0; }"
        "</style>"
        f"{body}"
    )


class ChatInputEdit(QTextEdit):
    """Input box supporting Ctrl+V image paste, drag-and-drop files/images, and Enter to send."""

    send_requested = Signal()
    files_added = Signal(list)

    def __init__(self, lang: str = "zh", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.lang = lang
        self.setAcceptDrops(True)
        self.setPlaceholderText(tr(lang, "input_placeholder"))

    def set_language(self, lang: str) -> None:
        self.lang = lang
        self.setPlaceholderText(tr(lang, "input_placeholder"))

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if not (event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                self.send_requested.emit()
                return
        super().keyPressEvent(event)

    def insertFromMimeData(self, source) -> None:
        if source.hasImage():
            img = source.imageData()
            if isinstance(img, QImage) and not img.isNull():
                buf = QBuffer()
                buf.open(QIODevice.OpenModeFlag.WriteOnly)
                img.save(buf, "PNG")
                saved_path = save_png_bytes_to_attachments(bytes(buf.data()))
                self.files_added.emit([saved_path])
                return
        if source.hasUrls():
            paths = [u.toLocalFile() for u in source.urls() if u.isLocalFile()]
            if paths:
                self.files_added.emit(paths)
                return
        super().insertFromMimeData(source)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        if event.mimeData().hasUrls():
            paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
            if paths:
                self.files_added.emit(paths)
            event.acceptProposedAction()
        else:
            super().dropEvent(event)


class MessageCard(QFrame):
    """Chatbox + SillyTavern-style message card with floor number, hide toggle, markdown/HTML, and live timer."""

    copy_requested = Signal(int)
    delete_requested = Signal(int)
    edit_saved = Signal(int, str, bool)
    regenerate_requested = Signal(int)
    variant_changed = Signal(int, int)
    hide_toggled = Signal(int)

    def __init__(
        self,
        index: int,
        msg: dict[str, Any],
        user_display_name: str,
        palette: dict[str, str],
        font_size: int = 13,
        is_streaming: bool = False,
        lang: str = "zh",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.index = index
        self.msg = msg
        self.role = msg.get("role", "user")
        self.palette = palette
        self.font_size = font_size
        self.is_streaming = is_streaming
        self.lang = lang
        self.is_hidden = bool(msg.get("hidden", False))
        if self.is_hidden:
            self.setObjectName("hiddenCard")
        else:
            self.setObjectName("userCard" if self.role == "user" else "assistantCard")

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(10, 8, 10, 8)
        self.main_layout.setSpacing(6)

        active_meta = self._get_active_meta(msg)

        # Header row (FlowLayout so card wraps cleanly in narrow 260px mode without horizontal scroll)
        header_widget = QWidget()
        header = FlowLayout(header_widget, margin=0, h_spacing=6, v_spacing=3)

        floor_lbl = QLabel(tr(lang, "floor_fmt", n=index))
        floor_lbl.setStyleSheet(f"color: {palette['subtext']}; font-size: {max(10, font_size - 2)}px; font-weight: bold;")
        header.addWidget(floor_lbl)

        if self.role == "user":
            sender_lbl = QLabel(user_display_name)
            sender_lbl.setStyleSheet(f"color: {palette['user_name_color']}; font-size: {max(10, font_size - 1)}px; font-weight: bold;")
            header.addWidget(sender_lbl)
        else:
            preset_name = tr(lang, "summary_badge") if msg.get("is_summary") else (active_meta.get("preset") or tr(lang, "ai_companion_name"))
            model_name = active_meta.get("model") or ""
            ts = active_meta.get("timestamp") or msg.get("timestamp") or ""
            title_parts = [preset_name]
            if model_name:
                title_parts.append(model_name)
            if ts:
                title_parts.append(ts)
            sender_lbl = QLabel(" · ".join(title_parts))
            sender_lbl.setWordWrap(True)
            sender_lbl.setStyleSheet(f"color: {palette['ai_name_color']}; font-size: {max(10, font_size - 1)}px; font-weight: bold;")
            header.addWidget(sender_lbl)

        if self.is_hidden:
            hid_badge = QLabel(tr(lang, "hidden_badge"))
            hid_badge.setStyleSheet(f"color: {palette['subtext']}; font-size: {max(10, font_size - 2)}px;")
            header.addWidget(hid_badge)

        variants = msg.get("variants")
        if self.role == "assistant" and isinstance(variants, list) and len(variants) > 1 and not is_streaming:
            active_idx = int(msg.get("active_index", len(variants) - 1))
            active_idx = max(0, min(active_idx, len(variants) - 1))

            prev_btn = QPushButton("◀")
            prev_btn.setObjectName("msgActionBtn")
            prev_btn.setEnabled(active_idx > 0)
            prev_btn.clicked.connect(lambda: self.variant_changed.emit(self.index, -1))

            ver_lbl = QLabel(f"{active_idx + 1}/{len(variants)}")
            ver_lbl.setStyleSheet(f"color: {palette['subtext']}; font-size: 11px;")

            next_btn = QPushButton("▶")
            next_btn.setObjectName("msgActionBtn")
            next_btn.setEnabled(active_idx < len(variants) - 1)
            next_btn.clicked.connect(lambda: self.variant_changed.emit(self.index, 1))

            header.addWidget(prev_btn)
            header.addWidget(ver_lbl)
            header.addWidget(next_btn)

        if not is_streaming:
            hide_btn = QPushButton(tr(lang, "btn_show") if self.is_hidden else tr(lang, "btn_hide"))
            hide_btn.setObjectName("msgActionBtn")
            hide_btn.clicked.connect(lambda: self.hide_toggled.emit(self.index))
            header.addWidget(hide_btn)

            copy_btn = QPushButton(tr(lang, "btn_copy"))
            copy_btn.setObjectName("msgActionBtn")
            copy_btn.clicked.connect(lambda: self.copy_requested.emit(self.index))
            header.addWidget(copy_btn)

            edit_btn = QPushButton(tr(lang, "btn_edit"))
            edit_btn.setObjectName("msgActionBtn")
            edit_btn.clicked.connect(self._enter_edit_mode)
            header.addWidget(edit_btn)

            if self.role == "assistant":
                regen_btn = QPushButton(tr(lang, "btn_regen"))
                regen_btn.setObjectName("msgActionBtn")
                regen_btn.clicked.connect(lambda: self.regenerate_requested.emit(self.index))
                header.addWidget(regen_btn)

            del_btn = QPushButton(tr(lang, "btn_del"))
            del_btn.setObjectName("msgActionBtn")
            del_btn.clicked.connect(lambda: self.delete_requested.emit(self.index))
            header.addWidget(del_btn)

        self.main_layout.addWidget(header_widget)

        # Body display (Ignored horizontal size policy so text always wraps to card width)
        text = get_message_text(msg)
        self.body_label = QLabel()
        self.body_label.setWordWrap(True)
        self.body_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.body_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.LinksAccessibleByMouse
        )
        self.body_label.setOpenExternalLinks(False)
        self.body_label.linkActivated.connect(_open_safe_external_link)
        self.set_display_text(text)
        self.main_layout.addWidget(self.body_label)

        # Attachments preview
        attachments = msg.get("attachments") or []
        if attachments:
            att_row = QHBoxLayout()
            att_row.setSpacing(8)
            for att in attachments:
                p = Path(att)
                if p.suffix.lower() in IMAGE_EXTS and p.exists():
                    img_lbl = QLabel()
                    pix = QPixmap(str(p)).scaled(
                        240, 180, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
                    )
                    img_lbl.setPixmap(pix)
                    att_row.addWidget(img_lbl)
                else:
                    file_lbl = QLabel(f"📎 {p.name}")
                    file_lbl.setTextFormat(Qt.TextFormat.PlainText)
                    file_lbl.setStyleSheet(f"color: {palette['link']}; font-size: 12px;")
                    att_row.addWidget(file_lbl)
            att_row.addStretch()
            self.main_layout.addLayout(att_row)

        ocr_text = str(msg.get("ocr_text", "")).strip()
        if ocr_text:
            ocr_lbl = QLabel(tr(lang, "ocr_prefix", text=ocr_text))
            ocr_lbl.setTextFormat(Qt.TextFormat.PlainText)
            ocr_lbl.setWordWrap(True)
            ocr_lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            ocr_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            ocr_lbl.setStyleSheet(
                f"color: {palette['subtext']}; font-size: 12px; padding: 6px; "
                f"border-left: 2px solid {palette['highlight_border']};"
            )
            self.main_layout.addWidget(ocr_lbl)

        # Inline editor container
        self.editor_widget = QWidget()
        self.editor_widget.setVisible(False)
        ed_lay = QVBoxLayout(self.editor_widget)
        ed_lay.setContentsMargins(0, 4, 0, 0)
        self.editor_box = QTextEdit()
        self.editor_box.setMinimumHeight(80)
        ed_lay.addWidget(self.editor_box)

        ed_btns = QHBoxLayout()
        ed_btns.addStretch()
        cancel_btn = QPushButton(tr(lang, "btn_cancel"))
        cancel_btn.clicked.connect(self._exit_edit_mode)
        ed_btns.addWidget(cancel_btn)

        save_btn = QPushButton(tr(lang, "btn_save"))
        save_btn.setObjectName("primaryBtn")
        save_btn.clicked.connect(lambda: self._commit_edit(resend=False))
        ed_btns.addWidget(save_btn)

        if self.role == "user":
            resend_btn = QPushButton(tr(lang, "btn_save_resend"))
            resend_btn.clicked.connect(lambda: self._commit_edit(resend=True))
            ed_btns.addWidget(resend_btn)

        ed_lay.addLayout(ed_btns)
        self.main_layout.addWidget(self.editor_widget)

        # Footer metadata / live streaming timer
        self.footer_lbl = QLabel()
        self.footer_lbl.setWordWrap(True)
        self.footer_lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.footer_lbl.setStyleSheet(f"color: {palette['subtext']}; font-size: {max(10, font_size - 2)}px;")
        if is_streaming:
            self.footer_lbl.setText(tr(lang, "streaming_req"))
            self.main_layout.addWidget(self.footer_lbl)
        else:
            footer_text = self._format_footer(text, active_meta)
            if footer_text:
                self.footer_lbl.setText(footer_text)
                self.main_layout.addWidget(self.footer_lbl)

    def _get_active_meta(self, msg: dict[str, Any]) -> dict[str, Any]:
        meta_list = msg.get("meta_variants")
        if isinstance(meta_list, list) and meta_list:
            idx = int(msg.get("active_index", len(meta_list) - 1))
            idx = max(0, min(idx, len(meta_list) - 1))
            return meta_list[idx] or {}
        return msg.get("meta") or {}

    def _format_footer(self, text: str, meta: dict[str, Any]) -> str:
        words = count_words(text)
        ts = meta.get("timestamp") or self.msg.get("timestamp") or ""
        if self.role == "user":
            parts = [f"{words} words"]
            if ts:
                parts.append(ts)
            return " · ".join(parts)

        parts = []
        in_tok = meta.get("prompt_tokens")
        out_tok = meta.get("completion_tokens")
        tot_tok = meta.get("total_tokens")
        if in_tok is not None and out_tok is not None:
            parts.append(tr(self.lang, "msg_tokens_io", in_tok=in_tok, out_tok=out_tok, tot_tok=tot_tok or (in_tok + out_tok)))
        elif tot_tok is not None:
            parts.append(f"{tot_tok} tokens")
        else:
            parts.append(f"~{estimate_tokens(text)} tokens")

        parts.append(f"{words} words")
        elapsed = meta.get("elapsed_sec")
        if elapsed is not None:
            parts.append(f"{elapsed}s")
        return " · ".join(parts)

    def update_streaming_timer(self, elapsed_sec: float, current_text: str) -> None:
        words = count_words(current_text)
        est = estimate_tokens(current_text)
        self.footer_lbl.setText(tr(self.lang, "streaming_gen", est=est, words=words, elapsed=elapsed_sec))

    def set_display_text(self, text: str) -> None:
        self.body_label.setTextFormat(Qt.TextFormat.RichText)
        self.body_label.setText(
            render_markdown_html(text or (tr(self.lang, "thinking") if self.is_streaming else ""), self.palette, self.font_size)
        )

    def _enter_edit_mode(self) -> None:
        self.editor_box.setPlainText(get_message_text(self.msg))
        self.body_label.setVisible(False)
        self.editor_widget.setVisible(True)

    def _exit_edit_mode(self) -> None:
        self.editor_widget.setVisible(False)
        self.body_label.setVisible(True)

    def _commit_edit(self, resend: bool) -> None:
        new_text = self.editor_box.toPlainText().strip()
        self._exit_edit_mode()
        self.edit_saved.emit(self.index, new_text, resend)


class ArchivedChatsDialog(QDialog):
    """Manage archived chat sessions: restore or permanently delete."""

    sessions_changed = Signal()

    def __init__(self, lang: str = "zh", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.lang = lang
        self.setWindowTitle(tr(lang, "arch_title"))
        self.resize(520, 420)
        self.archived: list[dict[str, Any]] = []

        lay = QVBoxLayout(self)
        self.list_widget = QListWidget()
        lay.addWidget(self.list_widget, 1)

        btns = QHBoxLayout()
        restore_btn = QPushButton(tr(lang, "arch_restore"))
        restore_btn.setObjectName("primaryBtn")
        restore_btn.clicked.connect(self._restore)
        del_btn = QPushButton(tr(lang, "arch_del"))
        del_btn.clicked.connect(self._delete)
        close_btn = QPushButton(tr(lang, "btn_close"))
        close_btn.clicked.connect(self.accept)
        btns.addWidget(restore_btn)
        btns.addWidget(del_btn)
        btns.addStretch()
        btns.addWidget(close_btn)
        lay.addLayout(btns)

        self._reload()

    def _reload(self) -> None:
        self.list_widget.clear()
        all_sess = list_chat_sessions(include_archived=True)
        self.archived = [s for s in all_sess if s.get("archived", False)]
        for s in self.archived:
            cnt = len(s.get("messages", []))
            self.list_widget.addItem(
                tr(self.lang, "arch_item", title=s.get("title", tr(self.lang, "new_chat")), cnt=cnt)
            )

    def _restore(self) -> None:
        row = self.list_widget.currentRow()
        if 0 <= row < len(self.archived):
            s = self.archived[row]
            s["archived"] = False
            save_chat_session(s)
            self._reload()
            self.sessions_changed.emit()

    def _delete(self) -> None:
        row = self.list_widget.currentRow()
        if 0 <= row < len(self.archived):
            s = self.archived[row]
            delete_chat_session(s["id"])
            self._reload()
            self.sessions_changed.emit()


class AllHistoryDialog(QDialog):
    """Displays all captured game dialogue from the start, with per-line boxes and AI-send highlighting."""

    def __init__(
        self,
        snapshot: dict[str, Any],
        include_current: bool,
        include_history: bool,
        include_choices: bool,
        history_count: int,
        palette: dict[str, str],
        lang: str = "zh",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.lang = lang
        self.setWindowTitle(tr(lang, "hist_title"))
        self.resize(780, 620)
        self.snapshot = snapshot

        history = list(snapshot.get("history") or [])
        cur = snapshot.get("current_dialogue")
        all_lines: list[dict[str, Any]] = []
        for idx, h in enumerate(history):
            will_send = include_history and history_count > 0 and (idx >= len(history) - history_count)
            all_lines.append({**h, "is_current": False, "will_send": will_send})
        if cur:
            all_lines.append({**cur, "is_current": True, "will_send": include_current})

        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        top_bar = QHBoxLayout()
        sent_cnt = sum(1 for x in all_lines if x["will_send"])
        info = QLabel(tr(lang, "hist_info", total=len(all_lines), sent=sent_cnt))
        info.setStyleSheet("font-weight: bold;")
        top_bar.addWidget(info, 1)

        copy_sent_btn = QPushButton(tr(lang, "hist_copy_hl"))
        copy_sent_btn.setObjectName("chipBtn")
        copy_sent_btn.clicked.connect(
            lambda: QApplication.clipboard().setText(
                "\n".join(format_dialogue_line(x) for x in all_lines if x["will_send"])
            )
        )
        top_bar.addWidget(copy_sent_btn)

        copy_all_btn = QPushButton(tr(lang, "hist_copy_all"))
        copy_all_btn.setObjectName("chipBtn")
        copy_all_btn.clicked.connect(
            lambda: QApplication.clipboard().setText("\n".join(format_dialogue_line(x) for x in all_lines))
        )
        top_bar.addWidget(copy_all_btn)
        layout.addLayout(top_bar)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        container.setObjectName("scrollContainer")
        cards_lay = QVBoxLayout(container)
        cards_lay.setSpacing(8)

        if not all_lines:
            empty = QLabel(tr(lang, "hist_empty"))
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cards_lay.addWidget(empty)
        else:
            for idx, entry in enumerate(all_lines):
                card = QFrame()
                card.setObjectName("historyHighlightCard" if entry["will_send"] else "historyNormalCard")
                cl = QVBoxLayout(card)
                cl.setContentsMargins(10, 7, 10, 7)
                cl.setSpacing(4)

                hdr = QHBoxLayout()
                sp = entry.get("speaker") or tr(lang, "narrator")
                tm = entry.get("time") or ""
                tag = tr(lang, "hist_cur_tag") if entry["is_current"] else ""

                meta_lbl = QLabel(f"#{idx + 1}  {sp}  {tm}{tag}")
                meta_lbl.setTextFormat(Qt.TextFormat.PlainText)
                meta_lbl.setStyleSheet(
                    f"font-size: 12px; font-weight: bold; color: {palette['highlight_border'] if entry['will_send'] else palette['subtext']};"
                )
                hdr.addWidget(meta_lbl, 1)

                cp_btn = QPushButton(tr(lang, "btn_copy"))
                cp_btn.setObjectName("msgActionBtn")
                line_text = format_dialogue_line(entry)
                cp_btn.clicked.connect(lambda _=False, t=line_text: QApplication.clipboard().setText(t))
                hdr.addWidget(cp_btn)
                cl.addLayout(hdr)

                body_lbl = QLabel(entry.get("text", ""))
                body_lbl.setTextFormat(Qt.TextFormat.PlainText)
                body_lbl.setWordWrap(True)
                body_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                cl.addWidget(body_lbl)

                cards_lay.addWidget(card)

        ch = snapshot.get("current_choices")
        if ch and ch.get("choices"):
            ch_card = QFrame()
            ch_card.setObjectName("historyHighlightCard" if include_choices else "historyNormalCard")
            cl = QVBoxLayout(ch_card)
            cl.setContentsMargins(10, 8, 10, 8)
            cl.addWidget(QLabel(tr(lang, "hist_cur_choices")))
            opts_text = "\n".join(f"{i}. {o}" for i, o in enumerate(ch["choices"], 1))
            lbl = QLabel(opts_text)
            lbl.setTextFormat(Qt.TextFormat.PlainText)
            lbl.setWordWrap(True)
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            cl.addWidget(lbl)
            cards_lay.addWidget(ch_card)

        cards_lay.addStretch()
        scroll.setWidget(container)
        layout.addWidget(scroll, 1)

        QTimer.singleShot(30, lambda: scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum()))


class PatchDropZone(QFrame):
    file_dropped = Signal(str)

    def __init__(self, palette: dict[str, str], lang: str = "zh", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.lang = lang
        self.setAcceptDrops(True)
        self.setMinimumHeight(170)
        self.setObjectName("contextCard")
        self.setStyleSheet(
            f"QFrame#contextCard {{ border: 2px dashed {palette['highlight_border']}; border-radius: 10px; }}"
        )

        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.setSpacing(8)

        self.icon_lbl = QLabel("🧩")
        self.icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_lbl.setStyleSheet("font-size: 36px;")
        lay.addWidget(self.icon_lbl)

        self.hint_lbl = QLabel(tr(lang, "patch_drop_hint"))
        self.hint_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint_lbl.setWordWrap(True)
        lay.addWidget(self.hint_lbl)

    def show_file_icon(self, path_str: str) -> None:
        info = QFileInfo(path_str)
        pix = QFileIconProvider().icon(info).pixmap(48, 48)
        if not pix.isNull():
            self.icon_lbl.setPixmap(pix)
        self.hint_lbl.setText(tr(self.lang, "patch_selected", name=Path(path_str).name, path=path_str))

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        if event.mimeData().hasUrls():
            for u in event.mimeData().urls():
                if u.isLocalFile():
                    self.file_dropped.emit(u.toLocalFile())
                    break
            event.acceptProposedAction()
        else:
            super().dropEvent(event)


class PatchInstallerDialog(QDialog):
    def __init__(self, palette: dict[str, str], lang: str = "zh", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.lang = lang
        self.setWindowTitle(tr(lang, "patch_title", patch=PATCH_FILENAME))
        self.resize(540, 340)

        lay = QVBoxLayout(self)
        lay.setSpacing(12)

        top_row = QHBoxLayout()
        self.drop_zone = PatchDropZone(palette, lang=lang)
        self.drop_zone.file_dropped.connect(self._process_selected_path)
        top_row.addWidget(self.drop_zone, 1)

        side_col = QVBoxLayout()
        side_col.setSpacing(8)
        pick_file_btn = QPushButton(tr(lang, "patch_pick_file"))
        pick_file_btn.setMinimumHeight(54)
        pick_file_btn.clicked.connect(self._pick_file)
        side_col.addWidget(pick_file_btn)

        pick_dir_btn = QPushButton(tr(lang, "patch_pick_dir"))
        pick_dir_btn.setMinimumHeight(42)
        pick_dir_btn.clicked.connect(self._pick_folder)
        side_col.addWidget(pick_dir_btn)
        side_col.addStretch()
        top_row.addLayout(side_col)

        lay.addLayout(top_row, 1)

        self.result_lbl = QLabel(tr(lang, "patch_cur_ver", patch=PATCH_FILENAME))
        self.result_lbl.setWordWrap(True)
        self.result_lbl.setStyleSheet(f"color: {palette['subtext']}; font-size: 12px;")
        lay.addWidget(self.result_lbl)

        close_btn = QPushButton(tr(lang, "btn_close"))
        close_btn.clicked.connect(self.accept)
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_row.addWidget(close_btn)
        lay.addLayout(btn_row)

    def _pick_file(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(
            self,
            tr(self.lang, "patch_pick_file_title", patch=PATCH_FILENAME),
            "",
            tr(self.lang, "patch_pick_file_filter"),
        )
        if selected:
            self._process_selected_path(selected)

    def _pick_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr(self.lang, "patch_pick_dir_title"))
        if folder:
            self._process_selected_path(folder)

    def _process_selected_path(self, path_str: str) -> None:
        self.drop_zone.show_file_icon(path_str)
        status, msg = install_or_update_patch(path_str, lang=self.lang)
        if status == "error":
            self.result_lbl.setStyleSheet("color: #e05252; font-size: 13px; font-weight: bold;")
        else:
            self.result_lbl.setStyleSheet("color: #2e9e5b; font-size: 13px; font-weight: bold;")
        self.result_lbl.setText(msg)


class MainWindow(QMainWindow):
    _WM_NCHITTEST = 0x0084
    _HTCLIENT = 1
    _HTLEFT = 10
    _HTRIGHT = 11
    _HTTOP = 12
    _HTTOPLEFT = 13
    _HTTOPRIGHT = 14
    _HTBOTTOM = 15
    _HTBOTTOMLEFT = 16
    _HTBOTTOMRIGHT = 17

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("mainWindow")
        self._win32_framed_hwnd = 0
        self._edge_cursor_shape: Qt.CursorShape | None = None
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowMinMaxButtonsHint
        )
        self.config = load_config()
        self.worldbooks = load_worldbooks()
        self.store = GameStateStore(max_history=5000)
        self.bridge = GameEventBridge()
        self.bridge.state_updated.connect(self._on_game_state_updated)
        self.bridge.server_error.connect(self._on_server_error)

        self.server = RenpyHTTPServer(
            port=int(self.config.get("port", 18765)),
            store=self.store,
            bridge=self.bridge,
            lang=self._lang(),
        )
        self.server.start()

        cleanup_unused_attachments()
        self.sessions: list[dict[str, Any]] = list_chat_sessions(include_archived=False)
        if not self.sessions:
            self.sessions = [new_chat_session(tr(self._lang(), "new_chat"))]
        self.current_session: dict[str, Any] = self.sessions[0]
        self._has_server_error = False
        self._auto_summary_dismissed_len: int | None = None

        self.pending_attachments: list[str] = []
        self.stream_worker: ChatStreamWorker | None = None
        self.ocr_worker: OcrWorker | None = None
        self.streaming_target_index: int | None = None
        self.streaming_card: MessageCard | None = None
        self.streaming_reply_text: str = ""
        self.streaming_gen_meta: dict[str, Any] = {}
        self.streaming_t0: float = 0.0
        self.last_stream_render_t: float = 0.0
        self.latest_snapshot: dict[str, Any] = self.store.snapshot()

        self.stream_timer = QTimer(self)
        self.stream_timer.setInterval(100)
        self.stream_timer.timeout.connect(self._on_stream_timer_tick)

        self._zoom_apply_timer = QTimer(self)
        self._zoom_apply_timer.setSingleShot(True)
        self._zoom_apply_timer.setInterval(60)
        self._zoom_apply_timer.timeout.connect(self._apply_pending_font_zoom)

        self._build_ui()
        self._global_theme_filter = GlobalThemeEventFilter(lambda: self.config.get("theme", "light"))
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self._global_theme_filter)
            app.installEventFilter(self)
        self._apply_theme(self.config.get("theme", "light"))
        if self.config.get("always_on_top", False):
            self._apply_always_on_top(True)
        self._refresh_session_list()
        self._render_chat_messages()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if sys.platform == "win32":
            hwnd = int(self.winId())
            if self._win32_framed_hwnd != hwnd or not _has_win32_borderless_styles(hwnd):
                self._win32_framed_hwnd = hwnd
                apply_win32_borderless_frame(self)
        apply_windows_rounded_corners(self)
        if self.config.get("always_on_top", False):
            self._apply_always_on_top(True)

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange and hasattr(self, "title_bar"):
            self.title_bar.update_max_icon(self.isMaximized())

    def _toggle_maximize(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()
        if self.config.get("always_on_top", False):
            self._apply_always_on_top(True)

    def nativeEvent(self, eventType, message):
        if sys.platform == "win32" and eventType == b"windows_generic_MSG":
            try:
                msg = ctypes.wintypes.MSG.from_address(int(message))
                if msg.message == 0x0083:  # WM_NCCALCSIZE
                    if msg.wParam:
                        hwnd = int(msg.hWnd)
                        if _USER32.IsZoomed(hwnd):
                            hmon = _USER32.MonitorFromWindow(hwnd, 2)
                            mi = _Win32MonitorInfo()
                            mi.cbSize = ctypes.sizeof(_Win32MonitorInfo)
                            if hmon and _USER32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                                params = _Win32NcCalcSizeParams.from_address(int(msg.lParam))
                                params.rgrc[0] = mi.rcWork
                    return True, 0
                if msg.message == self._WM_NCHITTEST and not _USER32.IsZoomed(int(msg.hWnd)):
                    x = ctypes.c_short(msg.lParam & 0xFFFF).value
                    y = ctypes.c_short((msg.lParam >> 16) & 0xFFFF).value
                    rect = ctypes.wintypes.RECT()
                    if _USER32.GetWindowRect(int(msg.hWnd), ctypes.byref(rect)):
                        dpr = max(1.0, float(self.devicePixelRatioF()))
                        border = max(5, int(5 * dpr))
                        top_border = max(5, int(5 * dpr))
                        corner = max(14, int(14 * dpr))
                        left = x < rect.left + border
                        right = x >= rect.right - border
                        top = y < rect.top + top_border
                        bottom = y >= rect.bottom - border
                        if (top and x < rect.left + corner) or (left and y < rect.top + corner):
                            return True, self._HTTOPLEFT
                        if (top and x >= rect.right - corner) or (right and y < rect.top + corner):
                            return True, self._HTTOPRIGHT
                        if (bottom and x < rect.left + corner) or (left and y >= rect.bottom - corner):
                            return True, self._HTBOTTOMLEFT
                        if (bottom and x >= rect.right - corner) or (right and y >= rect.bottom - corner):
                            return True, self._HTBOTTOMRIGHT
                        if left:
                            return True, self._HTLEFT
                        if right:
                            return True, self._HTRIGHT
                        if top:
                            return True, self._HTTOP
                        if bottom:
                            return True, self._HTBOTTOM
                if msg.message == 0x0020 and not _USER32.IsZoomed(int(msg.hWnd)):  # WM_SETCURSOR
                    ht = msg.lParam & 0xFFFF
                    idc_map = {
                        self._HTLEFT: 32644,        # IDC_SIZEWE
                        self._HTRIGHT: 32644,       # IDC_SIZEWE
                        self._HTTOP: 32645,         # IDC_SIZENS
                        self._HTBOTTOM: 32645,      # IDC_SIZENS
                        self._HTTOPLEFT: 32642,     # IDC_SIZENWSE
                        self._HTBOTTOMRIGHT: 32642, # IDC_SIZENWSE
                        self._HTTOPRIGHT: 32643,    # IDC_SIZENESW
                        self._HTBOTTOMLEFT: 32643,  # IDC_SIZENESW
                    }
                    idc = idc_map.get(ht)
                    if idc is not None:
                        hcur = _USER32.LoadCursorW(None, ctypes.c_void_p(idc))
                        if hcur:
                            _USER32.SetCursor(hcur)
                            return True, 1
            except Exception:
                pass
        return super().nativeEvent(eventType, message)

    def _edge_resize_flags(self, global_pos) -> Qt.Edge:
        if self.isMaximized():
            return Qt.Edge(0)
        pos = self.mapFromGlobal(global_pos)
        w, h = self.width(), self.height()
        if pos.x() < 0 or pos.y() < 0 or pos.x() >= w or pos.y() >= h:
            return Qt.Edge(0)
        left = pos.x() < 5
        right = pos.x() >= w - 5
        top = pos.y() < 5
        bottom = pos.y() >= h - 5
        edges = Qt.Edge(0)
        if left:
            edges |= Qt.Edge.LeftEdge
        if right:
            edges |= Qt.Edge.RightEdge
        if top:
            edges |= Qt.Edge.TopEdge
        if bottom:
            edges |= Qt.Edge.BottomEdge
        if (top and pos.x() < 14) or (left and pos.y() < 14):
            edges |= Qt.Edge.TopEdge | Qt.Edge.LeftEdge
        if (top and pos.x() >= w - 14) or (right and pos.y() < 14):
            edges |= Qt.Edge.TopEdge | Qt.Edge.RightEdge
        if (bottom and pos.x() < 14) or (left and pos.y() >= h - 14):
            edges |= Qt.Edge.BottomEdge | Qt.Edge.LeftEdge
        if (bottom and pos.x() >= w - 14) or (right and pos.y() >= h - 14):
            edges |= Qt.Edge.BottomEdge | Qt.Edge.RightEdge
        return edges

    def _clear_edge_cursor(self) -> None:
        if self._edge_cursor_shape is not None:
            self._edge_cursor_shape = None
            QApplication.restoreOverrideCursor()

    def _sync_edge_cursor(self, edges: Qt.Edge) -> None:
        if not edges:
            self._clear_edge_cursor()
            return
        if edges in (
            Qt.Edge.TopEdge | Qt.Edge.LeftEdge,
            Qt.Edge.BottomEdge | Qt.Edge.RightEdge,
        ):
            shape = Qt.CursorShape.SizeFDiagCursor
        elif edges in (
            Qt.Edge.TopEdge | Qt.Edge.RightEdge,
            Qt.Edge.BottomEdge | Qt.Edge.LeftEdge,
        ):
            shape = Qt.CursorShape.SizeBDiagCursor
        elif edges & (Qt.Edge.LeftEdge | Qt.Edge.RightEdge):
            shape = Qt.CursorShape.SizeHorCursor
        else:
            shape = Qt.CursorShape.SizeVerCursor

        if self._edge_cursor_shape != shape:
            if self._edge_cursor_shape is not None:
                QApplication.restoreOverrideCursor()
            QApplication.setOverrideCursor(shape)
            self._edge_cursor_shape = shape

    def eventFilter(self, obj, event) -> bool:
        ev_type = event.type()
        if obj is self and ev_type in (QEvent.Type.Leave, QEvent.Type.WindowDeactivate, QEvent.Type.Hide):
            self._clear_edge_cursor()
        elif ev_type in (QEvent.Type.HoverMove, QEvent.Type.MouseMove):
            if isinstance(obj, QWidget) and obj.window() is self and self.isActiveWindow():
                if hasattr(event, "globalPosition"):
                    self._sync_edge_cursor(self._edge_resize_flags(event.globalPosition().toPoint()))
            elif self._edge_cursor_shape is not None:
                self._clear_edge_cursor()
        elif ev_type == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            if isinstance(obj, QWidget) and obj.window() is self and self.isActiveWindow():
                edges = self._edge_resize_flags(event.globalPosition().toPoint())
                if edges:
                    self._clear_edge_cursor()
                    wh = self.windowHandle()
                    if wh and wh.startSystemResize(edges):
                        return True
        elif ev_type == QEvent.Type.Wheel and (event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            if self.config.get("font_zoom_shortcuts_enabled", True) and isinstance(obj, QWidget):
                if obj.window() is self:
                    delta = 1 if event.angleDelta().y() > 0 else -1
                    self._adjust_font_size(delta)
                    return True
        return super().eventFilter(obj, event)

    def event(self, ev: QEvent) -> bool:
        if ev.type() == QEvent.Type.NativeGesture and isinstance(ev, QNativeGestureEvent):
            if ev.gestureType() == Qt.NativeGestureType.ZoomNativeGesture:
                if self.config.get("font_zoom_shortcuts_enabled", True):
                    delta = 1 if ev.value() > 0 else -1
                    self._adjust_font_size(delta)
                    return True
        return super().event(ev)

    def _on_zoom_shortcut(self, delta: int) -> None:
        if self.config.get("font_zoom_shortcuts_enabled", True):
            self._adjust_font_size(delta)

    def _apply_pending_font_zoom(self) -> None:
        save_config(self.config)
        self._apply_theme(self.config.get("theme", "light"), refresh_win32=False)
        self._render_chat_messages(streaming_index=self.streaming_target_index)

    def _on_zoom_reset_shortcut(self) -> None:
        if not self.config.get("font_zoom_shortcuts_enabled", True):
            return
        if int(self.config.get("font_size", 13)) != 13:
            self.config["font_size"] = 13
            self._zoom_apply_timer.start()

    def _adjust_font_size(self, delta: int) -> None:
        cur = int(self.config.get("font_size", 13))
        new_size = max(10, min(26, cur + delta))
        if new_size != cur:
            self.config["font_size"] = new_size
            self._zoom_apply_timer.start()

    def _lang(self) -> str:
        lang = str(self.config.get("ui_language", "zh"))
        return lang if lang in ("zh", "en") else "zh"

    def _build_ui(self) -> None:
        lang = self._lang()
        icon = create_app_icon(self.config)
        self.setWindowTitle(tr(lang, "app_title"))
        self.setWindowIcon(icon)
        self.setMinimumSize(260, 360)
        self.resize(1080, 760)
        QShortcut(QKeySequence("Ctrl+K"), self, activated=self._open_search_dialog)
        QShortcut(QKeySequence("Ctrl+="), self, activated=lambda: self._on_zoom_shortcut(1))
        QShortcut(QKeySequence("Ctrl++"), self, activated=lambda: self._on_zoom_shortcut(1))
        QShortcut(QKeySequence("Ctrl+-"), self, activated=lambda: self._on_zoom_shortcut(-1))
        QShortcut(QKeySequence("Ctrl+0"), self, activated=self._on_zoom_reset_shortcut)

        central = QWidget()
        self.setCentralWidget(central)
        outer_layout = QVBoxLayout(central)
        outer_layout.setContentsMargins(1, 1, 1, 1)
        outer_layout.setSpacing(0)

        # Custom Frameless Title Bar with Pin button directly left of — □ ×
        self.title_bar = CustomTitleBar(icon, tr(lang, "app_title"), lang=lang, parent=self)
        self.pin_btn = self.title_bar.pin_btn
        self.pin_btn.setChecked(bool(self.config.get("always_on_top", False)))
        self.pin_btn.toggled.connect(self._on_pin_toggled)
        self.title_bar.min_btn.clicked.connect(self.showMinimized)
        self.title_bar.max_btn.clicked.connect(self._toggle_maximize)
        self.title_bar.close_btn.clicked.connect(self.close)
        outer_layout.addWidget(self.title_bar)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.main_splitter = splitter
        self._last_sidebar_width = 210
        outer_layout.addWidget(splitter, 1)

        # --- Left Sidebar ---
        self.sidebar = QWidget()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setMinimumWidth(0)
        self.sidebar.setMaximumWidth(360)
        sb_layout = QVBoxLayout(self.sidebar)
        sb_layout.setContentsMargins(10, 10, 10, 10)
        sb_layout.setSpacing(8)

        self.new_chat_btn = QPushButton(tr(lang, "btn_new_chat"))
        self.new_chat_btn.setObjectName("primaryBtn")
        self.new_chat_btn.clicked.connect(self._create_new_chat)
        sb_layout.addWidget(self.new_chat_btn)

        self.search_btn = QPushButton(tr(lang, "btn_search"))
        self.search_btn.clicked.connect(self._open_search_dialog)
        sb_layout.addWidget(self.search_btn)

        self.session_list = QListWidget()
        self.session_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.session_list.customContextMenuRequested.connect(self._on_session_context_menu)
        self.session_list.currentRowChanged.connect(self._on_session_selected)
        sb_layout.addWidget(self.session_list, 1)

        self.archived_btn = QPushButton(tr(lang, "btn_archived", n=0))
        self.archived_btn.clicked.connect(self._open_archived_chats)
        sb_layout.addWidget(self.archived_btn)

        self.patch_btn = QPushButton(tr(lang, "btn_patch"))
        self.patch_btn.clicked.connect(self._install_patch_dialog)
        sb_layout.addWidget(self.patch_btn)

        self.wb_btn = QPushButton(tr(lang, "btn_worldbook"))
        self.wb_btn.clicked.connect(self._open_worldbooks)
        sb_layout.addWidget(self.wb_btn)

        self.settings_btn = QPushButton(tr(lang, "btn_settings"))
        self.settings_btn.clicked.connect(self._open_settings)
        sb_layout.addWidget(self.settings_btn)

        splitter.addWidget(self.sidebar)

        # --- Right Main Panel ---
        right_panel = QWidget()
        right_panel.setMinimumWidth(180)
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 8, 5, 8)
        right_layout.setSpacing(6)

        # Top Bar (FlowLayout so it wraps cleanly down to 260px width)
        top_bar_widget = QWidget()
        top_bar = FlowLayout(top_bar_widget, margin=0, h_spacing=6, v_spacing=4)
        top_bar.setContentsMargins(8, 0, 3, 0)
        self.toggle_sb_btn = QPushButton("☰")
        self.toggle_sb_btn.setFixedWidth(32)
        self.toggle_sb_btn.clicked.connect(self._toggle_sidebar)
        top_bar.addWidget(self.toggle_sb_btn)

        self.chat_title_lbl = QLabel(tr(lang, "new_chat"))
        self.chat_title_lbl.setStyleSheet("font-weight: bold;")
        self.chat_title_lbl.setMinimumWidth(0)
        self.chat_title_lbl.setMaximumWidth(220)
        top_bar.addWidget(self.chat_title_lbl)

        self.rename_title_btn = QPushButton("✏️")
        self.rename_title_btn.setObjectName("msgActionBtn")
        self.rename_title_btn.setToolTip(tr(lang, "rename_tooltip"))
        self.rename_title_btn.clicked.connect(self._rename_current_chat)
        top_bar.addWidget(self.rename_title_btn)

        port = self.config.get("port", 18765)
        self.status_label = QLabel(tr(lang, "status_wait", port=port))
        self.status_label.setStyleSheet("color: #d9822b; font-weight: bold;")
        self.status_label.setMinimumWidth(0)
        top_bar.addWidget(self.status_label)

        right_layout.addWidget(top_bar_widget)

        # Vertical splitter between Game Context Preview Card and Chat Area (draggable height!)
        self.right_vsplitter = QSplitter(Qt.Orientation.Vertical)
        self.right_vsplitter.setObjectName("rightVSplitter")
        self.right_vsplitter.setHandleWidth(6)

        # Game Context Preview Card (vertical scrollbar only, width wraps to container)
        self.context_card = QFrame()
        self.context_card.setObjectName("contextCard")
        self.context_card.setMinimumHeight(68)
        self.context_card.setToolTip(tr(lang, "ctx_splitter_tip"))
        ctx_layout = QVBoxLayout(self.context_card)
        ctx_layout.setContentsMargins(10, 8, 10, 8)
        ctx_layout.setSpacing(4)

        ctx_header = QHBoxLayout()
        self.ctx_title_lbl = _ElidedLabel(tr(lang, "ctx_card_title"))
        self.ctx_title_lbl.setStyleSheet("font-size: 12px; font-weight: bold;")
        ctx_header.addWidget(self.ctx_title_lbl, 1)

        self.view_ctx_btn = QPushButton(tr(lang, "btn_all_history"))
        self.view_ctx_btn.setObjectName("chipBtn")
        self.view_ctx_btn.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.view_ctx_btn.setMinimumHeight(24)
        self.view_ctx_btn.clicked.connect(self._show_full_context_dialog)
        ctx_header.addWidget(self.view_ctx_btn)
        ctx_layout.addLayout(ctx_header)

        self.preview_edit = QTextEdit()
        self.preview_edit.setObjectName("contextPreview")
        self.preview_edit.setReadOnly(True)
        self.preview_edit.document().setDocumentMargin(0)
        self.preview_edit.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.preview_edit.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.preview_edit.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.preview_edit.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.preview_edit.setMinimumHeight(20)
        self.preview_edit.setPlainText(tr(lang, "preview_empty"))
        ctx_layout.addWidget(self.preview_edit, 1)

        ctx_wrap = QWidget()
        ctx_wrap_lay = QVBoxLayout(ctx_wrap)
        ctx_wrap_lay.setContentsMargins(8, 0, 3, 0)
        ctx_wrap_lay.setSpacing(0)
        ctx_wrap_lay.addWidget(self.context_card)

        self.right_vsplitter.addWidget(ctx_wrap)

        # Chat Scroll Area (no horizontal scrollbar; cards auto-wrap to viewport width)
        self.chat_scroll = QScrollArea()
        self.chat_scroll.setObjectName("chatScroll")
        self.chat_scroll.setWidgetResizable(True)
        self.chat_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.chat_scroll.setMinimumHeight(40)

        self.chat_container = QWidget()
        self.chat_container.setObjectName("chatContainer")
        self.chat_cards_layout = QVBoxLayout(self.chat_container)
        self.chat_cards_layout.setContentsMargins(10, 4, 10, 4)
        self.chat_cards_layout.setSpacing(10)
        self.chat_cards_layout.addStretch()

        self.chat_scroll.setWidget(self.chat_container)
        self.right_vsplitter.addWidget(self.chat_scroll)

        # Bottom Panel (resizable vertically via right_vsplitter, input_edit flexes with it)
        self.bottom_panel = QFrame()
        self.bottom_panel.setObjectName("bottomPanel")
        bottom_layout = QVBoxLayout(self.bottom_panel)
        bottom_layout.setContentsMargins(8, 6, 3, 0)
        bottom_layout.setSpacing(4)

        # Collapsible Options & Quick Chips Panel (with tiny toggle icon)
        show_opts = bool(self.config.get("show_options_bar", True))
        opts_toggle_row = QHBoxLayout()
        opts_toggle_row.setContentsMargins(0, 0, 0, 0)
        self.toggle_opts_btn = QPushButton("⚙ ▾" if show_opts else "⚙ ▸")
        self.toggle_opts_btn.setObjectName("msgActionBtn")
        self.toggle_opts_btn.setToolTip(tr(lang, "toggle_opts_tip"))
        self.toggle_opts_btn.clicked.connect(self._toggle_options_panel)
        opts_toggle_row.addWidget(self.toggle_opts_btn)
        opts_toggle_row.addStretch()
        bottom_layout.addLayout(opts_toggle_row)

        self.options_panel = QWidget()
        self.options_panel.setVisible(show_opts)
        op_vbox = QVBoxLayout(self.options_panel)
        op_vbox.setContentsMargins(0, 0, 0, 0)
        op_vbox.setSpacing(4)

        opts_flow_w = _FlowContainer(h_spacing=6, v_spacing=4)
        options_row = opts_flow_w.flow
        self.chk_current = QCheckBox(tr(lang, "chk_current"))
        self.chk_current.setChecked(bool(self.config.get("include_current_dialogue", True)))
        self.chk_current.toggled.connect(self._save_toggle_prefs)

        self.chk_history = QCheckBox(tr(lang, "chk_history"))
        self.chk_history.setChecked(bool(self.config.get("include_context_history", True)))
        self.chk_history.toggled.connect(self._save_toggle_prefs)

        prev_spin_wrap = QWidget()
        ps_lay = QHBoxLayout(prev_spin_wrap)
        ps_lay.setContentsMargins(0, 0, 0, 0)
        ps_lay.setSpacing(4)
        self.context_spin_inline = QSpinBox()
        self.context_spin_inline.setRange(0, 50)
        self.context_spin_inline.setValue(int(self.config.get("context_count", 8)))
        self.context_spin_inline.setFixedWidth(60)
        self.context_spin_inline.valueChanged.connect(self._on_inline_context_count_changed)
        ps_lay.addWidget(self.context_spin_inline)
        self.ctx_unit_lbl = QLabel(tr(lang, "unit_lines"))
        ps_lay.addWidget(self.ctx_unit_lbl)

        self.chk_ocr = QCheckBox(tr(lang, "chk_ocr"))
        self.chk_ocr.setToolTip(tr(lang, "chk_ocr_tip"))
        self.chk_ocr.setChecked(bool(self.config.get("ocr_enabled", False)))
        self.chk_ocr.toggled.connect(self._on_ocr_toggled)

        options_row.addWidget(self.chk_current)
        options_row.addWidget(self.chk_history)
        options_row.addWidget(prev_spin_wrap)
        options_row.addWidget(self.chk_ocr)
        op_vbox.addWidget(opts_flow_w)

        chips_flow_w = _FlowContainer(h_spacing=6, v_spacing=4)
        chips_row = chips_flow_w.flow
        self.sum_btn = QPushButton(tr(lang, "btn_summary"))
        self.sum_btn.setObjectName("chipBtn")
        self.sum_btn.clicked.connect(self._open_manual_summary)
        chips_row.addWidget(self.sum_btn)

        self.inspect_btn = QPushButton(tr(lang, "btn_inspector"))
        self.inspect_btn.setObjectName("chipBtn")
        self.inspect_btn.clicked.connect(self._open_prompt_inspector)
        chips_row.addWidget(self.inspect_btn)

        self.explain_btn = QPushButton(tr(lang, "chip_explain"))
        self.explain_btn.setObjectName("chipBtn")
        self.explain_btn.clicked.connect(lambda: self._fill_prompt_into_input(tr(self._lang(), "chip_explain_prompt")))
        chips_row.addWidget(self.explain_btn)

        self.grammar_btn = QPushButton(tr(lang, "chip_grammar"))
        self.grammar_btn.setObjectName("chipBtn")
        self.grammar_btn.clicked.connect(lambda: self._fill_prompt_into_input(tr(self._lang(), "chip_grammar_prompt")))
        chips_row.addWidget(self.grammar_btn)
        op_vbox.addWidget(chips_flow_w)
        bottom_layout.addWidget(self.options_panel)

        # Attachment Preview Strip
        self.attach_strip = QWidget()
        self.attach_layout = QHBoxLayout(self.attach_strip)
        self.attach_layout.setContentsMargins(0, 2, 0, 2)
        self.attach_layout.setSpacing(6)
        self.attach_strip.setVisible(False)
        bottom_layout.addWidget(self.attach_strip)

        # Input Area (stretches vertically with bottom_panel)
        input_row = QHBoxLayout()
        input_row.setSpacing(6)
        self.input_edit = ChatInputEdit(lang=lang)
        self.input_edit.setMinimumWidth(80)
        self.input_edit.setMinimumHeight(34)
        self.input_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.input_edit.send_requested.connect(self._send_message)
        self.input_edit.files_added.connect(self._add_attachments)
        input_row.addWidget(self.input_edit, 1)

        btn_col = QVBoxLayout()
        btn_col.setSpacing(4)
        btn_col.addStretch(1)

        self.attach_btn = QPushButton(tr(lang, "btn_attach"))
        self.attach_btn.setToolTip(tr(lang, "btn_attach_tip"))
        self.attach_btn.clicked.connect(self._pick_files)
        btn_col.addWidget(self.attach_btn)

        self.send_btn = QPushButton(tr(lang, "btn_send"))
        self.send_btn.setObjectName("primaryBtn")
        self.send_btn.clicked.connect(self._send_message)
        btn_col.addWidget(self.send_btn)

        input_row.addLayout(btn_col)
        bottom_layout.addLayout(input_row, 1)

        self.right_vsplitter.addWidget(self.bottom_panel)
        self.right_vsplitter.setStretchFactor(0, 0)
        self.right_vsplitter.setStretchFactor(1, 1)
        self.right_vsplitter.setStretchFactor(2, 0)
        self.right_vsplitter.setCollapsible(0, False)
        self.right_vsplitter.setCollapsible(1, False)
        self.right_vsplitter.setCollapsible(2, False)
        bottom_handle = self.right_vsplitter.handle(2)
        if bottom_handle is not None:
            bottom_handle.setObjectName("bottomSplitterHandle")
        saved_ctx_h = max(68, min(420, int(self.config.get("context_card_height", 110))))
        default_bot_h = 155 if show_opts else 96
        saved_bot_h = max(84, min(420, int(self.config.get("bottom_panel_height", default_bot_h))))
        self.right_vsplitter.setSizes([saved_ctx_h, 400, saved_bot_h])
        self.right_vsplitter.splitterMoved.connect(self._on_context_splitter_moved)
        right_layout.addWidget(self.right_vsplitter, 1)

        splitter.addWidget(right_panel)
        splitter.setSizes([210, 870])
        splitter.splitterMoved.connect(self._on_main_splitter_moved)

    def _apply_language(self, lang: str) -> None:
        sync_default_prompts_for_language(self.config, lang)
        app = QApplication.instance()
        if app is not None:
            app.setApplicationName(tr(lang, "app_title"))
        self.setWindowTitle(tr(lang, "app_title"))
        self.title_bar.set_language(lang, tr(lang, "app_title"))
        self.new_chat_btn.setText(tr(lang, "btn_new_chat"))
        self.search_btn.setText(tr(lang, "btn_search"))
        self.patch_btn.setText(tr(lang, "btn_patch"))
        self.wb_btn.setText(tr(lang, "btn_worldbook"))
        self.settings_btn.setText(tr(lang, "btn_settings"))
        self.rename_title_btn.setToolTip(tr(lang, "rename_tooltip"))
        self.sum_btn.setText(tr(lang, "btn_summary"))

        self.ctx_title_lbl.setText(tr(lang, "ctx_card_title"))
        self.ctx_title_lbl.setToolTip(tr(lang, "ctx_card_title"))
        self.context_card.setToolTip(tr(lang, "ctx_splitter_tip"))
        self.view_ctx_btn.setText(tr(lang, "btn_all_history"))
        if not self.latest_snapshot.get("current_dialogue"):
            self.preview_edit.setPlainText(tr(lang, "preview_empty"))
        if not self._has_server_error:
            total_cnt = len(self.latest_snapshot.get("history") or []) + (
                1 if self.latest_snapshot.get("current_dialogue") else 0
            )
            if total_cnt > 0:
                self.status_label.setText(tr(lang, "status_synced", cnt=total_cnt))
            else:
                self.status_label.setText(tr(lang, "status_wait", port=self.config.get("port", 18765)))

        self.toggle_opts_btn.setToolTip(tr(lang, "toggle_opts_tip"))
        self.chk_current.setText(tr(lang, "chk_current"))
        self.chk_history.setText(tr(lang, "chk_history"))
        self.ctx_unit_lbl.setText(tr(lang, "unit_lines"))
        self.chk_ocr.setText(tr(lang, "chk_ocr"))
        self.chk_ocr.setToolTip(tr(lang, "chk_ocr_tip"))
        self.inspect_btn.setText(tr(lang, "btn_inspector"))
        self.explain_btn.setText(tr(lang, "chip_explain"))
        self.grammar_btn.setText(tr(lang, "chip_grammar"))
        self.input_edit.set_language(lang)
        self.attach_btn.setText(tr(lang, "btn_attach"))
        self.attach_btn.setToolTip(tr(lang, "btn_attach_tip"))

        is_generating = (
            (self.stream_worker is not None and self.stream_worker.isRunning())
            or (self.ocr_worker is not None and self.ocr_worker.isRunning())
        )
        self.send_btn.setText(tr(lang, "btn_stop") if is_generating else tr(lang, "btn_send"))
        self._refresh_session_list()
        self._render_chat_messages(streaming_index=self.streaming_target_index)

    # --- Theme ---

    def _ensure_win32_frame_ready(self) -> None:
        if sys.platform != "win32" or not self.isVisible():
            return
        hwnd = int(self.winId())
        self._win32_framed_hwnd = hwnd
        apply_win32_borderless_frame(self)
        apply_windows_rounded_corners(self)
        if self.config.get("always_on_top", False):
            self._apply_always_on_top(True)

    def _apply_theme(self, theme_key: str, refresh_win32: bool = True) -> None:
        fs = int(self.config.get("font_size", 13))
        ss = build_stylesheet(theme_key, fs)
        app = QApplication.instance()
        if app is not None:
            f = QFont("Microsoft YaHei UI")
            f.setPixelSize(fs)
            app.setFont(f)
            app.setStyleSheet(ss)
        else:
            self.setStyleSheet(ss)
        pal = get_palette(theme_key)
        if hasattr(self, "title_bar"):
            self.title_bar.update_palette(pal)
        self.ctx_title_lbl.setStyleSheet(f"color: {pal['subtext']}; font-size: {max(10, fs - 1)}px; font-weight: bold;")
        if hasattr(self, "view_ctx_btn"):
            self.view_ctx_btn.ensurePolished()
            self.view_ctx_btn.setMinimumHeight(max(24, self.view_ctx_btn.sizeHint().height()))
        if hasattr(self, "context_spin_inline"):
            self.context_spin_inline.setFixedWidth(max(52, fs * 3 + 20))
        if hasattr(self, "options_panel") and self.options_panel.isVisible():
            avail_w = max(120, self.bottom_panel.width() - 16)
            for fc in self.options_panel.findChildren(_FlowContainer):
                fc.sync_height_for_width(avail_w)
        if hasattr(self, "current_session"):
            self._set_chat_title(self.current_session.get("title", tr(self._lang(), "new_chat")))
        if refresh_win32 and sys.platform == "win32" and self.isVisible():
            hwnd = int(self.winId())
            if not _has_win32_borderless_styles(hwnd):
                apply_win32_borderless_frame(self)
            if self.config.get("always_on_top", False):
                self._apply_always_on_top(True)

    def _exec_themed_dialog(self, dlg: QDialog) -> int:
        dlg.setWindowIcon(create_app_icon(self.config))
        apply_windows_titlebar_theme(dlg, self.config.get("theme", "light"))
        return dlg.exec()

    # --- Sidebar & Session Management ---

    def _on_context_splitter_moved(self, _pos: int, _idx: int) -> None:
        sizes = self.right_vsplitter.sizes()
        if sizes:
            self.config["context_card_height"] = max(68, sizes[0])
            if len(sizes) >= 3:
                self.config["bottom_panel_height"] = max(84, sizes[2])
            save_config(self.config)

    def _on_main_splitter_moved(self, _pos: int, _index: int) -> None:
        sizes = self.main_splitter.sizes()
        if not sizes:
            return
        if sizes[0] <= 0:
            if self.sidebar.isVisible():
                self.sidebar.setVisible(False)
        else:
            self._last_sidebar_width = max(140, sizes[0])

    def _toggle_sidebar(self) -> None:
        if self.sidebar.isVisible():
            sizes = self.main_splitter.sizes()
            if sizes and sizes[0] > 20:
                self._last_sidebar_width = max(140, sizes[0])
            self.sidebar.setVisible(False)
        else:
            self.sidebar.setVisible(True)
            sizes = self.main_splitter.sizes()
            if sizes and sizes[0] <= 20:
                total = max(400, self.width())
                restore_w = max(160, min(self._last_sidebar_width, max(180, total - 200)))
                self.main_splitter.setSizes([restore_w, max(180, total - restore_w)])

    def _toggle_options_panel(self) -> None:
        new_vis = not self.options_panel.isVisible()
        old_opts_h = self.options_panel.height() if self.options_panel.isVisible() else 0
        self.options_panel.setVisible(new_vis)
        self.toggle_opts_btn.setText("⚙ ▾" if new_vis else "⚙ ▸")
        self.config["show_options_bar"] = new_vis
        sizes = self.right_vsplitter.sizes()
        if len(sizes) >= 3:
            avail_w = max(120, self.bottom_panel.width() - 16)
            if new_vis:
                fcs = self.options_panel.findChildren(_FlowContainer)
                fc_heights = [fc.sync_height_for_width(avail_w) for fc in fcs]
                opts_inner_h = sum(fc_heights) + max(0, len(fc_heights) - 1) * 4
                opts_h = opts_inner_h + 4
                new_bot = sizes[2] + opts_h
                diff = new_bot - sizes[2]
                new_ctx = sizes[0]
                new_chat = sizes[1] - diff
                if new_chat < 40:
                    shortfall = 40 - new_chat
                    new_chat = 40
                    new_ctx = max(68, new_ctx - shortfall)
                self.right_vsplitter.setSizes([new_ctx, new_chat, new_bot])
            else:
                opts_h = (old_opts_h + 4) if old_opts_h > 0 else (self.options_panel.sizeHint().height() + 4)
                new_bot = max(72, sizes[2] - opts_h)
                diff = sizes[2] - new_bot
                new_chat = sizes[1] + diff
                self.right_vsplitter.setSizes([sizes[0], new_chat, new_bot])
            self.config["bottom_panel_height"] = new_bot
        save_config(self.config)

    def _set_chat_title(self, title: str) -> None:
        self.chat_title_lbl.setToolTip(title)
        f = QFont(self.chat_title_lbl.font())
        f.setPixelSize(int(self.config.get("font_size", 13)))
        f.setBold(True)
        fm = QFontMetrics(f)
        limit_px = fm.horizontalAdvance("一二三四五六七八九十")
        elided = fm.elidedText(title, Qt.TextElideMode.ElideRight, limit_px)
        self.chat_title_lbl.setMaximumWidth(limit_px + 4)
        self.chat_title_lbl.setText(elided)

    def _refresh_session_list(self) -> None:
        lang = self._lang()
        default_title = tr(lang, "new_chat")
        self.session_list.blockSignals(True)
        self.session_list.clear()
        cur_id = self.current_session["id"]
        target_row = 0
        for idx, sess in enumerate(self.sessions):
            item = QListWidgetItem(sess.get("title", default_title))
            item.setData(Qt.ItemDataRole.UserRole, sess["id"])
            self.session_list.addItem(item)
            if sess["id"] == cur_id:
                target_row = idx
        self.session_list.setCurrentRow(target_row)
        self.session_list.blockSignals(False)
        self._set_chat_title(self.current_session.get("title", default_title))

        archived_cnt = len([s for s in list_chat_sessions(include_archived=True) if s.get("archived", False)])
        self.archived_btn.setText(tr(lang, "btn_archived", n=archived_cnt))

    def _create_new_chat(self) -> None:
        lang = self._lang()
        if self.stream_worker and self.stream_worker.isRunning():
            QMessageBox.information(self, tr(lang, "tip_title"), tr(lang, "tip_wait_ai"))
            return
        sess = new_chat_session(tr(lang, "new_chat"))
        self.sessions.insert(0, sess)
        self.current_session = sess
        self._refresh_session_list()
        self._render_chat_messages()

    def _on_session_selected(self, row: int) -> None:
        if row < 0 or row >= len(self.sessions):
            return
        if self.stream_worker and self.stream_worker.isRunning():
            return
        sess_id = self.sessions[row]["id"]
        loaded = load_chat_session(sess_id)
        if loaded:
            self.current_session = loaded
            self.sessions[row] = loaded
            self._set_chat_title(loaded.get("title", tr(self._lang(), "new_chat")))
            self._render_chat_messages()

    def _rename_current_chat(self) -> None:
        self._rename_session(self.current_session)

    def _rename_session(self, sess: dict[str, Any]) -> None:
        lang = self._lang()
        old_title = sess.get("title", tr(lang, "new_chat"))
        new_title, ok = QInputDialog.getText(self, tr(lang, "rename_title"), tr(lang, "rename_prompt"), text=old_title)
        if ok and new_title.strip():
            sess["title"] = new_title.strip()
            save_chat_session(sess)
            self._refresh_session_list()

    def _on_session_context_menu(self, pos) -> None:
        item = self.session_list.itemAt(pos)
        if not item:
            return
        lang = self._lang()
        row = self.session_list.row(item)
        menu = QMenu(self)
        rename_act = QAction(tr(lang, "menu_rename"), self)
        rename_act.triggered.connect(lambda: self._rename_session(self.sessions[row]))
        archive_act = QAction(tr(lang, "menu_archive"), self)
        archive_act.triggered.connect(lambda: self._archive_session_at(row))
        delete_act = QAction(tr(lang, "menu_delete"), self)
        delete_act.triggered.connect(lambda: self._delete_session_at(row))
        menu.addAction(rename_act)
        menu.addAction(archive_act)
        menu.addSeparator()
        menu.addAction(delete_act)
        menu.exec(self.session_list.mapToGlobal(pos))

    def _archive_session_at(self, row: int) -> None:
        if row < 0 or row >= len(self.sessions):
            return
        sess = self.sessions.pop(row)
        sess["archived"] = True
        save_chat_session(sess)
        if not self.sessions:
            self.sessions = [new_chat_session(tr(self._lang(), "new_chat"))]
        self.current_session = self.sessions[0]
        self._refresh_session_list()
        self._render_chat_messages()

    def _delete_session_at(self, row: int) -> None:
        if row < 0 or row >= len(self.sessions):
            return
        sess = self.sessions.pop(row)
        delete_chat_session(sess["id"])
        if not self.sessions:
            self.sessions = [new_chat_session(tr(self._lang(), "new_chat"))]
        self.current_session = self.sessions[0]
        self._refresh_session_list()
        self._render_chat_messages()

    def _open_archived_chats(self) -> None:
        dlg = ArchivedChatsDialog(lang=self._lang(), parent=self)
        dlg.sessions_changed.connect(self._reload_active_sessions)
        self._exec_themed_dialog(dlg)

    def _reload_active_sessions(self) -> None:
        cur_id = self.current_session["id"]
        self.sessions = list_chat_sessions(include_archived=False)
        if not self.sessions:
            self.sessions = [new_chat_session(tr(self._lang(), "new_chat"))]
        match = [s for s in self.sessions if s["id"] == cur_id]
        self.current_session = match[0] if match else self.sessions[0]
        self._refresh_session_list()
        self._render_chat_messages()

    # --- Dialogs ---

    def _install_patch_dialog(self) -> None:
        pal = get_palette(self.config.get("theme", "light"))
        dlg = PatchInstallerDialog(pal, lang=self._lang(), parent=self)
        self._exec_themed_dialog(dlg)

    def _open_worldbooks(self) -> None:
        dlg = WorldbookDialog(lang=self._lang(), parent=self)
        if self._exec_themed_dialog(dlg) == QDialog.DialogCode.Accepted:
            self.worldbooks = load_worldbooks()

    def _on_live_theme_selected(self, theme_key: str, dlg: QDialog | None = None, persist: bool = True) -> None:
        if not theme_key or theme_key == self.config.get("theme"):
            return
        self.config["theme"] = theme_key
        if persist:
            save_config(self.config)
        self._apply_theme(theme_key, refresh_win32=False)
        if dlg is not None:
            apply_windows_titlebar_theme(dlg, theme_key)
        self._render_chat_messages(streaming_index=self.streaming_target_index)

    def _open_settings(self) -> None:
        old_lang = self._lang()
        old_theme = self.config.get("theme", "light")
        old_port = int(self.config.get("port", 18765))
        dlg = SettingsDialog(self.config, current_session=self.current_session, parent=self)
        dlg.theme_changed.connect(lambda tkey, d=dlg: self._on_live_theme_selected(tkey, d, persist=False))
        if self._exec_themed_dialog(dlg) == QDialog.DialogCode.Accepted:
            self.config = dlg.get_updated_config()
            save_config(self.config)
            self._auto_summary_dismissed_len = None
            if dlg.edited_pointer is not None:
                self.current_session["summary_pointer"] = dlg.edited_pointer
                save_chat_session(self.current_session)
            icon = create_app_icon(self.config)
            self.setWindowIcon(icon)
            self.title_bar.set_icon(icon)
            app = QApplication.instance()
            if app is not None:
                app.setWindowIcon(icon)
            self._apply_theme(self.config.get("theme", "light"))
            new_lang = self._lang()
            new_port = int(self.config.get("port", 18765))
            if new_port != old_port:
                self.server.stop(wait=True)
                self._has_server_error = False
                self.server = RenpyHTTPServer(
                    port=new_port,
                    store=self.store,
                    bridge=self.bridge,
                    lang=new_lang,
                )
                self.server.start()
                total_cnt = len(self.latest_snapshot.get("history") or []) + (
                    1 if self.latest_snapshot.get("current_dialogue") else 0
                )
                if total_cnt == 0 and not self._has_server_error:
                    self.status_label.setText(tr(new_lang, "status_wait", port=new_port))
                    self.status_label.setStyleSheet("color: #d9822b; font-weight: bold;")
            else:
                self.server.lang = new_lang
            if new_lang != old_lang:
                self._apply_language(new_lang)
            else:
                self._render_chat_messages(streaming_index=self.streaming_target_index)
            self._check_auto_summary()
        elif self.config.get("theme", "light") != old_theme:
            self.config["theme"] = old_theme
            self._apply_theme(old_theme, refresh_win32=False)
            self._render_chat_messages(streaming_index=self.streaming_target_index)

    def _open_search_dialog(self) -> None:
        dlg = SearchDialog(self.current_session, lang=self._lang(), parent=self)
        dlg.jump_requested.connect(self._jump_to_chat_floor)
        self._exec_themed_dialog(dlg)

    def _jump_to_chat_floor(self, session_id: str, floor_index: int) -> None:
        if session_id != self.current_session.get("id"):
            loaded = load_chat_session(session_id)
            if loaded:
                self.current_session = loaded
                for i, s in enumerate(self.sessions):
                    if s.get("id") == session_id:
                        self.sessions[i] = loaded
                        break
                self._refresh_session_list()
        self._render_chat_messages()
        QTimer.singleShot(50, lambda: self._scroll_to_floor(floor_index))

    def _scroll_to_floor(self, floor_index: int) -> None:
        for i in range(self.chat_cards_layout.count()):
            w = self.chat_cards_layout.itemAt(i).widget()
            if isinstance(w, MessageCard) and w.index == floor_index:
                self.chat_scroll.ensureWidgetVisible(w, 0, 80)
                break

    def _open_manual_summary(self) -> None:
        lang = self._lang()
        msgs = self.current_session.get("messages", [])
        if not msgs:
            QMessageBox.information(self, tr(lang, "tip_title"), tr(lang, "tip_no_msg_summary"))
            return
        ptr = int(self.current_session.get("summary_pointer", 0))
        dlg = SummaryDialog(self.config, msgs, summary_pointer=ptr, auto_range=None, parent=self)
        dlg.summary_applied.connect(self._on_summary_applied)
        dlg.pointer_changed.connect(self._on_summary_pointer_changed)
        self._exec_themed_dialog(dlg)

    def _on_summary_pointer_changed(self, new_ptr: int) -> None:
        self.current_session["summary_pointer"] = max(0, new_ptr)
        save_chat_session(self.current_session)

    def _on_summary_applied(self, start_floor: int, end_floor: int, summary_text: str, meta: dict[str, Any]) -> None:
        msgs = self.current_session["messages"]
        for i in range(start_floor, min(end_floor + 1, len(msgs))):
            msgs[i]["hidden"] = True

        summary_msg = {
            "role": "assistant",
            "is_summary": True,
            "variants": [summary_text],
            "meta_variants": [meta],
            "active_index": 0,
            "text": summary_text,
            "meta": meta,
        }
        insert_pos = min(end_floor + 1, len(msgs))
        msgs.insert(insert_pos, summary_msg)
        # Advance summary_pointer to the inserted summary floor so next cycle starts from here
        self.current_session["summary_pointer"] = insert_pos
        self._auto_summary_dismissed_len = None
        save_chat_session(self.current_session)
        self._render_chat_messages()

    def _check_auto_summary(self) -> None:
        if not self.config.get("auto_summary_enabled", False):
            return
        if (self.stream_worker and self.stream_worker.isRunning()) or (
            self.ocr_worker and self.ocr_worker.isRunning()
        ):
            return
        msgs = self.current_session.get("messages", [])
        if not msgs:
            return
        if self._auto_summary_dismissed_len is not None and len(msgs) <= self._auto_summary_dismissed_len:
            return

        trigger = int(self.config.get("auto_summary_trigger", 100))
        sum_count = int(self.config.get("auto_summary_count", 90))

        ptr = max(0, min(int(self.current_session.get("summary_pointer", 0)), len(msgs)))
        unprocessed_span = len(msgs) - ptr
        if unprocessed_span >= trigger:
            s = ptr
            e = min(len(msgs) - 1, s + sum_count - 1)
            if s <= e:
                dlg = SummaryDialog(self.config, msgs, summary_pointer=ptr, auto_range=(s, e), parent=self)
                dlg.summary_applied.connect(self._on_summary_applied)
                dlg.disable_auto_requested.connect(self._on_disable_auto_summary)
                if self._exec_themed_dialog(dlg) != QDialog.DialogCode.Accepted:
                    self._auto_summary_dismissed_len = len(msgs)

    def _on_disable_auto_summary(self) -> None:
        self.config["auto_summary_enabled"] = False
        save_config(self.config)

    def _open_prompt_inspector(self) -> None:
        lang = self._lang()
        pending_text = self.input_edit.toPlainText().strip()
        sections = build_prompt_sections(
            system_prompt=self.config.get("system_prompt", ""),
            worldbooks=self.worldbooks,
            snapshot=self.latest_snapshot,
            include_current=self.chk_current.isChecked(),
            include_history=self.chk_history.isChecked(),
            include_choices=False,
            history_count=int(self.config.get("context_count", 8)),
            session_messages=self.current_session.get("messages", []),
            pending_user_text=pending_text if pending_text else None,
            lang=lang,
        )
        dlg = PromptInspectorDialog(
            sections=sections,
            model_name=self.config.get("model", ""),
            preset_name=self.config.get("active_preset", tr(lang, "default_preset_name")),
            lang=lang,
            parent=self,
        )
        self._exec_themed_dialog(dlg)

    def _on_ocr_toggled(self, checked: bool) -> None:
        self.config["ocr_enabled"] = checked
        save_config(self.config)

    def _on_pin_toggled(self, checked: bool) -> None:
        self.config["always_on_top"] = checked
        save_config(self.config)
        self._apply_always_on_top(checked)

    def _apply_always_on_top(self, on_top: bool) -> None:
        if sys.platform == "win32":
            try:
                hwnd = int(self.winId())
                # HWND_TOPMOST = -1, HWND_NOTOPMOST = -2 (passed via typed c_void_p HWND argtype)
                hwnd_after = -1 if on_top else -2
                if _USER32.SetWindowPos(hwnd, hwnd_after, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010):
                    return
            except Exception:
                pass
        flags = self.windowFlags()
        has_top = bool(flags & Qt.WindowType.WindowStaysOnTopHint)
        if has_top == on_top:
            return
        if on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        else:
            flags &= ~Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.show()

    def _save_toggle_prefs(self) -> None:
        self.config["include_current_dialogue"] = self.chk_current.isChecked()
        self.config["include_context_history"] = self.chk_history.isChecked()
        save_config(self.config)

    def _on_inline_context_count_changed(self, value: int) -> None:
        self.config["context_count"] = value
        save_config(self.config)

    # --- Game Event Updates ---

    def _on_server_error(self, msg: str) -> None:
        self._has_server_error = True
        self.status_label.setText(f"● {msg}")
        self.status_label.setStyleSheet("color: #e05252; font-weight: bold;")

    def _on_game_state_updated(self, snapshot: dict[str, Any]) -> None:
        self._has_server_error = False
        self.latest_snapshot = snapshot
        total_cnt = len(snapshot.get("history") or []) + (1 if snapshot.get("current_dialogue") else 0)
        if total_cnt > 0:
            self.status_label.setText(tr(self._lang(), "status_synced", cnt=total_cnt))
            self.status_label.setStyleSheet("color: #2e9e5b; font-weight: bold;")
        else:
            self.status_label.setText(tr(self._lang(), "status_wait", port=self.config.get("port", 18765)))
            self.status_label.setStyleSheet("color: #d9822b; font-weight: bold;")

        cur = snapshot.get("current_dialogue")
        if cur:
            self.preview_edit.setPlainText(format_dialogue_line(cur))
        else:
            self.preview_edit.setPlainText(tr(self._lang(), "preview_empty"))

    def _show_full_context_dialog(self) -> None:
        pal = get_palette(self.config.get("theme", "light"))
        dlg = AllHistoryDialog(
            snapshot=self.latest_snapshot,
            include_current=self.chk_current.isChecked(),
            include_history=self.chk_history.isChecked(),
            include_choices=False,
            history_count=int(self.config.get("context_count", 8)),
            palette=pal,
            lang=self._lang(),
            parent=self,
        )
        self._exec_themed_dialog(dlg)

    # --- Attachments ---

    def _pick_files(self) -> None:
        lang = self._lang()
        files, _ = QFileDialog.getOpenFileNames(
            self,
            tr(lang, "pick_files_title"),
            "",
            tr(lang, "pick_files_filter"),
        )
        if files:
            self._add_attachments(files)

    def _add_attachments(self, paths: list[str]) -> None:
        lang = self._lang()
        data_root = DATA_DIR.resolve()
        for p in paths:
            try:
                resolved = Path(p).resolve()
                stored = p if resolved.is_relative_to(data_root) else copy_attachment_to_data(p)
                self.pending_attachments.append(stored)
            except Exception as exc:
                QMessageBox.warning(self, tr(lang, "attach_err_title"), tr(lang, "attach_err_msg", path=p, exc=exc))
        self._refresh_attach_strip()

    def _remove_attachment(self, idx: int) -> None:
        if 0 <= idx < len(self.pending_attachments):
            removed = self.pending_attachments.pop(idx)
            cleanup_unused_attachments([removed], extra_keep_paths=self.pending_attachments)
            self._refresh_attach_strip()

    def _refresh_attach_strip(self) -> None:
        while self.attach_layout.count():
            item = self.attach_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not self.pending_attachments:
            self.attach_strip.setVisible(False)
            return

        pal = get_palette(self.config.get("theme", "light"))
        self.attach_strip.setVisible(True)
        for idx, path_str in enumerate(self.pending_attachments):
            p = Path(path_str)
            chip = QFrame()
            chip.setObjectName("contextCard")
            cl = QHBoxLayout(chip)
            cl.setContentsMargins(6, 4, 6, 4)
            cl.setSpacing(6)

            if p.suffix.lower() in IMAGE_EXTS:
                thumb = QLabel()
                pix = QPixmap(str(p)).scaled(
                    36, 36, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
                )
                thumb.setPixmap(pix)
                cl.addWidget(thumb)

            name_lbl = QLabel(p.name[:24])
            name_lbl.setStyleSheet(f"font-size: 12px; color: {pal['text']};")
            cl.addWidget(name_lbl)

            rm_btn = QPushButton("×")
            rm_btn.setFixedSize(20, 20)
            rm_btn.setStyleSheet("padding: 0; border: none; color: #e05252; font-weight: bold;")
            rm_btn.clicked.connect(lambda _=False, i=idx: self._remove_attachment(i))
            cl.addWidget(rm_btn)

            self.attach_layout.addWidget(chip)

        self.attach_layout.addStretch()

    # --- Message Actions ---

    def _on_copy_message(self, idx: int) -> None:
        msgs = self.current_session.get("messages", [])
        if 0 <= idx < len(msgs):
            QApplication.clipboard().setText(get_message_text(msgs[idx]))

    def _on_hide_toggled(self, idx: int) -> None:
        msgs = self.current_session.get("messages", [])
        if 0 <= idx < len(msgs):
            msgs[idx]["hidden"] = not bool(msgs[idx].get("hidden", False))
            save_chat_session(self.current_session)
            self._render_chat_messages()

    def _on_delete_message(self, idx: int) -> None:
        if self.stream_worker and self.stream_worker.isRunning():
            return
        msgs = self.current_session.get("messages", [])
        if 0 <= idx < len(msgs):
            removed_msg = msgs.pop(idx)
            ptr = int(self.current_session.get("summary_pointer", 0))
            if idx < ptr:
                ptr = max(0, ptr - 1)
            ptr = min(ptr, max(0, len(msgs) - 1)) if msgs else 0
            self.current_session["summary_pointer"] = ptr
            save_chat_session(self.current_session)
            removed_atts = removed_msg.get("attachments") or []
            if removed_atts:
                cleanup_unused_attachments(removed_atts, extra_keep_paths=self.pending_attachments)
            self._render_chat_messages()

    def _on_edit_saved(self, idx: int, new_text: str, resend: bool) -> None:
        if self.stream_worker and self.stream_worker.isRunning():
            return
        msgs = self.current_session.get("messages", [])
        if not (0 <= idx < len(msgs)):
            return

        msg = msgs[idx]
        variants = msg.get("variants")
        if isinstance(variants, list) and variants:
            active_idx = int(msg.get("active_index", len(variants) - 1))
            active_idx = max(0, min(active_idx, len(variants) - 1))
            variants[active_idx] = new_text
        else:
            msg["text"] = new_text

        if resend and msg.get("role") == "user":
            dropped_atts = [att for m in msgs[idx + 1 :] for att in (m.get("attachments") or [])]
            self.current_session["messages"] = msgs[: idx + 1]
            ptr = int(self.current_session.get("summary_pointer", 0))
            self.current_session["summary_pointer"] = min(ptr, max(0, len(self.current_session["messages"]) - 1))
            save_chat_session(self.current_session)
            if dropped_atts:
                cleanup_unused_attachments(dropped_atts, extra_keep_paths=self.pending_attachments)
            self._start_ai_generation(target_assistant_index=None)
        else:
            save_chat_session(self.current_session)
            self._render_chat_messages()

    def _on_variant_changed(self, idx: int, delta: int) -> None:
        msgs = self.current_session.get("messages", [])
        if 0 <= idx < len(msgs):
            msg = msgs[idx]
            variants = msg.get("variants") or []
            if len(variants) > 1:
                cur = int(msg.get("active_index", len(variants) - 1))
                msg["active_index"] = max(0, min(cur + delta, len(variants) - 1))
                save_chat_session(self.current_session)
                self._render_chat_messages()

    def _on_regenerate_requested(self, idx: int) -> None:
        if self.stream_worker and self.stream_worker.isRunning():
            return
        msgs = self.current_session.get("messages", [])
        if not (0 <= idx < len(msgs)) or msgs[idx].get("role") != "assistant":
            return
        self._start_ai_generation(target_assistant_index=idx)

    # --- Chat & Streaming ---

    def _fill_prompt_into_input(self, prompt: str) -> None:
        cur = self.input_edit.toPlainText().strip()
        if cur:
            self.input_edit.setPlainText(f"{cur}\n{prompt}")
        else:
            self.input_edit.setPlainText(prompt)
        self.input_edit.setFocus()
        cursor = self.input_edit.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.input_edit.setTextCursor(cursor)

    def _send_message(self) -> None:
        if self.stream_worker and self.stream_worker.isRunning():
            self.stream_worker.cancel()
            return

        text = self.input_edit.toPlainText().strip()
        if not text and not self.pending_attachments:
            if self.current_session.get("messages"):
                self._start_ai_generation(target_assistant_index=None)
            return

        attachments = list(self.pending_attachments)
        self.pending_attachments.clear()
        self._refresh_attach_strip()
        self.input_edit.clear()

        if not self.current_session["messages"]:
            title_src = text or Path(attachments[0]).name
            self.current_session["title"] = title_src[:18] + ("..." if len(title_src) > 18 else "")
            self._refresh_session_list()

        user_msg = {
            "role": "user",
            "text": text,
            "attachments": attachments,
            "timestamp": datetime.now().strftime("%m-%d %H:%M"),
        }
        self.current_session["messages"].append(user_msg)
        save_chat_session(self.current_session)

        image_atts = [a for a in attachments if Path(a).suffix.lower() in IMAGE_EXTS]
        lang = self._lang()
        if image_atts and self.config.get("ocr_enabled", False):
            self.streaming_target_index = None
            self.streaming_reply_text = tr(lang, "ocr_running")
            self.streaming_gen_meta = {
                "preset": self.config.get("ocr_active_preset", "OCR"),
                "model": self.config.get("ocr_model", ""),
                "timestamp": datetime.now().strftime("%m-%d %H:%M"),
            }
            self.streaming_t0 = time.perf_counter()
            self.stream_timer.start()
            self.send_btn.setText(tr(lang, "btn_stop"))
            self.ocr_worker = OcrWorker(
                base_url=self.config.get("ocr_api_base_url", ""),
                api_key=self.config.get("ocr_api_key", ""),
                model=self.config.get("ocr_model", ""),
                ocr_prompt=self.config.get("ocr_prompt", ""),
                image_paths=image_atts,
                lang=lang,
            )
            self.ocr_worker.ocr_done.connect(self._on_ocr_done)
            self.ocr_worker.ocr_failed.connect(self._on_ocr_failed)
            self.ocr_worker.start()
            self._render_chat_messages(streaming_index=None)
            return

        self._start_ai_generation(target_assistant_index=None)

    def _on_ocr_done(self, ocr_text: str) -> None:
        msgs = self.current_session["messages"]
        if msgs and msgs[-1].get("role") == "user":
            msgs[-1]["ocr_text"] = ocr_text
            save_chat_session(self.current_session)
        self._start_ai_generation(target_assistant_index=None)

    def _on_ocr_failed(self, err: str) -> None:
        self.stream_timer.stop()
        self.send_btn.setText(tr(self._lang(), "btn_send"))
        self.streaming_reply_text = ""
        meta = {**self.streaming_gen_meta, "elapsed_sec": round(time.perf_counter() - self.streaming_t0, 1)}
        self._save_generated_reply(f"⚠️ {err}", meta)
        self._render_chat_messages()

    def _start_ai_generation(self, target_assistant_index: int | None) -> None:
        lang = self._lang()
        msgs = self.current_session["messages"]
        context_slice = msgs if target_assistant_index is None else msgs[:target_assistant_index]

        api_msgs = build_api_messages(
            system_prompt=self.config.get("system_prompt", ""),
            worldbooks=self.worldbooks,
            snapshot=self.latest_snapshot,
            include_current=self.chk_current.isChecked(),
            include_history=self.chk_history.isChecked(),
            include_choices=False,
            history_count=int(self.config.get("context_count", 8)),
            session_messages=context_slice,
        )

        self.streaming_target_index = target_assistant_index
        self.streaming_reply_text = ""
        self.streaming_gen_meta = {
            "preset": self.config.get("active_preset", tr(lang, "default_preset_name")),
            "model": self.config.get("model", ""),
            "timestamp": datetime.now().strftime("%m-%d %H:%M"),
        }
        self.streaming_t0 = time.perf_counter()
        self.last_stream_render_t = 0.0

        self.send_btn.setText(tr(lang, "btn_stop"))
        self.stream_worker = ChatStreamWorker(
            base_url=self.config.get("api_base_url", ""),
            api_key=self.config.get("api_key", ""),
            model=self.config.get("model", ""),
            messages=api_msgs,
            lang=lang,
        )
        self.stream_worker.chunk_received.connect(self._on_stream_chunk)
        self.stream_worker.finished_ok.connect(self._on_stream_finished)
        self.stream_worker.failed.connect(self._on_stream_failed)
        self.stream_worker.start()

        self.stream_timer.start()
        self._render_chat_messages(streaming_index=target_assistant_index)

    def _on_stream_timer_tick(self) -> None:
        if self.streaming_card is not None:
            elapsed = time.perf_counter() - self.streaming_t0
            self.streaming_card.update_streaming_timer(elapsed, self.streaming_reply_text)

    def _on_stream_chunk(self, chunk: str) -> None:
        self.streaming_reply_text += chunk
        now = time.perf_counter()
        if self.streaming_card is not None and (now - self.last_stream_render_t >= 0.05):
            self.last_stream_render_t = now
            self.streaming_card.set_display_text(self.streaming_reply_text)
            self._scroll_to_bottom()

    def _on_stream_finished(self, full_text: str, usage: dict[str, int], elapsed_sec: float) -> None:
        self.stream_timer.stop()
        lang = self._lang()
        self.send_btn.setText(tr(lang, "btn_send"))
        was_cancelled = bool(self.stream_worker and getattr(self.stream_worker, "_cancelled", False))
        reply = full_text.strip()
        meta = {**self.streaming_gen_meta, **usage, "elapsed_sec": elapsed_sec}
        was_new_reply = self.streaming_target_index is None
        if reply:
            self._save_generated_reply(reply, meta)
        elif not was_cancelled:
            self._save_generated_reply(tr(lang, "stream_empty_err"), meta)
        self.streaming_target_index = None
        self.streaming_card = None
        self.streaming_reply_text = ""
        self._render_chat_messages()
        if was_new_reply and reply:
            self._check_auto_summary()

    def _on_stream_failed(self, err: str, elapsed_sec: float) -> None:
        self.stream_timer.stop()
        self.send_btn.setText(tr(self._lang(), "btn_send"))
        meta = {**self.streaming_gen_meta, "elapsed_sec": elapsed_sec}
        self._save_generated_reply(f"⚠️ {err}", meta)
        self.streaming_target_index = None
        self.streaming_card = None
        self.streaming_reply_text = ""
        self._render_chat_messages()

    def _save_generated_reply(self, reply_text: str, meta: dict[str, Any]) -> None:
        msgs = self.current_session["messages"]
        idx = self.streaming_target_index
        if idx is not None and 0 <= idx < len(msgs) and msgs[idx].get("role") == "assistant":
            target = msgs[idx]
            variants = target.get("variants")
            if not isinstance(variants, list):
                old_text = target.get("text", "")
                variants = [old_text] if old_text else []
            meta_variants = target.get("meta_variants")
            if not isinstance(meta_variants, list):
                old_meta = target.get("meta") or {}
                meta_variants = [old_meta for _ in variants]
            variants.append(reply_text)
            meta_variants.append(meta)
            target["variants"] = variants
            target["meta_variants"] = meta_variants
            target["active_index"] = len(variants) - 1
            target["text"] = reply_text
            target["meta"] = meta
        else:
            msgs.append({
                "role": "assistant",
                "variants": [reply_text],
                "meta_variants": [meta],
                "active_index": 0,
                "text": reply_text,
                "meta": meta,
            })
        save_chat_session(self.current_session)

    def _scroll_to_bottom(self) -> None:
        QTimer.singleShot(
            20,
            lambda: self.chat_scroll.verticalScrollBar().setValue(self.chat_scroll.verticalScrollBar().maximum()),
        )

    def _render_chat_messages(self, streaming_index: int | None = None) -> None:
        while self.chat_cards_layout.count() > 1:
            item = self.chat_cards_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self.streaming_card = None

        lang = self._lang()
        msgs = self.current_session.get("messages", [])
        default_player = tr(lang, "default_player")
        user_name = self.config.get("user_display_name", default_player) or default_player
        if user_name == "玩家" and lang == "en":
            user_name = default_player
        pal = get_palette(self.config.get("theme", "light"))
        fs = int(self.config.get("font_size", 13))

        is_generating = (
            (self.stream_worker is not None and self.stream_worker.isRunning())
            or (self.ocr_worker is not None and self.ocr_worker.isRunning())
        )

        if not msgs and streaming_index is None and not is_generating:
            empty_lbl = QLabel(tr(lang, "empty_chat_hint", patch=PATCH_FILENAME))
            empty_lbl.setWordWrap(True)
            empty_lbl.setMinimumWidth(0)
            empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty_lbl.setStyleSheet(f"color: {pal['subtext']}; margin-top: 60px; line-height: 1.6;")
            self.chat_cards_layout.insertWidget(0, empty_lbl)
            return

        insert_pos = 0
        for idx, msg in enumerate(msgs):
            is_target_streaming = is_generating and streaming_index == idx
            card_msg = (
                {"role": "assistant", "text": self.streaming_reply_text or tr(lang, "thinking"), "meta": self.streaming_gen_meta}
                if is_target_streaming
                else msg
            )
            card = MessageCard(idx, card_msg, user_name, pal, font_size=fs, is_streaming=is_target_streaming, lang=lang)
            card.copy_requested.connect(self._on_copy_message)
            card.delete_requested.connect(self._on_delete_message)
            card.edit_saved.connect(self._on_edit_saved)
            card.regenerate_requested.connect(self._on_regenerate_requested)
            card.variant_changed.connect(self._on_variant_changed)
            card.hide_toggled.connect(self._on_hide_toggled)
            self.chat_cards_layout.insertWidget(insert_pos, card)
            insert_pos += 1
            if is_target_streaming:
                self.streaming_card = card

        if is_generating and streaming_index is None:
            temp_msg = {
                "role": "assistant",
                "text": self.streaming_reply_text or tr(lang, "thinking"),
                "meta": self.streaming_gen_meta,
            }
            card = MessageCard(len(msgs), temp_msg, user_name, pal, font_size=fs, is_streaming=True, lang=lang)
            self.chat_cards_layout.insertWidget(insert_pos, card)
            self.streaming_card = card

        self._scroll_to_bottom()

    def closeEvent(self, event) -> None:
        self.stream_timer.stop()
        if self.stream_worker and self.stream_worker.isRunning():
            self.stream_worker.cancel()
        detach_running_worker(self.stream_worker)
        detach_running_worker(self.ocr_worker)
        self.stream_worker = None
        self.ocr_worker = None
        self.pending_attachments.clear()
        cleanup_unused_attachments()
        self.server.stop(wait=True)
        save_config(self.config)
        event.accept()
        QApplication.quit()

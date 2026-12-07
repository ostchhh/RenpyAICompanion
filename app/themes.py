import sys
from pathlib import Path
from typing import Any


def _resolve_assets_dir() -> Path:
    if getattr(sys, "frozen", False):
        exe_assets = Path(sys.executable).resolve().parent / "assets"
        if exe_assets.exists():
            return exe_assets
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass) / "assets"
    return Path(__file__).resolve().parent / "assets"


ASSETS_DIR = _resolve_assets_dir()

THEME_PALETTES: dict[str, dict[str, str]] = {
    "dark": {
        "name": "黑色模式",
        "is_light": "0",
        "bg": "#18191f",
        "sidebar_bg": "#121318",
        "sidebar_border": "#2a2c36",
        "text": "#e6e7ec",
        "subtext": "#8f95ab",
        "card_bg": "#1e2029",
        "card_border": "#2d303e",
        "user_card_bg": "#232d45",
        "user_card_border": "#314063",
        "user_name_color": "#8ab4f8",
        "ai_name_color": "#7ee787",
        "btn_bg": "#262936",
        "btn_hover": "#323647",
        "btn_border": "#353849",
        "primary_bg": "#4b6bfb",
        "primary_hover": "#5c79fc",
        "primary_text": "#ffffff",
        "chip_bg": "#20232e",
        "chip_border": "#303444",
        "chip_text": "#c7cbda",
        "input_bg": "#20222b",
        "input_border": "#323544",
        "code_bg": "#2a2d3a",
        "pre_bg": "#14161d",
        "link": "#7cc4fa",
        "highlight_bg": "#2b364f",
        "highlight_border": "#5c85ff",
        "item_selected": "#2b3245",
        "item_hover": "#1e2029",
        "checked_bg": "#374a7a",
        "checked_border": "#5574c4",
        "tab_bg": "#20222b",
        "tab_selected": "#2b3245",
    },
    "light": {
        "name": "白色模式",
        "is_light": "1",
        "bg": "#f5f6fa",
        "sidebar_bg": "#eceef4",
        "sidebar_border": "#d5d8e2",
        "text": "#1f232e",
        "subtext": "#656c80",
        "card_bg": "#ffffff",
        "card_border": "#dcdfe8",
        "user_card_bg": "#e6effe",
        "user_card_border": "#bdd2fa",
        "user_name_color": "#2557b8",
        "ai_name_color": "#1a7f37",
        "btn_bg": "#ffffff",
        "btn_hover": "#eaedf5",
        "btn_border": "#cfd4e0",
        "primary_bg": "#3b5bdb",
        "primary_hover": "#4c6ef5",
        "primary_text": "#ffffff",
        "chip_bg": "#ffffff",
        "chip_border": "#cfd4e0",
        "chip_text": "#343a4c",
        "input_bg": "#ffffff",
        "input_border": "#c8cddb",
        "code_bg": "#edf0f7",
        "pre_bg": "#f0f2f8",
        "link": "#1d4ed8",
        "highlight_bg": "#e8f1ff",
        "highlight_border": "#3b82f6",
        "item_selected": "#dbe4ff",
        "item_hover": "#e2e6f0",
        "checked_bg": "#3b5bdb",
        "checked_border": "#364fc7",
        "tab_bg": "#e4e7f0",
        "tab_selected": "#ffffff",
    },
    "brown": {
        "name": "棕色模式",
        "is_light": "1",
        "bg": "#ede0d4",
        "sidebar_bg": "#e2cfc0",
        "sidebar_border": "#cbb29e",
        "text": "#2f2219",
        "subtext": "#6e5544",
        "card_bg": "#f7f0e8",
        "card_border": "#d9c4b1",
        "user_card_bg": "#ead7c5",
        "user_card_border": "#cca98c",
        "user_name_color": "#6f3f20",
        "ai_name_color": "#33613c",
        "btn_bg": "#f5ede4",
        "btn_hover": "#e9dacb",
        "btn_border": "#ccb29b",
        "primary_bg": "#7f5539",
        "primary_hover": "#946546",
        "primary_text": "#fffaf5",
        "chip_bg": "#f5ede4",
        "chip_border": "#ccb29b",
        "chip_text": "#3d2c20",
        "input_bg": "#fbf7f2",
        "input_border": "#ccb29b",
        "code_bg": "#e3d1c1",
        "pre_bg": "#eae0d5",
        "link": "#78421e",
        "highlight_bg": "#fcf8f3",
        "highlight_border": "#8c5735",
        "item_selected": "#d8bfa9",
        "item_hover": "#e5d3c3",
        "checked_bg": "#7f5539",
        "checked_border": "#634029",
        "tab_bg": "#e2cfc0",
        "tab_selected": "#ede0d4",
    },
    "pink": {
        "name": "粉色模式",
        "is_light": "1",
        "bg": "#f4e6ea",
        "sidebar_bg": "#ead6dc",
        "sidebar_border": "#d4b5bf",
        "text": "#362028",
        "subtext": "#75525e",
        "card_bg": "#fbf5f7",
        "card_border": "#e3c8d1",
        "user_card_bg": "#f0dce2",
        "user_card_border": "#d8b4c0",
        "user_name_color": "#993d58",
        "ai_name_color": "#2f6b58",
        "btn_bg": "#f9eff2",
        "btn_hover": "#f0dce2",
        "btn_border": "#d9b9c3",
        "primary_bg": "#b05b73",
        "primary_hover": "#c26c84",
        "primary_text": "#ffffff",
        "chip_bg": "#f9eff2",
        "chip_border": "#d9b9c3",
        "chip_text": "#472933",
        "input_bg": "#fdf9fa",
        "input_border": "#d9b9c3",
        "code_bg": "#ebd5dc",
        "pre_bg": "#f0dfe4",
        "link": "#9c405b",
        "highlight_bg": "#fdf9fa",
        "highlight_border": "#b05b73",
        "item_selected": "#e2c3cd",
        "item_hover": "#ebd1d9",
        "checked_bg": "#b05b73",
        "checked_border": "#8f4459",
        "tab_bg": "#ead6dc",
        "tab_selected": "#f4e6ea",
    },
    "blue": {
        "name": "蓝色模式",
        "is_light": "1",
        "bg": "#e6eef6",
        "sidebar_bg": "#d8e4f0",
        "sidebar_border": "#b7cbe0",
        "text": "#1c2b3a",
        "subtext": "#506880",
        "card_bg": "#f5f9fd",
        "card_border": "#c9d9eb",
        "user_card_bg": "#dce8f5",
        "user_card_border": "#b2cbe4",
        "user_name_color": "#265a94",
        "ai_name_color": "#266b57",
        "btn_bg": "#f0f5fb",
        "btn_hover": "#e0eaf5",
        "btn_border": "#bccfe3",
        "primary_bg": "#3b6ea5",
        "primary_hover": "#497eb8",
        "primary_text": "#ffffff",
        "chip_bg": "#f0f5fb",
        "chip_border": "#bccfe3",
        "chip_text": "#25384a",
        "input_bg": "#fafcff",
        "input_border": "#bccfe3",
        "code_bg": "#d6e2ef",
        "pre_bg": "#e0eaf4",
        "link": "#285d96",
        "highlight_bg": "#f8fbff",
        "highlight_border": "#3b6ea5",
        "item_selected": "#c2d6eb",
        "item_hover": "#d0e0f0",
        "checked_bg": "#3b6ea5",
        "checked_border": "#2b5685",
        "tab_bg": "#d8e4f0",
        "tab_selected": "#e6eef6",
    },
    "purple": {
        "name": "紫色模式",
        "is_light": "1",
        "bg": "#ece8f4",
        "sidebar_bg": "#e0d9ec",
        "sidebar_border": "#c4b8db",
        "text": "#261f38",
        "subtext": "#5c5078",
        "card_bg": "#f7f5fc",
        "card_border": "#d6cde8",
        "user_card_bg": "#e4ddf2",
        "user_card_border": "#c0b2de",
        "user_name_color": "#583e96",
        "ai_name_color": "#286958",
        "btn_bg": "#f3f0fa",
        "btn_hover": "#e7e0f5",
        "btn_border": "#c8bddf",
        "primary_bg": "#6d56a5",
        "primary_hover": "#7e67b8",
        "primary_text": "#ffffff",
        "chip_bg": "#f3f0fa",
        "chip_border": "#c8bddf",
        "chip_text": "#33294a",
        "input_bg": "#fbfaff",
        "input_border": "#c8bddf",
        "code_bg": "#ded6ee",
        "pre_bg": "#e7e1f4",
        "link": "#584094",
        "highlight_bg": "#fcfaff",
        "highlight_border": "#6d56a5",
        "item_selected": "#cec3e6",
        "item_hover": "#dbd2ed",
        "checked_bg": "#6d56a5",
        "checked_border": "#543f87",
        "tab_bg": "#e0d9ec",
        "tab_selected": "#ece8f4",
    },
    "gray": {
        "name": "灰色模式",
        "is_light": "1",
        "bg": "#e5e7eb",
        "sidebar_bg": "#d9dce2",
        "sidebar_border": "#bcc1cb",
        "text": "#1f242c",
        "subtext": "#575f6d",
        "card_bg": "#f4f5f7",
        "card_border": "#cbcfd7",
        "user_card_bg": "#e1e4ea",
        "user_card_border": "#b8bfc9",
        "user_name_color": "#334d6e",
        "ai_name_color": "#2a6648",
        "btn_bg": "#eef0f3",
        "btn_hover": "#dfe2e8",
        "btn_border": "#c0c5cf",
        "primary_bg": "#4b5563",
        "primary_hover": "#5d6878",
        "primary_text": "#ffffff",
        "chip_bg": "#eef0f3",
        "chip_border": "#c0c5cf",
        "chip_text": "#2c3340",
        "input_bg": "#f9fafb",
        "input_border": "#c0c5cf",
        "code_bg": "#d6d9e0",
        "pre_bg": "#dfe2e7",
        "link": "#384f6e",
        "highlight_bg": "#fafbfc",
        "highlight_border": "#4b5563",
        "item_selected": "#c8cdd6",
        "item_hover": "#d2d6de",
        "checked_bg": "#4b5563",
        "checked_border": "#37404d",
        "tab_bg": "#d9dce2",
        "tab_selected": "#e5e7eb",
    },
    "green": {
        "name": "绿色模式",
        "is_light": "1",
        "bg": "#e5efe8",
        "sidebar_bg": "#d7e6dc",
        "sidebar_border": "#b3ccb9",
        "text": "#1d2e24",
        "subtext": "#4c6958",
        "card_bg": "#f4faf6",
        "card_border": "#c4dccb",
        "user_card_bg": "#dcebe1",
        "user_card_border": "#adccb8",
        "user_name_color": "#236645",
        "ai_name_color": "#275a78",
        "btn_bg": "#eff7f1",
        "btn_hover": "#dfece2",
        "btn_border": "#b6cfbd",
        "primary_bg": "#3d7a5a",
        "primary_hover": "#4a8c69",
        "primary_text": "#ffffff",
        "chip_bg": "#eff7f1",
        "chip_border": "#b6cfbd",
        "chip_text": "#243b2d",
        "input_bg": "#f9fcfa",
        "input_border": "#b6cfbd",
        "code_bg": "#d2e3d7",
        "pre_bg": "#dcebe0",
        "link": "#286646",
        "highlight_bg": "#f7fcf8",
        "highlight_border": "#3d7a5a",
        "item_selected": "#bed6c6",
        "item_hover": "#cae0d1",
        "checked_bg": "#3d7a5a",
        "checked_border": "#2b5c42",
        "tab_bg": "#d7e6dc",
        "tab_selected": "#e5efe8",
    },
}


def get_palette(theme_key: str) -> dict[str, str]:
    return THEME_PALETTES.get(theme_key, THEME_PALETTES["dark"])


def build_stylesheet(theme_key: str, font_size: int = 13) -> str:
    p = get_palette(theme_key)
    fs = max(10, min(26, int(font_size)))
    fs_sm = max(10, fs - 1)
    fs_xs = max(9, fs - 2)
    spin_h = fs + 5
    spin_btn_w = max(13, fs + 2)
    spin_btn_h = max(9, (spin_h + 2) // 2)
    arrow_sz = max(6, fs // 2)
    suffix = "light" if p.get("is_light") == "1" else "dark"
    up_url = (ASSETS_DIR / f"up_{suffix}.svg").as_posix()
    down_url = (ASSETS_DIR / f"down_{suffix}.svg").as_posix()

    return f"""
* {{
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: {fs}px;
}}
QMainWindow#mainWindow {{
    border: 1px solid {p["sidebar_border"]};
}}
QMainWindow, QDialog {{
    background-color: {p["bg"]};
    color: {p["text"]};
}}
QWidget#titleBar {{
    background-color: {p["sidebar_bg"]};
    border-bottom: 1px solid {p["sidebar_border"]};
}}
QLabel#titleBarLabel {{
    color: {p["text"]};
    font-size: {fs_sm}px;
    font-weight: 500;
}}
QPushButton#titleBarBtn {{
    background-color: transparent;
    border: none;
    border-radius: 4px;
    color: {p["text"]};
    padding: 0px;
    font-size: 13px;
}}
QPushButton#titleBarBtn:hover {{
    background-color: {p["btn_hover"]};
}}
QPushButton#titleBarPinBtn {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 4px;
    color: {p["subtext"]};
    padding: 0px;
    font-size: 13px;
}}
QPushButton#titleBarPinBtn:hover {{
    background-color: {p["btn_hover"]};
    color: {p["text"]};
}}
QPushButton#titleBarPinBtn:checked {{
    background-color: {p["checked_bg"]};
    border: 1px solid {p["checked_border"]};
    color: {p["primary_text"]};
}}
QPushButton#titleBarCloseBtn {{
    background-color: transparent;
    border: none;
    border-radius: 4px;
    color: {p["text"]};
    padding: 0px;
    font-size: 14px;
}}
QPushButton#titleBarCloseBtn:hover {{
    background-color: #e81123;
    color: #ffffff;
}}
QDialog QWidget {{
    color: {p["text"]};
}}
QTabWidget::pane {{
    background-color: {p["bg"]};
    border: 1px solid {p["card_border"]};
    border-radius: 6px;
    padding: 6px;
}}
QTabBar::tab {{
    background-color: {p["tab_bg"]};
    color: {p["subtext"]};
    border: 1px solid {p["card_border"]};
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 6px 14px;
    margin-right: 3px;
}}
QTabBar::tab:selected {{
    background-color: {p["tab_selected"]};
    color: {p["text"]};
    font-weight: bold;
}}
QWidget#sidebar {{
    background-color: {p["sidebar_bg"]};
    border-right: 1px solid {p["sidebar_border"]};
}}
QSplitter::handle {{
    background-color: {p["sidebar_border"]};
    width: 4px;
    height: 4px;
}}
QSplitter#rightVSplitter::handle {{
    background-color: transparent;
    border: none;
    height: 5px;
}}
QFrame#bottomPanel {{
    border: none;
    border-top: 1px solid {p["input_border"]};
    background-color: transparent;
}}
QScrollBar:vertical {{
    background-color: {p["bg"]};
    width: 10px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background-color: {p["sidebar_border"]};
    min-height: 24px;
    border-radius: 5px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar:horizontal {{
    background-color: {p["bg"]};
    height: 10px;
    margin: 0;
}}
QScrollBar::handle:horizontal {{
    background-color: {p["sidebar_border"]};
    min-width: 24px;
    border-radius: 5px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}
QListWidget {{
    background-color: {p["card_bg"]};
    border: 1px solid {p["card_border"]};
    border-radius: 6px;
    padding: 4px;
    outline: none;
    color: {p["text"]};
}}
QWidget#sidebar QListWidget {{
    background-color: transparent;
    border: none;
    padding: 2px;
}}
QListWidget::item {{
    padding: 6px 10px;
    border-radius: 6px;
    margin: 1px 0px;
}}
QListWidget::item:selected {{
    background-color: {p["item_selected"]};
    color: {p["text"]};
    font-weight: bold;
}}
QListWidget::item:hover:!selected {{
    background-color: {p["item_hover"]};
}}
QPushButton {{
    background-color: {p["btn_bg"]};
    color: {p["text"]};
    border: 1px solid {p["btn_border"]};
    border-radius: 6px;
    padding: 5px 10px;
}}
QPushButton:hover {{
    background-color: {p["btn_hover"]};
}}
QPushButton#primaryBtn {{
    background-color: {p["primary_bg"]};
    border-color: {p["primary_bg"]};
    color: {p["primary_text"]};
    font-weight: bold;
}}
QPushButton#primaryBtn:hover {{
    background-color: {p["primary_hover"]};
}}
QPushButton#chipBtn {{
    background-color: {p["chip_bg"]};
    border: 1px solid {p["chip_border"]};
    border-radius: 12px;
    padding: 3px 10px;
    font-size: {fs_sm}px;
    color: {p["chip_text"]};
}}
QPushButton#chipBtn:hover {{
    background-color: {p["btn_hover"]};
}}
QPushButton#msgActionBtn {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 4px;
    padding: 2px 6px;
    font-size: {fs_xs}px;
    color: {p["subtext"]};
}}
QPushButton#msgActionBtn:hover {{
    background-color: {p["btn_hover"]};
    color: {p["text"]};
}}
QPushButton:checked {{
    background-color: {p["checked_bg"]};
    border-color: {p["checked_border"]};
    color: {p["primary_text"]};
}}
QScrollArea, QScrollArea#chatScroll {{
    background-color: {p["bg"]};
    border: none;
}}
QScrollArea > QWidget > QWidget, QWidget#chatContainer, QWidget#scrollContainer {{
    background-color: {p["bg"]};
}}
QFrame#userCard {{
    background-color: {p["user_card_bg"]};
    border: 1px solid {p["user_card_border"]};
    border-radius: 10px;
}}
QFrame#assistantCard {{
    background-color: {p["card_bg"]};
    border: 1px solid {p["card_border"]};
    border-radius: 10px;
}}
QFrame#hiddenCard {{
    background-color: {p["card_bg"]};
    border: 1px dashed {p["subtext"]};
    border-radius: 10px;
}}
QFrame#contextCard, QFrame#historyNormalCard {{
    background-color: {p["card_bg"]};
    border: 1px solid {p["card_border"]};
    border-radius: 8px;
}}
QFrame#historyHighlightCard {{
    background-color: {p["highlight_bg"]};
    border: 2px solid {p["highlight_border"]};
    border-radius: 8px;
}}
QTextEdit, QLineEdit, QSpinBox, QComboBox {{
    background-color: {p["input_bg"]};
    color: {p["text"]};
    border: 1px solid {p["input_border"]};
    border-radius: 6px;
    padding: 5px 6px;
    selection-background-color: {p["primary_bg"]};
    selection-color: {p["primary_text"]};
}}
QSpinBox {{
    padding: 0px {spin_btn_w + 2}px 0px 5px;
    min-height: {spin_h}px;
    max-height: {spin_h}px;
}}
QSpinBox QLineEdit {{
    padding: 0px;
    margin: 0px;
    border: none;
    background: transparent;
}}
QSpinBox::up-button {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: {spin_btn_w}px;
    height: {spin_btn_h}px;
    border-left: 1px solid {p["input_border"]};
    border-bottom: 1px solid {p["input_border"]};
    border-top-right-radius: 5px;
    background-color: {p["btn_bg"]};
}}
QSpinBox::up-button:hover {{
    background-color: {p["btn_hover"]};
}}
QSpinBox::down-button {{
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: {spin_btn_w}px;
    height: {spin_btn_h}px;
    border-left: 1px solid {p["input_border"]};
    border-bottom-right-radius: 5px;
    background-color: {p["btn_bg"]};
}}
QSpinBox::down-button:hover {{
    background-color: {p["btn_hover"]};
}}
QSpinBox::up-arrow {{
    image: url("{up_url}");
    width: {arrow_sz}px;
    height: {arrow_sz}px;
}}
QSpinBox::down-arrow {{
    image: url("{down_url}");
    width: {arrow_sz}px;
    height: {arrow_sz}px;
}}
QTextEdit:focus, QLineEdit:focus, QComboBox:focus {{
    border-color: {p["primary_bg"]};
}}
QTextEdit#contextPreview, QTextEdit#contextPreview:focus {{
    background-color: transparent;
    border: none;
    padding: 0px;
    color: {p["text"]};
}}
QComboBox QAbstractItemView {{
    background-color: {p["input_bg"]};
    color: {p["text"]};
    selection-background-color: {p["item_selected"]};
    selection-color: {p["text"]};
}}
QMenu {{
    background-color: {p["card_bg"]};
    color: {p["text"]};
    border: 1px solid {p["card_border"]};
    border-radius: 6px;
    padding: 4px;
}}
QMenu::item {{
    background-color: transparent;
    color: {p["text"]};
    padding: 6px 18px 6px 12px;
    border-radius: 4px;
}}
QMenu::item:selected {{
    background-color: {p["item_selected"]};
    color: {p["text"]};
}}
QMenu::item:disabled {{
    color: {p["subtext"]};
}}
QMenu::separator {{
    height: 1px;
    background: {p["card_border"]};
    margin: 4px 8px;
}}
QToolTip {{
    background-color: {p["card_bg"]};
    color: {p["text"]};
    border: 1px solid {p["card_border"]};
    border-radius: 4px;
    padding: 4px 6px;
}}
QCheckBox {{
    color: {p["text"]};
    spacing: 6px;
}}
QLabel {{
    color: {p["text"]};
    background-color: transparent;
}}
"""

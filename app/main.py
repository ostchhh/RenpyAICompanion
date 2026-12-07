import ctypes
import sys
from PySide6.QtWidgets import QApplication

from i18n import tr
from main_window import MainWindow, create_app_icon
from storage import load_config


def main() -> int:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("RenpyAICompanion.App.Desktop")
        except Exception:
            pass
    app = QApplication(sys.argv)
    cfg = load_config()
    lang = str(cfg.get("ui_language", "zh"))
    app.setApplicationName(tr(lang if lang in ("zh", "en") else "zh", "app_title"))
    app.setWindowIcon(create_app_icon(cfg))
    win = MainWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

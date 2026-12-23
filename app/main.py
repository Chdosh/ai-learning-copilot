from __future__ import annotations

import os
import sys


def _configure_windows_qt() -> None:
    """在 Windows 高分屏上启用无锯齿 FreeType 字体引擎与精确 DPI 缩放。"""
    if sys.platform == "win32" and not os.environ.get("QT_QPA_PLATFORM"):
        os.environ["QT_QPA_PLATFORM"] = "windows:fontengine=freetype"


def main() -> int:
    if len(sys.argv) >= 2 and sys.argv[1] == "--screenshot-worker":
        from app.services.screenshot_worker import main as screenshot_worker_main

        return screenshot_worker_main(sys.argv[2:])

    _configure_windows_qt()

    from PySide6.QtCore import QLockFile, Qt, QTimer
    from PySide6.QtWidgets import QApplication, QMessageBox

    from app.paths import DATA_DIR, ensure_app_dirs
    from app.ui.main_window import MainWindow

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    ensure_app_dirs()
    lock = QLockFile(str(DATA_DIR / "app.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        QMessageBox.warning(None, "AI Learning Copilot", "程序已在运行，不能重复启动。")
        return 1

    app = QApplication(sys.argv)
    app.setApplicationName("AI Learning Copilot")
    app.setQuitOnLastWindowClosed(False)

    window = MainWindow()
    window.show()
    # 首次启动检查只在真实入口触发，避免测试实例化窗口时弹出模态框
    QTimer.singleShot(600, window.show_startup_diagnostics)
    try:
        return app.exec()
    finally:
        lock.unlock()


if __name__ == "__main__":
    raise SystemExit(main())

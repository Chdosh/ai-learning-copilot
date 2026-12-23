from __future__ import annotations

from PySide6.QtWidgets import QApplication, QMessageBox

import app.ui.main_window as main_window_module
from app.services.history_store import HistoryStore

# 模块导入时保存真实实现：_build_window 会把类属性替换成空实现
_REAL_START_HOTKEY = main_window_module.MainWindow._start_hotkey


class _RecordingMessageBox(QMessageBox):
    """记录弹窗，并允许测试指定被点击的按钮。"""

    records: list["_RecordingMessageBox"] = []
    clicked_label: str | None = None

    def exec(self) -> int:  # noqa: D102 - 仅用于测试
        _RecordingMessageBox.records.append(self)
        if self.clicked_label is not None:
            for button in self.buttons():
                if button.text() == self.clicked_label:
                    self._clicked = button
        return 0

    def clickedButton(self):  # noqa: D102 - 仅用于测试
        return getattr(self, "_clicked", None)


def _build_window(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    store = HistoryStore(tmp_path / "app.db")

    monkeypatch.setattr(main_window_module, "HistoryStore", lambda: store)
    monkeypatch.setattr(main_window_module, "ensure_app_dirs", lambda: None)
    monkeypatch.setattr(main_window_module.MainWindow, "_build_tray", lambda self: None)
    monkeypatch.setattr(main_window_module.MainWindow, "_start_hotkey", lambda self: None)
    monkeypatch.setattr(main_window_module.MainWindow, "_run_capture", lambda self: None)
    monkeypatch.setattr(main_window_module, "QMessageBox", _RecordingMessageBox)
    _RecordingMessageBox.records.clear()
    _RecordingMessageBox.clicked_label = None

    return app, main_window_module.MainWindow()


def _mac(monkeypatch, *, accessibility: bool, screen_recording: bool) -> list[str]:
    opened: list[str] = []
    monkeypatch.setattr(main_window_module, "is_macos", lambda: True)
    monkeypatch.setattr(
        main_window_module, "accessibility_granted", lambda: accessibility
    )
    monkeypatch.setattr(
        main_window_module, "screen_recording_granted", lambda: screen_recording
    )
    monkeypatch.setattr(
        main_window_module, "open_privacy_settings", lambda kind: opened.append(kind)
    )
    return opened


def test_capture_is_blocked_without_screen_recording(tmp_path, monkeypatch) -> None:
    app, window = _build_window(tmp_path, monkeypatch)
    opened = _mac(monkeypatch, accessibility=True, screen_recording=False)

    window.start_capture()

    assert window._capturing is False
    assert len(_RecordingMessageBox.records) == 1
    assert "屏幕录制" in _RecordingMessageBox.records[0].text()
    assert opened == []
    window.close()
    app.processEvents()


def test_capture_can_open_privacy_settings(tmp_path, monkeypatch) -> None:
    app, window = _build_window(tmp_path, monkeypatch)
    opened = _mac(monkeypatch, accessibility=True, screen_recording=False)
    _RecordingMessageBox.clicked_label = "打开系统设置"

    window.start_capture()

    assert opened == ["screen_recording"]
    assert window._capturing is False
    window.close()
    app.processEvents()


def test_capture_proceeds_when_granted(tmp_path, monkeypatch) -> None:
    app, window = _build_window(tmp_path, monkeypatch)
    _mac(monkeypatch, accessibility=True, screen_recording=True)

    window.start_capture()

    assert window._capturing is True
    assert _RecordingMessageBox.records == []
    window.close()
    app.processEvents()


def test_hotkey_is_not_started_without_accessibility(tmp_path, monkeypatch) -> None:
    app, window = _build_window(tmp_path, monkeypatch)
    _mac(monkeypatch, accessibility=False, screen_recording=True)

    _REAL_START_HOTKEY(window)

    assert window.hotkey_manager is not None
    assert window.hotkey_manager._listener is None
    assert "辅助功能" in window._hotkey_error
    window.close()
    app.processEvents()


def test_permission_items_are_added_to_diagnostics(tmp_path, monkeypatch) -> None:
    app, window = _build_window(tmp_path, monkeypatch)
    _mac(monkeypatch, accessibility=False, screen_recording=True)

    keys = [item.key for item in window._current_diagnostics()]

    assert "accessibility" in keys
    assert "screen_recording" in keys
    window.close()
    app.processEvents()


def test_no_permission_items_off_macos(tmp_path, monkeypatch) -> None:
    app, window = _build_window(tmp_path, monkeypatch)
    monkeypatch.setattr(main_window_module, "is_macos", lambda: False)

    assert window._permission_diagnostics() == []
    window.close()
    app.processEvents()

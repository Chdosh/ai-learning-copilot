from __future__ import annotations

from PySide6.QtWidgets import QApplication, QMessageBox

import app.ui.main_window as main_window_module
from app.services.history_store import HistoryStore


class _RecordingMessageBox(QMessageBox):
    """记录弹窗内容但不阻塞测试。"""

    records: list["_RecordingMessageBox"] = []

    def exec(self) -> int:  # noqa: D102 - 仅用于测试
        _RecordingMessageBox.records.append(self)
        return 0


def _build_window(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    store = HistoryStore(tmp_path / "app.db")

    monkeypatch.setattr(main_window_module, "HistoryStore", lambda: store)
    monkeypatch.setattr(main_window_module, "ensure_app_dirs", lambda: None)
    monkeypatch.setattr(main_window_module.MainWindow, "_build_tray", lambda self: None)
    monkeypatch.setattr(main_window_module.MainWindow, "_start_hotkey", lambda self: None)
    monkeypatch.setattr(main_window_module, "QMessageBox", _RecordingMessageBox)
    # 权限项依赖运行机器的真实授权状态，这里固定为非 macOS 以保持断言稳定；
    # macOS 权限流程由 tests/test_mac_permission_flow.py 覆盖
    monkeypatch.setattr(main_window_module, "is_macos", lambda: False)
    _RecordingMessageBox.records.clear()

    return app, main_window_module.MainWindow()


def test_startup_check_is_silent_when_configured(tmp_path, monkeypatch) -> None:
    app, window = _build_window(tmp_path, monkeypatch)
    window.settings.api_key = "sk-test"

    window.show_startup_diagnostics()

    assert _RecordingMessageBox.records == []
    window.close()
    app.processEvents()


def test_startup_check_reports_missing_api_key(tmp_path, monkeypatch) -> None:
    app, window = _build_window(tmp_path, monkeypatch)
    window.settings.api_key = ""

    window.show_startup_diagnostics()

    assert len(_RecordingMessageBox.records) == 1
    box = _RecordingMessageBox.records[0]
    assert "API Key" in box.informativeText()
    assert "去设置" in [button.text() for button in box.buttons()]
    window.close()
    app.processEvents()


def test_manual_diagnostics_reports_pending_items(tmp_path, monkeypatch) -> None:
    app, window = _build_window(tmp_path, monkeypatch)
    window.api_key_input.setText("")

    window._run_diagnostics()

    assert len(_RecordingMessageBox.records) == 1
    box = _RecordingMessageBox.records[0]
    assert "待处理" in box.informativeText()
    assert "API Key" in box.informativeText()
    window.close()
    app.processEvents()


def test_manual_diagnostics_passes_with_complete_inputs(tmp_path, monkeypatch) -> None:
    app, window = _build_window(tmp_path, monkeypatch)
    window.api_key_input.setText("sk-test")
    window.base_url_input.setText("https://api.deepseek.com/v1")
    window.model_input.setText("deepseek-v4-flash")

    window._run_diagnostics()

    assert len(_RecordingMessageBox.records) == 1
    box = _RecordingMessageBox.records[0]
    assert "全部通过" in box.text()
    assert "测试连接" in box.informativeText()
    window.close()
    app.processEvents()



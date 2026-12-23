from __future__ import annotations

from PySide6.QtCore import QObject, Signal


class HotkeyManager(QObject):
    hotkey_pressed = Signal()
    clipboard_hotkey_pressed = Signal()
    failed = Signal(str)

    def __init__(self, hotkey: str, clipboard_hotkey: str = "") -> None:
        super().__init__()
        self.hotkey = (hotkey or "").strip()
        self.clipboard_hotkey = (clipboard_hotkey or "").strip()
        self._listener = None

    def start(self) -> None:
        try:
            from pynput import keyboard
        except ImportError:
            self.failed.emit("未安装 pynput，全局快捷键不可用。")
            return

        bindings: dict[str, object] = {}
        if self.hotkey:
            bindings[self.hotkey] = self.hotkey_pressed.emit
        if self.clipboard_hotkey and self.clipboard_hotkey != self.hotkey:
            bindings[self.clipboard_hotkey] = self.clipboard_hotkey_pressed.emit
        if not bindings:
            return

        try:
            self._listener = keyboard.GlobalHotKeys(bindings)
            self._listener.start()
        except Exception as exc:
            # 若次级剪贴板快捷键格式异常，回退到只注册主截图快捷键，不让主功能失效
            if len(bindings) > 1 and self.hotkey:
                try:
                    self._listener = keyboard.GlobalHotKeys(
                        {self.hotkey: self.hotkey_pressed.emit}
                    )
                    self._listener.start()
                    self.failed.emit(f"剪贴板快捷键注册失败（已保留截图快捷键）: {exc}")
                    return
                except Exception:
                    pass
            self._listener = None
            self.failed.emit(f"全局快捷键启动失败: {exc}")

    def stop(self) -> None:
        if self._listener is not None:
            self._listener.stop()
            self._listener = None

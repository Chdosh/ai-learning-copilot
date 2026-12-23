"""macOS 权限检测与引导。

只使用 preflight 类 API：检测本身不会触发系统授权弹窗。
非 macOS 平台所有检测函数返回 None，调用方应视为“不适用”。
"""

from __future__ import annotations

import ctypes
import subprocess
import sys


_CORE_GRAPHICS = "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"
_APPLICATION_SERVICES = (
    "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices"
)

ACCESSIBILITY = "accessibility"
SCREEN_RECORDING = "screen_recording"

_SETTINGS_URLS = {
    ACCESSIBILITY: (
        "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"
    ),
    SCREEN_RECORDING: (
        "x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture"
    ),
}


def is_macos() -> bool:
    return sys.platform == "darwin"


def screen_recording_granted() -> bool | None:
    """是否已授予屏幕录制权限；无法判断时返回 None。"""
    if not is_macos():
        return None
    try:
        library = ctypes.CDLL(_CORE_GRAPHICS)
        library.CGPreflightScreenCaptureAccess.restype = ctypes.c_bool
        return bool(library.CGPreflightScreenCaptureAccess())
    except Exception:
        return None


def accessibility_granted() -> bool | None:
    """是否已授予辅助功能权限；无法判断时返回 None。"""
    if not is_macos():
        return None
    try:
        library = ctypes.CDLL(_APPLICATION_SERVICES)
        library.AXIsProcessTrusted.restype = ctypes.c_bool
        return bool(library.AXIsProcessTrusted())
    except Exception:
        return None


def open_privacy_settings(kind: str) -> bool:
    """打开对应的系统隐私设置面板；成功返回 True。"""
    url = _SETTINGS_URLS.get(kind)
    if url is None or not is_macos():
        return False
    try:
        subprocess.Popen(["open", url])
    except OSError:
        return False
    return True

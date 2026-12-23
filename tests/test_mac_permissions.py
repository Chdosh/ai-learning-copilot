from __future__ import annotations

import sys

from app.services import mac_permissions
from app.services.diagnostics import permission_items


def test_checks_return_none_off_macos(monkeypatch) -> None:
    monkeypatch.setattr(sys, "platform", "win32")

    assert mac_permissions.screen_recording_granted() is None
    assert mac_permissions.accessibility_granted() is None
    assert mac_permissions.open_privacy_settings(mac_permissions.SCREEN_RECORDING) is False


def test_open_privacy_settings_uses_open_command(monkeypatch) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    commands: list[list[str]] = []
    monkeypatch.setattr(
        mac_permissions.subprocess, "Popen", lambda args: commands.append(args)
    )

    assert mac_permissions.open_privacy_settings(mac_permissions.ACCESSIBILITY) is True
    assert commands == [
        [
            "open",
            "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility",
        ]
    ]


def test_open_privacy_settings_handles_oserror(monkeypatch) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")

    def _boom(_args):
        raise OSError("no open")

    monkeypatch.setattr(mac_permissions.subprocess, "Popen", _boom)

    assert mac_permissions.open_privacy_settings(mac_permissions.SCREEN_RECORDING) is False


def test_permission_items_when_denied() -> None:
    items = permission_items(False, False)

    assert [item.ok for item in items] == [False, False]
    assert "屏幕录制" in items[1].action
    assert "重启" in items[1].action


def test_permission_items_when_detection_fails() -> None:
    items = permission_items(None, True)

    assert items[0].ok is False
    assert "无法检测" in items[0].detail
    assert items[1].ok is True



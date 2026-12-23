from __future__ import annotations

from types import SimpleNamespace

from app.services.diagnostics import (
    check_ai_settings,
    check_ocr,
    format_report,
    pending_items,
    run_diagnostics,
)
from app.services.settings import AppSettings


def _ok_settings() -> AppSettings:
    return AppSettings(
        api_key="sk-test",
        base_url="https://api.deepseek.com/v1",
        model="deepseek-v4-flash",
    )


def test_complete_settings_have_no_pending_items() -> None:
    items = check_ai_settings(_ok_settings())

    assert [item.key for item in items] == ["api_key", "base_url", "model"]
    assert pending_items(items) == []


def test_missing_api_key_is_pending_with_action() -> None:
    items = check_ai_settings(AppSettings(api_key="  ", model="m"))
    api_key = next(item for item in items if item.key == "api_key")

    assert api_key.ok is False
    assert "AI 配置" in api_key.action


def test_base_url_without_scheme_is_pending() -> None:
    items = check_ai_settings(
        AppSettings(api_key="k", base_url="api.deepseek.com/v1", model="m")
    )
    base_url = next(item for item in items if item.key == "base_url")

    assert base_url.ok is False
    assert "http" in base_url.action


def test_ocr_status_is_reflected() -> None:
    ok_item = check_ocr(SimpleNamespace(ok=True, message="RapidOCR 可用"))
    failed_item = check_ocr(SimpleNamespace(ok=False, message="未安装 RapidOCR"))
    unknown_item = check_ocr(None)

    assert ok_item.ok is True and ok_item.action == ""
    assert failed_item.ok is False and "rapidocr" in failed_item.action
    assert unknown_item.ok is False


def test_run_diagnostics_covers_all_keys() -> None:
    items = run_diagnostics(
        AppSettings(api_key="", model=""),
        ocr_status=SimpleNamespace(ok=True, message="可用"),
        hotkey_error="启动失败",
    )

    assert [item.key for item in items] == [
        "api_key",
        "base_url",
        "model",
        "ocr",
        "hotkey",
    ]
    assert [item.key for item in pending_items(items)] == [
        "api_key",
        "model",
        "hotkey",
    ]


def test_format_report_marks_pending_items() -> None:
    report = format_report(run_diagnostics(AppSettings(api_key="", model="m")))

    assert "[待处理] API Key" in report
    assert "[通过] 模型名称" in report
    assert "建议：" in report

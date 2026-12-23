"""启动与手动配置诊断。

只做本地检查：配置是否完整、OCR 与全局快捷键是否可用。
不发起网络请求——接口连通性由设置页的“测试连接”负责，避免诊断阻塞界面。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Protocol

from app.services.settings import AppSettings


class OCRStatusLike(Protocol):
    ok: bool
    message: str


@dataclass(frozen=True, slots=True)
class DiagnosticItem:
    key: str
    title: str
    ok: bool
    detail: str
    action: str = ""


def check_ai_settings(settings: AppSettings) -> list[DiagnosticItem]:
    items: list[DiagnosticItem] = []

    api_key = (settings.api_key or "").strip()
    items.append(
        DiagnosticItem(
            key="api_key",
            title="API Key",
            ok=bool(api_key),
            detail="已配置。" if api_key else "未填写，截图后无法请求 AI 解释。",
            action=""
            if api_key
            else "在“设置 → AI 配置”填写 API Key（本地模型可填任意非空值）。",
        )
    )

    base_url = (settings.base_url or "").strip()
    if not base_url:
        items.append(
            DiagnosticItem(
                key="base_url",
                title="Base URL",
                ok=False,
                detail="未填写。",
                action="填写兼容 OpenAI 的接口地址，通常以 /v1 结尾。",
            )
        )
    elif not base_url.startswith(("http://", "https://")):
        items.append(
            DiagnosticItem(
                key="base_url",
                title="Base URL",
                ok=False,
                detail=f"需要以 http:// 或 https:// 开头，当前为 {base_url}。",
                action="改成完整地址，例如 https://api.deepseek.com/v1。",
            )
        )
    else:
        detail = base_url
        if not base_url.rstrip("/").endswith("/v1"):
            detail = f"{base_url}（多数 OpenAI 兼容服务需要以 /v1 结尾）"
        items.append(
            DiagnosticItem(key="base_url", title="Base URL", ok=True, detail=detail)
        )

    model = (settings.model or "").strip()
    items.append(
        DiagnosticItem(
            key="model",
            title="模型名称",
            ok=bool(model),
            detail="已配置。" if model else "未填写。",
            action="" if model else "填写服务商当前支持的模型名。",
        )
    )

    return items


def check_ocr(status: OCRStatusLike | None) -> DiagnosticItem:
    if status is None:
        return DiagnosticItem(
            key="ocr",
            title="OCR",
            ok=False,
            detail="尚未获取 OCR 状态。",
            action="打开“设置 → OCR 配置”查看状态。",
        )
    ok = bool(status.ok)
    return DiagnosticItem(
        key="ocr",
        title="OCR",
        ok=ok,
        detail=str(status.message),
        action="" if ok else "确认已安装 rapidocr-onnxruntime，并查看“设置 → OCR 配置”。",
    )


def check_hotkey(error: str) -> DiagnosticItem:
    message = (error or "").strip()
    if message:
        return DiagnosticItem(
            key="hotkey",
            title="全局快捷键",
            ok=False,
            detail=message,
            action="在“设置 → 快捷键”更换组合，或改用主界面的“按下截图”。",
        )
    return DiagnosticItem(
        key="hotkey", title="全局快捷键", ok=True, detail="已注册。"
    )


def run_diagnostics(
    settings: AppSettings,
    ocr_status: OCRStatusLike | None = None,
    hotkey_error: str = "",
) -> list[DiagnosticItem]:
    items = check_ai_settings(settings)
    items.append(check_ocr(ocr_status))
    items.append(check_hotkey(hotkey_error))
    return items


def permission_items(
    accessibility: bool | None,
    screen_recording: bool | None,
) -> list[DiagnosticItem]:
    """macOS 权限检查项；调用方只在 macOS 上调用。"""
    specs = (
        (
            "accessibility",
            "辅助功能权限",
            accessibility,
            "全局快捷键依赖“辅助功能”授权，未授权时快捷键不会有任何反应。",
        ),
        (
            "screen_recording",
            "屏幕录制权限",
            screen_recording,
            "截图依赖“屏幕录制”授权，未授权时只能截到桌面壁纸，OCR 识别不到文字。",
        ),
    )

    items: list[DiagnosticItem] = []
    for key, title, granted, hint in specs:
        if granted is None:
            items.append(
                DiagnosticItem(key, title, False, "无法检测权限状态。", hint)
            )
        elif granted:
            items.append(DiagnosticItem(key, title, True, "已授权。"))
        else:
            items.append(
                DiagnosticItem(
                    key,
                    title,
                    False,
                    "未授权。",
                    hint + "在“系统设置 → 隐私与安全性”中开启，授权后需要重启应用。",
                )
            )
    return items


def pending_items(items: Iterable[DiagnosticItem]) -> list[DiagnosticItem]:
    return [item for item in items if not item.ok]


def format_report(items: Iterable[DiagnosticItem]) -> str:
    lines: list[str] = []
    for item in items:
        mark = "通过" if item.ok else "待处理"
        lines.append(f"[{mark}] {item.title}：{item.detail}")
        if item.action:
            lines.append(f"    建议：{item.action}")
    return "\n".join(lines)

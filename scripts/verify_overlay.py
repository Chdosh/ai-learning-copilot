"""测量选区遮罩在当前系统上的真实几何，验证坐标映射。

用法（需要图形会话，macOS 上无需授予屏幕录制权限）：

    python scripts/verify_overlay.py

输出 JSON：mss 虚拟桌面、遮罩画布的实测原点与尺寸、Quartz 窗口帧（若装了 pyobjc），
以及同一选区在“旧算法”和“实测原点算法”下的换算结果。
如果旧算法与实测原点算法结果不一致，说明遮罩没有铺满虚拟桌面。
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.screenshot_worker import (  # noqa: E402
    _canvas_origin,
    _create_overlay,
    _selection_to_physical,
)


def _quartz_window_frames(pid: int) -> list[dict]:
    try:
        from Quartz import (  # type: ignore
            CGWindowListCopyWindowInfo,
            kCGNullWindowID,
            kCGWindowListOptionOnScreenOnly,
        )
    except Exception:
        return []

    frames = []
    for info in CGWindowListCopyWindowInfo(
        kCGWindowListOptionOnScreenOnly, kCGNullWindowID
    ):
        if info.get("kCGWindowOwnerPID") == pid:
            frames.append(
                {
                    "bounds": dict(info.get("kCGWindowBounds") or {}),
                    "layer": info.get("kCGWindowLayer"),
                }
            )
    return frames


def main() -> int:
    import mss

    with mss.MSS() as screen_capture:
        bounds = {
            key: int(value)
            for key, value in screen_capture.monitors[0].items()
            if key in {"left", "top", "width", "height"}
        }

    root, canvas = _create_overlay(bounds)
    try:
        root.update_idletasks()
        root.update()
        time.sleep(0.4)
        root.update()

        canvas_size = (canvas.winfo_width(), canvas.winfo_height())
        origin = _canvas_origin(canvas)
        sample = (0, 0, canvas_size[0], canvas_size[1])

        report = {
            "platform": sys.platform,
            "mss_bounds": bounds,
            "requested_geometry": (
                bounds["width"],
                bounds["height"],
                bounds["left"],
                bounds["top"],
            ),
            "canvas_size": canvas_size,
            "canvas_origin": origin,
            "toplevel_origin": (root.winfo_rootx(), root.winfo_rooty()),
            "screen": (root.winfo_screenwidth(), root.winfo_screenheight()),
            "quartz_windows": _quartz_window_frames(__import__("os").getpid()),
            "sample_selection": sample,
            "legacy_region": _selection_to_physical(
                (sample[0], sample[1]), (sample[2], sample[3]), canvas_size, bounds
            ),
            "measured_region": _selection_to_physical(
                (sample[0], sample[1]),
                (sample[2], sample[3]),
                canvas_size,
                bounds,
                origin=origin,
            ),
        }
    finally:
        root.destroy()

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

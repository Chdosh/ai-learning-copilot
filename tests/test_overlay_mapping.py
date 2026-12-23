from __future__ import annotations

from app.services.screenshot_worker import _selection_to_physical


# 本机实测：macOS 把 1280x832 的遮罩压成画布 (5,57) 起、1280x775
BOUNDS = {"left": 0, "top": 0, "width": 1280, "height": 832}
CANVAS = (1280, 775)
ORIGIN = (5, 57)


def test_measured_origin_offsets_the_region() -> None:
    region = _selection_to_physical(
        (0, 0), (100, 50), CANVAS, BOUNDS, origin=ORIGIN
    )

    assert region == (5, 57, 100, 50)


def test_measured_origin_does_not_stretch_the_region() -> None:
    region = _selection_to_physical(
        (200, 100), (400, 300), CANVAS, BOUNDS, origin=ORIGIN
    )

    assert region == (205, 157, 200, 200)


def test_region_is_clamped_to_virtual_desktop() -> None:
    region = _selection_to_physical(
        (1200, 700), (1400, 900), CANVAS, BOUNDS, origin=ORIGIN
    )

    assert region == (1205, 757, 75, 75)



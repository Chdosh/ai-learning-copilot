"""统计图表组件测试：纯函数映射（热力图档位 / 分类归并 / 连续学习天数）。"""
from __future__ import annotations

from datetime import date, timedelta

from app.ui.statistics_widgets import bucket_categories, heat_level, learning_streak


def test_heat_level_mapping():
    assert heat_level(0, 10) == 0
    assert heat_level(5, 0) == 0  # 无数据时全为空格子
    assert heat_level(1, 8) == 1
    assert heat_level(8, 8) == 4
    assert heat_level(4, 8) == 2
    # 超出最大值也封顶在第 4 档
    assert heat_level(99, 8) == 4


def test_bucket_categories_merges_tail():
    small = {"报错": 3, "Python": 2}
    assert bucket_categories(small) == [("报错", 3), ("Python", 2)]

    many = {f"分类{i}": 10 - i for i in range(9)}
    merged = bucket_categories(many)
    assert len(merged) == 6
    assert merged[-1][0] == "其他"
    assert merged[-1][1] == sum(10 - i for i in range(5, 9))
    # 除"其他"外保持降序
    head = [v for _, v in merged[:-1]]
    assert head == sorted(head, reverse=True)


def test_bucket_categories_zero_values_dropped():
    assert bucket_categories({"报错": 0, "Python": 2}) == [("Python", 2)]


def test_learning_streak_counts_backwards():
    today = date.today()
    daily = {
        (today - timedelta(days=0)).isoformat(): 1,
        (today - timedelta(days=1)).isoformat(): 2,
        (today - timedelta(days=2)).isoformat(): 3,
        # days 3/4 空档
        (today - timedelta(days=5)).isoformat(): 1,
    }
    assert learning_streak(daily) == 3


def test_learning_streak_today_gap_does_not_break():
    yesterday = date.today() - timedelta(days=1)
    daily = {yesterday.isoformat(): 1}
    assert learning_streak(daily) == 1
    assert learning_streak({}) == 0



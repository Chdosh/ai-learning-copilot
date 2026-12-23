"""FlClash 公共组件、体验闭环（结果窗收藏/冲突切换、剪贴板直输、复习出处、成长统计）测试。"""
from __future__ import annotations

import os
from datetime import date, timedelta

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QPushButton

import app.ui.main_window as main_window_module
from app.services.history_store import HistoryStore
from app.services.knowledge_base import KnowledgeBase, KnowledgeIngest
from app.services.settings import DEFAULT_CLIPBOARD_HOTKEY, AppSettings, SettingsService
from app.ui.learning_page import LearningPage
from app.ui.result_window import ResultWindow
from app.ui.review import ReviewDialog
from app.ui.statistics_widgets import ActivitySparkline, recent_daily_series
from app.ui.theme import NavButton, ToggleSwitch


def _build_main_window(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    store = HistoryStore(tmp_path / "app.db")
    monkeypatch.setattr(main_window_module, "HistoryStore", lambda: store)
    monkeypatch.setattr(main_window_module, "ensure_app_dirs", lambda: None)
    monkeypatch.setattr(main_window_module.MainWindow, "_build_tray", lambda self: None)
    monkeypatch.setattr(main_window_module.MainWindow, "_start_hotkey", lambda self: None)
    monkeypatch.setattr(main_window_module, "is_macos", lambda: False)
    return app, store, main_window_module.MainWindow()


def test_theme_widgets_smoke() -> None:
    app = QApplication.instance() or QApplication([])

    nav = NavButton("学习", icon_name="learning")
    nav.setChecked(True)
    assert nav.isChecked()

    switch = ToggleSwitch()
    assert not switch.isChecked()
    switch.setChecked(True)
    assert switch.isChecked()

    today = date(2026, 12, 23)
    series = recent_daily_series(
        {"2026-12-23": 4, "2026-12-21": 2},
        days=5,
        today=today,
    )
    assert len(series) == 5
    assert series[-1] == (today, 4)
    assert series[-3] == (today - timedelta(days=2), 2)
    assert series[0][1] == 0

    spark = ActivitySparkline(days=14)
    spark.set_data({"2026-12-23": 3})
    spark.resize(320, 86)
    spark.grab()

    for w in (nav, switch, spark):
        w.deleteLater()
    app.processEvents()


def test_result_window_favorite_chips_and_conflict_banner() -> None:
    app = QApplication.instance() or QApplication([])
    window = ResultWindow()
    fav_events: list[tuple[int, bool]] = []
    switch_events: list[tuple[str, str, int]] = []
    window.toggle_term_favorite.connect(lambda tid, fav: fav_events.append((tid, fav)))
    window.switch_direction_and_retry.connect(
        lambda d, s, cid: switch_events.append((d, s, cid))
    )

    window.set_result(
        {
            "capture_id": 42,
            "source_text": "SELECT * FROM users",
            "translation": "查询用户表",
            "explanation": "数据库查询语句。",
            "terms": [{"term": "SQL", "chinese_name": "查询语言", "beginner_explanation": "数据库语言", "examples": []}],
            "persisted_terms": [{"id": 7, "term": "SQL", "chinese_name": "查询语言", "favorite": False}],
            "direction_hint": {
                "detected_domain": "编程",
                "detected_scene": "技术文档",
                "current_domain": "生物",
                "conflict": True,
            },
        }
    )
    app.processEvents()

    assert not window.term_chips_bar.isHidden()
    assert not window.conflict_banner.isHidden()
    chip = window._term_chip_buttons[7]
    assert chip.text().startswith("☆")
    chip.click()
    assert fav_events == [(7, True)]
    assert chip.text().startswith("★")

    window.conflict_switch_button.click()
    assert switch_events == [("编程", "技术文档", 42)]
    assert window.conflict_banner.isHidden()

    # 折叠浮动条时，chips 和冲突条必须一并隐藏
    window.set_bar_mode(True)
    window.toggle_expanded()
    app.processEvents()
    assert window.term_chips_bar.isHidden()
    assert window.conflict_banner.isHidden()
    window.force_close()
    app.processEvents()


def test_review_dialog_emits_source_jump(tmp_path) -> None:
    app = QApplication.instance() or QApplication([])
    store = HistoryStore(tmp_path / "app.db")
    kb = KnowledgeBase(store)
    capture_id = store.save_capture(
        image_path="",
        source_text="Index speeds up lookup",
        translation="索引加速查询",
        explanation="数据库索引",
        domain="编程",
    )
    res = kb.ingest(
        KnowledgeIngest(
            capture_id=capture_id,
            terms=[{"term": "Index", "chinese_name": "索引", "beginner_explanation": "加速查询"}],
            domain="编程",
        )
    )
    kb.set_favorite(res.term_ids[0], favorite=True)

    dialog = ReviewDialog(kb)
    jumped: list[int] = []
    dialog.source_requested.connect(jumped.append)

    dialog._reveal()
    assert not dialog.source_button.isHidden()
    assert "Index speeds up lookup" in dialog.source_button.text()
    dialog.source_button.click()
    assert jumped == [capture_id]
    dialog.deleteLater()
    app.processEvents()


def test_learning_page_related_view_and_recommendation_actions(tmp_path) -> None:
    app = QApplication.instance() or QApplication([])
    store = HistoryStore(tmp_path / "app.db")
    service = SettingsService(store)
    kb = KnowledgeBase(store)
    capture_id = store.save_capture(
        image_path="",
        source_text="overfitting and regularization",
        translation="过拟合与正则化",
        explanation="",
        domain="AI概念",
    )
    kb.ingest(
        KnowledgeIngest(
            capture_id=capture_id,
            terms=[
                {"term": "overfitting", "chinese_name": "过拟合", "domain": "AI概念"},
                {"term": "regularization", "chinese_name": "正则化", "domain": "AI概念"},
            ],
            learning_tip="对比 L1 与 L2 正则化差异",
            domain="AI概念",
        )
    )

    page = LearningPage(store, service, kb)
    opened_terms: list[int] = []
    explain_prompts: list[str] = []
    page.term_selected.connect(opened_terms.append)
    page.explain_requested.connect(explain_prompts.append)
    page.show()
    page.refresh()
    app.processEvents()

    related_button = next(
        b for b in page.accumulation_list.findChildren(QPushButton) if b.property("related") is True
    )
    related_button.click()
    app.processEvents()

    view_buttons = [
        b for b in page.accumulation_list.findChildren(QPushButton) if b.text() == "查看"
    ]
    assert view_buttons
    view_buttons[0].click()
    assert len(opened_terms) == 1

    explain_buttons = [
        b for b in page.accumulation_list.findChildren(QPushButton) if b.text() == "解释"
    ]
    assert explain_buttons
    explain_buttons[0].click()
    assert explain_prompts and "L1" in explain_prompts[0]

    page.deleteLater()
    app.processEvents()


def test_statistics_growth_metrics_and_main_window_usability(tmp_path, monkeypatch) -> None:
    app, store, window = _build_main_window(tmp_path, monkeypatch)
    kb = window.knowledge_base
    capture_id = store.save_capture(
        image_path="",
        source_text="Gradient descent minimizes loss",
        translation="梯度下降最小化损失",
        explanation="优化算法",
        category="AI概念",
        domain="AI概念",
    )
    res = kb.ingest(
        KnowledgeIngest(
            capture_id=capture_id,
            terms=[{"term": "Gradient", "chinese_name": "梯度", "beginner_explanation": "方向导数"}],
            learning_tip="进一步了解学习率衰减",
            domain="AI概念",
        )
    )
    term_id = res.term_ids[0]
    window._on_result_toggle_term_favorite(term_id, True)
    assert kb.get_term(term_id).favorite is True

    kb.review(term_id, grade=2)
    kb.review(term_id, grade=0)
    kb.set_tip_status(res.tip_id, "done")

    stats = store.get_statistics()
    assert stats["total_reviews"] == 2
    assert stats["remembered_reviews"] == 1
    assert stats["review_retention_rate"] == 50
    assert stats["done_tips"] == 1
    assert stats["pending_tips"] == 0

    window.refresh_stats()
    assert window._kpi_value_labels["reviews"].text() == "2"
    assert "50%" in window._kpi_sub_labels["reviews"].text()
    assert window._kpi_value_labels["tips"].text() == "1"

    # AI 一键预设填充
    window._apply_ai_preset("Ollama", "http://localhost:11434/v1", "qwen3", "ollama")
    assert window.base_url_input.text() == "http://localhost:11434/v1"
    assert window.model_input.text() == "qwen3"

    # 剪贴板快捷键默认值
    assert window.clipboard_hotkey_input.text() == DEFAULT_CLIPBOARD_HOTKEY
    assert AppSettings.from_mapping({}).clipboard_hotkey == DEFAULT_CLIPBOARD_HOTKEY

    # open_term 跳转定位
    window.open_term(term_id)
    assert window.pages.currentIndex() == 2
    assert window.term_name_label.text() == "Gradient"

    # 剪贴板为空时优雅提示，不报错
    QApplication.clipboard().setText("")
    window.explain_clipboard()
    assert "剪贴板" in window.status_label.text()

    # 真实离屏绘制 smoke：确保所有页面（含自定义 Delegate / QPainter）绘制无异常
    for page_index in range(window.pages.count()):
        window._switch_page(page_index)
        app.processEvents()
        assert not window.grab().isNull()

    window.close()
    app.processEvents()

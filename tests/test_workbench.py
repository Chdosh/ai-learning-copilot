from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import app.ui.main_window as main_window_module
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from app.services.history_store import HistoryStore
from app.services.knowledge_base import KnowledgeBase, KnowledgeIngest
from app.services.settings import SettingsService
from app.ui.overview import OverviewPage
from app.ui.workbench import WorkbenchPage


def _seed_store(store: HistoryStore) -> int:
    capture_id = store.save_capture(
        image_path="",
        source_text="Token limit exceeded",
        translation="超过 Token 限制",
        explanation="输入内容太长，需要缩短。",
        tags=["AI", "报错"],
        category="报错",
    )
    conv_id = store.create_conversation(capture_id, title="Token limit exceeded")
    store.add_message(conv_id, "user", "Token limit exceeded", mode="capture")
    store.add_message(
        conv_id,
        "assistant",
        '{"translation":"超过 Token 限制","explanation":"输入内容太长。","terms":[],"tags":["AI"]}',
        mode="default",
    )
    store.add_message(conv_id, "user", "怎么解决？", mode="custom")
    store.add_message(
        conv_id,
        "assistant",
        '{"translation":"","explanation":"把长内容拆成几段。","terms":[],"tags":[]}',
        mode="custom",
    )
    store._ingest_terms([{"term": "Token", "chinese_name": "文本单位", "beginner_explanation": "计量单位", "examples": []}])
    return capture_id


# ---------------------------------------------------------------------------
# 概览页（不变）
# ---------------------------------------------------------------------------


def test_overview_selects_and_renders_conversation(tmp_path) -> None:
    app = QApplication.instance() or QApplication([])
    store = HistoryStore(tmp_path / "app.db")
    capture_id = _seed_store(store)
    settings_service = SettingsService(store)

    overview = OverviewPage(store, settings_service)
    overview.refresh_sessions()
    assert overview.session_list.count() == 1

    overview.select_capture(capture_id)
    text = overview.message_browser.toPlainText()
    assert "Token limit exceeded" in text
    assert "怎么解决？" in text
    assert "把长内容拆成几段。" in text
    assert overview.header_meta.text() != ""
    assert overview.actions_menu_button.isEnabled()
    overview.deleteLater()
    app.processEvents()


# ---------------------------------------------------------------------------
# 工作台（精简版契约）：单一职责 = 学习方向
# ---------------------------------------------------------------------------


def test_workbench_apply_is_temporary_and_save_creates_record(tmp_path) -> None:
    app = QApplication.instance() or QApplication([])
    store = HistoryStore(tmp_path / "app.db")
    service = SettingsService(store)
    workbench = WorkbenchPage(store, service)

    assert service.load().current_context_id is None
    assert workbench.domain_combo.isEditable()  # 领域可自由输入（操作范围拓宽）
    assert workbench.scene_combo.isEditable()

    changed: list = []
    workbench.context_changed.connect(changed.append)

    workbench.domain_combo.setCurrentText("生物")
    workbench.scene_combo.setCurrentText("学术论文")
    workbench.apply_direction_button.click()

    # 应用 = 临时生效，不落库
    assert service.load().current_context_id is None
    assert service.get_quick_context() == ("生物", "学术论文")
    assert [c for c in store.list_contexts() if not c.builtin] == []
    assert "生物 · 学术论文" in workbench.direction_status_label.text()
    assert changed == [None]

    # 保存 = 落库
    workbench.summary_input.setPlainText("CRISPR 基因编辑")
    workbench.instruction_input.setText("术语给中文对照")
    workbench.save_as_new_button.click()
    current = service.load().current_context_id
    assert current is not None
    context = store.get_context(current)
    assert context.domain == "生物"
    assert context.scene == "学术论文"
    assert context.summary == "CRISPR 基因编辑"
    assert context.instruction == "术语给中文对照"
    assert context.name == "生物 · 学术论文"
    assert changed[-1] == current

    # 保存后进入编辑态，再次点应用 = 保存修改，不重复建记录
    workbench.apply_direction_button.click()
    non_builtin = [c for c in store.list_contexts() if not c.builtin]
    assert len(non_builtin) == 1
    assert changed[-1] == current

    workbench.reset_direction_button.click()
    assert service.load().current_context_id is None
    assert changed[-1] is None
    workbench.deleteLater()
    app.processEvents()


def test_workbench_save_never_updates_unselected_record(tmp_path) -> None:
    app = QApplication.instance() or QApplication([])
    store = HistoryStore(tmp_path / "app.db")
    service = SettingsService(store)
    existing_id = store.save_context(
        name="生物 · 学术论文",
        domain="生物",
        scene="学术论文",
        summary="CRISPR 基因编辑",
    )

    workbench = WorkbenchPage(store, service)
    workbench.domain_combo.setCurrentText("生物")
    workbench.scene_combo.setCurrentText("技术文档")
    workbench.summary_input.setPlainText("串口协议手册")
    workbench.save_as_new_button.click()

    non_builtin = [c for c in store.list_contexts() if not c.builtin]
    assert len(non_builtin) == 2
    existing = store.get_context(existing_id)
    assert existing.scene == "学术论文"
    assert existing.summary == "CRISPR 基因编辑"
    assert service.load().current_context_id != existing_id
    workbench.deleteLater()
    app.processEvents()


def test_workbench_form_loads_current_context(tmp_path) -> None:
    app = QApplication.instance() or QApplication([])
    store = HistoryStore(tmp_path / "app.db")
    service = SettingsService(store)
    context_id = store.save_context(
        name="生物论文",
        domain="生物",
        scene="学术论文",
        summary="CRISPR 基因编辑",
        instruction="术语给中文对照",
    )
    service.set_current_context(context_id)

    workbench = WorkbenchPage(store, service)
    assert workbench.domain_combo.currentText() == "生物"
    assert workbench.scene_combo.currentText() == "学术论文"
    assert "CRISPR 基因编辑" in workbench.summary_input.toPlainText()
    assert "术语给中文对照" in workbench.instruction_input.text()
    assert "生物论文" in workbench.direction_status_label.text()
    assert "已保存" in workbench.direction_status_label.text()
    workbench.deleteLater()
    app.processEvents()


def test_workbench_edit_only_updates_selected_id(tmp_path) -> None:
    app = QApplication.instance() or QApplication([])
    store = HistoryStore(tmp_path / "app.db")
    service = SettingsService(store)
    a_id = store.save_context(
        name="生物 · 学术论文",
        domain="生物",
        scene="学术论文",
        summary="CRISPR 基因编辑",
    )
    b_id = store.save_context(name="编程", domain="编程", scene="通用", summary="Python")
    service.set_current_context(a_id)

    workbench = WorkbenchPage(store, service)
    workbench._edit_direction(b_id)
    assert workbench.apply_direction_button.text() == "保存修改并应用"
    assert not workbench.cancel_edit_button.isHidden()
    workbench.domain_combo.setCurrentText("医学")
    workbench.apply_direction_button.click()

    assert service.load().current_context_id == b_id
    b = store.get_context(b_id)
    assert b.domain == "医学"
    assert b.scene == "通用"
    assert b.name == "医学"
    a = store.get_context(a_id)
    assert a.domain == "生物"
    assert a.scene == "学术论文"
    assert a.summary == "CRISPR 基因编辑"
    workbench.deleteLater()
    app.processEvents()


def test_workbench_direction_list_rows_and_click_switches(tmp_path) -> None:
    app = QApplication.instance() or QApplication([])
    store = HistoryStore(tmp_path / "app.db")
    service = SettingsService(store)
    bio_id = store.save_context(name="生物论文", domain="生物", scene="学术论文")
    code_id = store.save_context(name="Python 文档", domain="编程", scene="技术文档")
    service.set_current_context(bio_id)

    workbench = WorkbenchPage(store, service)
    assert workbench.direction_list.count() == 2

    for index in range(workbench.direction_list.count()):
        item = workbench.direction_list.item(index)
        if item.data(Qt.ItemDataRole.UserRole) == code_id:
            workbench._on_direction_item_clicked(item)
    assert service.load().current_context_id == code_id
    assert workbench.direction_status_label.text() == "当前生效：Python 文档（已保存）"
    # 切换只改当前指向，不改任何记录的领域/场景
    assert store.get_context(bio_id).domain == "生物"
    assert store.get_context(code_id).domain == "编程"

    workbench._switch_to(None)
    assert service.load().current_context_id is None
    assert workbench.direction_status_label.text() == "当前生效：通用（临时）"
    workbench.deleteLater()
    app.processEvents()


def test_workbench_draft_does_not_affect_effective_direction(tmp_path) -> None:
    app = QApplication.instance() or QApplication([])
    store = HistoryStore(tmp_path / "app.db")
    service = SettingsService(store)
    workbench = WorkbenchPage(store, service)

    workbench.domain_combo.setCurrentText("生物")
    workbench.scene_combo.setCurrentText("学术论文")
    workbench.save_as_new_button.click()
    bio_id = service.load().current_context_id

    # 保存后处于编辑态：修改字段是草稿，不影响生效方向
    workbench.domain_combo.setCurrentText("医学")
    assert service.load().current_context_id == bio_id
    assert not workbench.draft_warning_label.isHidden()
    assert "生物 · 学术论文" in workbench.direction_status_label.text()
    assert "医学" not in workbench.direction_status_label.text()

    # 刷新不覆盖草稿
    workbench.refresh_directions()
    assert workbench.domain_combo.currentText() == "医学"

    # 取消编辑回到当前方向字段
    workbench.cancel_edit_button.click()
    assert workbench.domain_combo.currentText() == "生物"
    assert workbench.scene_combo.currentText() == "学术论文"
    assert workbench.draft_warning_label.isHidden()
    workbench.deleteLater()
    app.processEvents()


def test_workbench_quick_apply_overrides_saved_current(tmp_path) -> None:
    app = QApplication.instance() or QApplication([])
    store = HistoryStore(tmp_path / "app.db")
    service = SettingsService(store)
    context_id = store.save_context(
        name="生物 · 学术论文",
        domain="生物",
        scene="学术论文",
        summary="CRISPR 基因编辑",
    )
    service.set_current_context(context_id)
    workbench = WorkbenchPage(store, service)

    workbench.domain_combo.setCurrentText("医学")
    workbench.apply_direction_button.click()

    assert service.load().current_context_id is None
    assert service.get_quick_context() == ("医学", "学术论文")
    assert workbench.direction_status_label.text() == "当前生效：医学 · 学术论文（临时）"
    workbench.deleteLater()
    app.processEvents()


def test_workbench_editor_keeps_explicit_target_when_current_direction_changes(tmp_path) -> None:
    app = QApplication.instance() or QApplication([])
    store = HistoryStore(tmp_path / "app.db")
    service = SettingsService(store)
    bio_id = store.save_context(name="生物论文", domain="生物", scene="学术论文")
    code_id = store.save_context(name="Python 文档", domain="编程", scene="技术文档")
    service.set_current_context(bio_id)
    workbench = WorkbenchPage(store, service)

    workbench._edit_direction(bio_id)
    workbench.summary_input.setPlainText("尚未保存的生物草稿")
    workbench._switch_to(code_id)

    assert service.load().current_context_id == code_id
    assert workbench._editing_context_id == bio_id
    assert workbench.summary_input.toPlainText() == "尚未保存的生物草稿"
    assert workbench.direction_status_label.text() == "当前生效：Python 文档（已保存）"
    workbench.deleteLater()
    app.processEvents()


def test_workbench_analysis_apply_and_cancel(tmp_path) -> None:
    app = QApplication.instance() or QApplication([])
    store = HistoryStore(tmp_path / "app.db")
    service = SettingsService(store)
    workbench = WorkbenchPage(store, service)

    workbench._apply_analysis(
        domain="生物",
        scene="学术论文",
        keywords=["CRISPR", "基因"],
        summary_preview="核心关键词：CRISPR、基因\n摘要概述：本研究使用 CRISPR 基因编辑。",
    )
    assert workbench.domain_combo.currentText() == "生物"
    assert workbench.scene_combo.currentText() == "学术论文"
    assert "核心关键词" in workbench.summary_input.toPlainText()
    assert "命中关键词" in workbench.context_analysis_label.text()
    assert service.load().current_context_id is None

    workbench.save_as_new_button.click()
    settings = service.load()
    assert settings.current_context_id is not None
    assert "领域：生物" in settings.context_block
    assert "场景：学术论文" in settings.context_block
    assert "核心关键词" in settings.context_block
    assert "CRISPR" in settings.context_block

    # 预览被取消时不改动表单
    from PySide6.QtWidgets import QDialog

    from app.ui.workbench import DirectionAnalysisPreviewDialog

    original_exec = DirectionAnalysisPreviewDialog.exec

    def rejected_exec(self):
        return int(QDialog.DialogCode.Rejected)

    DirectionAnalysisPreviewDialog.exec = rejected_exec
    try:
        workbench.context_source_input.setPlainText("量子力学 粒子 波函数")
        workbench._analyze_context_source()
    finally:
        DirectionAnalysisPreviewDialog.exec = original_exec
    assert workbench.domain_combo.currentText() == "生物"
    assert "已取消" in workbench.context_analysis_label.text()
    workbench.deleteLater()
    app.processEvents()


def test_workbench_mismatch_proposals_and_repair(tmp_path) -> None:
    app = QApplication.instance() or QApplication([])
    store = HistoryStore(tmp_path / "app.db")
    service = SettingsService(store)
    bad_id = store.save_context(name="生物", domain="通用", scene="技术文档")
    parse_id = store.save_context(name="编程 · 学术论文", domain="医学", scene="学术论文")
    good_id = store.save_context(name="化学", domain="化学", scene="通用")
    service.set_current_context(bad_id)

    workbench = WorkbenchPage(store, service)
    changed: list = []
    workbench.context_changed.connect(changed.append)
    proposals = workbench._repair_proposals()
    by_id = {int(p["record"].id): p for p in proposals}
    assert bad_id in by_id
    assert parse_id in by_id
    assert good_id not in by_id
    assert by_id[bad_id]["domain"] == "生物"
    assert by_id[bad_id]["scene"] == "技术文档"
    assert by_id[parse_id]["domain"] == "编程"
    assert by_id[parse_id]["scene"] == "学术论文"
    assert workbench._mismatched_contexts()

    applied = workbench._apply_repair([by_id[bad_id], by_id[parse_id]])
    assert applied == 2
    assert changed == [bad_id]
    assert workbench.direction_status_label.text() == "当前生效：生物 · 技术文档（已保存）"
    bad = store.get_context(bad_id)
    assert bad.name == "生物 · 技术文档"
    assert bad.domain == "生物"
    assert bad.scene == "技术文档"
    parsed = store.get_context(parse_id)
    assert parsed.name == "编程 · 学术论文"
    assert parsed.domain == "编程"
    assert parsed.scene == "学术论文"
    assert not workbench._repair_proposals()
    assert not workbench._mismatched_contexts()
    assert workbench.repair_notice_label.text() == ""
    workbench.deleteLater()
    app.processEvents()


# ---------------------------------------------------------------------------
# 主窗口（导航顺序更新：获取 / 学习 / 术语本 / 工作台 / 设置）
# ---------------------------------------------------------------------------


def test_terms_domain_filter_uses_term_classification(tmp_path, monkeypatch) -> None:
    app = QApplication.instance() or QApplication([])
    store = HistoryStore(tmp_path / "app.db")
    knowledge_base = KnowledgeBase(store)
    public_capture = store.save_capture(
        image_path="",
        source_text="Emergency management",
        translation="",
        explanation="",
        domain="公共安全",
    )
    other_capture = store.save_capture(
        image_path="",
        source_text="Dependency injection",
        translation="",
        explanation="",
        domain="编程",
    )
    knowledge_base.ingest(
        KnowledgeIngest(
            capture_id=public_capture,
            terms=[{"term": "Emergency", "domain": "公共安全"}],
            domain="公共安全",
        )
    )
    knowledge_base.ingest(
        KnowledgeIngest(
            capture_id=other_capture,
            terms=[{"term": "DependencyInjection", "domain": "编程"}],
            domain="编程",
        )
    )

    monkeypatch.setattr(main_window_module, "HistoryStore", lambda: store)
    monkeypatch.setattr(main_window_module, "ensure_app_dirs", lambda: None)
    monkeypatch.setattr(main_window_module.MainWindow, "_build_tray", lambda self: None)
    monkeypatch.setattr(main_window_module.MainWindow, "_start_hotkey", lambda self: None)

    window = main_window_module.MainWindow()
    assert window.terms_table.horizontalHeaderItem(1).text() == "领域"
    assert window.terms_domain_combo.findData("公共安全") >= 0
    assert window.terms_domain_combo.findData("编程") >= 0
    assert window.terms_table.rowCount() == 2

    window.terms_domain_combo.setCurrentIndex(
        window.terms_domain_combo.findData("公共安全")
    )
    app.processEvents()
    assert window.terms_table.rowCount() == 1
    assert window.terms_table.item(0, 0).text() == "Emergency"
    assert window.terms_table.item(0, 1).text() == "公共安全"
    assert window.terms_table.horizontalHeaderItem(1).text() == "领域"

    window.close()
    app.processEvents()


def test_resolve_term_domain_follows_current_context(tmp_path) -> None:
    from app.ui.workers import _resolve_term_domain

    store = HistoryStore(tmp_path / "app.db")
    settings_service = SettingsService(store)

    assert _resolve_term_domain(settings_service.load(), store) == "通用"

    context_id = store.save_context(name="生物", domain="生物", scene="通用")
    settings_service.set_current_context(context_id)
    assert _resolve_term_domain(settings_service.load(), store) == "生物"

    builtin = next(c for c in store.list_contexts() if c.builtin)
    settings_service.set_current_context(builtin.id)
    assert _resolve_term_domain(settings_service.load(), store) == "通用"

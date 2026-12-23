"""学习页：个人知识沉淀的行动入口。

承载三个区块（知识资产的 UI 侧）：

- 知识积累：最近进入知识库的术语、真实来源与方向理由；
- 今日复习：间隔重复到期队列入口；
- 学习建议：AI 建议清单，完成 / 忽略状态流转。

沉淀方向：AI 产出的知识只进入术语本与学习建议（个人知识库），
绝不写回学习方向——方向只负责截图识别与解释口径。
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.services.history_store import HistoryStore, LearningTip
from app.services.knowledge_base import (
    AccumulationItem,
    AccumulationQuery,
    KnowledgeBase,
    RecommendationQuery,
    RelatedTermQuery,
    TipQuery,
)
from app.services.settings import SettingsService
from app.ui.review import ReviewDialog
from app.ui import theme as _theme
from app.ui.theme import (
    ChevronComboBox,
    apply_primary_button_style,
    create_card,
    section_title,
)


def _term_display_name(term: str, chinese_name: str) -> str:
    primary = " ".join((term or "").split())
    chinese = " ".join((chinese_name or "").split())
    if not primary:
        return chinese
    if not chinese or primary.casefold() == chinese.casefold():
        return primary
    return f"{primary}（{chinese}）"


class LearningPage(QWidget):
    context_changed = Signal(object)
    capture_selected = Signal(int)
    term_selected = Signal(int)
    explain_requested = Signal(str)

    def __init__(
        self,
        history_store: HistoryStore,
        settings_service: SettingsService,
        knowledge_base: KnowledgeBase,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.history_store = history_store
        self.settings_service = settings_service
        self.knowledge_base = knowledge_base
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        centered = QWidget()
        centered.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        centered_layout = QHBoxLayout(centered)
        centered_layout.setContentsMargins(24, 18, 24, 18)
        centered_layout.addStretch(1)
        content = QWidget()
        content.setMaximumWidth(1180)
        content.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        centered_layout.addWidget(content, 100)
        centered_layout.addStretch(1)
        page_stack = QVBoxLayout(content)
        page_stack.setContentsMargins(0, 0, 0, 0)
        page_stack.setSpacing(14)

        page_heading = QLabel("学习")
        page_heading.setObjectName("pageTitle")
        page_heading.setFixedHeight(32)
        page_stack.addWidget(page_heading, 0)

        columns = QHBoxLayout()
        columns.setContentsMargins(0, 0, 0, 0)
        columns.setSpacing(16)
        self.content_widget = content
        self.content_layout = columns
        self.accumulation_card = self._build_accumulation_card()
        self.review_card = self._build_review_card()
        self.tips_card = self._build_tips_card()
        columns.addWidget(
            self.accumulation_card,
            1,
            Qt.AlignmentFlag.AlignTop,
        )
        self.right_panel = QWidget()
        self.right_panel.setObjectName("learningRightPanel")
        self.right_panel.setMinimumWidth(250)
        self.right_panel.setMaximumWidth(316)
        self.right_panel.setStyleSheet("QWidget#learningRightPanel { background: transparent; }")
        self.right_layout = QVBoxLayout(self.right_panel)
        self.right_layout.setContentsMargins(0, 0, 0, 0)
        self.right_layout.setSpacing(14)
        self.right_layout.addWidget(self.review_card)
        self.right_layout.addWidget(self.tips_card)
        self.right_layout.addStretch(1)
        columns.addWidget(
            self.right_panel,
            0,
            Qt.AlignmentFlag.AlignTop,
        )
        page_stack.addLayout(columns, 1)
        scroll.setWidget(centered)
        self._scroll_area = scroll
        outer.addWidget(scroll)

    def _build_card(self) -> QFrame:
        return create_card("learningCard")

    # ---- 最近知识积累 ----

    def _build_accumulation_card(self) -> QFrame:
        card = self._build_card()
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(8)
        layout.addWidget(section_title("知识积累"))

        summary = QLabel("最近从截图与追问中进入个人知识库的内容")
        summary.setProperty("role", "muted")
        summary.setWordWrap(True)
        layout.addWidget(summary)

        self.accumulation_list = QWidget()
        self.accumulation_list.setObjectName("accumulationList")
        self.accumulation_list.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        self.accumulation_list.setStyleSheet("QWidget#accumulationList { background: transparent; }")
        self.accumulation_list_layout = QVBoxLayout(self.accumulation_list)
        self.accumulation_list_layout.setContentsMargins(0, 0, 0, 0)
        self.accumulation_list_layout.setSpacing(6)
        layout.addWidget(self.accumulation_list)
        return card

    def refresh_accumulation(self) -> None:
        current_context_id, effective_domain = self._current_direction_facts()
        page = self.knowledge_base.query_accumulation(
            AccumulationQuery(
                limit=20,
                current_context_id=current_context_id,
                effective_domain=effective_domain,
            )
        )
        while self.accumulation_list_layout.count():
            item = self.accumulation_list_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        if not page.items:
            empty = QLabel("暂无知识积累。完成截图学习后，术语和真实来源会显示在这里。")
            empty.setProperty("role", "muted")
            empty.setWordWrap(True)
            self.accumulation_list_layout.addWidget(empty)
            return
        for item in page.items:
            self.accumulation_list_layout.addWidget(self._build_accumulation_row(item))
        self._sync_scroll_layout()

    def _sync_scroll_layout(self) -> None:
        """动态增删行后同步刷新滚动容器布局，避免切换页面首帧被压缩。"""
        self.accumulation_list_layout.activate()
        self.accumulation_list.updateGeometry()
        self.accumulation_card.updateGeometry()
        if hasattr(self, "tips_list_layout"):
            self.tips_list_layout.activate()
            self.tips_list.updateGeometry()
            self.tips_card.updateGeometry()
        if hasattr(self, "_scroll_area") and self._scroll_area.widget() is not None:
            container = self._scroll_area.widget()
            container.updateGeometry()
            if container.layout() is not None:
                container.layout().activate()

    def _current_direction_facts(self) -> tuple[int | None, str]:
        settings = self.settings_service.load()
        context_id = settings.current_context_id
        if context_id is not None:
            context = self.history_store.get_context(context_id)
            if context is not None and not context.builtin:
                return context_id, context.domain or "通用"
        domain, _scene = self.settings_service.get_quick_context()
        return None, domain or "通用"

    def _build_accumulation_row(self, item: AccumulationItem) -> QWidget:
        row = QFrame()
        row.setObjectName("accumulationRow")
        row.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        box = QVBoxLayout(row)
        box.setContentsMargins(2, 12, 2, 14)
        box.setSpacing(6)

        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(8)
        title = QLabel(_term_display_name(item.term.term, item.term.chinese_name))
        title.setStyleSheet(
            f"color: {_theme.TEXT}; font-size: 15px; font-weight: 600; background: transparent;"
        )
        title.setWordWrap(True)
        title.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        title_row.addWidget(title, 1)
        domain_pill = QLabel(item.term.domain or "通用")
        domain_pill.setStyleSheet(_theme.badge_qss("neutral"))
        title_row.addWidget(domain_pill, 0, Qt.AlignmentFlag.AlignTop)
        box.addLayout(title_row)

        explanation_text = item.term.beginner_explanation.strip()
        if explanation_text:
            explanation = QLabel(explanation_text)
            explanation.setStyleSheet(
                f"color: {_theme.TEXT_SECONDARY}; font-size: 13px; background: transparent;"
            )
            explanation.setWordWrap(True)
            explanation.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
            box.addWidget(explanation)

        captured_at = item.latest_capture_at.replace("T", " ")[:16]
        meta_parts = [f"{item.term.domain or '通用'} · 积累于 {captured_at}", f"{item.source_count} 条来源"]
        if item.reasons:
            meta_parts.extend(item.reasons)
        meta = QLabel(" · ".join(meta_parts))
        meta.setStyleSheet(
            f"color: {_theme.MUTED}; font-size: {_theme.FONT_MICRO}; background: transparent;"
        )
        meta.setWordWrap(True)
        meta.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        box.addWidget(meta)

        source_title = " ".join(item.latest_capture_title.split())
        if len(source_title) > 72:
            source_title = f"{source_title[:71]}…"
        source_button = QPushButton(
            f"来源：{source_title}" if source_title else "查看原学习记录"
        )
        source_button.setProperty("capture_id", item.latest_capture_id)
        source_button.setToolTip("回到这条知识最近出现的学习记录")
        source_button.setStyleSheet(_theme.link_button_qss())
        source_button.setMinimumWidth(0)
        source_button.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Fixed,
        )
        source_button.clicked.connect(
            lambda checked=False, capture_id=item.latest_capture_id: (
                self.capture_selected.emit(capture_id)
            )
        )

        # P1.5-C：相关知识（同来源共现），点击惰性加载，无 N+1
        related_button = QPushButton("相关知识")
        related_button.setProperty("related", True)
        related_button.setStyleSheet(_theme.link_button_qss())
        actions = QHBoxLayout()
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(12)
        actions.addWidget(source_button, 1)
        actions.addWidget(related_button, 0)
        box.addLayout(actions)

        related_panel = QWidget()
        related_panel.setObjectName("relatedPanel")
        related_panel.setStyleSheet("QWidget#relatedPanel { background: transparent; }")
        related_panel_layout = QVBoxLayout(related_panel)
        related_panel_layout.setContentsMargins(8, 2, 0, 2)
        related_panel_layout.setSpacing(3)
        related_panel.setVisible(False)
        related_button.clicked.connect(
            lambda checked=False, b=related_button, p=related_panel, i=item: (
                self._toggle_related(i, b, p)
            )
        )
        box.addWidget(related_panel)
        return row

    def _toggle_related(
        self,
        item: AccumulationItem,
        button: QPushButton,
        panel: QWidget,
    ) -> None:
        if not panel.property("loaded"):
            current_context_id, effective_domain = self._current_direction_facts()
            page = self.knowledge_base.query_related_terms(
                RelatedTermQuery(
                    term_id=item.term.id,
                    limit=5,
                    current_context_id=current_context_id,
                    effective_domain=effective_domain,
                )
            )
            layout = panel.layout()
            if page.items:
                for related in page.items:
                    rel_row = QWidget()
                    rel_row.setObjectName("relatedRow")
                    rel_row.setStyleSheet("QWidget#relatedRow { background: transparent; }")
                    rel_layout = QHBoxLayout(rel_row)
                    rel_layout.setContentsMargins(0, 0, 0, 0)
                    rel_layout.setSpacing(6)
                    label = QLabel(
                        _term_display_name(
                            related.term.term,
                            related.term.chinese_name,
                        )
                        + "　—　"
                        + " · ".join(related.reasons)
                    )
                    label.setStyleSheet(
                        f"color: {_theme.TEXT_SECONDARY}; font-size: 12px; "
                        "background: transparent;"
                    )
                    label.setWordWrap(True)
                    rel_layout.addWidget(label, 1)
                    view_btn = QPushButton("查看")
                    view_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                    view_btn.setStyleSheet(_theme.link_button_qss())
                    view_btn.clicked.connect(
                        lambda _checked=False, tid=related.term.id: self.term_selected.emit(tid)
                    )
                    rel_layout.addWidget(view_btn, 0)
                    layout.addWidget(rel_row)
            else:
                empty = QLabel("暂无相关知识（还没有和它出现在同一来源的知识）")
                empty.setStyleSheet(
                    f"color: {_theme.MUTED}; font-size: {_theme.FONT_MICRO}; background: transparent;"
                )
                empty.setWordWrap(True)
                layout.addWidget(empty)
            self._build_recommendation_section(layout, item, current_context_id, effective_domain)
            panel.setProperty("loaded", True)
        visible = not panel.isVisible()
        panel.setVisible(visible)
        button.setText("收起相关知识" if visible else "相关知识")

    def _build_recommendation_section(
        self,
        layout,
        item: AccumulationItem,
        current_context_id: int | None,
        effective_domain: str,
    ) -> None:
        """延伸推荐（P1.5-D）：只认真实来源事实，每条可忽略（持久生效）。"""
        page = self.knowledge_base.query_recommendations(
            RecommendationQuery(
                term_id=item.term.id,
                limit=5,
                current_context_id=current_context_id,
                effective_domain=effective_domain,
            )
        )
        title = QLabel("延伸推荐")
        title.setStyleSheet(
            f"color: {_theme.MUTED}; font-size: {_theme.FONT_MICRO}; background: transparent; "
            "margin-top: 4px;"
        )
        layout.addWidget(title)
        if not page.items:
            empty = QLabel("暂无延伸推荐")
            empty.setStyleSheet(
                f"color: {_theme.MUTED}; font-size: {_theme.FONT_MICRO}; background: transparent;"
            )
            layout.addWidget(empty)
            return
        for recommendation in page.items:
            row = QWidget()
            row.setObjectName("recommendationRow")
            row.setStyleSheet("QWidget#recommendationRow { background: transparent; }")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(6)
            if recommendation.term is not None:
                text = _term_display_name(
                    recommendation.term.term,
                    recommendation.term.chinese_name,
                )
            else:
                text = "学习建议"
            label = QLabel(f"{text}　—　{recommendation.reason}")
            label.setStyleSheet(
                f"color: {_theme.TEXT_SECONDARY}; font-size: 12px; background: transparent;"
            )
            label.setWordWrap(True)
            row_layout.addWidget(label, 1)
            if recommendation.term is not None:
                view_btn = QPushButton("查看")
                view_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                view_btn.setStyleSheet(_theme.link_button_qss())
                view_btn.clicked.connect(
                    lambda _checked=False, tid=recommendation.term.id: self.term_selected.emit(tid)
                )
                row_layout.addWidget(view_btn)
                fav_btn = QPushButton("★" if recommendation.term.favorite else "☆")
                fav_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                fav_btn.setToolTip("收藏或取消收藏该术语")
                fav_btn.setStyleSheet(_theme.button_qss())
                fav_btn.clicked.connect(
                    lambda _checked=False, b=fav_btn, tid=recommendation.term.id: (
                        self._toggle_recommendation_favorite(tid, b)
                    )
                )
                row_layout.addWidget(fav_btn)
            else:
                explain_btn = QPushButton("解释")
                explain_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                explain_btn.setStyleSheet(_theme.link_button_qss())
                explain_btn.clicked.connect(
                    lambda _checked=False, prompt=recommendation.reason: (
                        self.explain_requested.emit(prompt)
                    )
                )
                row_layout.addWidget(explain_btn)
            ignore_button = QPushButton("忽略")
            ignore_button.setProperty("recommendation_ignore", True)
            ignore_button.setStyleSheet(_theme.button_qss())
            ignore_button.clicked.connect(
                lambda checked=False, r=row, rec=recommendation: (
                    self._ignore_recommendation_row(r, rec)
                )
            )
            row_layout.addWidget(ignore_button)
            layout.addWidget(row)

    def _toggle_recommendation_favorite(self, term_id: int, button: QPushButton) -> None:
        target = button.text() != "★"
        updated = self.knowledge_base.set_favorite(term_id, favorite=target)
        button.setText("★" if updated.favorite else "☆")

    def _ignore_recommendation_row(self, row: QWidget, recommendation) -> None:
        self.knowledge_base.ignore_recommendation(
            term_id=recommendation.term.id if recommendation.term is not None else None,
            tip_id=recommendation.tip_id,
        )
        row.setVisible(False)
        row.deleteLater()

    # ---- 今日复习 ----

    def _build_review_card(self) -> QFrame:
        card = self._build_card()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(section_title("今日复习"))
        header.addStretch(1)
        self.review_status_badge = QLabel("● 已完成")
        self.review_status_badge.setProperty("badge", "success")
        header.addWidget(self.review_status_badge)
        layout.addLayout(header)

        metric_row = QHBoxLayout()
        metric_row.setSpacing(10)
        self.due_count_label = QLabel("0")
        self.due_count_label.setProperty("role", "heroValue")
        metric_row.addWidget(self.due_count_label)
        self.due_label = QLabel("0 个术语待复习")
        self.due_label.setProperty("role", "muted")
        self.due_label.setWordWrap(True)
        metric_row.addWidget(self.due_label, 1, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(metric_row)

        self.review_button = QPushButton("开始复习")
        apply_primary_button_style(self.review_button)
        self.review_button.setFixedHeight(36)
        self.review_button.clicked.connect(self._open_review)
        layout.addWidget(self.review_button)
        return card

    def _open_review(self) -> None:
        dialog = ReviewDialog(self.knowledge_base, self)
        dialog.source_requested.connect(self.capture_selected.emit)
        dialog.exec()
        self.refresh()

    # ---- 学习建议清单（自沉淀：AI 建议 → 状态流转） ----

    def _build_tips_card(self) -> QFrame:
        card = self._build_card()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(section_title("学习建议"))
        header.addStretch(1)
        self.tips_scope_combo = ChevronComboBox()
        self.tips_scope_combo.setObjectName("pillCombo")
        self.tips_scope_combo.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.tips_scope_combo.addItem("待处理", "pending")
        self.tips_scope_combo.addItem("已完成", "done")
        self.tips_scope_combo.addItem("全部", "")
        self.tips_scope_combo.setFixedWidth(98)
        self.tips_scope_combo.setFixedHeight(30)
        self.tips_scope_combo.setToolTip("按状态筛选建议")
        self.tips_scope_combo.currentIndexChanged.connect(self.refresh_tips)
        header.addWidget(self.tips_scope_combo)
        layout.addLayout(header)

        self.tips_list = QWidget()
        self.tips_list.setObjectName("tipsList")
        self.tips_list.setStyleSheet("QWidget#tipsList { background: transparent; }")
        self.tips_list_layout = QVBoxLayout(self.tips_list)
        self.tips_list_layout.setContentsMargins(0, 0, 0, 0)
        self.tips_list_layout.setSpacing(6)
        layout.addWidget(self.tips_list)
        return card

    def refresh_tips(self) -> None:
        scope = "pending"
        if hasattr(self, "tips_scope_combo"):
            selected_scope = self.tips_scope_combo.currentData()
            scope = "pending" if selected_scope is None else str(selected_scope)
        tips = self.knowledge_base.list_tips(TipQuery(status=scope, limit=60))
        while self.tips_list_layout.count():
            item = self.tips_list_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        if not tips:
            empty = QLabel("暂无学习建议。截图解释给出的建议会自动沉淀到这里。")
            empty.setProperty("role", "muted")
            empty.setWordWrap(True)
            self.tips_list_layout.addWidget(empty)
            return
        for tip in tips:
            self.tips_list_layout.addWidget(self._build_tip_row(tip))
        self._sync_scroll_layout()

    def _build_tip_row(self, tip: LearningTip) -> QWidget:
        row = QFrame()
        row.setObjectName("tipRow")
        box = QVBoxLayout(row)
        box.setContentsMargins(2, 8, 2, 10)
        box.setSpacing(6)

        content = QLabel(tip.content)
        content.setWordWrap(True)
        content.setStyleSheet(
            f"color: {_theme.TEXT_SECONDARY}; font-size: 13px; background: transparent;"
        )
        box.addWidget(content)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(6)
        meta = QLabel(f"{tip.domain or '通用'} · {tip.created_at.replace('T', ' ')[:16]}")
        meta.setStyleSheet(f"color: {_theme.MUTED}; font-size: {_theme.FONT_MICRO}; background: transparent;")
        meta_row.addWidget(meta)
        meta_row.addStretch(1)
        if tip.status == "pending":
            done_button = QPushButton("完成")
            done_button.setStyleSheet(_theme.button_qss())
            done_button.clicked.connect(
                lambda checked=False, t=tip.id: self._set_tip_status(t, "done")
            )
            ignore_button = QPushButton("忽略")
            ignore_button.setStyleSheet(_theme.button_qss())
            ignore_button.clicked.connect(
                lambda checked=False, t=tip.id: self._set_tip_status(t, "ignored")
            )
            meta_row.addWidget(done_button)
            meta_row.addWidget(ignore_button)
        box.addLayout(meta_row)
        return row

    def _set_tip_status(self, tip_id: int, status: str) -> None:
        self.knowledge_base.set_tip_status(tip_id, status)
        self.refresh_tips()

    def refresh_theme(self) -> None:
        self.tips_scope_combo._apply_popup_palette()
        self.refresh()

    # ---- 刷新 ----

    def refresh(self) -> None:
        self.refresh_accumulation()
        due = self.knowledge_base.count_due_terms()
        self.due_count_label.setText(str(due))
        if due > 0:
            self.due_label.setText(f"{due} 个术语待复习")
            self.review_button.setText(f"开始复习 ({due})")
            self.review_status_badge.setText("● 待复习")
            self.review_status_badge.setProperty("badge", "primary")
        else:
            self.due_label.setText("今天没有待复习的术语")
            self.review_button.setText("开始复习")
            self.review_status_badge.setText("● 已清零")
            self.review_status_badge.setProperty("badge", "success")
        self.review_status_badge.style().unpolish(self.review_status_badge)
        self.review_status_badge.style().polish(self.review_status_badge)
        self.refresh_tips()

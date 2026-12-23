"""Compact floating window for streaming capture results."""
from __future__ import annotations

import html

from PySide6.QtCore import QEvent, QPoint, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QColor,
    QCursor,
    QIcon,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPen,
    QTextOption,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QSizePolicy,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from app.services.ai_client import compact_line_breaks
from app.services.settings import (
    DEFAULT_RESULT_FONT_SIZE,
    MAX_RESULT_FONT_SIZE,
    MIN_RESULT_FONT_SIZE,
)
from app.ui.message_render import (
    build_doc_stylesheet,
    build_result_html,
    compose_html,
    render_lines,
)
from app.ui import theme as _theme

_QUICK_FOLLOWUPS: tuple[tuple[str, str], ...] = (
    ("更通俗", "请用更通俗直观的语言重新解释一遍，避免堆砌新术语。"),
    ("举个例子", "请结合一个具体的实际场景举 1 个简短例子说明。"),
    ("为什么", "请简要说明背后的原因或底层原理。"),
)


BAR_WIDTH = 170
BAR_CONTROL_WIDTH = 22
BAR_HEADER_HEIGHT = 24

MANUAL_MIN_WIDTH = 320
MANUAL_MAX_WIDTH = 500
MANUAL_MIN_HEIGHT = 100
MANUAL_MAX_HEIGHT = 720
_RESIZE_MARGIN = 5

_RESIZE_CURSORS = {
    "left": Qt.CursorShape.SizeHorCursor,
    "right": Qt.CursorShape.SizeHorCursor,
    "top": Qt.CursorShape.SizeVerCursor,
    "bottom": Qt.CursorShape.SizeVerCursor,
    "top-left": Qt.CursorShape.SizeFDiagCursor,
    "bottom-right": Qt.CursorShape.SizeFDiagCursor,
    "top-right": Qt.CursorShape.SizeBDiagCursor,
    "bottom-left": Qt.CursorShape.SizeBDiagCursor,
}


class _ToggleChevronButton(QPushButton):
    """Chevron (down when collapsed, up when expanded) matching app dropdowns."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("barToggleButton")
        self.setFixedSize(BAR_CONTROL_WIDTH, BAR_HEADER_HEIGHT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("展开 / 收起")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.chevron_down = True

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = QColor(_theme.TEXT if self.isEnabled() and self.underMouse() else _theme.MUTED)
        pen = QPen(color, 1.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        cx, cy = self.width() // 2, self.height() // 2
        if self.chevron_down:
            painter.drawLine(cx - 5, cy - 1, cx, cy + 4)
            painter.drawLine(cx, cy + 4, cx + 5, cy - 1)
        else:
            painter.drawLine(cx - 5, cy + 1, cx, cy - 4)
            painter.drawLine(cx, cy - 4, cx + 5, cy + 1)
        painter.end()


class _MoveHandle(QLabel):
    """Drag handle painted as the universal four-direction move arrows."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("dragHandle")
        self.setFixedSize(BAR_CONTROL_WIDTH, BAR_HEADER_HEIGHT)
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.setToolTip("拖动")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = QColor(_theme.TEXT if self.underMouse() else _theme.MUTED)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color))
        cx, cy = self.width() / 2, self.height() / 2
        radius = 1.8
        for col in (-3, 3):
            for row in (-6, 0, 6):
                painter.drawEllipse(
                    QRectF(
                        cx + col - radius,
                        cy + row - radius,
                        radius * 2,
                        radius * 2,
                    )
                )
        painter.end()


class _ClipboardWatchButton(QPushButton):
    """Painted clipboard-monitor toggle matching the header icon style."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("monitorButton")
        self.setCheckable(True)
        self.setFixedSize(BAR_CONTROL_WIDTH, BAR_HEADER_HEIGHT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("剪贴板监听（开启后 Ctrl+C 复制即自动解释）")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        active = self.isChecked()
        color = QColor(_theme.PRIMARY if active else (_theme.TEXT if self.underMouse() else _theme.MUTED))
        pen = QPen(color, 1.35)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        painter.drawRoundedRect(QRectF(cx - 5.0, cy - 5.0, 10.0, 11.5), 1.8, 1.8)
        painter.drawRoundedRect(QRectF(cx - 2.6, cy - 6.8, 5.2, 2.8), 1.0, 1.0)
        if active:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(_theme.PRIMARY))
            painter.drawEllipse(QRectF(cx + 3.2, cy - 6.8, 4.2, 4.2))
        painter.end()


class _CloseButton(QPushButton):
    """Painted close ``x`` matching the other painted header glyphs."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("closeButton")
        self.setFixedSize(BAR_CONTROL_WIDTH, BAR_HEADER_HEIGHT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("关闭")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = QColor(_theme.TEXT if self.underMouse() else _theme.MUTED)
        painter.setPen(QPen(color, 1.2))
        cx = self.width() / 2
        cy = self.height() / 2
        m = 4.5
        painter.drawLine(cx - m, cy - m, cx + m, cy + m)
        painter.drawLine(cx + m, cy - m, cx - m, cy + m)
        painter.end()


class ResultWindow(QWidget):
    request_followup = Signal(str, str, str)
    request_retry = Signal(int)
    open_history = Signal()
    font_size_changed = Signal(int)
    request_capture = Signal()
    position_changed = Signal(int, int)
    size_changed = Signal(int, int)
    size_reset = Signal()
    toggle_term_favorite = Signal(int, bool)
    switch_direction_and_retry = Signal(str, str, int)
    clipboard_monitor_toggled = Signal(bool)
    open_recalled_term = Signal(int)
    open_recalled_capture = Signal(int)

    def __init__(self, parent=None, font_size: int = DEFAULT_RESULT_FONT_SIZE) -> None:
        super().__init__(parent)
        self._font_size = max(MIN_RESULT_FONT_SIZE, min(MAX_RESULT_FONT_SIZE, int(font_size)))
        self.payload: dict = {}
        self._drag_offset: QPoint | None = None
        self._stream_buffers = {"translation": "", "explanation": "", "learning_tip": ""}
        self._followup_anchor: int | None = None
        self._followup_sections = {"translation": "", "explanation": ""}
        self._stream_terms: list[dict] = []
        self._persisted_terms: list[dict] = []
        self._recalled_memories: list[dict] = []
        self._term_chip_buttons: dict[int, QPushButton] = {}
        self._conflict_info: tuple[str, str, int] | None = None
        self._source_text = ""
        self._fit_width_peak = 0
        self._fit_height_peak = 0
        self._busy = False
        self._loading = False
        self._bar_mode = False
        self._expanded = True
        self._has_result = False
        self._show_retry = False
        self._bar_anchor_rect = None
        self._width_locked = False
        self._manual_size: tuple[int, int] | None = None
        self._resize_edge: str | None = None
        self._resize_start: tuple[QPoint, ...] | None = None
        self.setObjectName("resultWindow")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setMinimumWidth(380)
        self.setMaximumWidth(760)
        self.setMouseTracking(True)

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(8, 8, 8, 8)
        self._outer_layout = outer_layout
        self.card = QFrame()
        self.card.setObjectName("resultCard")
        outer_layout.addWidget(self.card)

        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(8, 4, 8, 8)
        layout.setSpacing(4)
        self._card_layout = layout

        self.header_widget = QWidget()
        self.header_widget.setObjectName("barHeader")
        self.header_widget.setFixedHeight(BAR_HEADER_HEIGHT)
        header = QHBoxLayout(self.header_widget)
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(2)
        self.bar_capture_button = QPushButton("")
        self.bar_capture_button.setObjectName("barCaptureButton")
        self.bar_capture_button.setFixedSize(BAR_HEADER_HEIGHT, BAR_HEADER_HEIGHT)
        self.bar_capture_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.bar_capture_button.setToolTip("截图识别")
        self.bar_capture_button.clicked.connect(self.request_capture.emit)
        self.status_label = QLabel("")
        self.status_label.setObjectName("statusLabel")
        self.status_label.setMinimumWidth(0)
        self.status_label.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Preferred,
        )
        self.bar_toggle_button = _ToggleChevronButton()
        self.bar_toggle_button.clicked.connect(self.toggle_expanded)
        self.monitor_button = _ClipboardWatchButton()
        self.monitor_button.toggled.connect(self.clipboard_monitor_toggled.emit)
        self.drag_handle = _MoveHandle()
        self.close_button = _CloseButton()
        self.close_button.clicked.connect(self.close)
        header.addWidget(self.bar_capture_button)
        header.addWidget(self.monitor_button)
        header.addWidget(self.status_label, 1)
        header.addWidget(self.bar_toggle_button)
        header.addWidget(self.drag_handle)
        header.addWidget(self.close_button)
        layout.addWidget(self.header_widget)

        self.conflict_banner = QFrame()
        self.conflict_banner.setObjectName("conflictBanner")
        conflict_layout = QHBoxLayout(self.conflict_banner)
        conflict_layout.setContentsMargins(10, 5, 8, 5)
        conflict_layout.setSpacing(8)
        self.conflict_label = QLabel("")
        self.conflict_label.setObjectName("conflictLabel")
        self.conflict_label.setWordWrap(True)
        self.conflict_switch_button = QPushButton("切换并重试")
        self.conflict_switch_button.setObjectName("conflictSwitchButton")
        self.conflict_switch_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.conflict_switch_button.clicked.connect(self._on_conflict_switch_clicked)
        conflict_layout.addWidget(self.conflict_label, 1)
        conflict_layout.addWidget(self.conflict_switch_button, 0)
        self.conflict_banner.hide()
        layout.addWidget(self.conflict_banner)

        self.recalled_bar = QWidget()
        self.recalled_bar.setObjectName("recalledBar")
        self._recalled_layout = QHBoxLayout(self.recalled_bar)
        self._recalled_layout.setContentsMargins(0, 1, 0, 2)
        self._recalled_layout.setSpacing(6)
        self.recalled_bar.hide()
        layout.addWidget(self.recalled_bar)

        self.text_browser = QTextBrowser()
        self.text_browser.setObjectName("resultBody")
        self.text_browser.setOpenExternalLinks(False)
        self.text_browser.setFrameShape(QFrame.Shape.NoFrame)
        self.text_browser.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.text_browser.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        base_font = self.text_browser.font()
        base_font.setPixelSize(self._font_size)
        self.text_browser.setFont(base_font)
        self.text_browser.document().setDefaultFont(base_font)
        self.text_browser.document().setDocumentMargin(2)
        self.text_browser.setMinimumHeight(40)
        self.text_browser.setMaximumHeight(720)
        self.text_browser.document().setDefaultStyleSheet(self._document_stylesheet())
        self.text_browser.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        layout.addWidget(self.text_browser)

        self.term_chips_bar = QWidget()
        self.term_chips_bar.setObjectName("termChipsBar")
        self._term_chips_layout = QHBoxLayout(self.term_chips_bar)
        self._term_chips_layout.setContentsMargins(0, 2, 0, 2)
        self._term_chips_layout.setSpacing(6)
        self.term_chips_bar.hide()
        layout.addWidget(self.term_chips_bar)

        self.tip_content = QLabel()
        self.tip_content.setObjectName("tipContent")
        self.tip_content.setWordWrap(True)
        self.tip_content.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.tip_content.hide()
        layout.addWidget(self.tip_content)

        self.quick_followup_bar = QWidget()
        self.quick_followup_bar.setObjectName("quickFollowupBar")
        qf_layout = QHBoxLayout(self.quick_followup_bar)
        qf_layout.setContentsMargins(0, 1, 0, 1)
        qf_layout.setSpacing(6)
        self._quick_followup_buttons: list[QPushButton] = []
        for label_text, prompt_text in _QUICK_FOLLOWUPS:
            btn = QPushButton(label_text)
            btn.setObjectName("quickFollowupChip")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(
                lambda _checked=False, p=prompt_text: self._send_quick_followup(p)
            )
            qf_layout.addWidget(btn)
            self._quick_followup_buttons.append(btn)
        qf_layout.addStretch(1)
        self.quick_followup_bar.hide()
        layout.addWidget(self.quick_followup_bar)

        actions = QHBoxLayout()
        actions.setSpacing(4)
        self.followup_input = QLineEdit()
        self.followup_input.setObjectName("followupInput")
        self.followup_input.setPlaceholderText("继续追问...")
        self.followup_input.returnPressed.connect(self._send_followup)
        self.send_button = QPushButton("发送")
        self.send_button.setObjectName("primaryButton")
        self.send_button.clicked.connect(self._send_followup)
        self.retry_button = QPushButton("重试")
        self.retry_button.clicked.connect(self._send_retry)
        self.retry_button.hide()
        more_button = QPushButton("···")
        more_button.setObjectName("moreButton")
        more_button.setMinimumWidth(28)
        more_button.setMaximumWidth(44)
        more_button.setFixedHeight(24)
        self.more_button = more_button
        more_menu = QMenu(more_button)
        more_menu.setObjectName("resultMenu")
        font_up = QAction("A+  加大字号", more_menu)
        font_up.triggered.connect(lambda: self.adjust_text_size(1))
        font_down = QAction("A-  缩小字号", more_menu)
        font_down.triggered.connect(lambda: self.adjust_text_size(-1))
        copy_action = QAction("复制结果", more_menu)
        copy_action.triggered.connect(self._copy_text)
        copy_source_action = QAction("复制原文", more_menu)
        copy_source_action.triggered.connect(self._copy_source_text)
        copy_translation_action = QAction("复制译文", more_menu)
        copy_translation_action.triggered.connect(self._copy_translation)
        history_action = QAction("打开历史", more_menu)
        history_action.triggered.connect(self.open_history.emit)
        reset_size_action = QAction("重置窗口大小", more_menu)
        reset_size_action.triggered.connect(self.reset_size)
        more_menu.addAction(font_up)
        more_menu.addAction(font_down)
        more_menu.addSeparator()
        more_menu.addAction(copy_action)
        more_menu.addAction(copy_source_action)
        more_menu.addAction(copy_translation_action)
        more_menu.addAction(history_action)
        more_menu.addSeparator()
        more_menu.addAction(reset_size_action)
        more_button.setMenu(more_menu)
        actions.addWidget(self.followup_input, 1)
        actions.addWidget(self.send_button)
        actions.addWidget(self.retry_button)
        actions.addWidget(more_button)
        layout.addLayout(actions)
        self._apply_style()
        self._install_resize_filter()

    def _install_resize_filter(self) -> None:
        """Track mouse movement over children so edge resize works everywhere."""
        for target in (self.card, self.text_browser, self.header_widget):
            target.setMouseTracking(True)
            target.installEventFilter(self)

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if not (self._bar_mode and self._expanded):
            return super().eventFilter(obj, event)
        if event.type() == QEvent.Type.MouseMove:
            if self._resize_edge is not None:
                self._apply_resize(event.globalPosition().toPoint())
                return True
            if self._drag_offset is None:
                edge = self._hit_resize_edge(obj.mapTo(self, event.position().toPoint()))
                self.setCursor(self._resize_cursor(edge) if edge else Qt.CursorShape.ArrowCursor)
        elif event.type() == QEvent.Type.MouseButtonPress:
            if event.button() == Qt.MouseButton.LeftButton:
                edge = self._hit_resize_edge(obj.mapTo(self, event.position().toPoint()))
                if edge:
                    self._start_resize(edge, event.globalPosition().toPoint())
                    return True
        elif event.type() == QEvent.Type.MouseButtonRelease and self._resize_edge is not None:
            self._finish_resize()
            return True
        return super().eventFilter(obj, event)

    def refresh_theme(self) -> None:
        self._apply_style()
        self._refresh_document_font()
        self.text_browser.viewport().update()
        self.bar_toggle_button.update()
        self.monitor_button.update()
        self.drag_handle.update()
        self.close_button.update()

    def _apply_style(self) -> None:
        primary_fg = _theme.primary_soft_fg()
        self.setStyleSheet(
            f"""
            QWidget#resultWindow {{
                background: transparent;
                color: {_theme.TEXT};
                font-family: {_theme.UI_FONT_QSS};
                font-size: {self._font_size}px;
            }}
            QFrame#resultCard {{
                background: {_theme.CARD};
                border: 1px solid {_theme.CARD_BORDER};
                border-radius: {_theme.RADIUS_LG};
            }}
            QWidget#resultWindow QLabel {{
                color: {_theme.TEXT};
                background: transparent;
                border: 0;
            }}
            QWidget#resultWindow QLabel#statusLabel {{
                color: {_theme.MUTED};
                background: transparent;
                border: 0;
                padding: 0;
                font-size: {max(MIN_RESULT_FONT_SIZE, self._font_size - 2)}px;
            }}
            QTextBrowser#resultBody {{
                color: {_theme.TEXT_SECONDARY};
                background: transparent;
                border: 0;
                padding: 0 1px 0 1px;
                selection-background-color: {_theme.PRIMARY_SOFT};
            }}
            QWidget#resultWindow QLabel#tipContent {{
                color: {_theme.TEXT_SECONDARY};
                background: {_theme.SURFACE_MUTED};
                border: 0;
                border-radius: {_theme.RADIUS_MD};
                padding: 6px 10px;
                font-size: {self._font_size}px;
            }}
            QFrame#conflictBanner {{
                background: {_theme.WARNING_SOFT};
                border: 1px solid {_theme.WARNING_BORDER};
                border-radius: {_theme.RADIUS_MD};
            }}
            QWidget#resultWindow QLabel#conflictLabel {{
                color: {_theme.WARNING};
                background: transparent;
                font-size: 12px;
                font-weight: 500;
            }}
            QWidget#resultWindow QPushButton#conflictSwitchButton {{
                background: {_theme.CARD};
                color: {_theme.WARNING};
                border: 1px solid {_theme.WARNING_BORDER};
                border-radius: {_theme.RADIUS_SM};
                padding: 0 8px;
                min-height: 22px;
                font-weight: 600;
            }}
            QWidget#resultWindow QPushButton#conflictSwitchButton:hover {{
                background: {_theme.WARNING};
                color: #ffffff;
                border-color: {_theme.WARNING};
            }}
            QWidget#resultWindow QLabel#recalledPrefix {{
                color: {_theme.MUTED};
                font-size: 11px;
                font-weight: 600;
            }}
            QWidget#resultWindow QPushButton#recalledChip {{
                background: {_theme.PRIMARY_SOFT};
                color: {primary_fg};
                border: 1px solid transparent;
                border-radius: 9px;
                padding: 0 8px;
                min-height: 20px;
                font-size: 11px;
                font-weight: 600;
            }}
            QWidget#resultWindow QPushButton#recalledChip:hover {{
                background: {_theme.PRIMARY};
                color: #ffffff;
            }}
            QWidget#resultWindow QPushButton#termFavChip {{
                background: {_theme.SURFACE_MUTED};
                color: {_theme.TEXT_SECONDARY};
                border: 1px solid transparent;
                border-radius: 10px;
                padding: 0 9px;
                min-height: 22px;
                font-size: 11px;
                font-weight: 500;
            }}
            QWidget#resultWindow QPushButton#termFavChip:hover {{
                background: {_theme.PRIMARY_SOFT};
                color: {_theme.PRIMARY};
            }}
            QWidget#resultWindow QPushButton#termFavChip[favorite="true"] {{
                background: {_theme.PRIMARY_SOFT};
                color: {primary_fg};
                font-weight: 600;
            }}
            QWidget#resultWindow QPushButton#quickFollowupChip {{
                background: {_theme.SURFACE_MUTED};
                color: {_theme.MUTED};
                border: 1px solid transparent;
                border-radius: 9px;
                padding: 0 8px;
                min-height: 20px;
                font-size: 11px;
                font-weight: 500;
            }}
            QWidget#resultWindow QPushButton#quickFollowupChip:hover {{
                background: {_theme.PRIMARY_SOFT};
                color: {_theme.PRIMARY};
            }}
            QLineEdit#followupInput {{
                color: {_theme.TEXT};
                background: {_theme.SURFACE_MUTED};
                border: 1px solid transparent;
                border-radius: {_theme.RADIUS_MD};
                padding: 4px 10px;
                selection-background-color: {_theme.PRIMARY_SOFT};
            }}
            QLineEdit#followupInput:focus {{
                background: {_theme.CARD};
                border-color: {_theme.PRIMARY};
            }}
            QWidget#resultWindow QPushButton {{
                min-height: 24px;
                border-radius: {_theme.RADIUS_MD};
                padding: 0 10px;
                font-size: 12px;
                background: {_theme.SURFACE_MUTED};
                border: none;
                color: {_theme.TEXT_SECONDARY};
            }}
            QWidget#resultWindow QPushButton:hover {{
                background: {_theme.SURFACE_HOVER};
                color: {_theme.PRIMARY};
            }}
            QWidget#resultWindow QPushButton#barCaptureButton,
            QWidget#resultWindow QPushButton#monitorButton,
            QWidget#resultWindow QPushButton#barToggleButton,
            QWidget#resultWindow QPushButton#closeButton,
            QLabel#dragHandle {{
                min-height: 0;
                max-height: 24px;
                padding: 0;
            }}
            QWidget#resultWindow QPushButton#primaryButton {{
                color: #ffffff;
                background: {_theme.PRIMARY};
                border: 1px solid {_theme.PRIMARY};
                font-weight: 600;
            }}
            QWidget#resultWindow QPushButton#primaryButton:hover {{ background: {_theme.PRIMARY_DARK}; border-color: {_theme.PRIMARY_DARK}; color: #ffffff; }}
            QWidget#resultWindow QPushButton#primaryButton:disabled {{ background: {_theme.SURFACE_MUTED}; border-color: transparent; color: {_theme.DISABLED}; }}
            QWidget#resultWindow QPushButton#moreButton {{
                color: {_theme.MUTED};
                background: transparent;
                border: 0;
                padding: 0 2px;
                font-size: 14px;
            }}
            QWidget#resultWindow QPushButton#moreButton:hover {{ color: {_theme.TEXT}; background: {_theme.SURFACE_MUTED}; }}
            QPushButton#moreButton::menu-indicator {{
                image: none;
                width: 0;
                height: 0;
            }}
            QWidget#resultWindow QPushButton#closeButton,
            QWidget#resultWindow QPushButton#barCaptureButton,
            QWidget#resultWindow QPushButton#monitorButton,
            QWidget#resultWindow QPushButton#barToggleButton {{
                background: transparent;
                border: 0;
                padding: 0;
                min-height: 0;
            }}
            QWidget#resultWindow QPushButton#closeButton:hover,
            QWidget#resultWindow QPushButton#barCaptureButton:hover,
            QWidget#resultWindow QPushButton#monitorButton:hover,
            QWidget#resultWindow QPushButton#barToggleButton:hover {{
                background: {_theme.SURFACE_MUTED};
                border-radius: {_theme.RADIUS_SM};
            }}
            QWidget#resultWindow QPushButton#monitorButton:checked {{
                background: {_theme.PRIMARY_SOFT};
                border-radius: {_theme.RADIUS_SM};
            }}
            QWidget#resultWindow QPushButton#barCaptureButton:disabled,
            QWidget#resultWindow QPushButton#barToggleButton:disabled {{ background: transparent; }}
            QLabel#dragHandle {{
                background: transparent;
                border: 0;
                padding: 0;
            }}
            QMenu#resultMenu {{
                color: {_theme.TEXT_SECONDARY};
                background: {_theme.CARD};
                border: 1px solid {_theme.BORDER};
                border-radius: {_theme.RADIUS_MD};
                padding: 5px;
            }}
            QMenu#resultMenu::item {{
                padding: 6px 18px 6px 10px;
                border-radius: {_theme.RADIUS_SM};
            }}
            QMenu#resultMenu::item:selected {{ background: {_theme.PRIMARY_SOFT}; color: {_theme.PRIMARY}; }}
            QTextBrowser#resultBody QScrollBar:vertical {{
                background: transparent;
                width: 6px;
                margin: 2px 0;
            }}
            QTextBrowser#resultBody QScrollBar::handle:vertical {{
                background: {_theme.SCROLLBAR_HANDLE};
                min-height: 24px;
                border-radius: 3px;
            }}
            QTextBrowser#resultBody QScrollBar::handle:vertical:hover {{ background: {_theme.SCROLLBAR_ACTIVE}; }}
            QTextBrowser#resultBody QScrollBar::add-line:vertical,
            QTextBrowser#resultBody QScrollBar::sub-line:vertical {{
                height: 0;
                background: transparent;
            }}
            QTextBrowser#resultBody QScrollBar::add-page:vertical,
            QTextBrowser#resultBody QScrollBar::sub-page:vertical {{
                background: transparent;
            }}
            """
        )

    def _document_stylesheet(self) -> str:
        # No per-class font-size overrides: the stylesheet's em units resolve
        # against the document's default font at layout time, so everything
        # (including the explanation's lead line) scales with A+/A-.
        return build_doc_stylesheet()

    def _refresh_document_font(self) -> None:
        document = self.text_browser.document()
        document.setDefaultStyleSheet(self._document_stylesheet())
        document.markContentsDirty(0, document.characterCount())

    def set_capture_icon(self, icon: QIcon) -> None:
        """Use the app icon on the bar's capture button (icon-only, compact)."""
        self.bar_capture_button.setIcon(icon)
        self.bar_capture_button.setIconSize(QSize(20, 20))

    def set_bar_mode(self, enabled: bool) -> None:
        """Switch between the classic popup and the persistent floating bar.

        Enabling does not change the expand state; callers decide whether the
        bar should start collapsed (see ``_show_float_bar``).
        """
        self._bar_mode = bool(enabled)
        if enabled:
            # Identical margins in both states keep the title-bar icons at the
            # exact same screen position while the window grows.
            self._outer_layout.setContentsMargins(0, 4, 0, 4)
            self._card_layout.setContentsMargins(6, 4, 6, 4)
            self._apply_width_bounds()
        else:
            self._expanded = True
            self._outer_layout.setContentsMargins(8, 8, 8, 8)
            self._card_layout.setContentsMargins(8, 4, 8, 8)
            self._apply_width_bounds()
        self._update_bar_ui()

    def _apply_width_bounds(self) -> None:
        if not self._bar_mode:
            self.setMaximumWidth(760)
            self.setMinimumWidth(380)
        elif self._expanded:
            if self._manual_size is not None:
                self.setMinimumWidth(MANUAL_MIN_WIDTH)
                self.setMaximumWidth(MANUAL_MAX_WIDTH)
            else:
                self.setMaximumWidth(760)
                self.setMinimumWidth(380)
        else:
            self.setMinimumWidth(BAR_WIDTH)
            self.setMaximumWidth(BAR_WIDTH)

    def set_expanded(self, expanded: bool) -> None:
        if not self._bar_mode:
            return
        self._expanded = bool(expanded)
        self._apply_width_bounds()
        if self._expanded and self._manual_size is not None:
            self.resize(*self._manual_size)
        self._update_bar_ui()
        self._fit_to_content()

    def toggle_expanded(self) -> None:
        if not self._has_result:
            return
        self.set_expanded(not self._expanded)

    def _update_bar_ui(self) -> None:
        if not self._bar_mode:
            self.bar_capture_button.setVisible(True)
            self.monitor_button.setVisible(True)
            self.bar_toggle_button.hide()
            self.drag_handle.hide()
            self.status_label.setVisible(not self._loading)
            self.conflict_banner.setVisible(not self._loading and self._conflict_info is not None)
            self.recalled_bar.setVisible(not self._loading and bool(self._recalled_memories))
            self.text_browser.setVisible(not self._loading)
            self.term_chips_bar.setVisible(not self._loading and bool(self._persisted_terms))
            self.tip_content.setVisible(not self._loading and bool(self.tip_content.text()))
            self.quick_followup_bar.setVisible(
                not self._loading and self._has_result and bool(self._source_text) and not self._show_retry
            )
            self.followup_input.setVisible(True)
            self.send_button.setVisible(True)
            self.retry_button.setVisible(self._show_retry)
            self.more_button.setVisible(True)
            return
        expanded = self._expanded
        self.status_label.setVisible(True)
        self.conflict_banner.setVisible(expanded and self._conflict_info is not None)
        self.recalled_bar.setVisible(expanded and bool(self._recalled_memories))
        self.text_browser.setVisible(expanded)
        self.term_chips_bar.setVisible(expanded and bool(self._persisted_terms))
        self.tip_content.setVisible(expanded and bool(self.tip_content.text()))
        self.quick_followup_bar.setVisible(
            expanded and self._has_result and bool(self._source_text) and not self._show_retry
        )
        self.followup_input.setVisible(expanded)
        self.send_button.setVisible(expanded)
        self.retry_button.setVisible(expanded and self._show_retry)
        self.more_button.setVisible(expanded)
        self.bar_capture_button.setVisible(True)
        self.bar_capture_button.setEnabled(not self._busy)
        self.monitor_button.setVisible(True)
        self.bar_toggle_button.setVisible(True)
        self.bar_toggle_button.setEnabled(self._has_result)
        self.bar_toggle_button.chevron_down = not expanded
        self.bar_toggle_button.update()
        self.drag_handle.setVisible(True)

    def show_loading(self) -> None:
        self.payload = {}
        self._stream_buffers = {"translation": "", "explanation": "", "learning_tip": ""}
        self._stream_terms = []
        self._set_persisted_terms([])
        self._set_recalled_memories([])
        self._set_conflict_hint(None, None)
        self._source_text = ""
        self._fit_width_peak = 0
        self._fit_height_peak = 0
        self._followup_anchor = None
        self._followup_sections = {"translation": "", "explanation": ""}
        self.text_browser.document().setTextWidth(-1)
        self.text_browser.setPlainText("")
        self._set_tip("")
        self.followup_input.clear()
        self._enter_loading()
        self._set_busy(True)
        self._has_result = False
        self._show_retry = False
        self._width_locked = False
        if self._bar_mode:
            self.set_expanded(False)
        self.status_label.setText("正在识别...")
        self._fit_to_content()
        if not self._bar_mode:
            self._move_near_cursor()
        self.show()
        self.raise_()

    def _enter_loading(self) -> None:
        self._loading = True
        self.conflict_banner.setVisible(False)
        self.recalled_bar.setVisible(False)
        self.text_browser.setVisible(False)
        self.term_chips_bar.setVisible(False)
        self.tip_content.setVisible(False)
        self.quick_followup_bar.setVisible(False)
        self.followup_input.setVisible(False)
        self.send_button.setVisible(False)
        self.retry_button.setVisible(False)
        self.more_button.setVisible(False)

    def _exit_loading(self) -> None:
        if not self._loading:
            return
        self._loading = False
        self.text_browser.setVisible(True)
        self.retry_button.setVisible(False)
        self._set_tip(self.tip_content.text())

    def _show_actions(self) -> None:
        self.followup_input.setVisible(True)
        self.send_button.setVisible(True)
        self.more_button.setVisible(True)

    def set_status(self, status: str) -> None:
        normalized = status.strip()
        if normalized in {"", "完成", "已完成", "就绪"}:
            self.status_label.setText("解析完成")
        else:
            self.status_label.setText(normalized)
        self.status_label.setVisible(True)
        self._fit_to_content()

    def append_stream_chunk(self, section: str, chunk: str) -> None:
        """Append a real provider delta, re-rendering both visible sections."""
        if section not in self._stream_buffers or not chunk:
            return
        self._stream_buffers[section] += chunk
        if section == "learning_tip":
            self._set_tip(self._stream_buffers["learning_tip"])
            self._fit_to_content()
            return
        if self._bar_mode and not self._expanded:
            self.set_expanded(True)
        self._exit_loading()
        self.text_browser.document().setTextWidth(-1)
        self.text_browser.setHtml(
            build_result_html(
                translation=self._stream_buffers["translation"],
                explanation=self._stream_buffers["explanation"],
                source_text=self._source_text,
                terms=self._stream_terms,
            )
        )
        self._fit_to_content()

    def set_stream_terms(self, terms: list[dict]) -> None:
        if not isinstance(terms, list):
            return
        self._stream_terms = [term for term in terms if isinstance(term, dict)]
        if self._bar_mode and not self._expanded:
            self.set_expanded(True)
        self._exit_loading()
        self.text_browser.document().setTextWidth(-1)
        self.text_browser.setHtml(
            build_result_html(
                translation=self._stream_buffers["translation"],
                explanation=self._stream_buffers["explanation"],
                source_text=self._source_text,
                terms=self._stream_terms,
            )
        )
        self._fit_to_content()

    def set_source_text(self, source_text: str) -> None:
        self._source_text = source_text or ""

    def set_result(self, payload: dict) -> None:
        self.payload = dict(payload)
        self._source_text = str(payload.get("source_text") or "")
        self._exit_loading()
        error = str(payload.get("error") or "").strip()
        if error:
            self._render_error(payload, error)
            self._set_persisted_terms([])
            self._set_recalled_memories([])
            self._set_conflict_hint(None, None)
            self.set_status(error if len(error) <= 60 else error[:57] + "...")
        else:
            self.text_browser.document().setTextWidth(-1)
            self.text_browser.setHtml(
                build_result_html(
                    translation=str(payload.get("translation") or ""),
                    explanation=str(payload.get("explanation") or ""),
                    source_text=str(payload.get("source_text") or ""),
                    terms=payload.get("terms") if isinstance(payload.get("terms"), list) else [],
                )
            )
            self._set_persisted_terms(
                payload.get("persisted_terms")
                if isinstance(payload.get("persisted_terms"), list)
                else []
            )
            self._set_recalled_memories(
                payload.get("recalled_memories")
                if isinstance(payload.get("recalled_memories"), list)
                else []
            )
            self._set_conflict_hint(
                payload.get("direction_hint") if isinstance(payload.get("direction_hint"), dict) else None,
                payload.get("capture_id"),
            )
            self._set_tip(str(payload.get("learning_tip") or ""))
            self.set_status("完成")
        capture_id = self.payload.get("capture_id")
        self._show_retry = bool(error) and isinstance(capture_id, int) and capture_id > 0
        self._set_busy(False)
        self._has_result = True
        if self._bar_mode:
            self.set_expanded(True)
        else:
            self._update_bar_ui()
            self._show_actions()
        self._fit_to_content()
        if not self.isVisible():
            self._move_near_cursor()
            self.show()
            self.raise_()

    def _render_error(self, payload: dict, error: str) -> None:
        parts = [
            '<div class="meta-label">错误</div>',
            f'<div class="body-line" style="color:{_theme.DANGER};">{html.escape(error)}</div>',
        ]
        partial_translation = str(payload.get("partial_translation") or "").strip()
        partial_explanation = str(payload.get("partial_explanation") or "").strip()
        if partial_translation:
            parts.append('<div class="meta-label">已获取的翻译</div>')
            parts.append(            render_lines(partial_translation))
        if partial_explanation:
            parts.append('<div class="meta-label">已获取的解释</div>')
            parts.append(            render_lines(partial_explanation))
        source_text = str(payload.get("source_text") or "").strip()
        if source_text:
            parts.append('<div class="meta-label">OCR 原文</div>')
            parts.append(            render_lines(source_text))
        self.text_browser.document().setTextWidth(-1)
        self.text_browser.setHtml("".join(parts))
        self._set_tip("")

    def begin_followup(self) -> None:
        self._followup_sections = {"translation": "", "explanation": ""}
        self.status_label.setText("正在追问...")
        self.status_label.show()
        self.retry_button.hide()
        self._set_busy(True)
        self._width_locked = True
        cursor = self.text_browser.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self._followup_anchor = cursor.position()
        cursor.insertHtml(self._followup_block_html(pending=True))
        self.text_browser.setTextCursor(cursor)
        self._fit_to_content()

    def append_followup_chunk(self, section: str, chunk: str) -> None:
        if section not in self._followup_sections or not chunk:
            return
        self._followup_sections[section] += chunk
        if self._followup_anchor is None:
            return
        self._update_followup_block(
            translation=self._followup_sections["translation"],
            explanation=self._followup_sections["explanation"],
        )
        self._fit_to_content()

    def show_followup_error(self, message: str) -> None:
        if self._followup_anchor is not None:
            self._update_followup_block(
                translation=self._followup_sections["translation"],
                explanation=self._followup_sections["explanation"],
                error=message,
            )
        else:
            self.set_status(message)
        self.set_status(message if len(message) <= 60 else message[:57] + "...")
        self._set_busy(False)
        self._fit_to_content()

    def append_followup_result(self, payload: dict) -> None:
        self.payload.update(payload)
        if self._followup_anchor is None:
            explanation = str(payload.get("explanation") or "").strip()
            if explanation:
                cursor = self.text_browser.textCursor()
                cursor.movePosition(cursor.MoveOperation.End)
                cursor.insertBlock()
                cursor.insertHtml(
                    '<div class="meta-label">追问回答</div>'
                    + render_lines(explanation)
                )
                self.text_browser.setTextCursor(cursor)
        else:
            self._update_followup_block(
                translation=str(payload.get("translation") or ""),
                explanation=str(payload.get("explanation") or ""),
            )
        self.set_status("完成")
        self._set_busy(False)
        self._fit_to_content()

    def _followup_block_html(
        self,
        translation: str = "",
        explanation: str = "",
        *,
        pending: bool = False,
        error: str = "",
    ) -> str:
        parts = ['<div class="meta-label">追问回答</div>']
        if translation:
            parts.append('<div class="meta-label">翻译</div>')
            parts.append(render_lines(translation))
        if explanation:
            parts.append(render_lines(explanation))
        if error:
            parts.append(
                f'<div class="body-line" style="color:{_theme.DANGER};">{html.escape(error)}</div>'
            )
        elif not translation and not explanation:
            if pending:
                parts.append(
                    f'<div class="body-line" style="color:{_theme.MUTED};">思考中…</div>'
                )
            else:
                parts.append(compose_html("没有可显示的结果。", ""))
        return "".join(parts)

    def _update_followup_block(self, **kwargs) -> None:
        cursor = self.text_browser.textCursor()
        cursor.setPosition(self._followup_anchor)
        cursor.movePosition(cursor.MoveOperation.End, cursor.MoveMode.KeepAnchor)
        cursor.removeSelectedText()
        self._followup_anchor = cursor.position()
        cursor.insertHtml(self._followup_block_html(**kwargs))
        self.text_browser.setTextCursor(cursor)

    def adjust_text_size(self, delta: int) -> None:
        current = self._font_size
        size = max(MIN_RESULT_FONT_SIZE, min(MAX_RESULT_FONT_SIZE, current + delta))
        if size == current:
            return
        self._font_size = size
        font = self.text_browser.font()
        font.setPixelSize(size)
        self.text_browser.setFont(font)
        self.text_browser.document().setDefaultFont(font)
        self._refresh_document_font()
        self._apply_style()
        self.font_size_changed.emit(size)
        self._fit_width_peak = 0
        self._fit_height_peak = 0
        self._fit_to_content()

    def _copy_text(self) -> None:
        parts = [self.text_browser.toPlainText().strip()]
        if self.tip_content.text().strip():
            parts.append(self.tip_content.text().strip())
        QApplication.clipboard().setText("\n".join(part for part in parts if part))

    def _copy_source_text(self) -> None:
        text = str(self.payload.get("source_text") or self._source_text or "").strip()
        if text:
            QApplication.clipboard().setText(text)
            self.set_status("已复制原文")

    def _copy_translation(self) -> None:
        text = str(self.payload.get("translation") or "").strip()
        if text:
            QApplication.clipboard().setText(text)
            self.set_status("已复制译文")

    def _send_quick_followup(self, prompt: str) -> None:
        if self._busy:
            return
        source_text = str(self.payload.get("source_text") or self._source_text or "").strip()
        if not source_text:
            return
        self.request_followup.emit(source_text, prompt, "custom")

    def _send_followup(self) -> None:
        if self._busy:
            return
        question = self.followup_input.text().strip()
        source_text = str(self.payload.get("source_text") or "").strip()
        if not question:
            return
        if not source_text:
            self.set_status("当前结果没有可追问的 OCR 原文。")
            return
        self.followup_input.clear()
        self.request_followup.emit(source_text, question, "custom")

    def _send_retry(self) -> None:
        capture_id = self.payload.get("capture_id")
        if isinstance(capture_id, int) and capture_id > 0:
            self.request_retry.emit(capture_id)

    def _set_persisted_terms(self, terms: list[dict]) -> None:
        self._persisted_terms = [
            item for item in terms if isinstance(item, dict) and isinstance(item.get("id"), int)
        ][:5]
        self._term_chip_buttons.clear()
        while self._term_chips_layout.count():
            child = self._term_chips_layout.takeAt(0)
            widget = child.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        if not self._persisted_terms:
            self.term_chips_bar.hide()
            return
        for item in self._persisted_terms:
            term_id = int(item["id"])
            term_name = str(item.get("term") or "").strip()
            favorite = bool(item.get("favorite"))
            chip = QPushButton(f"{'★' if favorite else '☆'} {term_name}")
            chip.setObjectName("termFavChip")
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.setProperty("term_id", term_id)
            chip.setProperty("favorite", favorite)
            chip.setToolTip("点击收藏或取消收藏，收藏后自动进入复习队列")
            chip.clicked.connect(
                lambda _checked=False, tid=term_id: self._on_term_chip_clicked(tid)
            )
            self._term_chips_layout.addWidget(chip)
            self._term_chip_buttons[term_id] = chip
        self._term_chips_layout.addStretch(1)
        self.term_chips_bar.setVisible(not self._loading and (not self._bar_mode or self._expanded))

    def _on_term_chip_clicked(self, term_id: int) -> None:
        chip = self._term_chip_buttons.get(term_id)
        if chip is None:
            return
        target = not bool(chip.property("favorite"))
        self.update_term_favorite(term_id, target)
        self.toggle_term_favorite.emit(term_id, target)

    def update_term_favorite(self, term_id: int, favorite: bool) -> None:
        for item in self._persisted_terms:
            if int(item["id"]) == term_id:
                item["favorite"] = bool(favorite)
        chip = self._term_chip_buttons.get(term_id)
        if chip is None:
            return
        term_name = chip.text().lstrip("★☆ ").strip()
        chip.setText(f"{'★' if favorite else '☆'} {term_name}")
        chip.setProperty("favorite", bool(favorite))
        chip.style().unpolish(chip)
        chip.style().polish(chip)

    def _set_conflict_hint(self, hint: dict | None, capture_id: object) -> None:
        if (
            hint
            and hint.get("conflict")
            and hint.get("detected_domain")
            and isinstance(capture_id, int)
            and capture_id > 0
        ):
            detected_domain = str(hint["detected_domain"])
            detected_scene = str(hint.get("detected_scene") or "通用")
            self._conflict_info = (detected_domain, detected_scene, capture_id)
            self.conflict_label.setText(f"识别为「{detected_domain}」方向，与当前方向不同")
            self.conflict_banner.setVisible(
                not self._loading and (not self._bar_mode or self._expanded)
            )
        else:
            self._conflict_info = None
            self.conflict_banner.hide()

    def _on_conflict_switch_clicked(self) -> None:
        if self._conflict_info is None:
            return
        domain, scene, capture_id = self._conflict_info
        self._set_conflict_hint(None, None)
        self.switch_direction_and_retry.emit(domain, scene, capture_id)

    def _set_recalled_memories(self, memories: list[dict]) -> None:
        self._recalled_memories = [m for m in memories if isinstance(m, dict) and m.get("label")][:3]
        while self._recalled_layout.count():
            child = self._recalled_layout.takeAt(0)
            widget = child.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        if not self._recalled_memories:
            self.recalled_bar.hide()
            return
        prefix = QLabel("关联已学")
        prefix.setObjectName("recalledPrefix")
        self._recalled_layout.addWidget(prefix)
        for item in self._recalled_memories:
            label = str(item.get("label") or "").strip()
            if len(label) > 22:
                label = label[:21] + "…"
            chip = QPushButton(label)
            chip.setObjectName("recalledChip")
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.setToolTip(str(item.get("summary") or label))
            if item.get("kind") == "term" and isinstance(item.get("term_id"), int):
                tid = int(item["term_id"])
                chip.clicked.connect(lambda _c=False, t=tid: self.open_recalled_term.emit(t))
            elif item.get("kind") == "capture" and isinstance(item.get("capture_id"), int):
                cid = int(item["capture_id"])
                chip.clicked.connect(lambda _c=False, c=cid: self.open_recalled_capture.emit(c))
            self._recalled_layout.addWidget(chip)
        self._recalled_layout.addStretch(1)
        self.recalled_bar.setVisible(not self._loading and (not self._bar_mode or self._expanded))

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.followup_input.setEnabled(not busy)
        self.send_button.setEnabled(not busy)
        self.bar_capture_button.setEnabled(not busy)
        for btn in self._quick_followup_buttons:
            btn.setEnabled(not busy)

    def _fit_to_content(self) -> None:
        screen = (
            QApplication.screenAt(self.frameGeometry().center())
            or QApplication.screenAt(QCursor.pos())
            or QApplication.primaryScreen()
        )
        available = screen.availableGeometry() if screen is not None else None
        available_width = available.width() if available is not None else 1280
        available_height = available.height() if available is not None else 800
        old_rect = self.geometry()

        if self._bar_mode and not self._expanded:
            anchor = self._bar_anchor_rect or old_rect
            self._outer_layout.activate()
            self._card_layout.activate()
            self.adjustSize()
            height = max(30, min(48, self.sizeHint().height()))
            x = anchor.left()
            y = anchor.top()
            if available is not None:
                x = max(available.left(), min(x, available.right() - BAR_WIDTH + 1))
                y = max(available.top(), min(y, available.bottom() - height + 1))
            self.setGeometry(x, y, BAR_WIDTH, height)
            if self._bar_anchor_rect is None:
                self._bar_anchor_rect = self.geometry()
            return

        if self._loading:
            self._outer_layout.activate()
            self._card_layout.activate()
            self.adjustSize()
            width = max(200, min(300, self.sizeHint().width()))
            self.resize(width, self.height())
            return

        if self._manual_size is not None:
            # User-sized: keep the geometry; just re-wrap at the viewport
            # width so streaming content never fights the manual size.
            self.text_browser.setMinimumHeight(40)
            self.text_browser.setMaximumHeight(720)
            self._outer_layout.activate()
            self._card_layout.activate()
            self.text_browser.document().setTextWidth(
                max(1, self.text_browser.viewport().width())
            )
            return

        # 6 (outer shadow margin) * 2 + 6+6 (card margins) + 2*2 (doc margins)
        horizontal_padding = 28
        document = self.text_browser.document()
        max_width = min(500, available_width - 40)
        anchor_ref = self._bar_anchor_rect or old_rect
        if self._width_locked:
            # Follow-ups keep the settled width; only the height may grow.
            target_width = self._fit_width_peak
        else:
            ideal = int(document.idealWidth())
            target_width = min(max_width, max(380, ideal + horizontal_padding))
            target_width = max(340, target_width)
            self._fit_width_peak = max(self._fit_width_peak, target_width)
            target_width = self._fit_width_peak

        # Resize and lay out synchronously, then expose only the final geometry
        # to Qt's normal event loop. Pumping the event loop between these steps
        # both flashes the translucent window on every chunk and can re-enter
        # this method recursively via queued stream signals (stack overflow).
        # ``adjustSize()`` is also avoided: it resizes to the layout's
        # totalSizeHint (narrower than the target width), causing a shrink/
        # regrow flash on every chunk.
        self.resize(target_width, self.height())
        self._outer_layout.activate()
        self._card_layout.activate()
        viewport_width = self.text_browser.viewport().width()
        effective_width = max(1, min(viewport_width, target_width - horizontal_padding - 8) if viewport_width > 0 else target_width - horizontal_padding - 8)
        document.setTextWidth(effective_width)
        height = int(document.size().height()) + 12
        max_body_height = max(180, min(560, int(available_height * 0.55)))
        self._fit_height_peak = max(self._fit_height_peak, min(max_body_height, height))
        self.text_browser.setMaximumHeight(max_body_height)
        self.text_browser.setFixedHeight(max(72, self._fit_height_peak))
        self._card_layout.invalidate()
        card_hint = self._card_layout.totalSizeHint()
        final_height = (
            self._outer_layout.contentsMargins().top()
            + self._outer_layout.contentsMargins().bottom()
            + card_hint.height()
        )
        self.resize(target_width, final_height)
        if available is not None and self.isVisible():
            if self._bar_mode:
                self._anchor_to_edges(anchor_ref, available)
            else:
                if self.x() + self.width() > available.right():
                    self.move(available.right() - self.width() + 1, self.y())
                if self.y() + self.height() > available.bottom():
                    self.move(self.x(), available.bottom() - self.height() + 1)

    def _anchor_to_edges(self, ref_rect, available) -> None:
        """Keep the bar's top-left anchored; clamp only to stay on screen.

        No edge-reversal: the window always grows right/down from the bar, and
        the user positions the bar wherever the window should appear.
        """
        x = ref_rect.left()
        y = ref_rect.top()
        x = max(available.left(), min(x, available.right() - self.width() + 1))
        y = max(available.top(), min(y, available.bottom() - self.height() + 1))
        self.move(x, y)

    def _set_tip(self, text: str) -> None:
        tip = compact_line_breaks(text)
        self.tip_content.setText(tip)
        self.tip_content.setVisible(
            bool(tip)
            and not self._loading
            and (not self._bar_mode or self._expanded)
        )
        self._fit_to_content()

    def _move_near_cursor(self) -> None:
        point = QCursor.pos() + QPoint(16, 18)
        screen = QApplication.screenAt(point) or QApplication.primaryScreen()
        if screen is None:
            self.move(point)
            return
        geometry = screen.availableGeometry()
        size = self.sizeHint()
        x = min(max(point.x(), geometry.left()), geometry.right() - size.width())
        y = min(max(point.y(), geometry.top()), geometry.bottom() - size.height())
        self.move(x, y)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            if self._bar_mode and self._expanded:
                edge = self._hit_resize_edge(event.position().toPoint())
                if edge:
                    self._start_resize(edge, event.globalPosition().toPoint())
                    return
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._resize_edge is not None:
            self._apply_resize(event.globalPosition().toPoint())
            return
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            return
        if self._bar_mode and self._expanded:
            edge = self._hit_resize_edge(event.position().toPoint())
            self.setCursor(self._resize_cursor(edge) if edge else Qt.CursorShape.ArrowCursor)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._resize_edge is not None:
            self._finish_resize()
            return
        if self._drag_offset is not None:
            if self._bar_mode and not self._expanded:
                self._bar_anchor_rect = self.geometry()
                self.position_changed.emit(self.x(), self.y())
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def _hit_resize_edge(self, pos: QPoint) -> str | None:
        rect = self.rect()
        left = pos.x() <= rect.left() + _RESIZE_MARGIN
        right = pos.x() >= rect.right() - _RESIZE_MARGIN
        top = pos.y() <= rect.top() + _RESIZE_MARGIN
        bottom = pos.y() >= rect.bottom() - _RESIZE_MARGIN
        if top and left:
            return "top-left"
        if top and right:
            return "top-right"
        if bottom and left:
            return "bottom-left"
        if bottom and right:
            return "bottom-right"
        if left:
            return "left"
        if right:
            return "right"
        if top:
            return "top"
        if bottom:
            return "bottom"
        return None

    def _resize_cursor(self, edge: str | None):
        return _RESIZE_CURSORS.get(edge, Qt.CursorShape.ArrowCursor)

    def _start_resize(self, edge: str, global_pos: QPoint) -> None:
        self._resize_edge = edge
        self._resize_start = (global_pos, self.geometry())
        self.setCursor(self._resize_cursor(edge))

    def _apply_resize(self, global_pos: QPoint) -> None:
        if self._resize_edge is None or self._resize_start is None:
            return
        start_pos, start_geo = self._resize_start
        delta = global_pos - start_pos
        edge = self._resize_edge
        x, y, w, h = start_geo.x(), start_geo.y(), start_geo.width(), start_geo.height()
        if "left" in edge:
            w -= delta.x()
        if "right" in edge:
            w += delta.x()
        if "top" in edge:
            h -= delta.y()
        if "bottom" in edge:
            h += delta.y()
        w = max(MANUAL_MIN_WIDTH, min(MANUAL_MAX_WIDTH, w))
        h = max(MANUAL_MIN_HEIGHT, min(MANUAL_MAX_HEIGHT, h))
        if "left" in edge:
            x = start_geo.right() - w + 1
        if "top" in edge:
            y = start_geo.bottom() - h + 1
        self.setGeometry(x, y, w, h)

    def _finish_resize(self) -> None:
        if self._resize_edge is None:
            return
        self._resize_edge = None
        self._resize_start = None
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self._manual_size = (self.width(), self.height())
        self._apply_width_bounds()
        screen = QApplication.screenAt(self.frameGeometry().center()) or QApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            g = self.geometry()
            x = max(avail.left(), min(g.x(), avail.right() - g.width() + 1))
            y = max(avail.top(), min(g.y(), avail.bottom() - g.height() + 1))
            self.move(x, y)
        self.size_changed.emit(self.width(), self.height())

    def set_manual_size(self, width: int, height: int) -> None:
        """Apply a persisted manual size (loaded from settings)."""
        self._manual_size = (int(width), int(height))
        self._apply_width_bounds()
        if self._bar_mode and self._expanded:
            self.resize(*self._manual_size)
            self._fit_to_content()

    def reset_size(self) -> None:
        """Return to auto-fitting the window to the content."""
        if self._manual_size is None:
            return
        self._manual_size = None
        self._fit_width_peak = 0
        self._fit_height_peak = 0
        self._apply_width_bounds()
        if self._bar_mode and self._expanded:
            self._fit_to_content()
        self.size_reset.emit()

    def home_position(self) -> tuple[int, int]:
        """The collapsed bar's stable home position (fallback: current)."""
        if self._bar_anchor_rect is not None:
            return self._bar_anchor_rect.x(), self._bar_anchor_rect.y()
        return self.x(), self.y()

    def set_home_position(self, x: int, y: int) -> None:
        """Move the collapsed bar and record it as the stable home."""
        self.move(int(x), int(y))
        if self._bar_mode and not self._expanded:
            self._bar_anchor_rect = self.geometry()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            if self._bar_mode and self._expanded:
                self.set_expanded(False)
            else:
                self.close()
            return
        super().keyPressEvent(event)

    def force_close(self) -> None:
        self.close()

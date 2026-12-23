"""设计系统：FlClash 风格统一 token、矢量图标与公共组件。

规则：
- 所有颜色 / 圆角 / 间距 / 字号 / 字体均从本模块引用，禁止业务代码写裸色值。
- 表面层级靠色调明度差（冷瓷灰底 BG + 浅灰侧栏 SIDEBAR_BG + 纯白大圆角卡片 CARD），
  减少生硬灰框线，贴近 Material You + Apple HIG 的轻盈质感。
- 圆角 4 级：sm(8px) / md(12px) / lg(16px) / pill(18px)。
- 字号 4 级：micro(12px) / body(13px) / title(16px) / heading(20px)。
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPalette, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QLabel,
    QPushButton,
    QWidget,
)

# ---- 色板（FlClash 风格：冷瓷灰画布 + 纯白大圆角卡片 + 清亮主蓝） ----
PRIMARY = "#0A7AFF"          # 清亮主蓝（主按钮 / 选中指示 / 开关开启态）
PRIMARY_DARK = "#0062D6"     # 主色悬停 / 按下
PRIMARY_SOFT = "#E8F2FF"     # 浅蓝柔和底（选中项 / 轻量徽章）
PRIMARY_BORDER = "#C5DFFF"   # 浅蓝细描边（需强调的浅蓝徽章）

TEXT = "#111827"             # 主文字
TEXT_SECONDARY = "#374151"   # 正文 / 次级文字
MUTED = "#6B7280"            # 元数据 / 说明
DISABLED = "#9CA3AF"         # 禁用文字

BG = "#F2F4F8"               # 页面冷瓷灰底色
SIDEBAR_BG = "#EBEEF4"       # 左侧导航栏柔和浅灰底
SIDEBAR_ACTIVE = "#DCE4F0"   # 侧栏激活项胶囊底
CARD = "#FFFFFF"             # 纯白卡片表面
SURFACE_MUTED = "#EEF1F6"    # 柔灰填充底（输入框 / 次级按钮 / 分段外轨）
SURFACE_HOVER = "#E4E9F2"    # 柔灰悬停底

BORDER = "#E4E8F0"           # 细腻结构边
BORDER_LIGHT = "#EEF1F6"     # 行内弱分隔线
CARD_BORDER = "#EAEFF6"      # 卡片极淡边缘（保证低对比显示器也有轮廓）
SCROLLBAR_HANDLE = "#CBD3DF" # 默认滚动条滑块
SCROLLBAR_ACTIVE = "#8AB8FF" # 浮层/阅读区滚动条滑块

DANGER = "#DC2626"           # 危险红
DANGER_SOFT = "#FEF2F2"      # 危险浅红底
DANGER_BORDER = "#FECACA"    # 危险浅红边
SUCCESS = "#15803D"          # 成功深绿
SUCCESS_SOFT = "#DCFCE7"     # 成功薄荷绿胶囊底（FlClash "运行中 / 优" 同款质感）
SUCCESS_BORDER = "#BBF7D0"   # 成功浅绿边
WARNING = "#B45309"          # 提示琥珀深色
WARNING_SOFT = "#FEF3C7"     # 提示柔和琥珀底
WARNING_BORDER = "#FDE68A"   # 提示浅琥珀边

# ---- 图表色板 ----
# 热力图：主蓝 5 级色阶（0=空格子，1-4 由浅到深）
CHART_HEAT_LEVELS = ["#EAEEF5", "#CBE2FF", "#7BB6FF", "#0A7AFF", "#0056C4"]
# 分类图：主色领衔的清爽柔和色，末档为"其他"灰
CHART_CATEGORICAL = ["#0A7AFF", "#22C55E", "#F59E0B", "#8B5CF6", "#06B6D4", "#9CA3AF"]

# ---- 圆角 ----
RADIUS_SM = "8px"            # 紧凑标签 / 内部徽章
RADIUS_MD = "12px"           # 按钮 / 输入框 / 列表项 / 导航项
RADIUS_LG = "16px"           # 卡片 / 面板 / 悬浮窗
RADIUS_PILL = "18px"         # 全胶囊筛选 / 徽章 / 分段轨

# ---- 字号 ----
FONT_MICRO = "12px"          # 元数据 / 状态
FONT_BODY = "13px"           # 正文
FONT_TITLE = "16px"          # 页头 / 标题
FONT_HEADING = "20px"        # 卡片主标题 / 大号指标

# ---- 字体 ----
# 仅引用系统已安装字体，不随应用打包或分发字体文件。
# 中文 UI 优先使用完整覆盖中文字形的字体，避免用西文字体度量、再回退绘制中文。
UI_FONT_FAMILIES = [
    "Source Han Sans CN",
    "Noto Sans SC",
    "Microsoft YaHei UI",
    "Microsoft YaHei",
    "Segoe UI",
    "Arial",
]
UI_FONT_QSS = ", ".join(f'"{family}"' for family in UI_FONT_FAMILIES)


# ---------------------------------------------------------------------------
# QSS 生成器（统一入口，避免业务页面内联重复样式）
# ---------------------------------------------------------------------------


def button_qss(
    base: str = SURFACE_MUTED,
    *,
    border: str = "transparent",
    hover_border: str = "transparent",
) -> str:
    """统一圆角按钮 QSS：默认柔灰填充（卡片内），可传白底细边（画布上）。"""
    return f"""
    QPushButton {{
        background: {base};
        border: 1px solid {border};
        border-radius: {RADIUS_MD};
        padding: 6px 14px;
        color: {TEXT_SECONDARY};
        font-weight: 500;
    }}
    QPushButton:hover {{
        background: {PRIMARY_SOFT};
        border-color: {hover_border};
        color: {PRIMARY};
    }}
    QPushButton:pressed {{
        background: {SIDEBAR_ACTIVE};
        color: {PRIMARY_DARK};
    }}
    QPushButton:checked {{
        background: {PRIMARY};
        border-color: {PRIMARY};
        color: #ffffff;
    }}
    QPushButton:disabled {{
        background: {SURFACE_MUTED};
        color: {DISABLED};
        border-color: transparent;
    }}
    """


def link_button_qss() -> str:
    """轻量文字链接按钮（学习页来源 / 相关知识 / 复习回看出处共用）。"""
    return f"""
    QPushButton {{
        background: transparent;
        border: none;
        padding: 2px 4px;
        border-radius: {RADIUS_SM};
        color: {PRIMARY};
        text-align: left;
        font-weight: 500;
    }}
    QPushButton:hover {{
        background: {PRIMARY_SOFT};
        color: {PRIMARY_DARK};
    }}
    QPushButton:pressed {{
        color: {PRIMARY_DARK};
    }}
    """


def badge_qss(tone: str = "neutral") -> str:
    """FlClash 风格无硬边框柔彩胶囊徽章（圆角不超过半高，确保 Qt 稳定圆角裁切）。"""
    tones = {
        "neutral": (SURFACE_MUTED, TEXT_SECONDARY),
        "primary": (PRIMARY_SOFT, PRIMARY_DARK),
        "success": (SUCCESS_SOFT, SUCCESS),
        "warning": (WARNING_SOFT, WARNING),
        "danger": (DANGER_SOFT, DANGER),
    }
    bg, fg = tones.get(tone, tones["neutral"])
    return (
        f"background: {bg}; color: {fg}; border: 1px solid {bg}; "
        f"border-radius: 8px; padding: 3px 9px; "
        f"font-size: {FONT_MICRO}; font-weight: 600;"
    )


def nav_qss() -> str:
    """子导航（如设置页侧栏）：无边框圆角胶囊，选中浅蓝底。"""
    return f"""
    QPushButton {{
        text-align: left;
        padding: 8px 12px;
        border: 0;
        border-radius: {RADIUS_MD};
        background: transparent;
        color: {TEXT_SECONDARY};
        font-weight: 500;
    }}
    QPushButton:hover {{
        background: {SURFACE_HOVER};
        color: {TEXT};
    }}
    QPushButton:checked {{
        background: {CARD};
        color: {PRIMARY};
        font-weight: 600;
    }}
    """


def card_qss(object_name: str = "card") -> str:
    """FlClash 风格纯白大圆角卡片：以明度差浮出，极淡微边保证轮廓清晰。"""
    return f"""
    QFrame#{object_name} {{
        background: {CARD};
        border: 1px solid {CARD_BORDER};
        border-radius: {RADIUS_LG};
    }}
    """


def create_card(object_name: str = "card") -> QFrame:
    """统一创建纯白大圆角卡片，替代散落在各页面的 _card / _build_card。"""
    frame = QFrame()
    frame.setObjectName(object_name)
    frame.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    frame.setStyleSheet(card_qss(object_name))
    return frame


def section_title(text: str, *, accent: bool = True) -> QLabel:
    """统一卡片/区块标题，替代各页面重复的 _card_title / _field_title / _section_label。"""
    label = QLabel(text)
    if accent:
        label.setStyleSheet(
            f"color: {TEXT}; background: transparent; "
            f"border-left: 3px solid {PRIMARY}; padding-left: 8px; "
            "font-weight: 600;"
        )
    else:
        label.setStyleSheet(
            f"color: {TEXT}; background: transparent; font-weight: 600;"
        )
    label.setFixedHeight(22)
    label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    return label


def input_qss() -> str:
    """柔底圆角输入控件：默认浅灰柔和填充，聚焦切纯白并亮起主蓝描边。"""
    return f"""
    QLineEdit, QTextEdit, QTextBrowser, QPlainTextEdit {{
        background: {SURFACE_MUTED};
        border: 1px solid transparent;
        border-radius: {RADIUS_MD};
        padding: 6px 10px;
        color: {TEXT};
        selection-background-color: {PRIMARY};
        selection-color: #ffffff;
    }}
    QLineEdit:hover, QTextEdit:hover, QPlainTextEdit:hover {{
        background: {SURFACE_HOVER};
    }}
    QLineEdit:focus, QTextEdit:focus, QTextBrowser:focus, QPlainTextEdit:focus {{
        background: {CARD};
        border: 1px solid {PRIMARY};
    }}
    """


def overlay_scrollbar_qss(object_name: str) -> str:
    """统一浮层滚动条样式，消除散落的硬编码色值。"""
    return f"""
    QScrollBar#{object_name} {{
        border: none;
        background: transparent;
        margin: 0;
    }}
    QScrollBar#{object_name}::handle:vertical {{
        background: transparent;
        border-radius: 2px;
        min-height: 24px;
    }}
    QScrollBar#{object_name}::handle:vertical[active="true"] {{
        background: {SCROLLBAR_ACTIVE};
    }}
    QScrollBar#{object_name}::add-line:vertical,
    QScrollBar#{object_name}::sub-line:vertical {{
        width: 0;
        height: 0;
        border: none;
    }}
    """


def thin_browser_qss(object_name: str) -> str:
    """阅读区域透明 QTextBrowser + 细柔滚动条样式。"""
    return f"""
    QTextBrowser#{object_name} {{
        background: transparent;
        border: none;
        padding: 0;
    }}
    QTextBrowser#{object_name} QScrollBar:vertical {{
        width: 6px;
        background: transparent;
        margin: 2px 0;
    }}
    QTextBrowser#{object_name} QScrollBar::handle:vertical {{
        background: {SCROLLBAR_HANDLE};
        border-radius: 3px;
        min-height: 24px;
    }}
    QTextBrowser#{object_name} QScrollBar::handle:vertical:hover {{
        background: {SCROLLBAR_ACTIVE};
    }}
    QTextBrowser#{object_name} QScrollBar::add-line:vertical,
    QTextBrowser#{object_name} QScrollBar::sub-line:vertical,
    QTextBrowser#{object_name} QScrollBar::add-page:vertical,
    QTextBrowser#{object_name} QScrollBar::sub-page:vertical {{
        height: 0;
        border: none;
        background: transparent;
    }}
    """


APP_STYLE = f"""
QMainWindow, QWidget {{
    background: {BG};
    color: {TEXT};
    font-family: {UI_FONT_QSS};
}}
QLabel {{
    background: transparent;
}}
{input_qss()}
QComboBox {{
    background: {SURFACE_MUTED};
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 5px 18px 5px 9px;
    color: {TEXT_SECONDARY};
    min-height: 20px;
}}
QComboBox:hover {{
    background: {SURFACE_HOVER};
}}
QComboBox:focus {{
    background: {CARD};
    border: 1px solid {PRIMARY};
}}
QComboBox::drop-down {{
    border: none;
    width: 18px;
}}
QComboBox::down-arrow {{
    image: none;
    width: 0px;
    height: 0px;
    border: none;
}}
QComboBox QAbstractItemView {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: {RADIUS_MD};
    outline: 0;
    padding: 4px;
}}
QComboBox QAbstractItemView::item {{
    min-height: 26px;
    padding: 4px 10px;
    border-radius: {RADIUS_SM};
    color: {TEXT_SECONDARY};
    background: transparent;
}}
QComboBox QAbstractItemView::item:hover,
QComboBox QAbstractItemView::item:selected {{
    background: {PRIMARY_SOFT};
    color: {PRIMARY};
}}
QComboBox QAbstractItemView QScrollBar:vertical {{
    background: transparent;
    width: 6px;
    margin: 2px 2px 2px 0;
}}
QComboBox QAbstractItemView QScrollBar::handle:vertical {{
    background: {SCROLLBAR_HANDLE};
    border-radius: 3px;
    min-height: 24px;
}}
QComboBox QAbstractItemView QScrollBar::handle:vertical:hover {{
    background: {DISABLED};
}}
QComboBox QAbstractItemView QScrollBar::add-line:vertical,
QComboBox QAbstractItemView QScrollBar::sub-line:vertical,
QComboBox QAbstractItemView QScrollBar::add-page:vertical,
QComboBox QAbstractItemView QScrollBar::sub-page:vertical {{
    height: 0;
    border: none;
    background: transparent;
}}
{button_qss(base=CARD, border=BORDER, hover_border=PRIMARY_BORDER)}
QPushButton#primaryButton {{
    background: {PRIMARY};
    color: #ffffff;
    border: 1px solid {PRIMARY};
    border-radius: {RADIUS_MD};
    font-weight: 600;
}}
QPushButton#primaryButton:hover {{
    background: {PRIMARY_DARK};
    border-color: {PRIMARY_DARK};
    color: #ffffff;
}}
QPushButton#primaryButton:pressed {{
    background: {PRIMARY_DARK};
    color: #ffffff;
}}
QPushButton#primaryButton:disabled {{
    background: {SURFACE_MUTED};
    color: {DISABLED};
    border-color: transparent;
}}
QPushButton#dangerButton {{
    background: {DANGER_SOFT};
    color: {DANGER};
    border: 1px solid {DANGER_BORDER};
    border-radius: {RADIUS_MD};
}}
QPushButton#dangerButton:hover {{
    background: {DANGER_BORDER};
    color: {DANGER};
}}
QTableWidget {{
    background: {CARD};
    border: none;
    gridline-color: transparent;
}}
QHeaderView::section {{
    background: {CARD};
    border: none;
    border-bottom: 1px solid {BORDER_LIGHT};
    padding: 8px 7px;
    color: {MUTED};
    font-weight: 600;
}}
QTableWidget::item {{
    padding: 7px;
    border-bottom: 1px solid {BORDER_LIGHT};
}}
QTableWidget::item:selected {{
    background: {PRIMARY_SOFT};
    color: {TEXT};
}}
QListWidget {{
    background: {CARD};
    border: none;
    outline: 0;
}}
QListWidget::item {{
    padding: 8px 10px;
    border-radius: {RADIUS_MD};
}}
QListWidget::item:selected {{
    background: {PRIMARY_SOFT};
    color: {TEXT};
}}
QScrollBar:vertical, QScrollBar:horizontal {{
    border: none;
    background: transparent;
    margin: 4px;
}}
QScrollBar:vertical {{ width: 7px; }}
QScrollBar:horizontal {{ height: 7px; }}
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{
    background: {SCROLLBAR_HANDLE};
    border-radius: 3px;
    min-height: 28px;
    min-width: 28px;
}}
QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover {{
    background: {DISABLED};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    width: 0;
    height: 0;
    border: none;
    background: transparent;
}}
QScrollBar::corner {{ background: transparent; }}
"""


def ensure_label_backgrounds_transparent(root: QWidget) -> None:
    """Remove inherited widget fills from labels without an intentional background."""
    labels = [root] if isinstance(root, QLabel) else []
    labels.extend(root.findChildren(QLabel))
    for label in labels:
        style = label.styleSheet()
        normalized = style.lower()
        if any(
            property_name in normalized
            for property_name in ("background:", "background-color:", "background-image:")
        ):
            continue
        suffix = "background: transparent;"
        label.setStyleSheet(f"{style.rstrip()}\n{suffix}" if style.strip() else suffix)


# ---------------------------------------------------------------------------
# 零依赖矢量线性图标绘制（QPainter，高 DPI 清晰锐利）
# ---------------------------------------------------------------------------


def draw_glyph(
    painter: QPainter,
    name: str,
    rect: QRectF,
    color: QColor,
    *,
    stroke: float = 1.6,
) -> None:
    """在 rect 内绘制统一线宽的极简矢量图标。"""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(color, stroke)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    cx, cy = x + w / 2, y + h / 2

    if name == "overview":
        # 2×2 柔和圆角仪表盘/获取格（呼应 FlClash 导航质感）
        cell = w * 0.34
        gap = w * 0.14
        left = cx - cell - gap / 2
        top = cy - cell - gap / 2
        for r in range(2):
            for c in range(2):
                painter.drawRoundedRect(
                    QRectF(left + c * (cell + gap), top + r * (cell + gap), cell, cell),
                    2.2,
                    2.2,
                )
    elif name == "learning":
        # 展开书本（学习沉淀）
        path = QPainterPath()
        path.moveTo(cx, y + h * 0.24)
        path.quadTo(x + w * 0.28, y + h * 0.14, x + w * 0.12, y + h * 0.24)
        path.lineTo(x + w * 0.12, y + h * 0.80)
        path.quadTo(x + w * 0.28, y + h * 0.72, cx, y + h * 0.82)
        path.quadTo(x + w * 0.72, y + h * 0.72, x + w * 0.88, y + h * 0.80)
        path.lineTo(x + w * 0.88, y + h * 0.24)
        path.quadTo(x + w * 0.72, y + h * 0.14, cx, y + h * 0.24)
        painter.drawPath(path)
        painter.drawLine(QPointF(cx, y + h * 0.25), QPointF(cx, y + h * 0.81))
    elif name == "terms":
        # 书签卡片（术语本）
        path = QPainterPath()
        path.moveTo(x + w * 0.24, y + h * 0.16)
        path.lineTo(x + w * 0.76, y + h * 0.16)
        path.lineTo(x + w * 0.76, y + h * 0.86)
        path.lineTo(cx, y + h * 0.68)
        path.lineTo(x + w * 0.24, y + h * 0.86)
        path.closeSubpath()
        painter.drawPath(path)
    elif name == "workbench":
        # 指南针（学习方向）
        r = min(w, h) * 0.39
        painter.drawEllipse(QPointF(cx, cy), r, r)
        diamond = QPainterPath()
        diamond.moveTo(cx + r * 0.42, cy - r * 0.42)
        diamond.lineTo(cx + r * 0.12, cy + r * 0.12)
        diamond.lineTo(cx - r * 0.42, cy + r * 0.42)
        diamond.lineTo(cx - r * 0.12, cy - r * 0.12)
        diamond.closeSubpath()
        painter.setBrush(color)
        painter.drawPath(diamond)
    elif name == "stats":
        # 折线脉冲 / 趋势图（统计）
        path = QPainterPath()
        path.moveTo(x + w * 0.12, y + h * 0.72)
        path.lineTo(x + w * 0.35, y + h * 0.48)
        path.lineTo(x + w * 0.56, y + h * 0.62)
        path.lineTo(x + w * 0.86, y + h * 0.24)
        painter.drawPath(path)
        painter.drawLine(
            QPointF(x + w * 0.12, y + h * 0.84),
            QPointF(x + w * 0.88, y + h * 0.84),
        )
    elif name == "settings":
        # 三条滑块（设置）
        for ratio, knob in ((0.28, 0.36), (0.52, 0.68), (0.76, 0.44)):
            yy = y + h * ratio
            painter.drawLine(QPointF(x + w * 0.14, yy), QPointF(x + w * 0.86, yy))
            painter.setBrush(QColor(CARD))
            painter.drawEllipse(QPointF(x + w * knob, yy), 2.1, 2.1)
            painter.setBrush(Qt.BrushStyle.NoBrush)

    painter.restore()


# ---------------------------------------------------------------------------
# FlClash 风格公共组件（零第三方依赖，兼容标准 Qt 接口）
# ---------------------------------------------------------------------------


class NavButton(QPushButton):
    """FlClash 风格侧边导航按钮：左侧圆角主蓝指示条 + 柔和选中底 + 矢量图标。"""

    def __init__(self, text: str, icon_name: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.icon_name = icon_name
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setMinimumHeight(36)
        self.setStyleSheet("QPushButton { background: transparent; border: none; }")

    def sizeHint(self) -> QSize:  # noqa: N802
        base = super().sizeHint()
        return QSize(max(96, base.width() + 28), max(36, base.height()))

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(self.rect()).adjusted(2, 1, -2, -1)
        checked = self.isChecked()
        hovered = self.underMouse() and self.isEnabled()

        if checked:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(SIDEBAR_ACTIVE))
            painter.drawRoundedRect(rect, 11, 11)
            # 左侧标志性主蓝圆角指示条
            indicator = QRectF(rect.left() + 1, rect.center().y() - 9, 3.5, 18)
            painter.setBrush(QColor(PRIMARY))
            painter.drawRoundedRect(indicator, 1.75, 1.75)
        elif hovered:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(SURFACE_HOVER))
            painter.drawRoundedRect(rect, 11, 11)

        fg = QColor(PRIMARY if checked else (TEXT if hovered else TEXT_SECONDARY))
        text_left = rect.left() + 14
        if self.icon_name:
            icon_rect = QRectF(rect.left() + 12, rect.center().y() - 8, 16, 16)
            draw_glyph(
                painter,
                self.icon_name,
                icon_rect,
                fg,
                stroke=1.7 if checked else 1.45,
            )
            text_left = icon_rect.right() + 9

        font = QFont(self.font())
        font.setWeight(QFont.Weight.DemiBold if checked else QFont.Weight.Medium)
        painter.setFont(font)
        painter.setPen(QColor(TEXT if checked else fg))
        text_rect = QRectF(text_left, rect.top(), rect.right() - text_left - 8, rect.height())
        painter.drawText(
            text_rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self.text(),
        )
        painter.end()


class ToggleSwitch(QCheckBox):
    """FlClash 风格胶囊拨动开关（继承 QCheckBox，无缝兼容现有设置逻辑与测试）。"""

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self._track_w = 44
        self._track_h = 24
        self.setMinimumSize(self._track_w + 4, self._track_h + 4)

    def sizeHint(self) -> QSize:  # noqa: N802
        if not self.text():
            return QSize(self._track_w + 4, self._track_h + 4)
        text_w = self.fontMetrics().horizontalAdvance(self.text())
        return QSize(self._track_w + text_w + 14, max(self._track_h + 4, self.fontMetrics().height() + 6))

    def hitButton(self, pos) -> bool:  # noqa: N802
        return self.rect().contains(pos)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        y = (self.height() - self._track_h) / 2.0
        track = QRectF(2, y, self._track_w, self._track_h)
        checked = self.isChecked()
        hovered = self.underMouse() and self.isEnabled()

        if not self.isEnabled():
            track_color = QColor(BORDER)
        elif checked:
            track_color = QColor(PRIMARY_DARK if hovered else PRIMARY)
        else:
            track_color = QColor("#BFC8D8" if hovered else "#CFD7E4")

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track_color)
        painter.drawRoundedRect(track, self._track_h / 2.0, self._track_h / 2.0)

        margin = 3.0
        knob_d = self._track_h - margin * 2
        knob_x = track.right() - margin - knob_d if checked else track.left() + margin
        knob = QRectF(knob_x, track.top() + margin, knob_d, knob_d)
        painter.setBrush(QColor(CARD))
        painter.setPen(QPen(QColor(0, 0, 0, 18), 0.75))
        painter.drawEllipse(knob)

        if self.text():
            painter.setPen(QColor(TEXT_SECONDARY if self.isEnabled() else DISABLED))
            text_rect = QRectF(
                track.right() + 10,
                0,
                max(0.0, self.width() - track.right() - 10),
                self.height(),
            )
            painter.drawText(
                text_rect,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                self.text(),
            )
        painter.end()


class ChevronComboBox(QComboBox):
    """QComboBox with a font-independent painted chevron arrow (matches filter combos)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        popup_qss = f"""
        QAbstractItemView {{
            background: {CARD};
            color: {TEXT_SECONDARY};
            border: 1px solid {BORDER};
            border-radius: {RADIUS_MD};
            outline: 0;
            padding: 4px;
        }}
        QAbstractItemView::item {{
            min-height: 26px;
            padding: 4px 10px;
            border-radius: {RADIUS_SM};
            color: {TEXT_SECONDARY};
            background: {CARD};
        }}
        QAbstractItemView::item:hover,
        QAbstractItemView::item:selected {{
            background: {PRIMARY_SOFT};
            color: {PRIMARY};
        }}
        """
        self.view().setStyleSheet(popup_qss)
        palette = self.view().palette()
        palette.setColor(QPalette.ColorRole.Base, QColor(CARD))
        palette.setColor(QPalette.ColorRole.Window, QColor(CARD))
        palette.setColor(QPalette.ColorRole.Text, QColor(TEXT_SECONDARY))
        palette.setColor(QPalette.ColorRole.Highlight, QColor(PRIMARY_SOFT))
        palette.setColor(QPalette.ColorRole.HighlightedText, QColor(PRIMARY))
        self.view().setPalette(palette)
        self.view().setAutoFillBackground(True)
        self.view().viewport().setPalette(palette)
        self.view().viewport().setAutoFillBackground(True)

    def showPopup(self) -> None:  # noqa: N802
        super().showPopup()
        popup = self.view().window()
        palette = popup.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor(CARD))
        palette.setColor(QPalette.ColorRole.Base, QColor(CARD))
        popup.setPalette(palette)
        popup.setAutoFillBackground(True)
        popup.setStyleSheet(f"background: {CARD};")

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor(MUTED), 1.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        x = self.width() - 12
        y = self.height() // 2 - 1
        painter.drawLine(x - 3, y, x, y + 3)
        painter.drawLine(x, y + 3, x + 3, y)
        painter.end()


class ArrowSendButton(QPushButton):
    """A compact send control with a font-independent arrow glyph."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("primaryButton")
        self.setFixedSize(30, 30)
        self.setText("")

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        active = bool(self.property("active")) and self.isEnabled()
        color = QColor("#ffffff" if active else MUTED)
        pen = QPen(color, 1.9)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        center_x = self.width() // 2
        center_y = self.height() // 2
        painter.drawLine(center_x, center_y + 5, center_x, center_y - 4)
        painter.drawLine(center_x - 4, center_y, center_x, center_y - 4)
        painter.drawLine(center_x + 4, center_y, center_x, center_y - 4)
        painter.end()


def apply_primary_button_style(button: QPushButton) -> QPushButton:
    """Apply the primary button style directly to avoid parent QSS scope issues."""
    button.setObjectName("primaryButton")
    button.setStyleSheet(
        f"""
        QPushButton#primaryButton {{
            background: {PRIMARY};
            border: 1px solid {PRIMARY};
            border-radius: {RADIUS_MD};
            padding: 6px 14px;
            color: #ffffff;
            font-weight: 600;
        }}
        QPushButton#primaryButton:hover {{
            background: {PRIMARY_DARK};
            border-color: {PRIMARY_DARK};
            color: #ffffff;
        }}
        QPushButton#primaryButton:pressed {{
            background: {PRIMARY_DARK};
            border-color: {PRIMARY_DARK};
            color: #ffffff;
        }}
        QPushButton#primaryButton:disabled {{
            background: {SURFACE_MUTED};
            border-color: transparent;
            color: {DISABLED};
        }}
        """
    )
    return button

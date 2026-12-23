"""设计系统：FlClash 风格浅/深双色 token、矢量图标与公共组件。

规则：
- 所有颜色 / 圆角 / 字号 / 字体统一从本模块引用，禁止业务代码写裸色值。
- 支持运行时浅色（light）/ 深色（dark）切换：调用 ``set_theme_mode(mode)`` 刷新
  色板与 ``build_app_style()``，自定义绘制组件在 ``paintEvent`` 中读取当前 token。
- 表面层级靠色调明度差（BG 画布 + SIDEBAR_BG 侧栏 + CARD 卡片），弱化硬框线。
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

# ---- 浅色 / 深色双色板（FlClash 风格） ----
LIGHT_PALETTE: dict[str, object] = {
    "PRIMARY": "#0A7AFF",
    "PRIMARY_DARK": "#0062D6",
    "PRIMARY_SOFT": "#E8F2FF",
    "PRIMARY_BORDER": "#C5DFFF",
    "TEXT": "#111827",
    "TEXT_SECONDARY": "#374151",
    "MUTED": "#6B7280",
    "DISABLED": "#9CA3AF",
    "BG": "#F2F4F8",
    "SIDEBAR_BG": "#EBEEF4",
    "SIDEBAR_ACTIVE": "#DCE4F0",
    "CARD": "#FFFFFF",
    "SURFACE_MUTED": "#EEF1F6",
    "SURFACE_HOVER": "#E4E9F2",
    "BORDER": "#E4E8F0",
    "BORDER_LIGHT": "#EEF1F6",
    "CARD_BORDER": "#EAEFF6",
    "SCROLLBAR_HANDLE": "#CBD3DF",
    "SCROLLBAR_ACTIVE": "#8AB8FF",
    "SWITCH_OFF": "#CFD7E4",
    "SWITCH_OFF_HOVER": "#BFC8D8",
    "DANGER": "#DC2626",
    "DANGER_SOFT": "#FEF2F2",
    "DANGER_BORDER": "#FECACA",
    "SUCCESS": "#15803D",
    "SUCCESS_SOFT": "#DCFCE7",
    "SUCCESS_BORDER": "#BBF7D0",
    "WARNING": "#B45309",
    "WARNING_SOFT": "#FEF3C7",
    "WARNING_BORDER": "#FDE68A",
    "CHART_HEAT_LEVELS": ["#EAEEF5", "#CBE2FF", "#7BB6FF", "#0A7AFF", "#0056C4"],
    "CHART_CATEGORICAL": ["#0A7AFF", "#22C55E", "#F59E0B", "#8B5CF6", "#06B6D4", "#9CA3AF"],
}

DARK_PALETTE: dict[str, object] = {
    "PRIMARY": "#3B9BFF",
    "PRIMARY_DARK": "#2184F0",
    "PRIMARY_SOFT": "#1A2E47",
    "PRIMARY_BORDER": "#2A4B74",
    "TEXT": "#F3F5F8",
    "TEXT_SECONDARY": "#C9D2E0",
    "MUTED": "#8B97AA",
    "DISABLED": "#5E687B",
    "BG": "#11141B",
    "SIDEBAR_BG": "#161B24",
    "SIDEBAR_ACTIVE": "#232C3D",
    "CARD": "#1B212C",
    "SURFACE_MUTED": "#232A37",
    "SURFACE_HOVER": "#2B3444",
    "BORDER": "#2B3444",
    "BORDER_LIGHT": "#232A38",
    "CARD_BORDER": "#262F3F",
    "SCROLLBAR_HANDLE": "#3B4559",
    "SCROLLBAR_ACTIVE": "#5BA8FF",
    "SWITCH_OFF": "#364053",
    "SWITCH_OFF_HOVER": "#445066",
    "DANGER": "#F87171",
    "DANGER_SOFT": "#351C21",
    "DANGER_BORDER": "#5E2932",
    "SUCCESS": "#4ADE80",
    "SUCCESS_SOFT": "#153224",
    "SUCCESS_BORDER": "#23553B",
    "WARNING": "#FBBF24",
    "WARNING_SOFT": "#352814",
    "WARNING_BORDER": "#5B441D",
    "CHART_HEAT_LEVELS": ["#232A37", "#19385C", "#215CA0", "#3B9BFF", "#7CC0FF"],
    "CHART_CATEGORICAL": ["#3B9BFF", "#4ADE80", "#FBBF24", "#A78BFA", "#22D3EE", "#6B7280"],
}

_THEME_MODE: str = "light"

# 初始默认浅色 token（通过 set_theme_mode 运行时同步更新）
PRIMARY = str(LIGHT_PALETTE["PRIMARY"])
PRIMARY_DARK = str(LIGHT_PALETTE["PRIMARY_DARK"])
PRIMARY_SOFT = str(LIGHT_PALETTE["PRIMARY_SOFT"])
PRIMARY_BORDER = str(LIGHT_PALETTE["PRIMARY_BORDER"])
TEXT = str(LIGHT_PALETTE["TEXT"])
TEXT_SECONDARY = str(LIGHT_PALETTE["TEXT_SECONDARY"])
MUTED = str(LIGHT_PALETTE["MUTED"])
DISABLED = str(LIGHT_PALETTE["DISABLED"])
BG = str(LIGHT_PALETTE["BG"])
SIDEBAR_BG = str(LIGHT_PALETTE["SIDEBAR_BG"])
SIDEBAR_ACTIVE = str(LIGHT_PALETTE["SIDEBAR_ACTIVE"])
CARD = str(LIGHT_PALETTE["CARD"])
SURFACE_MUTED = str(LIGHT_PALETTE["SURFACE_MUTED"])
SURFACE_HOVER = str(LIGHT_PALETTE["SURFACE_HOVER"])
BORDER = str(LIGHT_PALETTE["BORDER"])
BORDER_LIGHT = str(LIGHT_PALETTE["BORDER_LIGHT"])
CARD_BORDER = str(LIGHT_PALETTE["CARD_BORDER"])
SCROLLBAR_HANDLE = str(LIGHT_PALETTE["SCROLLBAR_HANDLE"])
SCROLLBAR_ACTIVE = str(LIGHT_PALETTE["SCROLLBAR_ACTIVE"])
SWITCH_OFF = str(LIGHT_PALETTE["SWITCH_OFF"])
SWITCH_OFF_HOVER = str(LIGHT_PALETTE["SWITCH_OFF_HOVER"])
DANGER = str(LIGHT_PALETTE["DANGER"])
DANGER_SOFT = str(LIGHT_PALETTE["DANGER_SOFT"])
DANGER_BORDER = str(LIGHT_PALETTE["DANGER_BORDER"])
SUCCESS = str(LIGHT_PALETTE["SUCCESS"])
SUCCESS_SOFT = str(LIGHT_PALETTE["SUCCESS_SOFT"])
SUCCESS_BORDER = str(LIGHT_PALETTE["SUCCESS_BORDER"])
WARNING = str(LIGHT_PALETTE["WARNING"])
WARNING_SOFT = str(LIGHT_PALETTE["WARNING_SOFT"])
WARNING_BORDER = str(LIGHT_PALETTE["WARNING_BORDER"])
CHART_HEAT_LEVELS: list[str] = list(LIGHT_PALETTE["CHART_HEAT_LEVELS"])  # type: ignore[arg-type]
CHART_CATEGORICAL: list[str] = list(LIGHT_PALETTE["CHART_CATEGORICAL"])  # type: ignore[arg-type]

# ---- 圆角 / 字号 / 字体 ----
RADIUS_SM = "8px"
RADIUS_MD = "12px"
RADIUS_LG = "16px"
RADIUS_PILL = "18px"

FONT_MICRO = "12px"
FONT_BODY = "13px"
FONT_TITLE = "16px"
FONT_HEADING = "20px"

UI_FONT_FAMILIES = [
    "Source Han Sans CN",
    "Noto Sans SC",
    "Microsoft YaHei UI",
    "Microsoft YaHei",
    "Segoe UI",
    "Arial",
]
UI_FONT_QSS = ", ".join(f'"{family}"' for family in UI_FONT_FAMILIES)


def get_theme_mode() -> str:
    return _THEME_MODE


def primary_soft_fg() -> str:
    """在 PRIMARY_SOFT 浅蓝底色上保持高对比度的前景蓝色。"""
    return PRIMARY if _THEME_MODE == "dark" else PRIMARY_DARK


def set_theme_mode(mode: str) -> str:
    """切换全局浅色/深色色板，返回规范化后的模式名。"""
    global _THEME_MODE, APP_STYLE
    normalized = "dark" if (mode or "").strip().lower() == "dark" else "light"
    _THEME_MODE = normalized
    palette = DARK_PALETTE if normalized == "dark" else LIGHT_PALETTE
    for key, value in palette.items():
        globals()[key] = list(value) if isinstance(value, list) else value
    APP_STYLE = build_app_style()
    return normalized


# ---------------------------------------------------------------------------
# QSS 生成器（动态读取当前色板，切主题零残留）
# ---------------------------------------------------------------------------


def button_qss(
    base: str | None = None,
    *,
    border: str = "transparent",
    hover_border: str = "transparent",
) -> str:
    bg = SURFACE_MUTED if base is None else base
    return f"""
    QPushButton {{
        background: {bg};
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
    QPushButton:pressed {{ color: {PRIMARY_DARK}; }}
    """


def badge_qss(tone: str = "neutral") -> str:
    """FlClash 风格柔彩胶囊徽章（圆角不超过半高，确保 Qt 稳定圆角裁切）。"""
    tones = {
        "neutral": (SURFACE_MUTED, TEXT_SECONDARY),
        "primary": (PRIMARY_SOFT, primary_soft_fg()),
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
    QPushButton:hover {{ background: {SURFACE_HOVER}; color: {TEXT}; }}
    QPushButton:checked {{ background: {CARD}; color: {PRIMARY}; font-weight: 600; }}
    """


def card_qss(object_name: str = "card") -> str:
    return f"""
    QFrame#{object_name} {{
        background: {CARD};
        border: 1px solid {CARD_BORDER};
        border-radius: {RADIUS_LG};
    }}
    """


def create_card(object_name: str = "card") -> QFrame:
    """创建大圆角卡片；样式由全局 APP_STYLE 按 objectName 统一接管，支持热切主题。"""
    frame = QFrame()
    frame.setObjectName(object_name)
    frame.setProperty("card", True)
    frame.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    return frame


def section_title(text: str, *, accent: bool = True) -> QLabel:
    label = QLabel(text)
    label.setObjectName("sectionTitle" if accent else "plainSectionTitle")
    label.setFixedHeight(22)
    label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    return label


def input_qss() -> str:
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
    return f"""
    QScrollBar#{object_name} {{ border: none; background: transparent; margin: 0; }}
    QScrollBar#{object_name}::handle:vertical {{ background: transparent; border-radius: 2px; min-height: 24px; }}
    QScrollBar#{object_name}::handle:vertical[active="true"] {{ background: {SCROLLBAR_ACTIVE}; }}
    QScrollBar#{object_name}::add-line:vertical, QScrollBar#{object_name}::sub-line:vertical {{
        width: 0; height: 0; border: none;
    }}
    """


def thin_browser_qss(object_name: str) -> str:
    return f"""
    QTextBrowser#{object_name} {{ background: transparent; border: none; padding: 0; }}
    QTextBrowser#{object_name} QScrollBar:vertical {{ width: 6px; background: transparent; margin: 2px 0; }}
    QTextBrowser#{object_name} QScrollBar::handle:vertical {{ background: {SCROLLBAR_HANDLE}; border-radius: 3px; min-height: 24px; }}
    QTextBrowser#{object_name} QScrollBar::handle:vertical:hover {{ background: {SCROLLBAR_ACTIVE}; }}
    QTextBrowser#{object_name} QScrollBar::add-line:vertical,
    QTextBrowser#{object_name} QScrollBar::sub-line:vertical,
    QTextBrowser#{object_name} QScrollBar::add-page:vertical,
    QTextBrowser#{object_name} QScrollBar::sub-page:vertical {{
        height: 0; border: none; background: transparent;
    }}
    """


def build_app_style() -> str:
    """按当前浅/深色板生成全局样式表（语义 objectName 集中管理，热切即生效）。"""
    primary_fg = primary_soft_fg()
    return f"""
QMainWindow, QWidget {{
    background: {BG};
    color: {TEXT};
    font-family: {UI_FONT_QSS};
}}
QDialog, QMessageBox, QInputDialog {{
    background: {BG};
    color: {TEXT};
}}
QScrollArea {{ background: transparent; border: none; }}
QLabel {{ background: transparent; color: {TEXT}; }}
QLabel#pageTitle {{ font-size: {FONT_HEADING}; font-weight: 700; color: {TEXT}; }}
QLabel#sectionTitle {{
    color: {TEXT};
    background: transparent;
    border-left: 3px solid {PRIMARY};
    padding-left: 8px;
    font-weight: 600;
}}
QLabel#plainSectionTitle {{ color: {TEXT}; background: transparent; font-weight: 600; }}
QLabel#statusBar {{
    background: {BG};
    color: {MUTED};
    padding: 0 16px;
    font-size: {FONT_MICRO};
    border-top: 1px solid {BORDER_LIGHT};
}}
QLabel[role="muted"] {{ color: {MUTED}; font-size: {FONT_MICRO}; }}
QLabel[role="secondary"] {{ color: {TEXT_SECONDARY}; }}
QLabel[role="title"] {{ font-size: {FONT_TITLE}; color: {TEXT}; }}
QLabel[role="kpiValue"] {{ color: {TEXT}; font-size: 22px; font-weight: 700; }}
QLabel[role="statValue"] {{ color: {TEXT}; font-size: {FONT_BODY}; font-weight: 700; }}
QLabel[role="statCaption"] {{ color: {MUTED}; font-size: 11px; }}
QLabel[role="danger"] {{ color: {DANGER}; font-size: {FONT_MICRO}; }}
QLabel[role="success"] {{ color: {SUCCESS}; }}
QLabel#aboutLogo {{ font-size: {FONT_HEADING}; color: {PRIMARY}; }}
QLabel#aboutName {{ font-size: {FONT_HEADING}; font-weight: 700; color: {TEXT}; }}
QLabel#contextTerms {{ background: transparent; color: {TEXT_SECONDARY}; padding: 2px 0; }}
QLabel[badge="neutral"] {{ {badge_qss("neutral")} }}
QLabel[badge="primary"] {{ {badge_qss("primary")} }}
QLabel[badge="success"] {{ {badge_qss("success")} }}
QLabel[badge="warning"] {{ {badge_qss("warning")} }}
QLabel[badge="danger"] {{ {badge_qss("danger")} }}

QFrame#sidebar {{ background: {SIDEBAR_BG}; border: none; }}
QFrame#sidebarCard {{
    background: {CARD};
    border: 1px solid {CARD_BORDER};
    border-radius: {RADIUS_MD};
}}
QFrame[card="true"] {{
    background: {CARD};
    border: 1px solid {CARD_BORDER};
    border-radius: {RADIUS_LG};
}}
QFrame#hDivider {{ color: {BORDER_LIGHT}; background: {BORDER_LIGHT}; max-height: 1px; }}
QFrame#accumulationRow, QFrame#tipRow {{
    background: transparent;
    border: none;
    border-bottom: 1px solid {BORDER_LIGHT};
    border-radius: 0;
}}
QWidget#pageCanvas, QWidget#readingPanel, QFrame#settingsNav {{ background: {BG}; }}
QWidget#sessionPanel {{ background: {BG}; border-right: 1px solid {BORDER_LIGHT}; }}
QWidget#advancedPanel {{ background: {CARD}; }}
QWidget#termDetailPanel {{ background: transparent; border: none; }}
QFrame#followupComposer {{
    background: {CARD};
    border: 1px solid {CARD_BORDER};
    border-radius: {RADIUS_LG};
}}
QFrame#sourceComposer {{
    background: {SURFACE_MUTED};
    border: 1px solid {BORDER};
    border-radius: {RADIUS_LG};
}}
QFrame#termsSection {{ border-top: 1px solid {BORDER}; background: transparent; }}

{input_qss()}
QLineEdit#sessionSearch {{
    padding: 7px 11px;
    border: 1px solid {CARD_BORDER};
    border-radius: {RADIUS_MD};
    background: {CARD};
    color: {TEXT};
}}
QLineEdit#sessionSearch:focus {{ border-color: {PRIMARY}; background: {CARD}; }}
QLineEdit#termsSearch {{
    padding: 0 11px;
    border: 1px solid transparent;
    border-radius: {RADIUS_MD};
    background: {SURFACE_MUTED};
    color: {TEXT};
}}
QLineEdit#termsSearch:focus {{ background: {CARD}; border-color: {PRIMARY}; }}
QLineEdit#transparentInput {{
    padding: 6px 8px;
    border: none;
    background: transparent;
    color: {TEXT};
}}
QLineEdit#transparentInput:focus {{ background: transparent; border: none; }}
QTextEdit#transparentInput {{
    border: none;
    background: transparent;
    padding: 4px 8px;
    color: {TEXT};
    selection-background-color: {PRIMARY_SOFT};
}}
QTextEdit#transparentInput:focus {{ background: transparent; border: none; }}
QTextEdit#readonlyBox {{
    background: transparent;
    border: none;
    padding: 0;
    color: {TEXT_SECONDARY};
}}
QComboBox {{
    background: {SURFACE_MUTED};
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 5px 18px 5px 9px;
    color: {TEXT_SECONDARY};
    min-height: 20px;
}}
QComboBox:hover {{ background: {SURFACE_HOVER}; }}
QComboBox:focus {{ background: {CARD}; border: 1px solid {PRIMARY}; }}
QComboBox#compactCombo {{
    background: {CARD};
    border: 1px solid {CARD_BORDER};
    border-radius: {RADIUS_MD};
    padding: 4px 16px 4px 7px;
    color: {TEXT_SECONDARY};
}}
QComboBox#compactCombo:hover {{ border-color: {PRIMARY}; background: {CARD}; }}
QComboBox::drop-down {{ border: none; width: 18px; }}
QComboBox::down-arrow {{ image: none; width: 0px; height: 0px; border: none; }}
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
{button_qss(base=CARD, border=BORDER, hover_border=PRIMARY_BORDER)}
QPushButton#primaryButton {{
    background: {PRIMARY};
    color: #ffffff;
    border: 1px solid {PRIMARY};
    border-radius: {RADIUS_MD};
    font-weight: 600;
}}
QPushButton#primaryButton:hover, QPushButton#primaryButton:pressed {{
    background: {PRIMARY_DARK};
    border-color: {PRIMARY_DARK};
    color: #ffffff;
}}
QPushButton#primaryButton:disabled {{
    background: {SURFACE_MUTED};
    color: {DISABLED};
    border-color: transparent;
}}
QPushButton#arrowSendButton {{
    background: {BORDER};
    color: {MUTED};
    border: 0;
    border-radius: 15px;
    padding: 0;
}}
QPushButton#arrowSendButton[active="true"] {{ background: {PRIMARY}; color: #ffffff; }}
QPushButton#arrowSendButton[active="true"]:hover {{ background: {PRIMARY_DARK}; }}
QPushButton#arrowSendButton:disabled {{ background: {BORDER_LIGHT}; color: {DISABLED}; }}
QPushButton#dangerButton {{
    background: {DANGER_SOFT};
    color: {DANGER};
    border: 1px solid {DANGER_BORDER};
    border-radius: {RADIUS_MD};
}}
QPushButton#dangerButton:hover {{ background: {DANGER_BORDER}; color: {DANGER}; }}
QPushButton#softButton {{
    background: {SURFACE_MUTED};
    border: 1px solid transparent;
    border-radius: {RADIUS_MD};
    padding: 6px 14px;
    color: {TEXT_SECONDARY};
    font-weight: 500;
}}
QPushButton#softButton:hover {{ background: {PRIMARY_SOFT}; color: {PRIMARY}; }}
QPushButton#softButton:checked {{ background: {PRIMARY}; color: #ffffff; }}
QPushButton#linkButton {{
    background: transparent;
    border: none;
    padding: 2px 4px;
    border-radius: {RADIUS_SM};
    color: {PRIMARY};
    text-align: left;
    font-weight: 500;
}}
QPushButton#linkButton:hover {{ background: {PRIMARY_SOFT}; color: {PRIMARY_DARK}; }}
QPushButton#settingsNavBtn {{
    text-align: left;
    padding: 8px 12px;
    border: 0;
    border-radius: {RADIUS_MD};
    background: transparent;
    color: {TEXT_SECONDARY};
    font-weight: 500;
}}
QPushButton#settingsNavBtn:hover {{ background: {SURFACE_HOVER}; color: {TEXT}; }}
QPushButton#settingsNavBtn:checked {{ background: {CARD}; color: {PRIMARY}; font-weight: 600; }}
QPushButton#clipboardSidebarBtn {{
    background: {CARD};
    border: 1px solid {CARD_BORDER};
    border-radius: {RADIUS_MD};
    padding: 4px 8px;
    color: {TEXT_SECONDARY};
    font-size: {FONT_MICRO};
    font-weight: 500;
}}
QPushButton#clipboardSidebarBtn:hover {{
    background: {PRIMARY_SOFT};
    color: {PRIMARY};
    border-color: transparent;
}}
QPushButton#miniBtn {{
    background: {CARD};
    border: 1px solid {CARD_BORDER};
    border-radius: {RADIUS_SM};
    padding: 0;
    min-width: 0;
    color: {TEXT_SECONDARY};
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#miniBtn:hover {{
    background: {PRIMARY_SOFT};
    border-color: transparent;
    color: {PRIMARY};
}}
QPushButton#pageNavBtn {{
    background: {SURFACE_MUTED};
    border: none;
    border-radius: {RADIUS_SM};
    padding: 0;
    color: {TEXT_SECONDARY};
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 14px;
    font-weight: 600;
}}
QPushButton#pageNavBtn:hover {{ background: {PRIMARY_SOFT}; color: {PRIMARY}; }}
QPushButton#pageNavBtn:disabled {{ color: {DISABLED}; background: {SURFACE_MUTED}; }}
QPushButton#followupFilter {{
    background: {SURFACE_MUTED};
    border: none;
    border-radius: {RADIUS_MD};
    padding: 4px 8px;
    color: {TEXT_SECONDARY};
    font-weight: 500;
}}
QPushButton#followupFilter:hover {{ background: {SURFACE_HOVER}; color: {PRIMARY}; }}
QPushButton#followupFilter:checked {{ background: {PRIMARY}; color: #ffffff; font-weight: 600; }}
QPushButton#deleteRecordButton {{
    background: transparent;
    border: 1px solid {DANGER_BORDER};
    border-radius: {RADIUS_MD};
    padding: 6px 12px;
    color: {DANGER};
}}
QPushButton#deleteRecordButton:hover {{ background: {DANGER_SOFT}; }}
QPushButton#deleteRecordButton:disabled {{
    background: transparent;
    color: {DISABLED};
    border-color: {BORDER};
}}

QTableWidget, QTableWidget#termsTable {{
    background: {CARD};
    border: none;
    gridline-color: transparent;
    outline: 0;
    color: {TEXT};
}}
QTableWidget#termsTable QHeaderView {{ background: {CARD}; }}
QTableWidget#termsTable QTableCornerButton::section {{ background: {CARD}; border: none; }}
QHeaderView::section, QTableWidget#termsTable QHeaderView::section {{
    background: {CARD};
    border: none;
    border-bottom: 1px solid {BORDER_LIGHT};
    padding: 6px 7px;
    color: {MUTED};
    font-weight: 600;
}}
QTableWidget::item, QTableWidget#termsTable::item {{
    background: {CARD};
    color: {TEXT};
    padding: 6px 7px;
    border-bottom: 1px solid {BORDER_LIGHT};
}}
QTableWidget::item:selected, QTableWidget#termsTable::item:selected {{
    background: {PRIMARY_SOFT};
    color: {TEXT};
}}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ padding: 5px 12px; color: {MUTED}; background: transparent; border: none; }}
QTabBar::tab:selected {{ color: {PRIMARY}; border-bottom: 2px solid {PRIMARY}; }}

QListWidget {{ background: {CARD}; border: none; outline: 0; color: {TEXT}; }}
QListWidget::item {{ padding: 8px 10px; border-radius: {RADIUS_MD}; color: {TEXT}; }}
QListWidget::item:selected {{ background: {PRIMARY_SOFT}; color: {TEXT}; }}
QListWidget#sessionList, QListWidget#directionList {{ background: transparent; border: none; outline: 0; }}
QListWidget#sessionList::item, QListWidget#directionList::item {{ background: transparent; border: none; padding: 0; }}
QListWidget#directionList::item:selected {{ background: {PRIMARY_SOFT}; border-radius: 8px; }}
QListWidget#termSourcesList {{ background: transparent; border: none; outline: 0; }}
QListWidget#termSourcesList::item {{ padding: 4px 2px; color: {TEXT_SECONDARY}; }}
QListWidget#termSourcesList::item:selected {{ background: {PRIMARY_SOFT}; color: {TEXT}; border-radius: 4px; }}

QLabel#termReasonsLabel {{
    color: {primary_fg};
    background: {PRIMARY_SOFT};
    border-radius: {RADIUS_SM};
    padding: 4px 8px;
}}

{overlay_scrollbar_qss("termsOverlayScrollbar")}
{thin_browser_qss("sourceBrowser")}
{thin_browser_qss("readingBrowser")}

QScrollBar:vertical, QScrollBar:horizontal {{ border: none; background: transparent; margin: 4px; }}
QScrollBar:vertical {{ width: 7px; }}
QScrollBar:horizontal {{ height: 7px; }}
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{
    background: {SCROLLBAR_HANDLE};
    border-radius: 3px;
    min-height: 28px;
    min-width: 28px;
}}
QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover {{ background: {DISABLED}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    width: 0; height: 0; border: none; background: transparent;
}}
QScrollBar::corner {{ background: transparent; }}
"""


APP_STYLE = build_app_style()


def ensure_label_backgrounds_transparent(root: QWidget) -> None:
    """Remove inherited widget fills from labels without an intentional background."""
    labels = [root] if isinstance(root, QLabel) else []
    labels.extend(root.findChildren(QLabel))
    for label in labels:
        if label.property("badge") is not None or label.objectName() in (
            "statusBar",
            "termReasonsLabel",
            "termDomainBadge",
        ):
            continue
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
    """在 rect 内绘制统一线宽的极简矢量导航图标。"""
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
        path = QPainterPath()
        path.moveTo(x + w * 0.24, y + h * 0.16)
        path.lineTo(x + w * 0.76, y + h * 0.16)
        path.lineTo(x + w * 0.76, y + h * 0.86)
        path.lineTo(cx, y + h * 0.68)
        path.lineTo(x + w * 0.24, y + h * 0.86)
        path.closeSubpath()
        painter.drawPath(path)
    elif name == "workbench":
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
        for ratio, knob in ((0.28, 0.36), (0.52, 0.68), (0.76, 0.44)):
            yy = y + h * ratio
            painter.drawLine(QPointF(x + w * 0.14, yy), QPointF(x + w * 0.86, yy))
            painter.setBrush(QColor(CARD))
            painter.drawEllipse(QPointF(x + w * knob, yy), 2.1, 2.1)
            painter.setBrush(Qt.BrushStyle.NoBrush)

    painter.restore()


# ---------------------------------------------------------------------------
# FlClash 风格公共组件（paintEvent 均动态读取当前色板，天然支持热切主题）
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
            track_color = QColor(SWITCH_OFF_HOVER if hovered else SWITCH_OFF)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track_color)
        painter.drawRoundedRect(track, self._track_h / 2.0, self._track_h / 2.0)

        margin = 3.0
        knob_d = self._track_h - margin * 2
        knob_x = track.right() - margin - knob_d if checked else track.left() + margin
        knob = QRectF(knob_x, track.top() + margin, knob_d, knob_d)
        painter.setBrush(QColor("#FFFFFF"))
        painter.setPen(QPen(QColor(0, 0, 0, 26), 0.75))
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
    """QComboBox with a font-independent painted chevron arrow (theme-aware)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._apply_popup_palette()

    def _apply_popup_palette(self) -> None:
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
        self._apply_popup_palette()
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
        self.setObjectName("arrowSendButton")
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
    """标记主色按钮（由全局 APP_STYLE 中的 #primaryButton 统一着色，天然支持热切主题）。"""
    button.setObjectName("primaryButton")
    button.setStyleSheet("")
    return button

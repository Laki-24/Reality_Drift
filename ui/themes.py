"""
Modern theme definitions for dark and light modes.
Implements Windows 11 Fluent Design principles with crisp contrast,
smooth hover states, and complete component styling.
"""

DARK_THEME_QSS = """
/* Global Reset */
* {
    font-family: 'Segoe UI Variable Display', 'Segoe UI', system-ui, -apple-system, sans-serif;
    font-size: 13px;
    color: #e2e8f0;
}

QMainWindow, QWidget#CentralWidget, QStackedWidget {
    background-color: #121418;
}

/* ScrollArea and Viewports */
QScrollArea, QScrollArea > QWidget, QScrollArea > QWidget > QWidget {
    background-color: #121418;
    border: none;
}
QScrollArea QWidget#qt_scrollarea_viewport {
    background-color: #121418;
    border: none;
}

/* Scrollbars */
QScrollBar:vertical {
    border: none;
    background: #121418;
    width: 8px;
    margin: 0px;
    border-radius: 4px;
}
QScrollBar::handle:vertical {
    background: #2a2e39;
    min-height: 25px;
    border-radius: 4px;
}
QScrollBar::handle:vertical:hover {
    background: #3b4252;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
}

/* ToolBar / Settings Bar */
#SettingsBar {
    background-color: #1a1d24;
    border-bottom: 1px solid #2a2e39;
    padding: 6px 16px;
}

/* Home Brand Button */
QPushButton#HomeBrandButton {
    background-color: transparent;
    border: none;
    padding: 4px 10px;
    border-radius: 8px;
    color: #ffffff;
    font-size: 16px;
    font-weight: 800;
    text-align: left;
}
QPushButton#HomeBrandButton:hover {
    background-color: rgba(56, 189, 248, 0.15);
}

/* Buttons */
QPushButton {
    background-color: #1a1d24;
    border: 1px solid #2a2e39;
    border-radius: 6px;
    padding: 6px 14px;
    color: #f1f5f9;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #2a2e39;
    border-color: #3b4252;
}
QPushButton:pressed {
    background-color: #0ea5e9;
    border-color: #0284c7;
    color: #ffffff;
}

QPushButton#PrimaryButton {
    background-color: #2563eb;
    border: 1px solid #3b82f6;
    color: #ffffff;
    font-weight: 600;
}
QPushButton#PrimaryButton:hover {
    background-color: #1d4ed8;
    border-color: #60a5fa;
}

QPushButton#AnalyticsNavButton {
    background-color: #1a1d24;
    border: 1px solid #2a2e39;
    border-radius: 6px;
    padding: 6px 14px;
    color: #38bdf8;
    font-weight: 600;
}
QPushButton#AnalyticsNavButton:hover {
    background-color: #2a2e39;
    border-color: #38bdf8;
}
QPushButton#AnalyticsNavButton[active="true"] {
    background-color: #0284c7;
    border-color: #38bdf8;
    color: #ffffff;
}

/* Frameless Window Controls */
QPushButton#WinMinBtn, QPushButton#WinMaxBtn {
    background-color: transparent;
    border: none;
    border-radius: 4px;
    width: 34px;
    height: 28px;
    color: #94a3b8;
    font-size: 13px;
    font-weight: bold;
}
QPushButton#WinMinBtn:hover, QPushButton#WinMaxBtn:hover {
    background-color: #2a2e39;
    color: #ffffff;
}

QPushButton#WinCloseBtn {
    background-color: transparent;
    border: none;
    border-radius: 4px;
    width: 34px;
    height: 28px;
    color: #94a3b8;
    font-size: 13px;
    font-weight: bold;
}
QPushButton#WinCloseBtn:hover {
    background-color: #ef4444;
    color: #ffffff;
}

QPushButton#IconButton {
    background-color: transparent;
    border: none;
    padding: 4px;
    border-radius: 4px;
    color: #cbd5e1;
}
QPushButton#IconButton:hover {
    background-color: #2a2e39;
    color: #ffffff;
}

/* Period Navigation Arrow Buttons */
QPushButton#NavArrowBtn {
    background-color: #1a1d24;
    border: 1px solid #2a2e39;
    border-radius: 6px;
    color: #f1f5f9;
    font-size: 14px;
    font-weight: 700;
    min-width: 32px;
    max-width: 32px;
    min-height: 28px;
    max-height: 28px;
    padding: 0px;
}
QPushButton#NavArrowBtn:hover {
    background-color: #38bdf8;
    border-color: #38bdf8;
    color: #0f172a;
}

/* Inputs & Search */
QLineEdit {
    background-color: #121418;
    border: 1px solid #2a2e39;
    border-radius: 6px;
    padding: 6px 12px;
    color: #f8fafc;
    selection-background-color: #2563eb;
}
QLineEdit:focus {
    border: 1px solid #38bdf8;
    background-color: #1a1d24;
}

/* ComboBox */
QComboBox {
    background-color: #1a1d24;
    border: 1px solid #2a2e39;
    border-radius: 6px;
    padding: 5px 12px;
    color: #f8fafc;
}
QComboBox:hover {
    border-color: #3b4252;
}
QComboBox::drop-down {
    border: none;
    width: 20px;
}
QComboBox QAbstractItemView {
    background-color: #1a1d24;
    border: 1px solid #2a2e39;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
    padding: 4px;
    outline: none;
}

/* Labels */
QLabel {
    background: transparent;
}
QLabel#HeaderTitle {
    font-size: 18px;
    font-weight: 700;
    color: #f8fafc;
}
QLabel#SectionTitle {
    font-size: 14px;
    font-weight: 600;
    color: #cbd5e1;
}
QLabel#Subtitle {
    font-size: 12px;
    color: #94a3b8;
}

/* Game Card */
#GameCard {
    background-color: #1a1d24;
    border: 1px solid #2a2e39;
    border-radius: 12px;
}
#GameCard:hover {
    background-color: #20242d;
    border: 1px solid #38bdf8;
}
#GameCard[running="true"] {
    border: 2px solid #22c55e;
    background-color: #12241d;
}

/* Badges */
QLabel#PlaytimeBadge {
    background-color: rgba(56, 189, 248, 0.15);
    color: #38bdf8;
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}
QLabel#InstalledBadge {
    background-color: rgba(34, 197, 94, 0.15);
    color: #4ade80;
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}
QLabel#UninstalledBadge {
    background-color: rgba(148, 163, 184, 0.15);
    color: #94a3b8;
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 500;
}
QLabel#RunningBadge {
    background-color: rgba(34, 197, 94, 0.25);
    color: #22c55e;
    border: 1px solid #22c55e;
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 700;
}
QLabel#SteamBadge {
    background-color: rgba(37, 99, 235, 0.25);
    color: #60a5fa;
    border-radius: 8px;
    padding: 2px 6px;
    font-size: 10px;
    font-weight: 700;
}
QLabel#EpicBadge {
    background-color: rgba(147, 51, 234, 0.25);
    color: #c084fc;
    border-radius: 8px;
    padding: 2px 6px;
    font-size: 10px;
    font-weight: 700;
}
QLabel#LocalBadge {
    background-color: rgba(71, 85, 105, 0.25);
    color: #94a3b8;
    border-radius: 8px;
    padding: 2px 6px;
    font-size: 10px;
    font-weight: 600;
}

/* Tables */
QTableWidget {
    background-color: #121418;
    border: 1px solid #2a2e39;
    border-radius: 6px;
    gridline-color: #1a1d24;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
    color: #e2e8f0;
}
QHeaderView::section {
    background-color: #1a1d24;
    color: #94a3b8;
    padding: 6px 8px;
    border: none;
    font-weight: 600;
}

/* Context Menu */
QMenu {
    background-color: #1a1d24;
    border: 1px solid #2a2e39;
    border-radius: 8px;
    padding: 4px;
}
QMenu::item {
    padding: 6px 20px;
    border-radius: 4px;
    color: #e2e8f0;
}
QMenu::item:selected {
    background-color: #2563eb;
    color: #ffffff;
}
"""

LIGHT_THEME_QSS = """
/* Global Reset */
* {
    font-family: 'Segoe UI Variable Display', 'Segoe UI', system-ui, -apple-system, sans-serif;
    font-size: 13px;
    color: #0f172a;
}

QMainWindow, QWidget#CentralWidget, QStackedWidget {
    background-color: #f4f6f9;
}

/* ScrollArea and Viewports */
QScrollArea, QScrollArea > QWidget, QScrollArea > QWidget > QWidget {
    background-color: #f4f6f9;
    border: none;
}
QScrollArea QWidget#qt_scrollarea_viewport {
    background-color: #f4f6f9;
    border: none;
}

/* Scrollbars */
QScrollBar:vertical {
    border: none;
    background: #f4f6f9;
    width: 8px;
    margin: 0px;
    border-radius: 4px;
}
QScrollBar::handle:vertical {
    background: #cbd5e1;
    min-height: 25px;
    border-radius: 4px;
}
QScrollBar::handle:vertical:hover {
    background: #94a3b8;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
}

/* ToolBar / Settings Bar */
#SettingsBar {
    background-color: #ffffff;
    border-bottom: 1px solid #e2e8f0;
    padding: 6px 16px;
}

/* Home Brand Button */
QPushButton#HomeBrandButton {
    background-color: transparent;
    border: none;
    padding: 4px 10px;
    border-radius: 8px;
    color: #0f172a;
    font-size: 16px;
    font-weight: 800;
    text-align: left;
}
QPushButton#HomeBrandButton:hover {
    background-color: rgba(2, 132, 199, 0.12);
}

/* Buttons */
QPushButton {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 6px 14px;
    color: #0f172a;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #f1f5f9;
    border-color: #94a3b8;
}
QPushButton:pressed {
    background-color: #0284c7;
    border-color: #0369a1;
    color: #ffffff;
}

QPushButton#PrimaryButton {
    background-color: #2563eb;
    border: 1px solid #1d4ed8;
    color: #ffffff;
    font-weight: 600;
}
QPushButton#PrimaryButton:hover {
    background-color: #1d4ed8;
}

QPushButton#AnalyticsNavButton {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 6px 14px;
    color: #0284c7;
    font-weight: 600;
}
QPushButton#AnalyticsNavButton:hover {
    background-color: #f0f9ff;
    border-color: #0284c7;
}
QPushButton#AnalyticsNavButton[active="true"] {
    background-color: #0284c7;
    border-color: #0284c7;
    color: #ffffff;
}

/* Frameless Window Controls */
QPushButton#WinMinBtn, QPushButton#WinMaxBtn {
    background-color: transparent;
    border: none;
    border-radius: 4px;
    width: 34px;
    height: 28px;
    color: #475569;
    font-size: 13px;
    font-weight: bold;
}
QPushButton#WinMinBtn:hover, QPushButton#WinMaxBtn:hover {
    background-color: #e2e8f0;
    color: #0f172a;
}

QPushButton#WinCloseBtn {
    background-color: transparent;
    border: none;
    border-radius: 4px;
    width: 34px;
    height: 28px;
    color: #475569;
    font-size: 13px;
    font-weight: bold;
}
QPushButton#WinCloseBtn:hover {
    background-color: #ef4444;
    color: #ffffff;
}

QPushButton#IconButton {
    background-color: transparent;
    border: none;
    padding: 4px;
    border-radius: 4px;
    color: #475569;
}
QPushButton#IconButton:hover {
    background-color: #e2e8f0;
    color: #0f172a;
}

/* Period Navigation Arrow Buttons */
QPushButton#NavArrowBtn {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    color: #0f172a;
    font-size: 14px;
    font-weight: 700;
    min-width: 32px;
    max-width: 32px;
    min-height: 28px;
    max-height: 28px;
    padding: 0px;
}
QPushButton#NavArrowBtn:hover {
    background-color: #0284c7;
    border-color: #0284c7;
    color: #ffffff;
}

/* Inputs & Search */
QLineEdit {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 6px 12px;
    color: #0f172a;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
}
QLineEdit:focus {
    border: 1px solid #0284c7;
    background-color: #ffffff;
}

/* ComboBox */
QComboBox {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 5px 12px;
    color: #0f172a;
}
QComboBox:hover {
    border-color: #94a3b8;
}
QComboBox::drop-down {
    border: none;
    width: 20px;
}
QComboBox QAbstractItemView {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
    padding: 4px;
    outline: none;
    color: #0f172a;
}

/* Labels */
QLabel {
    background: transparent;
}
QLabel#HeaderTitle {
    font-size: 18px;
    font-weight: 700;
    color: #0f172a;
}
QLabel#SectionTitle {
    font-size: 14px;
    font-weight: 600;
    color: #334155;
}
QLabel#Subtitle {
    font-size: 12px;
    color: #64748b;
}

/* Game Card */
#GameCard {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
}
#GameCard:hover {
    background-color: #ffffff;
    border: 1px solid #0284c7;
}
#GameCard[running="true"] {
    border: 2px solid #16a34a;
    background-color: #f0fdf4;
}

/* Badges */
QLabel#PlaytimeBadge {
    background-color: rgba(2, 132, 199, 0.12);
    color: #0284c7;
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}
QLabel#InstalledBadge {
    background-color: rgba(22, 163, 74, 0.12);
    color: #16a34a;
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}
QLabel#UninstalledBadge {
    background-color: rgba(100, 116, 139, 0.12);
    color: #64748b;
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 500;
}
QLabel#RunningBadge {
    background-color: rgba(22, 163, 74, 0.2);
    color: #16a34a;
    border: 1px solid #16a34a;
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 700;
}
QLabel#SteamBadge {
    background-color: rgba(37, 99, 235, 0.12);
    color: #2563eb;
    border-radius: 8px;
    padding: 2px 6px;
    font-size: 10px;
    font-weight: 700;
}
QLabel#EpicBadge {
    background-color: rgba(147, 51, 234, 0.12);
    color: #9333ea;
    border-radius: 8px;
    padding: 2px 6px;
    font-size: 10px;
    font-weight: 700;
}
QLabel#LocalBadge {
    background-color: rgba(100, 116, 139, 0.12);
    color: #475569;
    border-radius: 8px;
    padding: 2px 6px;
    font-size: 10px;
    font-weight: 600;
}

/* Tables */
QTableWidget {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    gridline-color: #f1f5f9;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
    color: #0f172a;
}
QHeaderView::section {
    background-color: #f8fafc;
    color: #475569;
    padding: 6px 8px;
    border: none;
    font-weight: 600;
}

/* Context Menu */
QMenu {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 4px;
}
QMenu::item {
    padding: 6px 20px;
    border-radius: 4px;
    color: #0f172a;
}
QMenu::item:selected {
    background-color: #2563eb;
    color: #ffffff;
}
"""

# Color schemes for Matplotlib charts
CHART_DARK = {
    "bg": "#1a1d24",
    "text": "#94a3b8",
    "grid": "#2a2e39",
    "primary": "#38bdf8",
    "secondary": "#818cf8",
    "accent": "#f472b6",
    "palette": ["#38bdf8", "#818cf8", "#34d399", "#fbbf24", "#f472b6", "#a78bfa", "#2dd4bf"],
}

CHART_LIGHT = {
    "bg": "#ffffff",
    "text": "#334155",
    "grid": "#e2e8f0",
    "primary": "#0284c7",
    "secondary": "#6366f1",
    "accent": "#ec4899",
    "palette": ["#0284c7", "#6366f1", "#10b981", "#f59e0b", "#ec4899", "#8b5cf6", "#14b8a6"],
}


def get_theme_qss(theme_name: str) -> str:
    if theme_name.lower() == "light":
        return LIGHT_THEME_QSS
    return DARK_THEME_QSS


def get_chart_theme(theme_name: str) -> dict:
    if theme_name.lower() == "light":
        return CHART_LIGHT
    return CHART_DARK

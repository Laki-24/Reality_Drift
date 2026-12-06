from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QPushButton,
    QLineEdit,
    QComboBox,
    QLabel,
    QFileDialog,
)
from PySide6.QtGui import QIcon, QPixmap, QCursor
from PySide6.QtCore import Signal, Qt, QPoint

from core.resource import resource_path


class SettingsBar(QWidget):
    """
    Top Header Bar featuring:
    - Left: Home Brand Button with Logo + 'RealityDrift' text
    - Center/Right: Tracked folder selector, Rescan (silent total scan), search,
      installed filter, theme switcher, and dedicated Analytics button
    - Far Right: Integrated frameless window controls (Minimize, Maximize/Restore, Close)
    - Custom window drag and double-click maximize/restore
    """

    home_clicked = Signal()
    directory_changed = Signal(str)
    rescan_requested = Signal()
    search_changed = Signal(str)
    filter_mode_changed = Signal(bool)
    theme_changed = Signal(str)
    analytics_clicked = Signal()

    def __init__(self, default_dir: Optional[str] = None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("SettingsBar")
        self.setFixedHeight(54)
        self.current_dir = default_dir or str(Path.cwd().resolve())
        self._drag_pos: Optional[QPoint] = None
        self._init_ui()

    def _init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 6, 12, 6)
        layout.setSpacing(10)

        # 1. Top-Left Home Brand Button (Logo + "RealityDrift")
        self.home_btn = QPushButton(" RealityDrift")
        self.home_btn.setObjectName("HomeBrandButton")
        self.home_btn.setCursor(Qt.PointingHandCursor)
        self.home_btn.setToolTip("Click to return to Game Library")

        logo_path = resource_path("assets/realitydrift.png")
        if not logo_path.exists():
            logo_path = resource_path("assets/logo.png")
        if logo_path.exists():
            pix = QPixmap(str(logo_path)).scaled(26, 26, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.home_btn.setIcon(QIcon(pix))
            self.home_btn.setIconSize(pix.size())

        self.home_btn.clicked.connect(self.home_clicked.emit)
        layout.addWidget(self.home_btn)

        layout.addSpacing(6)

        # 2. Folder Section
        self.folder_btn = QPushButton()
        self.folder_btn.setCursor(Qt.PointingHandCursor)
        self._update_folder_btn_text()
        self.folder_btn.clicked.connect(self._on_choose_folder)

        self.rescan_btn = QPushButton("↻ Rescan")
        self.rescan_btn.setCursor(Qt.PointingHandCursor)
        self.rescan_btn.setToolTip("Total Scan: updates local games, Steam, and Epic Games libraries silently")
        self.rescan_btn.clicked.connect(self.rescan_requested.emit)

        layout.addWidget(self.folder_btn)
        layout.addWidget(self.rescan_btn)

        layout.addSpacing(6)

        # 3. Search Box
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("🔍 Search games...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setFixedWidth(180)
        self.search_input.textChanged.connect(self.search_changed.emit)
        layout.addWidget(self.search_input)

        # 4. Filter Toggle
        self.filter_combo = QComboBox()
        self.filter_combo.addItem("All Games", False)
        self.filter_combo.addItem("Installed Only", True)
        self.filter_combo.currentIndexChanged.connect(self._on_filter_changed)
        layout.addWidget(self.filter_combo)

        # 5. Dedicated Analytics Button
        self.analytics_btn = QPushButton("📊 Analytics")
        self.analytics_btn.setObjectName("AnalyticsNavButton")
        self.analytics_btn.setCursor(Qt.PointingHandCursor)
        self.analytics_btn.setToolTip("Open Full-Screen Playtime Analytics Dashboard")
        self.analytics_btn.clicked.connect(self.analytics_clicked.emit)
        layout.addWidget(self.analytics_btn)

        # Theme Switcher
        self.theme_combo = QComboBox()
        self.theme_combo.addItem("🌙 Dark", "Dark")
        self.theme_combo.addItem("☀️ Light", "Light")
        self.theme_combo.currentIndexChanged.connect(self._on_theme_changed)
        layout.addWidget(self.theme_combo)

        layout.addStretch()

        # 6. Integrated Frameless Window Controls
        win_controls_layout = QHBoxLayout()
        win_controls_layout.setContentsMargins(0, 0, 0, 0)
        win_controls_layout.setSpacing(4)

        self.min_btn = QPushButton("—")
        self.min_btn.setObjectName("WinMinBtn")
        self.min_btn.setToolTip("Minimize")
        self.min_btn.clicked.connect(self._minimize_window)

        self.max_btn = QPushButton("□")
        self.max_btn.setObjectName("WinMaxBtn")
        self.max_btn.setToolTip("Maximize / Restore")
        self.max_btn.clicked.connect(self._toggle_maximize_window)

        self.close_btn = QPushButton("✕")
        self.close_btn.setObjectName("WinCloseBtn")
        self.close_btn.setToolTip("Close")
        self.close_btn.clicked.connect(self._close_window)

        win_controls_layout.addWidget(self.min_btn)
        win_controls_layout.addWidget(self.max_btn)
        win_controls_layout.addWidget(self.close_btn)

        layout.addLayout(win_controls_layout)

    def _update_folder_btn_text(self):
        p = Path(self.current_dir)
        display = p.name if p.name else str(p)
        self.folder_btn.setText(f"📁 {display}")
        self.folder_btn.setToolTip(f"Active Folder: {p.resolve()}\nClick to change folder")

    def _on_choose_folder(self):
        chosen = QFileDialog.getExistingDirectory(
            self,
            "Select Tracked Parent Directory",
            self.current_dir,
            QFileDialog.ShowDirsOnly,
        )
        if chosen:
            self.current_dir = chosen
            self._update_folder_btn_text()
            self.directory_changed.emit(chosen)

    def _on_filter_changed(self, index: int):
        installed_only = self.filter_combo.currentData()
        self.filter_mode_changed.emit(bool(installed_only))

    def _on_theme_changed(self, index: int):
        theme_key = self.theme_combo.currentData()
        self.theme_changed.emit(str(theme_key))

    def set_directory(self, new_dir: str):
        self.current_dir = new_dir
        self._update_folder_btn_text()

    def set_analytics_active(self, active: bool):
        self.analytics_btn.setProperty("active", "true" if active else "false")
        self.analytics_btn.style().unpolish(self.analytics_btn)
        self.analytics_btn.style().polish(self.analytics_btn)

    def update_max_button_icon(self, is_maximized: bool):
        self.max_btn.setText("❐" if is_maximized else "□")

    # ----------------- Window Actions & Dragging -----------------
    def _minimize_window(self):
        win = self.window()
        if win:
            win.showMinimized()

    def _toggle_maximize_window(self):
        win = self.window()
        if win:
            if win.isMaximized():
                win.showNormal()
                self.max_btn.setText("□")
            else:
                win.showMaximized()
                self.max_btn.setText("❐")

    def _close_window(self):
        win = self.window()
        if win:
            win.close()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            win = self.window()
            if win and win.windowHandle():
                win.windowHandle().startSystemMove()
            else:
                self._drag_pos = event.globalPosition().toPoint() - self.window().pos()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_pos and event.buttons() == Qt.LeftButton:
            win = self.window()
            if win and not win.isMaximized():
                win.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._toggle_maximize_window()
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)

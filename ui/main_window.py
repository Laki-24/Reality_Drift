import sys
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QStackedWidget,
    QMessageBox,
    QApplication,
)
from PySide6.QtCore import Qt, QTimer, QPoint
from PySide6.QtGui import QIcon, QCursor

from core.db import Database
from core.scanner import LibraryScanner
from core.tracker import ProcessTracker
from core.storefronts import StorefrontManager, total_scan
from core.config import get_saved_games_dir, set_saved_games_dir, get_saved_theme, set_saved_theme
from core.resource import resource_path, ensure_app_logo
from ui.settings_bar import SettingsBar
from ui.library_grid import LibraryGrid
from ui.analytics_view import AnalyticsView
from ui.themes import get_theme_qss


class MainWindow(QMainWindow):
    """
    Main application window featuring:
    - Frameless window with custom drag, edge-resizing, and integrated header controls
    - Top Header with brand Home button, utility filters, and window controls
    - QStackedWidget hosting:
        Page 0: Main Game Library Grid
        Page 1: Full-Screen Analytics Dashboard
    - Automatic clean database and folder scanner
    """

    BORDER_MARGIN = 7

    def __init__(self, default_dir: Optional[str] = None):
        super().__init__()
        self.setWindowTitle("RealityDrift")
        self.resize(1260, 800)
        self.setMinimumSize(880, 560)

        # 1. Frameless window setup with taskbar integration
        self.setWindowFlags(
            Qt.Window
            | Qt.FramelessWindowHint
            | Qt.WindowSystemMenuHint
            | Qt.WindowMinimizeButtonHint
            | Qt.WindowMaximizeButtonHint
        )
        self.setAttribute(Qt.WA_Hover, True)
        self.setMouseTracking(True)

        # 2. Ensure application logos exist from root PNG and set window icon
        logo_png, logo_ico = ensure_app_logo()
        if logo_ico.exists():
            self.setWindowIcon(QIcon(str(logo_ico)))
        elif logo_png.exists():
            self.setWindowIcon(QIcon(str(logo_png)))

        # 3. Initialize Core Services with Persistent Configuration
        self.library_dir = default_dir or get_saved_games_dir()
        self.db = Database()
        self.scanner = LibraryScanner(self.db)
        self.storefronts = StorefrontManager(self.db)
        self.tracker = ProcessTracker(self.db, self)

        # State (Persisted theme)
        self.current_theme = get_saved_theme()
        self._resizing_edge: Optional[Qt.Edge] = None

        # 4. Setup UI Layout
        self._init_ui()

        # 5. Connect Signals
        self._connect_signals()

        # 6. Apply Initial Theme & Initial Silent Total Scan
        self.apply_theme(self.current_theme)
        QTimer.singleShot(80, self.total_scan_library)

    def _init_ui(self):
        self.central_widget = QWidget(self)
        self.central_widget.setObjectName("CentralWidget")
        self.setCentralWidget(self.central_widget)

        self.root_layout = QVBoxLayout(self.central_widget)
        self.root_layout.setContentsMargins(0, 0, 0, 0)
        self.root_layout.setSpacing(0)

        # Integrated Top Header Bar (Frameless Title Bar + Tools)
        self.settings_bar = SettingsBar(default_dir=self.library_dir, parent=self)
        self.root_layout.addWidget(self.settings_bar)

        # Central Stacked Widget
        self.stack = QStackedWidget(self)

        # Page 0: Game Library Grid
        self.library_grid = LibraryGrid(self.db, self.library_dir, self)
        self.stack.addWidget(self.library_grid)

        # Page 1: Full-Screen Analytics Dashboard
        self.analytics_view = AnalyticsView(self.db, theme_name=self.current_theme, parent=self)
        self.stack.addWidget(self.analytics_view)

        self.root_layout.addWidget(self.stack, stretch=1)

    def _connect_signals(self):
        # Settings Bar Navigation Signals
        self.settings_bar.home_clicked.connect(self.show_library_view)
        self.settings_bar.analytics_clicked.connect(self.show_analytics_view)
        self.settings_bar.directory_changed.connect(self._on_directory_changed)
        self.settings_bar.rescan_requested.connect(self.total_scan_library)
        self.settings_bar.search_changed.connect(self.library_grid.set_search_query)
        self.settings_bar.filter_mode_changed.connect(self.library_grid.set_installed_filter)
        self.settings_bar.theme_changed.connect(self.apply_theme)

        # Library Grid Signals
        self.library_grid.launch_game.connect(self._on_launch_game)
        self.library_grid.game_exe_changed.connect(self._on_game_modified)
        self.library_grid.game_details_changed.connect(self._on_game_modified)
        self.library_grid.games_merged.connect(self._on_game_modified)
        self.library_grid.choose_folder_requested.connect(self.settings_bar._on_choose_folder)
        self.library_grid.rescan_requested.connect(self.total_scan_library)

        # Analytics View Signals
        self.analytics_view.navigate_home.connect(self.show_library_view)

        # Process Tracker Signals
        self.tracker.game_started.connect(self._on_game_started)
        self.tracker.game_tick.connect(self._on_game_tick)
        self.tracker.game_stopped.connect(self._on_game_stopped)
        self.tracker.game_launch_failed.connect(self._on_game_launch_failed)

    # ----------------- View Navigation -----------------
    def show_library_view(self):
        self.stack.setCurrentIndex(0)
        self.settings_bar.set_analytics_active(False)

    def show_analytics_view(self):
        self.analytics_view.refresh_analytics()
        self.stack.setCurrentIndex(1)
        self.settings_bar.set_analytics_active(True)

    def apply_theme(self, theme_name: str):
        self.current_theme = theme_name
        set_saved_theme(theme_name)
        qss = get_theme_qss(theme_name)
        app = QApplication.instance()
        if app:
            app.setStyleSheet(qss)
        self.setStyleSheet(qss)
        self.analytics_view.set_theme(theme_name)
        self.library_grid.refilter_and_layout()

    def _on_directory_changed(self, new_dir: str):
        set_saved_games_dir(new_dir)
        self.library_dir = new_dir
        self.library_grid.set_parent_dir(new_dir)
        self.total_scan_library()

    def total_scan_library(self):
        """
        Executes a silent unified scan across:
        1. Local folder (only updates source='local')
        2. Steam libraries & playtime (only updates source='steam')
        3. Epic Games manifests (only updates source='epic')
        Refreshes UI immediately without any popup alert.
        """
        total_scan(self.db, self.library_dir)
        games = self.db.get_all_games(installed_only=False)
        self.library_grid.set_games(games)
        self.analytics_view.refresh_analytics()

    def _on_game_modified(self, game_id: Optional[int] = None):
        games = self.db.get_all_games(installed_only=False)
        self.library_grid.set_games(games)
        self.analytics_view.refresh_analytics()

    def _on_launch_game(self, game_id: int):
        self.tracker.launch_game(game_id, self.library_dir)

    def _on_game_started(self, game_id: int):
        self.library_grid.set_game_running(game_id, True, elapsed=0)

    def _on_game_tick(self, game_id: int, elapsed_seconds: int):
        self.library_grid.set_game_running(game_id, True, elapsed=elapsed_seconds)

    def _on_game_stopped(self, game_id: int, session_id: int, duration_seconds: int):
        self.library_grid.set_game_running(game_id, False)
        game = self.db.get_game_by_id(game_id)
        if game:
            self.library_grid.update_game_playtime(game_id, game["total_playtime"])
        self.analytics_view.refresh_analytics()

    def _on_game_launch_failed(self, game_id: int, error_message: str):
        QMessageBox.warning(self, "Launch Error", error_message)

    # ----------------- Frameless Window Edge Resizing -----------------
    def _get_edge_at(self, pos: QPoint):
        if self.isMaximized():
            return None

        rect = self.rect()
        m = self.BORDER_MARGIN

        left = pos.x() <= m
        right = pos.x() >= rect.width() - m
        top = pos.y() <= m
        bottom = pos.y() >= rect.height() - m

        if top and left:
            return Qt.TopEdge | Qt.LeftEdge
        if top and right:
            return Qt.TopEdge | Qt.RightEdge
        if bottom and left:
            return Qt.BottomEdge | Qt.LeftEdge
        if bottom and right:
            return Qt.BottomEdge | Qt.RightEdge
        if left:
            return Qt.LeftEdge
        if right:
            return Qt.RightEdge
        if top:
            return Qt.TopEdge
        if bottom:
            return Qt.BottomEdge
        return None

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            edge = self._get_edge_at(event.position().toPoint())
            if edge and self.windowHandle():
                self.windowHandle().startSystemResize(edge)
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        edge = self._get_edge_at(pos)

        if edge:
            if edge in (Qt.TopEdge | Qt.LeftEdge, Qt.BottomEdge | Qt.RightEdge):
                self.setCursor(Qt.SizeFDiagCursor)
            elif edge in (Qt.TopEdge | Qt.RightEdge, Qt.BottomEdge | Qt.LeftEdge):
                self.setCursor(Qt.SizeBDiagCursor)
            elif edge in (Qt.LeftEdge, Qt.RightEdge):
                self.setCursor(Qt.SizeHorCursor)
            elif edge in (Qt.TopEdge, Qt.BottomEdge):
                self.setCursor(Qt.SizeVerCursor)
        else:
            self.unsetCursor()

        super().mouseMoveEvent(event)

    def changeEvent(self, event):
        if event.type() == event.Type.WindowStateChange:
            self.settings_bar.update_max_button_icon(self.isMaximized())
        super().changeEvent(event)

    def closeEvent(self, event):
        self.tracker.stop_all()
        super().closeEvent(event)

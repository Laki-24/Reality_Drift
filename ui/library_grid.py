import os
import subprocess
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtWidgets import (
    QWidget,
    QScrollArea,
    QGridLayout,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QMenu,
    QFileDialog,
    QDialog,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QLineEdit,
    QSpinBox,
    QFormLayout,
)
from PySide6.QtGui import QPixmap, QIcon, QCursor
from PySide6.QtCore import Signal, Qt

from core.db import Database


def format_duration(seconds: int) -> str:
    """Formats duration seconds into human-friendly string like 2h 45m or 15m."""
    if seconds <= 0:
        return "0m"
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    if hours > 0:
        return f"{hours}h {minutes}m"
    if minutes > 0:
        return f"{minutes}m"
    return f"{secs}s"


class GameCard(QWidget):
    """
    Sleek interactive game card.
    Displays icon, title, playtime, source, installed badge, playing indicator, and 3-dot menu.
    """
    launch_requested = Signal(int)  # game_id
    change_exe_requested = Signal(int)  # game_id
    link_profile_requested = Signal(int)  # game_id
    view_sessions_requested = Signal(int)  # game_id
    edit_details_requested = Signal(int)  # game_id

    def __init__(self, game_data: Dict[str, Any], parent_dir: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.game_data = game_data
        self.parent_dir = parent_dir
        self.game_id = game_data["id"]
        self.is_running = False
        self.setObjectName("GameCard")
        self.setFixedSize(210, 275)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(8)

        # Header with source badge, status badge & 3-dot menu
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(6)

        # Source badge (Steam / Epic / Local)
        source = self.game_data.get("source", "local").lower()
        self.source_badge = QLabel()
        if source == "steam":
            self.source_badge.setText("Steam")
            self.source_badge.setObjectName("SteamBadge")
        elif source == "epic":
            self.source_badge.setText("Epic")
            self.source_badge.setObjectName("EpicBadge")
        else:
            self.source_badge.setText("Local")
            self.source_badge.setObjectName("LocalBadge")
        top_row.addWidget(self.source_badge)

        # Status badge
        is_installed = bool(self.game_data.get("installed", 1))
        self.status_badge = QLabel()
        if is_installed:
            self.status_badge.setText("● Installed")
            self.status_badge.setObjectName("InstalledBadge")
        else:
            self.status_badge.setText("○ Missing")
            self.status_badge.setObjectName("UninstalledBadge")
        top_row.addWidget(self.status_badge)

        top_row.addStretch()

        # Three-dot menu button
        self.menu_btn = QPushButton("⋮")
        self.menu_btn.setObjectName("IconButton")
        self.menu_btn.setFixedSize(24, 24)
        self.menu_btn.setToolTip("Options")
        self.menu_btn.clicked.connect(self._show_context_menu)
        top_row.addWidget(self.menu_btn)

        main_layout.addLayout(top_row)

        # Game Icon
        self.icon_label = QLabel()
        self.icon_label.setAlignment(Qt.AlignCenter)
        self.icon_label.setFixedSize(186, 115)
        self._load_icon()
        main_layout.addWidget(self.icon_label, alignment=Qt.AlignCenter)

        # Title
        self.title_label = QLabel(self.game_data.get("title", "Unknown Game"))
        self.title_label.setObjectName("SectionTitle")
        self.title_label.setWordWrap(True)
        self.title_label.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.title_label.setFixedHeight(40)
        main_layout.addWidget(self.title_label)

        # Bottom row: Playtime badge and Running state
        bottom_row = QHBoxLayout()
        bottom_row.setContentsMargins(0, 0, 0, 0)

        total_secs = self.game_data.get("total_playtime", 0)
        self.playtime_badge = QLabel(f"⏱ {format_duration(total_secs)}")
        self.playtime_badge.setObjectName("PlaytimeBadge")
        bottom_row.addWidget(self.playtime_badge)

        bottom_row.addStretch()

        self.running_badge = QLabel("▶ Playing")
        self.running_badge.setObjectName("RunningBadge")
        self.running_badge.setVisible(False)
        bottom_row.addWidget(self.running_badge)

        main_layout.addLayout(bottom_row)

    def _load_icon(self):
        icon_path = self.game_data.get("icon_path")
        pixmap = None
        if icon_path and Path(icon_path).exists():
            pixmap = QPixmap(icon_path)

        if not pixmap or pixmap.isNull():
            pixmap = QPixmap(96, 96)
            pixmap.fill(Qt.transparent)

        scaled = pixmap.scaled(96, 96, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.icon_label.setPixmap(scaled)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            if not self.menu_btn.geometry().contains(event.position().toPoint()):
                if not self.is_running and bool(self.game_data.get("installed", 1)):
                    self.launch_requested.emit(self.game_id)
        super().mousePressEvent(event)

    def _show_context_menu(self):
        menu = QMenu(self)

        launch_act = menu.addAction("▶ Launch Game")
        launch_act.setEnabled(not self.is_running and bool(self.game_data.get("installed", 1)))
        launch_act.triggered.connect(lambda: self.launch_requested.emit(self.game_id))

        menu.addSeparator()

        edit_act = menu.addAction("✏️ Edit Game Details / Playtime...")
        edit_act.triggered.connect(lambda: self.edit_details_requested.emit(self.game_id))

        change_exe_act = menu.addAction("🎯 Select .exe File...")
        change_exe_act.triggered.connect(lambda: self.change_exe_requested.emit(self.game_id))

        link_act = menu.addAction("🔗 Link to Past Game...")
        link_act.triggered.connect(lambda: self.link_profile_requested.emit(self.game_id))

        sessions_act = menu.addAction("📊 View Play Sessions...")
        sessions_act.triggered.connect(lambda: self.view_sessions_requested.emit(self.game_id))

        folder_act = menu.addAction("📂 Open Game Folder")
        folder_act.triggered.connect(self._open_game_folder)

        menu.exec(QCursor.pos())

    def _open_game_folder(self):
        raw_folder = Path(self.game_data.get("folder_name", ""))
        p = raw_folder.resolve() if raw_folder.is_absolute() else (Path(self.parent_dir) / raw_folder).resolve()
        if p.exists():
            try:
                os.startfile(str(p))
            except Exception:
                subprocess.Popen(["explorer", str(p)])
        else:
            QMessageBox.warning(self, "Folder Not Found", f"Directory does not exist:\n{p}")

    def set_running_state(self, running: bool, live_elapsed: int = 0):
        self.is_running = running
        self.running_badge.setVisible(running)
        self.setProperty("running", "true" if running else "false")
        self.style().unpolish(self)
        self.style().polish(self)

        base_playtime = self.game_data.get("total_playtime", 0)
        display_playtime = base_playtime + (live_elapsed if running else 0)
        self.playtime_badge.setText(f"⏱ {format_duration(display_playtime)}")

    def update_playtime(self, new_total_seconds: int):
        self.game_data["total_playtime"] = new_total_seconds
        self.playtime_badge.setText(f"⏱ {format_duration(new_total_seconds)}")


class EditGameDialog(QDialog):
    """
    Dialog allowing manual adjustments of game details:
    - Title
    - Imported / Past Playtime (Hours & Minutes)
    - Custom Icon Path (via file picker)
    - Executable Relative Path (via file picker)
    """

    def __init__(self, game_data: Dict[str, Any], parent_dir: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.game_data = game_data
        self.parent_dir = parent_dir
        self.setWindowTitle(f"Edit Game Details — {game_data.get('title', 'Game')}")
        self.setMinimumSize(480, 340)
        self._init_ui()

    def _init_ui(self):
        vbox = QVBoxLayout(self)
        vbox.setContentsMargins(20, 20, 20, 20)
        vbox.setSpacing(14)

        header = QLabel("Edit Game Details & Playtime")
        header.setObjectName("HeaderTitle")
        header.setStyleSheet("font-size: 16px; font-weight: 700;")
        vbox.addWidget(header)

        sub = QLabel("Adjust game metadata, custom artwork, or set historical playtime.")
        sub.setObjectName("Subtitle")
        vbox.addWidget(sub)

        form_layout = QFormLayout()
        form_layout.setSpacing(10)

        # 1. Title
        self.title_input = QLineEdit(self.game_data.get("title", ""))
        form_layout.addRow("Game Title:", self.title_input)

        # 2. Imported Playtime (Hours & Minutes)
        current_imported_sec = self.game_data.get("imported_playtime_sec", 0) or 0
        init_hours = current_imported_sec // 3600
        init_mins = (current_imported_sec % 3600) // 60

        pt_row = QHBoxLayout()
        self.hours_spin = QSpinBox()
        self.hours_spin.setRange(0, 999999)
        self.hours_spin.setValue(init_hours)
        self.hours_spin.setSuffix(" hrs")

        self.mins_spin = QSpinBox()
        self.mins_spin.setRange(0, 59)
        self.mins_spin.setValue(init_mins)
        self.mins_spin.setSuffix(" mins")

        pt_row.addWidget(self.hours_spin)
        pt_row.addWidget(self.mins_spin)
        form_layout.addRow("Past Playtime:", pt_row)

        # 3. Custom Icon Path
        icon_row = QHBoxLayout()
        self.icon_input = QLineEdit(self.game_data.get("icon_path", "") or "")
        self.icon_btn = QPushButton("Browse...")
        self.icon_btn.clicked.connect(self._browse_icon)
        icon_row.addWidget(self.icon_input)
        icon_row.addWidget(self.icon_btn)
        form_layout.addRow("Custom Icon:", icon_row)

        # 4. Executable
        exe_row = QHBoxLayout()
        self.exe_input = QLineEdit(self.game_data.get("exe_rel_path", "") or "")
        self.exe_btn = QPushButton("Browse...")
        self.exe_btn.clicked.connect(self._browse_exe)
        exe_row.addWidget(self.exe_input)
        exe_row.addWidget(self.exe_btn)
        form_layout.addRow("Executable:", exe_row)

        vbox.addLayout(form_layout)

        # Buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("Save Changes")
        save_btn.setObjectName("PrimaryButton")
        save_btn.clicked.connect(self.accept)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        vbox.addLayout(btn_row)

    def _browse_icon(self):
        chosen, _ = QFileDialog.getOpenFileName(
            self,
            "Select Game Icon / Artwork",
            self.parent_dir,
            "Images (*.png *.ico *.jpg *.jpeg *.bmp)",
        )
        if chosen:
            self.icon_input.setText(chosen)

    def _browse_exe(self):
        raw_folder = Path(self.game_data.get("folder_name", ""))
        game_folder = raw_folder.resolve() if raw_folder.is_absolute() else (Path(self.parent_dir) / raw_folder).resolve()
        start_dir = str(game_folder) if game_folder.exists() else self.parent_dir

        chosen, _ = QFileDialog.getOpenFileName(
            self,
            "Select Executable File",
            start_dir,
            "Executable Files (*.exe)",
        )
        if chosen:
            chosen_path = Path(chosen).resolve()
            if game_folder.resolve() in chosen_path.parents:
                self.exe_input.setText(str(chosen_path.relative_to(game_folder.resolve())))
            else:
                self.exe_input.setText(chosen_path.name)

    def get_title(self) -> str:
        return self.title_input.text().strip()

    def get_imported_playtime_sec(self) -> int:
        return self.hours_spin.value() * 3600 + self.mins_spin.value() * 60

    def get_icon_path(self) -> Optional[str]:
        val = self.icon_input.text().strip()
        return val if val else None

    def get_exe_path(self) -> str:
        return self.exe_input.text().strip()


class LibraryGrid(QWidget):
    """
    Scrollable responsive grid view of game cards with horizontal centering.
    Dynamically recalculates columns and centers all cards across windowed and maximized modes.
    """
    launch_game = Signal(int)
    game_exe_changed = Signal(int)
    game_details_changed = Signal(int)
    games_merged = Signal()
    choose_folder_requested = Signal()
    rescan_requested = Signal()

    CARD_WIDTH = 210
    SPACING = 20
    HORIZONTAL_MARGIN = 48

    def __init__(self, db: Database, parent_dir: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.db = db
        self.parent_dir = parent_dir
        self.cards: Dict[int, GameCard] = {}
        self.games: List[Dict[str, Any]] = []
        self.search_query: str = ""
        self.installed_only: bool = False
        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Scroll area for cards
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setFrameShape(QScrollArea.NoFrame)

        # Container widget that centers the inner grid host horizontally
        self.container_widget = QWidget()
        self.container_layout = QVBoxLayout(self.container_widget)
        self.container_layout.setContentsMargins(24, 24, 24, 24)
        self.container_layout.setAlignment(Qt.AlignTop | Qt.AlignHCenter)

        # Inner grid host
        self.grid_host = QWidget(self.container_widget)
        self.grid_layout = QGridLayout(self.grid_host)
        self.grid_layout.setContentsMargins(0, 0, 0, 0)
        self.grid_layout.setSpacing(self.SPACING)
        self.grid_layout.setAlignment(Qt.AlignTop | Qt.AlignHCenter)

        self.container_layout.addWidget(self.grid_host, alignment=Qt.AlignHCenter | Qt.AlignTop)

        # Empty state container
        self.empty_widget = QWidget(self.container_widget)
        empty_layout = QVBoxLayout(self.empty_widget)
        empty_layout.setAlignment(Qt.AlignCenter)
        empty_layout.setSpacing(12)

        icon_label = QLabel("🎮", self.empty_widget)
        icon_label.setStyleSheet("font-size: 54px; margin-bottom: 4px;")
        icon_label.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(icon_label)

        title_label = QLabel("No Games Detected", self.empty_widget)
        title_label.setObjectName("HeaderTitle")
        title_label.setStyleSheet("font-size: 20px; font-weight: 700;")
        title_label.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(title_label)

        desc_label = QLabel(
            "RealityDrift automatically scans immediate subdirectories where each folder represents a game.\n"
            "Select your local Games folder or click 'Sync Storefronts' to import Steam & Epic Games.",
            self.empty_widget,
        )
        desc_label.setObjectName("Subtitle")
        desc_label.setAlignment(Qt.AlignCenter)
        desc_label.setStyleSheet("line-height: 1.4;")
        empty_layout.addWidget(desc_label)

        btn_row = QHBoxLayout()
        btn_row.setAlignment(Qt.AlignCenter)
        btn_row.setSpacing(12)

        self.empty_folder_btn = QPushButton("📁 Select Games Folder...", self.empty_widget)
        self.empty_folder_btn.setObjectName("PrimaryButton")
        self.empty_folder_btn.setCursor(Qt.PointingHandCursor)
        self.empty_folder_btn.clicked.connect(self.choose_folder_requested.emit)

        self.empty_rescan_btn = QPushButton("↻ Rescan", self.empty_widget)
        self.empty_rescan_btn.setCursor(Qt.PointingHandCursor)
        self.empty_rescan_btn.clicked.connect(self.rescan_requested.emit)

        btn_row.addWidget(self.empty_folder_btn)
        btn_row.addWidget(self.empty_rescan_btn)
        empty_layout.addLayout(btn_row)

        self.container_layout.addWidget(self.empty_widget, alignment=Qt.AlignCenter)
        self.empty_widget.setVisible(False)

        self.scroll_area.setWidget(self.container_widget)
        main_layout.addWidget(self.scroll_area)

    def set_parent_dir(self, parent_dir: str):
        self.parent_dir = parent_dir
        for card in self.cards.values():
            card.parent_dir = parent_dir

    def set_games(self, games: List[Dict[str, Any]]):
        self.games = games
        self.refilter_and_layout()

    def refilter_and_layout(self):
        # Clear existing cards
        for card in self.cards.values():
            card.setParent(None)
        self.cards.clear()

        # Filter games
        filtered = []
        for g in self.games:
            if self.installed_only and not g.get("installed", 1):
                continue
            if self.search_query:
                title = g.get("title", "").lower()
                slug = g.get("slug", "").lower()
                q = self.search_query.lower()
                if q not in title and q not in slug:
                    continue
            filtered.append(g)

        if not filtered:
            self.grid_host.setVisible(False)
            self.empty_widget.setVisible(True)
            return

        self.empty_widget.setVisible(False)
        self.grid_host.setVisible(True)

        # Responsive Centered Column Layout Calculation
        viewport_w = self.scroll_area.viewport().width() if self.scroll_area.viewport() else self.width()
        viewport_w = max(400, viewport_w)
        available_w = max(300, viewport_w - self.HORIZONTAL_MARGIN)

        columns = max(1, available_w // (self.CARD_WIDTH + self.SPACING))
        # Ensure we don't create empty excess columns if total games is smaller
        actual_cols = min(columns, len(filtered))
        actual_cols = max(1, actual_cols)

        # Fix grid host width so it centers cleanly in the viewport
        host_w = actual_cols * self.CARD_WIDTH + (actual_cols - 1) * self.SPACING
        self.grid_host.setFixedWidth(host_w)

        for idx, g in enumerate(filtered):
            card = GameCard(g, self.parent_dir, self.grid_host)
            card.launch_requested.connect(self.launch_game.emit)
            card.edit_details_requested.connect(self._on_edit_details)
            card.change_exe_requested.connect(self._on_change_exe)
            card.link_profile_requested.connect(self._on_link_profile)
            card.view_sessions_requested.connect(self._on_view_sessions)

            row = idx // actual_cols
            col = idx % actual_cols
            self.grid_layout.addWidget(card, row, col, Qt.AlignCenter)
            self.cards[g["id"]] = card

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.cards:
            self.refilter_and_layout()

    def set_search_query(self, query: str):
        self.search_query = query.strip()
        self.refilter_and_layout()

    def set_installed_filter(self, installed_only: bool):
        self.installed_only = installed_only
        self.refilter_and_layout()

    def set_game_running(self, game_id: int, running: bool, elapsed: int = 0):
        if game_id in self.cards:
            self.cards[game_id].set_running_state(running, elapsed)

    def update_game_playtime(self, game_id: int, new_total: int):
        if game_id in self.cards:
            self.cards[game_id].update_playtime(new_total)

    def _on_edit_details(self, game_id: int):
        game = self.db.get_game_by_id(game_id)
        if not game:
            return

        dialog = EditGameDialog(game, self.parent_dir, self)
        if dialog.exec() == QDialog.Accepted:
            new_title = dialog.get_title()
            new_imported_sec = dialog.get_imported_playtime_sec()
            new_icon = dialog.get_icon_path()
            new_exe = dialog.get_exe_path()

            self.db.update_game_details(
                game_id=game_id,
                title=new_title,
                imported_playtime_sec=new_imported_sec,
                icon_path=new_icon,
                exe_rel_path=new_exe,
            )

            # Update live card immediately if present
            if game_id in self.cards:
                updated_game = self.db.get_game_by_id(game_id)
                if updated_game:
                    self.cards[game_id].game_data = updated_game
                    self.cards[game_id].title_label.setText(updated_game.get("title", ""))
                    self.cards[game_id].update_playtime(updated_game.get("total_playtime", 0))
                    self.cards[game_id]._load_icon()

            self.game_details_changed.emit(game_id)
            self.games_merged.emit()

    def _on_change_exe(self, game_id: int):
        game = self.db.get_game_by_id(game_id)
        if not game:
            return

        raw_folder = Path(game["folder_name"])
        game_folder = raw_folder.resolve() if raw_folder.is_absolute() else (Path(self.parent_dir) / raw_folder).resolve()
        initial_dir = str(game_folder) if game_folder.exists() else self.parent_dir

        chosen_exe, _ = QFileDialog.getOpenFileName(
            self,
            f"Select Executable for {game['title']}",
            initial_dir,
            "Executable Files (*.exe)",
        )
        if chosen_exe:
            chosen_path = Path(chosen_exe).resolve()
            if game_folder.resolve() in chosen_path.parents:
                exe_rel = str(chosen_path.relative_to(game_folder.resolve()))
            else:
                exe_rel = chosen_path.name

            from core.icon_extractor import IconExtractor
            extractor = IconExtractor()
            icon_path = extractor.extract_icon(str(chosen_path), game["slug"], game["title"])

            self.db.update_game_exe(game_id, exe_rel, icon_path)
            self.game_exe_changed.emit(game_id)
            QMessageBox.information(
                self,
                "Executable Updated",
                f"Configured executable:\n{exe_rel}",
            )

    def _on_link_profile(self, game_id: int):
        all_games = self.db.get_all_games(installed_only=False)
        candidates = [g for g in all_games if g["id"] != game_id]
        if not candidates:
            QMessageBox.information(
                self, "No Other Profiles", "There are no other game profiles to link to."
            )
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("Link to Existing Game Profile")
        dialog.setMinimumSize(420, 320)
        vbox = QVBoxLayout(dialog)

        vbox.addWidget(
            QLabel("Select an existing game profile to merge this game's session history into:")
        )

        list_widget = QListWidget()
        for g in candidates:
            dur = format_duration(g.get("total_playtime", 0))
            status = "Installed" if g.get("installed", 1) else "Uninstalled"
            source_tag = f"[{g.get('source', 'local').upper()}]"
            item = QListWidgetItem(f"{g['title']} {source_tag} ({status}) — Playtime: {dur}")
            item.setData(Qt.UserRole, g["slug"])
            list_widget.addItem(item)
        vbox.addWidget(list_widget)

        btn_row = QHBoxLayout()
        link_btn = QPushButton("Link & Merge")
        cancel_btn = QPushButton("Cancel")
        btn_row.addStretch()
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(link_btn)
        vbox.addLayout(btn_row)

        cancel_btn.clicked.connect(dialog.reject)

        def do_link():
            selected = list_widget.currentItem()
            if not selected:
                QMessageBox.warning(dialog, "Select Profile", "Please choose a game profile to link to.")
                return
            target_slug = selected.data(Qt.UserRole)
            success = self.db.link_game_profile(target_slug, game_id)
            if success:
                dialog.accept()
                self.games_merged.emit()
                QMessageBox.information(
                    self,
                    "Profiles Linked",
                    "Session history and playtime have been successfully merged!",
                )
            else:
                QMessageBox.critical(dialog, "Error", "Failed to link profiles.")

        link_btn.clicked.connect(do_link)
        dialog.exec()

    def _on_view_sessions(self, game_id: int):
        game = self.db.get_game_by_id(game_id)
        if not game:
            return

        sessions = self.db.get_game_sessions(game_id)

        dialog = QDialog(self)
        dialog.setWindowTitle(f"Play Sessions: {game['title']}")
        dialog.setMinimumSize(540, 360)
        vbox = QVBoxLayout(dialog)

        summary_label = QLabel(
            f"<b>{game['title']}</b> &nbsp;—&nbsp; Total Sessions: {len(sessions)} &nbsp;|&nbsp; "
            f"Total Playtime: {format_duration(game.get('total_playtime', 0))}"
        )
        summary_label.setObjectName("SectionTitle")
        vbox.addWidget(summary_label)

        table = QTableWidget(len(sessions), 4)
        table.setHorizontalHeaderLabels(["Date", "Start Time", "Finish Time", "Duration"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setAlternatingRowColors(True)

        from datetime import datetime
        for row, s in enumerate(sessions):
            st_dt = datetime.fromtimestamp(s["start_ts"])
            et_dt = datetime.fromtimestamp(s["end_ts"])
            dur_str = format_duration(s["duration_seconds"])

            table.setItem(row, 0, QTableWidgetItem(st_dt.strftime("%Y-%m-%d")))
            table.setItem(row, 1, QTableWidgetItem(st_dt.strftime("%I:%M:%S %p")))
            table.setItem(row, 2, QTableWidgetItem(et_dt.strftime("%I:%M:%S %p")))
            table.setItem(row, 3, QTableWidgetItem(dur_str))

        vbox.addWidget(table)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(dialog.accept)
        vbox.addWidget(close_btn, alignment=Qt.AlignRight)

        dialog.exec()

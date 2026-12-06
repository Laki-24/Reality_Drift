import calendar
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QScrollArea,
    QFrame,
    QButtonGroup,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCursor, QPixmap, QIcon

import matplotlib
matplotlib.use("QtAgg")
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from core.db import Database
from ui.themes import get_chart_theme
from ui.library_grid import format_duration


class KPICard(QFrame):
    """Sleek KPI stat summary card."""

    def __init__(self, title: str, icon_symbol: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("GameCard")
        self.setFixedHeight(95)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(4)

        top_row = QHBoxLayout()
        self.title_lbl = QLabel(title.upper())
        self.title_lbl.setObjectName("Subtitle")
        self.title_lbl.setStyleSheet("font-size: 11px; font-weight: 600; letter-spacing: 0.5px;")

        self.icon_lbl = QLabel(icon_symbol)
        self.icon_lbl.setStyleSheet("font-size: 16px;")

        top_row.addWidget(self.title_lbl)
        top_row.addStretch()
        top_row.addWidget(self.icon_lbl)
        layout.addLayout(top_row)

        self.value_lbl = QLabel("—")
        self.value_lbl.setObjectName("HeaderTitle")
        self.value_lbl.setStyleSheet("font-size: 22px; font-weight: 800; color: #38bdf8;")
        layout.addWidget(self.value_lbl)

        self.subtext_lbl = QLabel("")
        self.subtext_lbl.setObjectName("Subtitle")
        self.subtext_lbl.setStyleSheet("font-size: 11px;")
        layout.addWidget(self.subtext_lbl)

    def set_content(self, value: str, subtext: str = "", highlight_color: Optional[str] = None):
        self.value_lbl.setText(value)
        self.subtext_lbl.setText(subtext)
        if highlight_color:
            self.value_lbl.setStyleSheet(f"font-size: 22px; font-weight: 800; color: {highlight_color};")


class AnalyticsView(QWidget):
    """
    Full-Screen Analytics Dashboard featuring:
    - Top KPI Row: Lifetime Playtime, Most Played Game, Total Sessions, Current Weekly Playtime
    - Interactive Weekly/Monthly Bar Chart with period navigation
    - Game Contribution Donut Breakdown
    - Interactive Drill-Down Session History Table
    """

    navigate_home = Signal()

    def __init__(self, db: Database, theme_name: str = "Dark", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.db = db
        self.theme_name = theme_name

        self.view_mode = "week"  # "week" or "month"
        self.current_ref_date = datetime.now()
        self.selected_day_str: Optional[str] = None
        self.bar_rects = []
        self.bar_dates = []

        self._init_ui()
        self.refresh_analytics()

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Scroll area for entire dashboard
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setFrameShape(QScrollArea.NoFrame)

        container = QWidget()
        self.content_layout = QVBoxLayout(container)
        self.content_layout.setContentsMargins(28, 20, 28, 24)
        self.content_layout.setSpacing(18)

        # 1. Header Bar with Back Button & Title
        header_row = QHBoxLayout()
        self.back_btn = QPushButton("← Back to Library")
        self.back_btn.setObjectName("PrimaryButton")
        self.back_btn.setCursor(Qt.PointingHandCursor)
        self.back_btn.clicked.connect(self.navigate_home.emit)
        header_row.addWidget(self.back_btn)

        dash_title = QLabel("Playtime Analytics Dashboard")
        dash_title.setObjectName("HeaderTitle")
        dash_title.setStyleSheet("font-size: 20px; font-weight: 800; margin-left: 10px;")
        header_row.addWidget(dash_title)

        header_row.addStretch()

        self.refresh_btn = QPushButton("↻ Refresh Analytics")
        self.refresh_btn.setCursor(Qt.PointingHandCursor)
        self.refresh_btn.clicked.connect(self.refresh_analytics)
        header_row.addWidget(self.refresh_btn)

        self.content_layout.addLayout(header_row)

        # 2. Top KPI Cards Row
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)

        self.kpi_lifetime = KPICard("Lifetime Playtime", "⏱", container)
        self.kpi_most_played = KPICard("Most Played Game", "👑", container)
        self.kpi_sessions = KPICard("Total Sessions", "🎮", container)
        self.kpi_weekly = KPICard("This Week's Playtime", "📈", container)

        kpi_row.addWidget(self.kpi_lifetime)
        kpi_row.addWidget(self.kpi_most_played)
        kpi_row.addWidget(self.kpi_sessions)
        kpi_row.addWidget(self.kpi_weekly)
        self.content_layout.addLayout(kpi_row)

        # 3. Main Visuals Section (Charts side-by-side)
        visuals_row = QHBoxLayout()
        visuals_row.setSpacing(16)

        # Left / Center: Bar Chart Card
        self.bar_card = QFrame()
        self.bar_card.setObjectName("GameCard")
        bar_card_layout = QVBoxLayout(self.bar_card)
        bar_card_layout.setContentsMargins(18, 14, 18, 14)
        bar_card_layout.setSpacing(10)

        # Bar controls
        bar_controls = QHBoxLayout()
        bar_title = QLabel("Playtime Activity")
        bar_title.setObjectName("SectionTitle")
        bar_controls.addWidget(bar_title)

        bar_controls.addStretch()

        self.btn_week = QPushButton("Weekly")
        self.btn_week.setCheckable(True)
        self.btn_week.setChecked(True)
        self.btn_week.clicked.connect(lambda: self._set_mode("week"))

        self.btn_month = QPushButton("Monthly")
        self.btn_month.setCheckable(True)
        self.btn_month.clicked.connect(lambda: self._set_mode("month"))

        self.mode_group = QButtonGroup(self)
        self.mode_group.addButton(self.btn_week)
        self.mode_group.addButton(self.btn_month)

        bar_controls.addWidget(self.btn_week)
        bar_controls.addWidget(self.btn_month)

        bar_controls.addSpacing(12)

        self.prev_btn = QPushButton("<")
        self.prev_btn.setObjectName("NavArrowBtn")
        self.prev_btn.setToolTip("Previous Period")
        self.prev_btn.setCursor(Qt.PointingHandCursor)
        self.prev_btn.clicked.connect(self._prev_period)

        self.period_label = QLabel("This Week")
        self.period_label.setObjectName("SectionTitle")
        self.period_label.setStyleSheet("font-size: 13px; font-weight: 600;")

        self.next_btn = QPushButton(">")
        self.next_btn.setObjectName("NavArrowBtn")
        self.next_btn.setToolTip("Next Period")
        self.next_btn.setCursor(Qt.PointingHandCursor)
        self.next_btn.clicked.connect(self._next_period)

        bar_controls.addWidget(self.prev_btn)
        bar_controls.addWidget(self.period_label)
        bar_controls.addWidget(self.next_btn)

        bar_card_layout.addLayout(bar_controls)

        # Bar Canvas
        self.bar_fig = Figure(figsize=(6.2, 2.8), dpi=100)
        self.bar_canvas = FigureCanvas(self.bar_fig)
        self.bar_canvas.setFixedHeight(260)
        self.bar_canvas.setCursor(QCursor(Qt.PointingHandCursor))
        self.bar_canvas.mpl_connect("button_press_event", self._on_bar_clicked)
        bar_card_layout.addWidget(self.bar_canvas)

        bar_hint = QLabel("💡 Tip: Click any bar to drill down into the session history below.")
        bar_hint.setObjectName("Subtitle")
        bar_hint.setAlignment(Qt.AlignCenter)
        bar_card_layout.addWidget(bar_hint)

        visuals_row.addWidget(self.bar_card, stretch=6)

        # Right: Donut Breakdown Card
        self.donut_card = QFrame()
        self.donut_card.setObjectName("GameCard")
        self.donut_card.setMinimumWidth(320)
        donut_layout = QVBoxLayout(self.donut_card)
        donut_layout.setContentsMargins(18, 14, 18, 14)
        donut_layout.setSpacing(10)

        donut_title = QLabel("Game Contribution")
        donut_title.setObjectName("SectionTitle")
        donut_layout.addWidget(donut_title)

        self.donut_fig = Figure(figsize=(3.8, 2.8), dpi=100)
        self.donut_canvas = FigureCanvas(self.donut_fig)
        self.donut_canvas.setFixedHeight(260)
        donut_layout.addWidget(self.donut_canvas)

        self.donut_subtitle = QLabel("Share of total recorded playtime")
        self.donut_subtitle.setObjectName("Subtitle")
        self.donut_subtitle.setAlignment(Qt.AlignCenter)
        donut_layout.addWidget(self.donut_subtitle)

        visuals_row.addWidget(self.donut_card, stretch=4)
        self.content_layout.addLayout(visuals_row)

        # 4. Interactive Drill-Down Table Card
        self.detail_card = QFrame()
        self.detail_card.setObjectName("GameCard")
        detail_layout = QVBoxLayout(self.detail_card)
        detail_layout.setContentsMargins(18, 16, 18, 16)
        detail_layout.setSpacing(12)

        detail_header_row = QHBoxLayout()
        self.detail_title = QLabel("Session History")
        self.detail_title.setObjectName("SectionTitle")
        self.detail_title.setStyleSheet("font-size: 15px; font-weight: 700;")
        detail_header_row.addWidget(self.detail_title)

        detail_header_row.addStretch()

        self.reset_filter_btn = QPushButton("Show All Recent Sessions")
        self.reset_filter_btn.setCursor(Qt.PointingHandCursor)
        self.reset_filter_btn.clicked.connect(self._clear_day_filter)
        detail_header_row.addWidget(self.reset_filter_btn)

        detail_layout.addLayout(detail_header_row)

        self.sessions_table = QTableWidget(0, 5)
        self.sessions_table.setHorizontalHeaderLabels(["Game", "Date", "Start Time", "Finish Time", "Exact Duration"])
        self.sessions_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.sessions_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.sessions_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.sessions_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.sessions_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.sessions_table.setMinimumHeight(240)
        self.sessions_table.setAlternatingRowColors(True)
        detail_layout.addWidget(self.sessions_table)

        self.content_layout.addWidget(self.detail_card)

        self.scroll_area.setWidget(container)
        root_layout.addWidget(self.scroll_area)

    def set_theme(self, theme_name: str):
        self.theme_name = theme_name
        self.refresh_analytics()

    def _set_mode(self, mode: str):
        self.view_mode = mode
        self.selected_day_str = None
        self.refresh_analytics()

    def _prev_period(self):
        if self.view_mode == "week":
            self.current_ref_date -= timedelta(days=7)
        else:
            year = self.current_ref_date.year
            month = self.current_ref_date.month - 1
            if month < 1:
                month = 12
                year -= 1
            self.current_ref_date = self.current_ref_date.replace(year=year, month=month, day=1)
        self.selected_day_str = None
        self.refresh_analytics()

    def _next_period(self):
        if self.view_mode == "week":
            self.current_ref_date += timedelta(days=7)
        else:
            year = self.current_ref_date.year
            month = self.current_ref_date.month + 1
            if month > 12:
                month = 1
                year += 1
            self.current_ref_date = self.current_ref_date.replace(year=year, month=month, day=1)
        self.selected_day_str = None
        self.refresh_analytics()

    def _clear_day_filter(self):
        self.selected_day_str = None
        theme_cfg = get_chart_theme(self.theme_name)
        for b in self.bar_rects:
            b.set_color(theme_cfg["primary"])
        self.bar_canvas.draw()
        self._update_drill_down_table()

    def refresh_analytics(self):
        theme_cfg = get_chart_theme(self.theme_name)
        self._update_kpis()
        self._update_bar_chart(theme_cfg)
        self._update_donut_chart(theme_cfg)
        self._update_drill_down_table()

    def _update_kpis(self):
        kpis = self.db.get_kpis()
        is_light = self.theme_name.lower() == "light"
        c_blue = "#0284c7" if is_light else "#38bdf8"
        c_purple = "#7c3aed" if is_light else "#a78bfa"
        c_green = "#059669" if is_light else "#34d399"
        c_amber = "#d97706" if is_light else "#fbbf24"

        # Lifetime
        self.kpi_lifetime.set_content(
            format_duration(kpis["total_seconds"]),
            "Total across all games",
            c_blue,
        )

        # Most played
        most_played = kpis["most_played_title"]
        most_dur = format_duration(kpis["most_played_seconds"])
        self.kpi_most_played.set_content(
            most_played[:18] + ("…" if len(most_played) > 18 else ""),
            f"Playtime: {most_dur}" if kpis["most_played_seconds"] > 0 else "No sessions recorded",
            c_purple,
        )

        # Total sessions
        self.kpi_sessions.set_content(
            str(kpis["total_sessions"]),
            "Individual play sessions",
            c_green,
        )

        # Weekly
        self.kpi_weekly.set_content(
            format_duration(kpis["weekly_seconds"]),
            "Since Monday 00:00",
            c_amber,
        )

    def _update_bar_chart(self, theme_cfg: dict):
        self.bar_fig.clear()
        self.bar_fig.patch.set_facecolor(theme_cfg["bg"])
        ax = self.bar_fig.add_subplot(111)
        ax.set_facecolor(theme_cfg["bg"])

        self.bar_rects.clear()
        self.bar_dates.clear()

        if self.view_mode == "week":
            ref = self.current_ref_date
            monday = ref - timedelta(days=ref.weekday())
            monday_start = datetime(monday.year, monday.month, monday.day, 0, 0, 0)
            sunday_end = monday_start + timedelta(days=6, hours=23, minutes=59, seconds=59)

            self.period_label.setText(
                f"{monday_start.strftime('%b %d')} - {sunday_end.strftime('%b %d, %Y')}"
            )

            start_ts = int(monday_start.timestamp())
            end_ts = int(sunday_end.timestamp())
            daily_data = self.db.get_daily_playtime_for_period(start_ts, end_ts)

            labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
            hours = [0.0] * 7
            day_keys = []
            for i in range(7):
                day_dt = monday_start + timedelta(days=i)
                d_str = day_dt.strftime("%Y-%m-%d")
                day_keys.append(d_str)

            daily_dict = {d["date"]: d["total_seconds"] for d in daily_data}
            for i, d_str in enumerate(day_keys):
                hours[i] = daily_dict.get(d_str, 0) / 3600.0

            bars = ax.bar(
                labels,
                hours,
                color=theme_cfg["primary"],
                width=0.55,
                edgecolor=theme_cfg["secondary"],
                linewidth=1,
            )
            self.bar_rects = list(bars)
            self.bar_dates = day_keys

        else:
            year = self.current_ref_date.year
            month = self.current_ref_date.month
            month_name = calendar.month_name[month]
            self.period_label.setText(f"{month_name} {year}")

            num_days = calendar.monthrange(year, month)[1]
            month_start = datetime(year, month, 1, 0, 0, 0)
            month_end = datetime(year, month, num_days, 23, 59, 59)

            start_ts = int(month_start.timestamp())
            end_ts = int(month_end.timestamp())
            daily_data = self.db.get_daily_playtime_for_period(start_ts, end_ts)
            daily_dict = {d["date"]: d["total_seconds"] for d in daily_data}

            days = list(range(1, num_days + 1))
            hours = []
            day_keys = []
            for d in days:
                d_str = f"{year:04d}-{month:02d}-{d:02d}"
                day_keys.append(d_str)
                hours.append(daily_dict.get(d_str, 0) / 3600.0)

            x_labels = [str(d) if d == 1 or d % 5 == 0 or d == num_days else "" for d in days]
            bars = ax.bar(
                days,
                hours,
                color=theme_cfg["primary"],
                width=0.7,
                edgecolor=theme_cfg["secondary"],
                linewidth=0.8,
            )
            ax.set_xticks(days)
            ax.set_xticklabels(x_labels)
            self.bar_rects = list(bars)
            self.bar_dates = day_keys

        ax.set_ylabel("Hours", color=theme_cfg["text"], fontsize=10)
        ax.tick_params(colors=theme_cfg["text"], labelsize=9)
        ax.grid(axis="y", color=theme_cfg["grid"], linestyle="--", alpha=0.5)
        for spine in ax.spines.values():
            spine.set_color(theme_cfg["grid"])

        # Highlight selected day if present
        if self.selected_day_str in self.bar_dates:
            idx = self.bar_dates.index(self.selected_day_str)
            if idx < len(self.bar_rects):
                self.bar_rects[idx].set_color(theme_cfg["accent"])

        self.bar_fig.tight_layout(pad=0.8)
        self.bar_canvas.draw()

    def _update_donut_chart(self, theme_cfg: dict):
        self.donut_fig.clear()
        self.donut_fig.patch.set_facecolor(theme_cfg["bg"])
        ax = self.donut_fig.add_subplot(111)
        ax.set_facecolor(theme_cfg["bg"])

        overview = self.db.get_lifetime_overview()
        total_seconds = overview["total_seconds"]
        breakdown = overview["breakdown"]

        if not breakdown or total_seconds <= 0:
            ax.text(
                0.5,
                0.5,
                "No playtime recorded yet",
                horizontalalignment="center",
                verticalalignment="center",
                transform=ax.transAxes,
                color=theme_cfg["text"],
                fontsize=11,
            )
            ax.axis("off")
            self.donut_canvas.draw()
            return

        top_games = breakdown[:5]
        other_seconds = sum(item["total_seconds"] for item in breakdown[5:])
        labels = [g["title"][:14] for g in top_games]
        values = [g["total_seconds"] for g in top_games]

        if other_seconds > 0:
            labels.append("Others")
            values.append(other_seconds)

        colors = theme_cfg["palette"][:len(values)]
        wedges, texts = ax.pie(
            values,
            labels=labels,
            colors=colors,
            startangle=140,
            textprops={"color": theme_cfg["text"], "fontsize": 9},
            wedgeprops={"width": 0.44, "edgecolor": theme_cfg["bg"], "linewidth": 2},
        )
        self.donut_fig.tight_layout(pad=0.5)
        self.donut_canvas.draw()

    def _on_bar_clicked(self, event):
        if event.inaxes is None or not self.bar_rects:
            return

        clicked_x = event.xdata
        if clicked_x is None:
            return

        min_dist = float("inf")
        closest_idx = -1
        for idx, bar in enumerate(self.bar_rects):
            bar_center = bar.get_x() + bar.get_width() / 2.0
            dist = abs(bar_center - clicked_x)
            if dist < min_dist and dist < (bar.get_width() * 1.5):
                min_dist = dist
                closest_idx = idx

        if closest_idx != -1 and closest_idx < len(self.bar_dates):
            self.selected_day_str = self.bar_dates[closest_idx]
            theme_cfg = get_chart_theme(self.theme_name)
            for i, b in enumerate(self.bar_rects):
                b.set_color(theme_cfg["accent"] if i == closest_idx else theme_cfg["primary"])
            self.bar_canvas.draw()
            self._update_drill_down_table()

    def _update_drill_down_table(self):
        if self.selected_day_str:
            try:
                dt = datetime.strptime(self.selected_day_str, "%Y-%m-%d")
                day_start = int(datetime(dt.year, dt.month, dt.day, 0, 0, 0).timestamp())
                day_end = int(datetime(dt.year, dt.month, dt.day, 23, 59, 59).timestamp())
                sessions = self.db.get_sessions_in_time_range(day_start, day_end)
                total_dur = sum(s["duration_seconds"] for s in sessions)
                self.detail_title.setText(
                    f"📅 Sessions for <b>{dt.strftime('%A, %b %d, %Y')}</b> "
                    f"({len(sessions)} session{'s' if len(sessions) != 1 else ''}, {format_duration(total_dur)})"
                )
            except Exception:
                sessions = self.db.get_all_recent_sessions(limit=50)
                self.detail_title.setText("Recent Sessions History")
        else:
            sessions = self.db.get_all_recent_sessions(limit=50)
            self.detail_title.setText(f"Recent Sessions History ({len(sessions)} session{'s' if len(sessions) != 1 else ''})")

        self.sessions_table.setRowCount(len(sessions))
        for row, s in enumerate(sessions):
            st_dt = datetime.fromtimestamp(s["start_ts"])
            et_dt = datetime.fromtimestamp(s["end_ts"])

            # Game column with icon
            game_item = QTableWidgetItem(s["game_title"])
            icon_p = s.get("game_icon_path")
            if icon_p and Path(icon_p).exists():
                game_item.setIcon(QIcon(str(icon_p)))
            self.sessions_table.setItem(row, 0, game_item)

            self.sessions_table.setItem(row, 1, QTableWidgetItem(st_dt.strftime("%Y-%m-%d")))
            self.sessions_table.setItem(row, 2, QTableWidgetItem(st_dt.strftime("%I:%M:%S %p")))
            self.sessions_table.setItem(row, 3, QTableWidgetItem(et_dt.strftime("%I:%M:%S %p")))
            self.sessions_table.setItem(row, 4, QTableWidgetItem(format_duration(s["duration_seconds"])))

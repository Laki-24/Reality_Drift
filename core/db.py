import sqlite3
import os
import re
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from contextlib import contextmanager
from typing import Optional, List, Dict, Any, Tuple, Generator
from core.config import get_db_path

DEFAULT_DB_NAME = "launcher_data.db"



def normalize_slug(text: str) -> str:
    """
    Normalizes a folder or game name into a stable slug identifier.
    Removes release tags like [v1.2], (Repack), [FitGirl], [Build 12345], v1.0, etc.
    Converts special characters to hyphens and produces clean lowercased slugs.
    """
    # 1. Remove bracketed/parenthesized content like [v1.2], (Repack), [FLT], [CODEX]
    s = re.sub(r"\[.*?\]", "", text)
    s = re.sub(r"\(.*?\)", "", s)
    s = re.sub(r"\{.*?\}", "", s)

    # 2. Remove common version tokens like v1.0.3, build 928392, ver 2.0, update 3
    s = re.sub(r"\b(v|ver|version|build|update|patch)\s*[\d\.\-\_]+", "", s, flags=re.IGNORECASE)

    # 3. Remove known scene tags / repack labels
    s = re.sub(
        r"\b(repack|rip|deluxe|complete|goty|edition|gold|remastered|remake|directors\s+cut)\b",
        "",
        s,
        flags=re.IGNORECASE,
    )

    # 4. Replace non-alphanumeric characters with spaces
    s = re.sub(r"[^a-zA-Z0-9]+", " ", s)

    # 5. Clean whitespace and hyphenate
    s = s.strip().lower()
    s = re.sub(r"\s+", "-", s)

    # Fallback if slug becomes empty
    if not s:
        s = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return s or "unknown-game"


def clean_title_from_folder(folder_name: str) -> str:
    """
    Derives a human-readable title from folder name by stripping noise brackets/versions
    and formatting nicely.
    """
    # Strip brackets and parentheses
    s = re.sub(r"\[.*?\]", "", folder_name)
    s = re.sub(r"\(.*?\)", "", s)
    s = re.sub(r"\{.*?\}", "", s)

    # Remove version tokens
    s = re.sub(r"\b(v|ver|version|build|update|patch)\s*[\d\.\-\_]+", "", s, flags=re.IGNORECASE)

    # Replace separators with space
    s = re.sub(r"[._-]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()

    if not s:
        s = folder_name.strip()
    return s.title()


class Database:
    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            self.db_path = get_db_path()
        else:
            self.db_path = str(Path(db_path).resolve())
        self._init_db()

    @contextmanager
    def get_connection(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        try:
            yield conn
        finally:
            conn.close()

    def _init_db(self):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS games (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slug TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                folder_name TEXT NOT NULL,
                exe_rel_path TEXT NOT NULL,
                icon_path TEXT,
                installed INTEGER DEFAULT 1
            );
            """)

            cursor.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                game_id INTEGER NOT NULL,
                start_ts INTEGER NOT NULL,
                end_ts INTEGER NOT NULL,
                FOREIGN KEY (game_id) REFERENCES games(id) ON DELETE CASCADE
            );
            """)

            cursor.execute("CREATE INDEX IF NOT EXISTS idx_sessions_game_id ON sessions(game_id);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_sessions_start_ts ON sessions(start_ts);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_games_slug ON games(slug);")

            # Check and perform migrations for storefront columns
            cursor.execute("PRAGMA table_info(games);")
            existing_cols = {col["name"] for col in cursor.fetchall()}
            if "source" not in existing_cols:
                cursor.execute("ALTER TABLE games ADD COLUMN source TEXT DEFAULT 'local';")
            if "external_id" not in existing_cols:
                cursor.execute("ALTER TABLE games ADD COLUMN external_id TEXT;")
            if "imported_playtime_sec" not in existing_cols:
                cursor.execute("ALTER TABLE games ADD COLUMN imported_playtime_sec INTEGER DEFAULT 0;")
            conn.commit()

    def upsert_game(
        self,
        slug: str,
        title: str,
        folder_name: str,
        exe_rel_path: str,
        icon_path: Optional[str] = None,
        installed: int = 1,
        source: str = "local",
        external_id: Optional[str] = None,
        imported_playtime_sec: int = 0,
    ) -> int:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, icon_path, imported_playtime_sec FROM games WHERE slug = ?", (slug,))
            row = cursor.fetchone()
            if row:
                game_id = row["id"]
                saved_icon = icon_path if icon_path is not None else row["icon_path"]
                # Keep the max imported playtime
                max_imported = max(imported_playtime_sec, row["imported_playtime_sec"] or 0)
                cursor.execute("""
                    UPDATE games
                    SET title = ?,
                        folder_name = ?,
                        exe_rel_path = ?,
                        icon_path = ?,
                        installed = ?,
                        source = COALESCE(?, source),
                        external_id = COALESCE(?, external_id),
                        imported_playtime_sec = ?
                    WHERE id = ?
                """, (title, folder_name, exe_rel_path, saved_icon, installed, source, external_id, max_imported, game_id))
            else:
                cursor.execute("""
                    INSERT INTO games (slug, title, folder_name, exe_rel_path, icon_path, installed, source, external_id, imported_playtime_sec)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (slug, title, folder_name, exe_rel_path, icon_path, installed, source, external_id, imported_playtime_sec))
                game_id = cursor.lastrowid
            conn.commit()
            return game_id

    def upsert_storefront_game(
        self,
        slug: str,
        title: str,
        folder_name: str,
        exe_rel_path: str,
        icon_path: Optional[str] = None,
        source: str = "steam",
        external_id: Optional[str] = None,
        imported_playtime_sec: int = 0,
        installed: int = 1,
    ) -> int:
        """
        Upserts game imported from Steam or Epic Games.
        Matches by (source, external_id) first, then fallback to slug.
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            row = None
            if external_id:
                cursor.execute(
                    "SELECT id, icon_path, imported_playtime_sec FROM games WHERE source = ? AND external_id = ?",
                    (source, external_id),
                )
                row = cursor.fetchone()

            if not row:
                cursor.execute(
                    "SELECT id, icon_path, imported_playtime_sec FROM games WHERE slug = ?",
                    (slug,),
                )
                row = cursor.fetchone()

            if row:
                game_id = row["id"]
                saved_icon = icon_path if icon_path is not None else row["icon_path"]
                max_imported = max(imported_playtime_sec, row["imported_playtime_sec"] or 0)
                cursor.execute("""
                    UPDATE games
                    SET title = ?,
                        folder_name = ?,
                        exe_rel_path = ?,
                        icon_path = ?,
                        installed = ?,
                        source = ?,
                        external_id = ?,
                        imported_playtime_sec = ?
                    WHERE id = ?
                """, (title, folder_name, exe_rel_path, saved_icon, installed, source, external_id, max_imported, game_id))
            else:
                cursor.execute("""
                    INSERT INTO games (slug, title, folder_name, exe_rel_path, icon_path, installed, source, external_id, imported_playtime_sec)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (slug, title, folder_name, exe_rel_path, icon_path, installed, source, external_id, imported_playtime_sec))
                game_id = cursor.lastrowid
            conn.commit()
            return game_id

    def update_game_exe(self, game_id: int, exe_rel_path: str, icon_path: Optional[str] = None):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if icon_path:
                cursor.execute(
                    "UPDATE games SET exe_rel_path = ?, icon_path = ? WHERE id = ?",
                    (exe_rel_path, icon_path, game_id),
                )
            else:
                cursor.execute(
                    "UPDATE games SET exe_rel_path = ? WHERE id = ?",
                    (exe_rel_path, game_id),
                )
            conn.commit()

    def update_game_details(
        self,
        game_id: int,
        title: Optional[str] = None,
        imported_playtime_sec: Optional[int] = None,
        icon_path: Optional[str] = None,
        exe_rel_path: Optional[str] = None,
    ):
        """
        Updates game metadata such as manual title, imported playtime, custom icon, or executable.
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            updates = []
            params = []
            if title is not None:
                updates.append("title = ?")
                params.append(title)
            if imported_playtime_sec is not None:
                updates.append("imported_playtime_sec = ?")
                params.append(imported_playtime_sec)
            if icon_path is not None:
                updates.append("icon_path = ?")
                params.append(icon_path)
            if exe_rel_path is not None:
                updates.append("exe_rel_path = ?")
                params.append(exe_rel_path)
            if updates:
                params.append(game_id)
                cursor.execute(
                    f"UPDATE games SET {', '.join(updates)} WHERE id = ?",
                    tuple(params),
                )
                conn.commit()

    def update_game_installation_status(self, game_id: int, installed: int):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE games SET installed = ? WHERE id = ?", (installed, game_id))
            conn.commit()

    def link_game_profile(self, target_slug: str, current_game_id: int) -> bool:
        """
        Merges or links current_game_id into target profile by slug.
        Moves sessions from current_game_id to target game, then deletes current_game_id record.
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM games WHERE slug = ?", (target_slug,))
            target = cursor.fetchone()
            if not target or target["id"] == current_game_id:
                return False

            target_id = target["id"]
            cursor.execute("UPDATE sessions SET game_id = ? WHERE game_id = ?", (target_id, current_game_id))
            cursor.execute("DELETE FROM games WHERE id = ?", (current_game_id,))
            conn.commit()
            return True

    def get_game_by_id(self, game_id: int) -> Optional[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT
                    g.*,
                    (COALESCE(SUM(s.end_ts - s.start_ts), 0) + COALESCE(g.imported_playtime_sec, 0)) AS total_playtime
                FROM games g
                LEFT JOIN sessions s ON g.id = s.game_id
                WHERE g.id = ?
                GROUP BY g.id
            """, (game_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_game_by_slug(self, slug: str) -> Optional[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM games WHERE slug = ?", (slug,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_all_games(
        self, installed_only: bool = False, source: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT
                g.id,
                g.slug,
                g.title,
                g.folder_name,
                g.exe_rel_path,
                g.icon_path,
                g.installed,
                COALESCE(g.source, 'local') AS source,
                g.external_id,
                COALESCE(g.imported_playtime_sec, 0) AS imported_playtime_sec,
                (COALESCE(SUM(s.end_ts - s.start_ts), 0) + COALESCE(g.imported_playtime_sec, 0)) AS total_playtime,
                MAX(s.end_ts) AS last_played_ts
            FROM games g
            LEFT JOIN sessions s ON g.id = s.game_id
        """
        where_clauses = []
        params = []
        if installed_only:
            where_clauses.append("g.installed = 1")
        if source:
            where_clauses.append("g.source = ?")
            params.append(source)

        if where_clauses:
            query += " WHERE " + " AND ".join(where_clauses)

        query += " GROUP BY g.id ORDER BY g.installed DESC, total_playtime DESC, g.title ASC"

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [dict(r) for r in cursor.fetchall()]

    def mark_storefront_uninstalled_missing(self, source: str, active_external_ids: set):
        """Marks installed=0 for storefront games that are no longer installed."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, external_id FROM games WHERE source = ? AND installed = 1", (source,))
            for row in cursor.fetchall():
                if row["external_id"] not in active_external_ids:
                    cursor.execute("UPDATE games SET installed = 0 WHERE id = ?", (row["id"],))
            conn.commit()

    # ----------------- SESSION TRACKING -----------------
    def start_session(self, game_id: int, start_ts: Optional[int] = None) -> int:
        now = int(time.time()) if start_ts is None else start_ts
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO sessions (game_id, start_ts, end_ts) VALUES (?, ?, ?)",
                (game_id, now, now),
            )
            session_id = cursor.lastrowid
            conn.commit()
            return session_id

    def checkpoint_session(self, session_id: int, end_ts: Optional[int] = None):
        now = int(time.time()) if end_ts is None else end_ts
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE sessions SET end_ts = ? WHERE id = ? AND end_ts <= ?",
                (now, session_id, now),
            )
            conn.commit()

    def end_session(self, session_id: int, end_ts: Optional[int] = None):
        now = int(time.time()) if end_ts is None else end_ts
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE sessions SET end_ts = ? WHERE id = ?",
                (now, session_id),
            )
            conn.commit()

    def delete_short_session(self, session_id: int, min_seconds: int = 5):
        """Discards sessions that lasted less than min_seconds (e.g. accidental launch)."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM sessions WHERE id = ? AND (end_ts - start_ts) < ?", (session_id, min_seconds))
            conn.commit()

    # ----------------- ANALYTICS QUERIES -----------------
    def get_game_sessions(self, game_id: int) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT
                    s.id,
                    s.game_id,
                    s.start_ts,
                    s.end_ts,
                    (s.end_ts - s.start_ts) AS duration_seconds,
                    g.title AS game_title
                FROM sessions s
                JOIN games g ON s.game_id = g.id
                WHERE s.game_id = ?
                ORDER BY s.start_ts DESC
            """, (game_id,))
            return [dict(r) for r in cursor.fetchall()]

    def get_sessions_in_time_range(
        self, start_ts: int, end_ts: int, game_id: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT
                s.id,
                s.game_id,
                s.start_ts,
                s.end_ts,
                (s.end_ts - s.start_ts) AS duration_seconds,
                g.title AS game_title,
                g.icon_path AS game_icon_path
            FROM sessions s
            JOIN games g ON s.game_id = g.id
            WHERE s.start_ts >= ? AND s.start_ts <= ?
        """
        params = [start_ts, end_ts]
        if game_id:
            query += " AND s.game_id = ?"
            params.append(game_id)
        query += " ORDER BY s.start_ts DESC"

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [dict(r) for r in cursor.fetchall()]

    def get_all_recent_sessions(self, limit: int = 100) -> List[Dict[str, Any]]:
        query = """
            SELECT
                s.id,
                s.game_id,
                s.start_ts,
                s.end_ts,
                (s.end_ts - s.start_ts) AS duration_seconds,
                g.title AS game_title,
                g.icon_path AS game_icon_path
            FROM sessions s
            JOIN games g ON s.game_id = g.id
            ORDER BY s.start_ts DESC
            LIMIT ?
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (limit,))
            return [dict(r) for r in cursor.fetchall()]

    def get_kpis(self) -> Dict[str, Any]:
        """
        Computes the 4 key metrics for the full-screen analytics dashboard:
        - Total Lifetime Playtime
        - Most Played Game (name + playtime)
        - Total Sessions Count
        - Current Weekly Playtime (since Monday 00:00:00 of current week)
        """
        now = datetime.now()
        # Monday of current week at 00:00:00
        current_monday = now - timedelta(days=now.weekday())
        week_start_dt = datetime(current_monday.year, current_monday.month, current_monday.day, 0, 0, 0)
        week_start_ts = int(week_start_dt.timestamp())

        with self.get_connection() as conn:
            cursor = conn.cursor()

            # 1. Lifetime seconds (sessions + imported) and session count
            cursor.execute("""
                SELECT
                    (COALESCE(SUM(s.end_ts - s.start_ts), 0) + (SELECT COALESCE(SUM(imported_playtime_sec), 0) FROM games)) AS total_seconds,
                    COUNT(s.id) AS total_sessions
                FROM sessions s
            """)
            overall_row = cursor.fetchone()
            total_seconds = overall_row["total_seconds"] if overall_row else 0
            total_sessions = overall_row["total_sessions"] if overall_row else 0

            # 2. Most played game (sessions + imported)
            cursor.execute("""
                SELECT
                    g.title,
                    g.icon_path,
                    (COALESCE(SUM(s.end_ts - s.start_ts), 0) + COALESCE(g.imported_playtime_sec, 0)) AS played_seconds
                FROM games g
                LEFT JOIN sessions s ON g.id = s.game_id
                GROUP BY g.id
                ORDER BY played_seconds DESC
                LIMIT 1
            """)
            top_game_row = cursor.fetchone()
            if top_game_row and top_game_row["played_seconds"] > 0:
                most_played_title = top_game_row["title"]
                most_played_seconds = top_game_row["played_seconds"]
                most_played_icon = top_game_row["icon_path"]
            else:
                most_played_title = "None"
                most_played_seconds = 0
                most_played_icon = None

            # 3. Current weekly playtime
            cursor.execute("""
                SELECT COALESCE(SUM(end_ts - start_ts), 0) AS weekly_seconds
                FROM sessions
                WHERE start_ts >= ?
            """, (week_start_ts,))
            weekly_row = cursor.fetchone()
            weekly_seconds = weekly_row["weekly_seconds"] if weekly_row else 0

            return {
                "total_seconds": total_seconds,
                "total_sessions": total_sessions,
                "most_played_title": most_played_title,
                "most_played_seconds": most_played_seconds,
                "most_played_icon": most_played_icon,
                "weekly_seconds": weekly_seconds,
            }

    def get_lifetime_overview(self) -> Dict[str, Any]:
        """
        Calculates total lifetime playtime and per-game distribution breakdown
        combining tracked sessions and imported storefront playtime.
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT
                    g.id,
                    g.title,
                    (COALESCE(SUM(s.end_ts - s.start_ts), 0) + COALESCE(g.imported_playtime_sec, 0)) AS total_seconds
                FROM games g
                LEFT JOIN sessions s ON g.id = s.game_id
                GROUP BY g.id
                HAVING total_seconds > 0
                ORDER BY total_seconds DESC
            """)
            games_summary = [dict(r) for r in cursor.fetchall()]

            total_seconds = sum(item["total_seconds"] for item in games_summary)
            for item in games_summary:
                item["percentage"] = (
                    (item["total_seconds"] / total_seconds * 100.0) if total_seconds > 0 else 0.0
                )

            return {
                "total_seconds": total_seconds,
                "breakdown": games_summary,
            }

    def get_daily_playtime_for_period(
        self, start_ts: int, end_ts: int, game_id: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Groups sessions by day within the given epoch range.
        Returns list of { "date": "YYYY-MM-DD", "day_start_ts": int, "total_seconds": int }
        """
        sessions = self.get_sessions_in_time_range(start_ts, end_ts, game_id)
        day_map: Dict[str, Tuple[int, int]] = {}

        for s in sessions:
            st = s["start_ts"]
            dur = max(0, s["duration_seconds"])
            dt = datetime.fromtimestamp(st)
            day_str = dt.strftime("%Y-%m-%d")
            # calculate midnight epoch for that day
            day_midnight = int(datetime(dt.year, dt.month, dt.day).timestamp())

            if day_str not in day_map:
                day_map[day_str] = (day_midnight, 0)
            midnight, cur_dur = day_map[day_str]
            day_map[day_str] = (midnight, cur_dur + dur)

        result = [
            {"date": d, "day_start_ts": val[0], "total_seconds": val[1]}
            for d, val in sorted(day_map.items())
        ]
        return result

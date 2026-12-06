import os
import subprocess
import time
from pathlib import Path
from typing import Optional, Dict, Set
from PySide6.QtCore import QObject, Signal, QThread

import psutil

from core.db import Database


class GameSessionWatcher(QThread):
    """
    Background worker thread that monitors a launched game process,
    its children/grandchildren, and any process running from the game directory.
    """
    tick_signal = Signal(int, int)  # game_id, elapsed_seconds
    stopped_signal = Signal(int, int, int)  # game_id, session_id, total_duration_seconds

    def __init__(
        self,
        db: Database,
        game_id: int,
        session_id: int,
        root_pid: int,
        game_root_dir: Path,
        checkpoint_interval: int = 30,
        parent: Optional[QObject] = None,
    ):
        super().__init__(parent)
        self.db = db
        self.game_id = game_id
        self.session_id = session_id
        self.root_pid = root_pid
        self.game_root_dir = game_root_dir.resolve()
        self.checkpoint_interval = checkpoint_interval
        self._is_running = True
        self.start_ts = int(time.time())

    def stop_monitoring(self):
        self._is_running = False

    def _is_any_process_alive(self, root_proc: Optional[psutil.Process], tracked_pids: Set[int]) -> bool:
        # Check root process and its tree
        if root_proc:
            try:
                if root_proc.is_running() and root_proc.status() != psutil.STATUS_ZOMBIE:
                    # Check for child processes
                    children = root_proc.children(recursive=True)
                    for child in children:
                        tracked_pids.add(child.pid)
                    return True
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

        # Check existing tracked child PIDs
        alive_children = set()
        for pid in list(tracked_pids):
            try:
                p = psutil.Process(pid)
                if p.is_running() and p.status() != psutil.STATUS_ZOMBIE:
                    alive_children.add(pid)
                    # Also capture new descendants
                    for c in p.children(recursive=True):
                        alive_children.add(c.pid)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

        if alive_children:
            tracked_pids.clear()
            tracked_pids.update(alive_children)
            return True

        # Fallback Check: Some launchers/bootstrappers detach completely.
        # Check if ANY running process on the system has its binary inside game_root_dir!
        try:
            for p in psutil.process_iter(["pid", "exe"]):
                try:
                    exe_str = p.info.get("exe")
                    if exe_str:
                        exe_path = Path(exe_str).resolve()
                        if self.game_root_dir in exe_path.parents or exe_path.parent == self.game_root_dir:
                            tracked_pids.add(p.pid)
                            return True
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
        except Exception:
            pass

        return False

    def run(self):
        root_proc = None
        try:
            root_proc = psutil.Process(self.root_pid)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

        tracked_pids: Set[int] = set()
        if self.root_pid:
            tracked_pids.add(self.root_pid)

        last_checkpoint = time.time()
        start_wait_time = time.time()
        process_ever_detected = False

        while self._is_running:
            time.sleep(1.0)
            now = time.time()

            is_alive = self._is_any_process_alive(root_proc, tracked_pids)
            if is_alive:
                process_ever_detected = True
            elif not process_ever_detected:
                # For storefronts (Steam / Epic), allow up to 30 seconds for the game to boot up
                if now - start_wait_time > 30:
                    break
                continue
            else:
                # Process was running and has now exited
                break

            elapsed = int(now - self.start_ts)
            # Send second-by-second UI progress tick
            self.tick_signal.emit(self.game_id, elapsed)

            # Incremental checkpoint to end_ts every 30 seconds
            if now - last_checkpoint >= self.checkpoint_interval:
                self.db.checkpoint_session(self.session_id, int(now))
                last_checkpoint = now

        # Session finished
        final_ts = int(time.time())
        self.db.end_session(self.session_id, final_ts)
        self.db.delete_short_session(self.session_id, min_seconds=5)
        total_duration = max(0, final_ts - self.start_ts)
        self.stopped_signal.emit(self.game_id, self.session_id, total_duration)


class ProcessTracker(QObject):
    """
    Central manager for launching and tracking game processes.
    Ensures duplicate launches are prevented and sessions are recorded.
    """
    game_started = Signal(int)  # game_id
    game_tick = Signal(int, int)  # game_id, elapsed_seconds
    game_stopped = Signal(int, int, int)  # game_id, session_id, duration_seconds
    game_launch_failed = Signal(int, str)  # game_id, error_message

    def __init__(self, db: Database, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.db = db
        # Active watchers keyed by game_id
        self._watchers: Dict[int, GameSessionWatcher] = {}

    def is_game_running(self, game_id: int) -> bool:
        return game_id in self._watchers and self._watchers[game_id].isRunning()

    def get_running_game_ids(self) -> Set[int]:
        return {gid for gid, watcher in self._watchers.items() if watcher.isRunning()}

    def launch_game(self, game_id: int, parent_library_dir: str) -> bool:
        if self.is_game_running(game_id):
            return False

        game = self.db.get_game_by_id(game_id)
        if not game:
            self.game_launch_failed.emit(game_id, "Game profile not found in database.")
            return False

        raw_folder = Path(game["folder_name"])
        if raw_folder.is_absolute():
            game_folder = raw_folder.resolve()
        else:
            parent_dir = Path(parent_library_dir).resolve()
            game_folder = (parent_dir / raw_folder).resolve()

        if not game_folder.exists():
            self.game_launch_failed.emit(
                game_id, f"Game directory not found on disk: {game_folder}"
            )
            return False

        source = game.get("source", "local")
        external_id = game.get("external_id")
        root_pid = 0

        if source == "steam" and external_id:
            # Launch via Steam protocol
            try:
                os.startfile(f"steam://rungameid/{external_id}")
            except Exception:
                try:
                    subprocess.Popen(["cmd", "/c", "start", "", f"steam://rungameid/{external_id}"])
                except Exception as e:
                    self.game_launch_failed.emit(game_id, f"Failed to launch via Steam:\n{e}")
                    return False
        elif source == "epic" and external_id:
            # Launch via Epic protocol or direct binary
            epic_url = f"com.epicgames.launcher://apps/{external_id}?action=launch&silent=true"
            try:
                os.startfile(epic_url)
            except Exception:
                full_exe = (game_folder / game.get("exe_rel_path", "")).resolve()
                if full_exe.exists():
                    try:
                        proc = subprocess.Popen([str(full_exe)], cwd=str(full_exe.parent))
                        root_pid = proc.pid
                    except Exception as e:
                        self.game_launch_failed.emit(game_id, f"Failed to launch executable:\n{e}")
                        return False
                else:
                    self.game_launch_failed.emit(game_id, f"Could not launch Epic game via {epic_url}")
                    return False
        else:
            if not game.get("exe_rel_path"):
                self.game_launch_failed.emit(
                    game_id, "No executable configured for this game. Select an .exe via the menu."
                )
                return False

            full_exe = (game_folder / game["exe_rel_path"]).resolve()
            if not full_exe.exists():
                self.game_launch_failed.emit(
                    game_id, f"Executable not found at:\n{full_exe}"
                )
                return False

            # Launch local process
            try:
                exe_working_dir = full_exe.parent
                proc = subprocess.Popen(
                    [str(full_exe)],
                    cwd=str(exe_working_dir),
                    shell=False,
                    creationflags=0,
                )
                root_pid = proc.pid
            except Exception as e:
                self.game_launch_failed.emit(game_id, f"Failed to launch executable:\n{e}")
                return False

        # Start database session
        session_id = self.db.start_session(game_id)

        # Create watcher thread
        watcher = GameSessionWatcher(
            db=self.db,
            game_id=game_id,
            session_id=session_id,
            root_pid=root_pid,
            game_root_dir=game_folder,
            checkpoint_interval=30,
            parent=self,
        )

        watcher.tick_signal.connect(self._on_watcher_tick)
        watcher.stopped_signal.connect(self._on_watcher_stopped)

        self._watchers[game_id] = watcher
        watcher.start()

        self.game_started.emit(game_id)
        return True

    def stop_game_session(self, game_id: int):
        if game_id in self._watchers:
            self._watchers[game_id].stop_monitoring()

    def stop_all(self):
        for watcher in self._watchers.values():
            watcher.stop_monitoring()
            watcher.wait(2000)
        self._watchers.clear()

    def _on_watcher_tick(self, game_id: int, elapsed: int):
        self.game_tick.emit(game_id, elapsed)

    def _on_watcher_stopped(self, game_id: int, session_id: int, duration: int):
        if game_id in self._watchers:
            del self._watchers[game_id]
        self.game_stopped.emit(game_id, session_id, duration)

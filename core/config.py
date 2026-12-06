import json
import os
import sys
from pathlib import Path
from typing import Optional, Dict, Any

APP_NAME = "RealityDrift"
CONFIG_FILENAME = "config.json"
DB_FILENAME = "launcher_data.db"


def get_app_data_dir() -> Path:
    r"""
    Returns the permanent application data directory:
    %LOCALAPPDATA%\RealityDrift on Windows, with fallback to ~/.realitydrift.
    Ensures the directory exists.
    """
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        app_dir = Path(local_app_data) / APP_NAME
    else:
        app_dir = Path.home() / f".{APP_NAME.lower()}"

    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir


def get_config_path() -> Path:
    return get_app_data_dir() / CONFIG_FILENAME


def get_db_path() -> str:
    return str(get_app_data_dir() / DB_FILENAME)


def load_config() -> Dict[str, Any]:
    cfg_path = get_config_path()
    if cfg_path.exists():
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_config(cfg: Dict[str, Any]):
    cfg_path = get_config_path()
    try:
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Error saving config: {e}")


def get_saved_games_dir() -> str:
    """
    Returns the persistent tracked games directory.
    If not previously set, initializes to the application's root directory
    (or current working directory) and saves it immediately.
    """
    cfg = load_config()
    saved_dir = cfg.get("local_games_dir")
    if saved_dir and Path(saved_dir).exists():
        return saved_dir

    # First launch: default to current working directory or exe directory
    if getattr(sys, "frozen", False):
        default_dir = str(Path(sys.executable).parent.resolve())
    else:
        default_dir = str(Path.cwd().resolve())

    cfg["local_games_dir"] = default_dir
    save_config(cfg)
    return default_dir


def set_saved_games_dir(path: str):
    """Persists the newly chosen games folder so it survives restarts."""
    cfg = load_config()
    cfg["local_games_dir"] = str(Path(path).resolve())
    save_config(cfg)


def get_saved_theme() -> str:
    cfg = load_config()
    return cfg.get("theme", "Dark")


def set_saved_theme(theme: str):
    cfg = load_config()
    cfg["theme"] = theme
    save_config(cfg)

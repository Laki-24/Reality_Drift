import os
import re
from pathlib import Path
from typing import Optional, List, Dict, Tuple, Any

from core.db import Database, normalize_slug, clean_title_from_folder
from core.icon_extractor import IconExtractor


EXCLUDE_EXE_PATTERNS = [
    r"unins.*\.exe$",
    r"uninstall.*\.exe$",
    r".*crash(report|handler|pad).*\.exe$",
    r"unitycrashhandler.*\.exe$",
    r"dxsetup\.exe$",
    r"vcredist.*\.exe$",
    r"vc_redist.*\.exe$",
    r"dotnet.*\.exe$",
    r"oalinst.*\.exe$",
    r"ue4prereqsetup.*\.exe$",
    r"directx.*\.exe$",
    r".*updater.*\.exe$",
    r".*patcher.*\.exe$",
    r".*redist.*\.exe$",
    r"7za?\.exe$",
    r"bsdtar\.exe$",
    r"quickbms.*\.exe$",
    r"easyanticheat.*\.exe$",
    r"battleye.*\.exe$",
    r"vulkan.*\.exe$",
]


def is_blacklisted_exe(filename: str) -> bool:
    fn = filename.lower()
    for pattern in EXCLUDE_EXE_PATTERNS:
        if re.match(pattern, fn):
            return True
    return False


def score_exe_candidate(exe_path: Path, game_folder: Path, slug: str) -> float:
    """
    Computes a score for an executable candidate based on:
    - File size (largest file is usually the main game binary)
    - Name resemblance to the game folder/slug
    - Directory depth (prefer binaries in root or Binaries/Win64)
    - Negative weights for helper/setup keywords
    """
    score = 0.0
    try:
        size = exe_path.stat().st_size
        # Size in megabytes contributes logarithmically / linearly up to 200MB
        score += min(size / (1024 * 1024), 300.0) * 10.0
    except OSError:
        return -1.0

    fn_lower = exe_path.name.lower()
    fn_stem = exe_path.stem.lower()
    slug_tokens = [t for t in slug.split("-") if len(t) > 2]

    # Name match bonus
    for token in slug_tokens:
        if token in fn_stem:
            score += 200.0

    # Strong exact match bonus
    clean_stem = re.sub(r"[^a-zA-Z0-9]+", "", fn_stem)
    clean_slug = re.sub(r"[^a-zA-Z0-9]+", "", slug)
    if clean_stem == clean_slug or clean_slug in clean_stem:
        score += 500.0

    # Unreal Engine standard path bonus: Binaries/Win64/<Game>-Win64-Shipping.exe
    rel_parts = [p.lower() for p in exe_path.relative_to(game_folder).parts]
    if "win64" in rel_parts or "binaries" in rel_parts:
        score += 150.0
    if "shipping" in fn_lower:
        score += 100.0

    # Depth penalty (prefer shallower or standard subdirs, penalize deep utility tools)
    depth = len(rel_parts)
    if depth == 1:
        score += 50.0  # directly in game root
    elif depth > 4:
        score -= (depth - 4) * 100.0

    # Penalize suspicious keywords that weren't strictly blacklisted
    if any(k in fn_lower for k in ["launcher", "config", "settings", "tool", "helper", "setup"]):
        score -= 80.0

    return score


def find_game_executables(game_folder: Path, max_depth: int = 4) -> List[Tuple[Path, float]]:
    """
    Recursively scans up to max_depth inside game_folder for .exe candidates.
    Returns list of (exe_path, score) sorted by score descending.
    """
    candidates = []
    base_depth = len(game_folder.parts)
    slug = normalize_slug(game_folder.name)

    try:
        for root, dirs, files in os.walk(game_folder):
            current_depth = len(Path(root).parts) - base_depth
            if current_depth > max_depth:
                dirs.clear()  # don't recurse deeper
                continue

            for f in files:
                if f.lower().endswith(".exe"):
                    if is_blacklisted_exe(f):
                        continue
                    p = Path(root) / f
                    score = score_exe_candidate(p, game_folder, slug)
                    candidates.append((p, score))
    except Exception:
        pass

    candidates.sort(key=lambda x: x[1], reverse=True)
    return candidates


IGNORED_DIR_NAMES = {
    "icons_cache",
    "core",
    "ui",
    "resources",
    "assets",
    "tests",
    "docs",
    "build",
    "dist",
    "env",
    "venv",
    ".venv",
    "node_modules",
    "__pycache__",
}


class LibraryScanner:
    def __init__(self, db: Database, icon_extractor: Optional[IconExtractor] = None):
        self.db = db
        self.icon_extractor = icon_extractor or IconExtractor()

    def scan_directory(self, parent_dir: str) -> Dict[str, Any]:
        """
        Scans immediate subdirectories in parent_dir.
        For each subfolder:
        1. Normalizes slug.
        2. Detects best .exe (up to 4 levels deep).
        3. Extracts icon.
        4. Upserts game record into DB.
        5. Updates installed=0 for games whose folders no longer exist in parent_dir.
        """
        p_dir = Path(parent_dir).resolve()
        if not p_dir.exists() or not p_dir.is_dir():
            return {"error": f"Directory does not exist: {p_dir}", "scanned": 0, "found": 0}

        active_slugs = set()
        active_ids = set()
        discovered_games = []

        # Scan immediate subdirectories
        for entry in p_dir.iterdir():
            if not entry.is_dir():
                continue

            # Ignore hidden or internal folders
            if entry.name.startswith(".") or entry.name.lower() in IGNORED_DIR_NAMES:
                continue

            candidates = find_game_executables(entry, max_depth=4)
            # Only treat folders containing an executable as game folders
            if not candidates:
                continue

            slug = normalize_slug(entry.name)
            title = clean_title_from_folder(entry.name)
            folder_name = entry.name

            best_exe, _ = candidates[0]
            exe_rel_path = str(best_exe.relative_to(entry))

            # Check if this slug already has an icon in db or extract new one
            existing_game = self.db.get_game_by_slug(slug)
            icon_path = existing_game["icon_path"] if existing_game else None

            if not icon_path or not Path(icon_path).exists():
                full_exe_path = entry / exe_rel_path if exe_rel_path else ""
                icon_path = self.icon_extractor.extract_icon(str(full_exe_path), slug, title)

            game_id = self.db.upsert_game(
                slug=slug,
                title=title,
                folder_name=folder_name,
                exe_rel_path=exe_rel_path,
                icon_path=icon_path,
                installed=1,
            )

            active_slugs.add(slug)
            active_ids.add(game_id)
            discovered_games.append({
                "id": game_id,
                "slug": slug,
                "title": title,
                "folder_name": folder_name,
                "exe_rel_path": exe_rel_path,
                "icon_path": icon_path,
            })

        # Check existing installed games in database for source='local' only:
        # If their folder is not found in parent_dir, set installed = 0 (Persistence across deletion!)
        local_games = self.db.get_all_games(installed_only=False, source="local")
        uninstalled_count = 0
        for g in local_games:
            folder_path = p_dir / g["folder_name"]
            if not folder_path.exists() or g["slug"] not in active_slugs:
                if g["installed"] == 1:
                    self.db.update_game_installation_status(g["id"], 0)
                    uninstalled_count += 1
            else:
                if g["installed"] == 0:
                    self.db.update_game_installation_status(g["id"], 1)

        return {
            "parent_dir": str(p_dir),
            "found_count": len(discovered_games),
            "uninstalled_count": uninstalled_count,
            "games": discovered_games,
        }

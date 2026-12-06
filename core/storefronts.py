import os
import re
import json
import winreg
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple

from core.db import Database, normalize_slug
from core.icon_extractor import IconExtractor
from core.scanner import find_game_executables


def get_steam_install_path() -> Optional[Path]:
    """Retrieves Steam's root directory from Windows Registry or default path."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            val, _ = winreg.QueryValueEx(key, "SteamPath")
            if val:
                p = Path(val.replace("/", "\\")).resolve()
                if p.exists():
                    return p
    except Exception:
        pass

    for reg_sub in [r"SOFTWARE\Valve\Steam", r"SOFTWARE\WOW6432Node\Valve\Steam"]:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, reg_sub) as key:
                val, _ = winreg.QueryValueEx(key, "InstallPath")
                if val:
                    p = Path(val.replace("/", "\\")).resolve()
                    if p.exists():
                        return p
        except Exception:
            pass

    default_p = Path(r"C:\Program Files (x86)\Steam")
    if default_p.exists():
        return default_p
    return None


def get_steam_library_folders(steam_path: Path) -> List[Path]:
    """Finds all Steam library directories from steamapps/libraryfolders.vdf."""
    libraries = [steam_path]
    vdf = steam_path / "steamapps" / "libraryfolders.vdf"
    if vdf.exists():
        try:
            content = vdf.read_text(encoding="utf-8", errors="ignore")
            matches = re.findall(r'"path"\s+"([^"]+)"', content)
            for m in matches:
                p = Path(m.replace("\\\\", "\\")).resolve()
                if p.exists() and p not in libraries:
                    libraries.append(p)
        except Exception:
            pass
    return libraries


def get_steam_playtimes(steam_path: Path) -> Dict[str, int]:
    """
    Parses userdata/<user_id>/config/localconfig.vdf for each appid's playtime (in minutes)
    and converts to seconds.
    Uses bracket-depth parsing to safely parse nested blocks (cloud, autocloud, etc.)
    without missing F2P games or games with nested subkeys.
    """
    playtimes: Dict[str, int] = {}
    userdata = steam_path / "userdata"
    if not userdata.exists():
        return playtimes

    for cfg in userdata.glob("*/config/localconfig.vdf"):
        try:
            vdf_content = cfg.read_text(encoding="utf-8", errors="ignore")
            app_matches = list(re.finditer(r'"(\d{3,10})"\s*\{', vdf_content))
            for am in app_matches:
                aid = am.group(1)
                # Find matching closing bracket
                brace_depth = 1
                curr = am.end()
                content_len = len(vdf_content)
                while curr < content_len and brace_depth > 0:
                    ch = vdf_content[curr]
                    if ch == '{':
                        brace_depth += 1
                    elif ch == '}':
                        brace_depth -= 1
                    curr += 1

                block = vdf_content[am.end():curr - 1]
                # Look for Playtime or playtime
                pm = re.search(r'"(?:Playtime|playtime)"\s*"(\d+)"', block, re.IGNORECASE)
                if pm:
                    mins = int(pm.group(1))
                    secs = mins * 60
                    if aid not in playtimes or secs > playtimes[aid]:
                        playtimes[aid] = secs
        except Exception:
            pass
    return playtimes


def fetch_steam_profile_playtime(steam_path: Path, appid: str) -> int:
    """
    Fallback query for Steam public profile XML feed
    https://steamcommunity.com/profiles/<steamid64>/games?tab=all&xml=1
    to extract <hoursOnRecord> for games where localconfig playtime is 0 or missing.
    """
    userdata = steam_path / "userdata"
    if not userdata.exists():
        return 0

    user_folders = [d.name for d in userdata.iterdir() if d.is_dir() and d.name.isdigit()]
    for uid in user_folders:
        try:
            steamid64 = str(76561197960265728 + int(uid))
            url = f"https://steamcommunity.com/profiles/{steamid64}/games?tab=all&xml=1"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            with urllib.request.urlopen(req, timeout=3) as resp:
                data = resp.read().decode("utf-8", errors="ignore")

            # Look for appid block in XML
            game_blocks = re.findall(r"<game>(.*?)</game>", data, re.DOTALL)
            for block in game_blocks:
                if f"<appID>{appid}</appID>" in block:
                    hm = re.search(r"<hoursOnRecord>([\d\.]+)</hoursOnRecord>", block)
                    if hm:
                        hours = float(hm.group(1).replace(",", ""))
                        return int(hours * 3600)
        except Exception:
            continue

    return 0


def get_steam_artwork(
    steam_path: Path,
    appid: str,
    slug: str,
    title: str,
    install_path: Path,
    icon_extractor: IconExtractor,
) -> Optional[str]:
    """
    Artwork fallback chain for Steam games:
    1. Check Steam's local cache folder <SteamPath>/appcache/librarycache/<appid>/
       (library_600x900.jpg, logo.png, icon.jpg, header.jpg, or largest valid image).
    2. Check <SteamPath>/steam/games/ for matching .ico/.jpg hashes.
    3. Fetch official Steam CDN cover art (library_600x900.jpg or header.jpg) and cache in icons_cache/.
    4. Fall back to .exe icon extraction if available.
    5. Fall back to generic icon generation.
    """
    # 1. Local Steam librarycache
    libcache = steam_path / "appcache" / "librarycache" / appid
    if libcache.exists() and libcache.is_dir():
        # Check standard names first
        for name in ["library_600x900.jpg", "logo.png", "icon.jpg", "icon.png", "header.jpg"]:
            cand = libcache / name
            if cand.exists() and cand.stat().st_size > 500:
                return str(cand)

        # Look for any valid jpg/png in librarycache
        valid_imgs = [
            f for f in libcache.iterdir()
            if f.suffix.lower() in [".jpg", ".png"] and f.stat().st_size > 1500
        ]
        if valid_imgs:
            valid_imgs.sort(key=lambda x: x.stat().st_size, reverse=True)
            return str(valid_imgs[0])

    # 2. Check <SteamPath>/steam/games/ for matching hash icons
    steam_games_dir = steam_path / "steam" / "games"
    if steam_games_dir.exists():
        # Check appmanifest for clienticon hash
        steamapps_acf = steam_path / "steamapps" / f"appmanifest_{appid}.acf"
        if steamapps_acf.exists():
            try:
                acf_text = steamapps_acf.read_text(encoding="utf-8", errors="ignore")
                icon_hash_m = re.search(r'"clienticon"\s+"([a-f0-9]+)"', acf_text, re.IGNORECASE)
                if icon_hash_m:
                    hash_val = icon_hash_m.group(1)
                    for ext in [".ico", ".jpg", ".png"]:
                        cand = steam_games_dir / f"{hash_val}{ext}"
                        if cand.exists() and cand.stat().st_size > 200:
                            return str(cand)
            except Exception:
                pass

    # 3. Official Steam CDN fetch and cache
    cached_cdn_icon = icon_extractor.cache_dir / f"steam_{appid}.jpg"
    if cached_cdn_icon.exists() and cached_cdn_icon.stat().st_size > 1000:
        return str(cached_cdn_icon)

    cdn_urls = [
        f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/library_600x900.jpg",
        f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/header.jpg",
        f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{appid}/library_600x900.jpg",
    ]
    for url in cdn_urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            with urllib.request.urlopen(req, timeout=3.5) as resp:
                if resp.status == 200:
                    img_data = resp.read()
                    if len(img_data) > 1000:
                        cached_cdn_icon.write_bytes(img_data)
                        return str(cached_cdn_icon)
        except Exception:
            continue

    # 4. Fall back to .exe extraction
    if install_path.exists():
        candidates = find_game_executables(install_path, max_depth=4)
        if candidates:
            best_exe, _ = candidates[0]
            extracted = icon_extractor.extract_icon(str(best_exe), slug, title)
            if extracted:
                return extracted

    # 5. Final fallback
    return icon_extractor.extract_icon("", slug, title)


def scan_steam_games(steam_path: Path, icon_extractor: IconExtractor) -> List[Dict[str, Any]]:
    """Scans all installed Steam games, their folders, icons, and historical playtime."""
    games = []
    playtimes = get_steam_playtimes(steam_path)
    libraries = get_steam_library_folders(steam_path)

    for lib in libraries:
        steamapps = lib / "steamapps"
        if not steamapps.exists():
            continue

        for acf in steamapps.glob("appmanifest_*.acf"):
            try:
                text = acf.read_text(encoding="utf-8", errors="ignore")
                appid_m = re.search(r'"appid"\s+"(\d+)"', text)
                name_m = re.search(r'"name"\s+"([^"]+)"', text)
                installdir_m = re.search(r'"installdir"\s+"([^"]+)"', text)

                if not (appid_m and name_m and installdir_m):
                    continue

                appid = appid_m.group(1)
                # Ignore Steamworks common redistributables
                if appid in ["228980"]:
                    continue

                name = name_m.group(1)
                installdir = installdir_m.group(1)
                install_path = (steamapps / "common" / installdir).resolve()

                slug = normalize_slug(name)
                playtime_sec = playtimes.get(appid, 0)

                # If playtime is 0 or missing (e.g. F2P titles like Aimlabs), query profile XML
                if playtime_sec == 0:
                    profile_playtime = fetch_steam_profile_playtime(steam_path, appid)
                    if profile_playtime > 0:
                        playtime_sec = profile_playtime

                exe_rel = ""
                if install_path.exists():
                    candidates = find_game_executables(install_path, max_depth=4)
                    if candidates:
                        best_exe, _ = candidates[0]
                        exe_rel = str(best_exe.relative_to(install_path))

                icon_path = get_steam_artwork(
                    steam_path=steam_path,
                    appid=appid,
                    slug=slug,
                    title=name,
                    install_path=install_path,
                    icon_extractor=icon_extractor,
                )

                games.append({
                    "title": name,
                    "slug": slug,
                    "folder_name": str(install_path),
                    "exe_rel_path": exe_rel,
                    "icon_path": icon_path,
                    "source": "steam",
                    "external_id": appid,
                    "imported_playtime_sec": playtime_sec,
                    "installed": 1 if install_path.exists() else 0,
                })
            except Exception:
                continue
    return games


def get_epic_playtimes() -> Dict[str, int]:
    """
    Parses Epic Games Launcher log files (%LOCALAPPDATA%\\EpicGamesLauncher\\Saved\\Logs\\*.log)
    for session tracking lines:
    'LogPortalPublishTime: Started tracking playtime for <id>'
    'LogPortalPublishTime: Stopped tracking playtime for <id>'
    Extracts timestamps, calculates elapsed session seconds, and aggregates playtime.
    """
    playtimes: Dict[str, int] = {}
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        return playtimes

    log_dir = Path(local_app_data) / "EpicGamesLauncher" / "Saved" / "Logs"
    if not log_dir.exists():
        return playtimes

    # Timestamp pattern: [YYYY.MM.DD-HH.MM.SS:mmm]
    ts_pattern = re.compile(r"\[(\d{4}\.\d{2}\.\d{2}-\d{2}\.\d{2}\.\d{2}):\d{3}\]")
    start_pattern = re.compile(r"LogPortalPublishTime:\s*Started tracking playtime for\s*(\S+)")
    stop_pattern = re.compile(r"LogPortalPublishTime:\s*Stopped tracking playtime for\s*(\S+)")

    for log_file in log_dir.glob("EpicGamesLauncher*.log"):
        try:
            content = log_file.read_text(encoding="utf-8", errors="ignore")
            lines = content.splitlines()
            active_starts: Dict[str, datetime] = {}

            for line in lines:
                ts_m = ts_pattern.search(line)
                if not ts_m:
                    continue

                try:
                    dt = datetime.strptime(ts_m.group(1), "%Y.%m.%d-%H.%M.%S")
                except Exception:
                    continue

                start_m = start_pattern.search(line)
                if start_m:
                    game_key = start_m.group(1).strip()
                    active_starts[game_key] = dt
                    continue

                stop_m = stop_pattern.search(line)
                if stop_m:
                    game_key = stop_m.group(1).strip()
                    if game_key in active_starts:
                        start_dt = active_starts.pop(game_key)
                        duration = int((dt - start_dt).total_seconds())
                        if duration > 0:
                            playtimes[game_key] = playtimes.get(game_key, 0) + duration
                            # Also map bare AppName if key has colons (namespace:catalogId:appName)
                            if ":" in game_key:
                                bare_app = game_key.split(":")[-1]
                                playtimes[bare_app] = playtimes.get(bare_app, 0) + duration

        except Exception:
            continue

    return playtimes


def get_epic_artwork(
    install_path: Path,
    launch_exe: str,
    slug: str,
    display_name: str,
    icon_extractor: IconExtractor,
) -> Optional[str]:
    """
    Checks for high-res splash or banner images in game installation folder,
    then extracts native executable icon, with graceful fallback.
    """
    # 1. Check for engine splash images (e.g. Unreal Engine Splash.bmp)
    splash_locations = [
        install_path / "Engine" / "Content" / "Splash" / "Splash.bmp",
        install_path / "Engine" / "Content" / "Splash" / "EdSplash.bmp",
        install_path / "Engine" / "Content" / "Splash" / "Splash.png",
        install_path / "Splash" / "Splash.bmp",
        install_path / "Splash" / "Splash.png",
    ]
    for sp in splash_locations:
        if sp.exists() and sp.stat().st_size > 1000:
            return str(sp)

    # 2. Extract from launch executable
    full_exe = (install_path / launch_exe).resolve()
    if full_exe.exists():
        extracted = icon_extractor.extract_icon(str(full_exe), slug, display_name)
        if extracted:
            return extracted

    # 3. Generic fallback
    return icon_extractor.extract_icon("", slug, display_name)


def scan_epic_games(icon_extractor: IconExtractor) -> List[Dict[str, Any]]:
    """Scans all installed Epic Games from local manifest .item files."""
    games = []
    manifest_dir = Path(r"C:\ProgramData\Epic\EpicGamesLauncher\Data\Manifests")
    if not manifest_dir.exists():
        return games

    epic_playtimes = get_epic_playtimes()

    for item_file in manifest_dir.glob("*.item"):
        try:
            data = json.loads(item_file.read_text(encoding="utf-8"))
            display_name = data.get("DisplayName")
            install_loc = data.get("InstallLocation")
            launch_exe = data.get("LaunchExecutable")
            catalog_item_id = data.get("CatalogItemId")
            catalog_ns = data.get("CatalogNamespace")
            app_name = data.get("AppName")

            if not display_name or not install_loc or not launch_exe:
                continue

            # Skip pure engine plugins or tools without binaries
            install_path = Path(install_loc).resolve()
            full_exe = (install_path / launch_exe).resolve()
            if not install_path.exists() or not full_exe.exists():
                continue

            slug = normalize_slug(display_name)
            external_id = f"{catalog_ns}:{catalog_item_id}:{app_name}"

            # Playtime from log parsing (checking full external_id and app_name)
            playtime_sec = epic_playtimes.get(external_id, 0)
            if playtime_sec == 0 and app_name:
                playtime_sec = epic_playtimes.get(app_name, 0)

            icon_path = get_epic_artwork(
                install_path=install_path,
                launch_exe=launch_exe,
                slug=slug,
                display_name=display_name,
                icon_extractor=icon_extractor,
            )

            games.append({
                "title": display_name,
                "slug": slug,
                "folder_name": str(install_path),
                "exe_rel_path": launch_exe,
                "icon_path": icon_path,
                "source": "epic",
                "external_id": external_id,
                "imported_playtime_sec": playtime_sec,
                "installed": 1,
            })
        except Exception:
            continue
    return games


class StorefrontManager:
    """Manages discovery and syncing of Steam and Epic Games libraries."""

    def __init__(self, db: Database, icon_extractor: Optional[IconExtractor] = None):
        self.db = db
        self.icon_extractor = icon_extractor or IconExtractor()

    def sync_all(self) -> Dict[str, Any]:
        steam_games = []
        steam_path = get_steam_install_path()
        if steam_path:
            steam_games = scan_steam_games(steam_path, self.icon_extractor)

        epic_games = scan_epic_games(self.icon_extractor)

        imported = []
        active_steam_ids = set()
        active_epic_ids = set()

        for g in steam_games:
            active_steam_ids.add(g["external_id"])
            gid = self.db.upsert_storefront_game(
                slug=g["slug"],
                title=g["title"],
                folder_name=g["folder_name"],
                exe_rel_path=g["exe_rel_path"],
                icon_path=g["icon_path"],
                source=g["source"],
                external_id=g["external_id"],
                imported_playtime_sec=g["imported_playtime_sec"],
                installed=g["installed"],
            )
            imported.append({"id": gid, **g})

        for g in epic_games:
            active_epic_ids.add(g["external_id"])
            gid = self.db.upsert_storefront_game(
                slug=g["slug"],
                title=g["title"],
                folder_name=g["folder_name"],
                exe_rel_path=g["exe_rel_path"],
                icon_path=g["icon_path"],
                source=g["source"],
                external_id=g["external_id"],
                imported_playtime_sec=g["imported_playtime_sec"],
                installed=g["installed"],
            )
            imported.append({"id": gid, **g})

        # Only update missing status for steam and epic rows respectively
        if steam_path:
            self.db.mark_storefront_uninstalled_missing("steam", active_steam_ids)
        self.db.mark_storefront_uninstalled_missing("epic", active_epic_ids)

        return {
            "steam_count": len(steam_games),
            "epic_count": len(epic_games),
            "total_imported": len(imported),
            "games": imported,
        }


def total_scan(db: Database, local_dir: str, icon_extractor: Optional[IconExtractor] = None) -> Dict[str, Any]:
    """
    Executes a unified, silent total scan across:
    1. Local games in local_dir (only updates source='local')
    2. Steam installed games and playtime (only updates source='steam')
    3. Epic Games installed games (only updates source='epic')
    Returns combined summary without any popup dialog.
    """
    from core.scanner import LibraryScanner
    extractor = icon_extractor or IconExtractor()
    scanner = LibraryScanner(db, extractor)
    storefronts = StorefrontManager(db, extractor)

    local_res = scanner.scan_directory(local_dir)
    sf_res = storefronts.sync_all()

    return {
        "local_found": local_res.get("found_count", 0),
        "local_uninstalled": local_res.get("uninstalled_count", 0),
        "steam_count": sf_res.get("steam_count", 0),
        "epic_count": sf_res.get("epic_count", 0),
        "total_games": len(db.get_all_games(installed_only=False)),
    }

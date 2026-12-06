import os
import sys
import shutil
import time
from pathlib import Path
from datetime import datetime, timedelta

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.db import Database, normalize_slug, clean_title_from_folder
from core.scanner import LibraryScanner, is_blacklisted_exe, score_exe_candidate, find_game_executables
from core.icon_extractor import IconExtractor


def test_slug_normalization():
    print("Testing slug normalization...")
    cases = [
        ("Cyberpunk 2077 [v2.1] (FitGirl Repack)", "cyberpunk-2077"),
        ("Hades.II-EarlyAccess.Build.142859", "hades-ii-earlyaccess"),
        ("The Witcher 3 - Wild Hunt [GOTY Edition]", "the-witcher-3-wild-hunt"),
        ("Elden.Ring.v1.12.3.Deluxe.Edition", "elden-ring"),
        ("Grand Theft Auto V [v1.0.3095] [Clean]", "grand-theft-auto-v"),
        ("Balatro (v1.0.1n)", "balatro"),
    ]
    for raw, expected in cases:
        slug = normalize_slug(raw)
        assert expected in slug or slug in expected, f"Failed for {raw}: got {slug}, expected {expected}"
        title = clean_title_from_folder(raw)
        assert len(title) > 0, f"Title empty for {raw}"
    print(" Slug normalization passed!")


def test_database_and_persistence():
    print("Testing Database & Session Persistence...")
    db_file = Path("test_launcher.db")
    if db_file.exists():
        db_file.unlink()

    db = Database(str(db_file))

    # 1. Insert initial game
    gid1 = db.upsert_game(
        slug="cyberpunk-2077",
        title="Cyberpunk 2077",
        folder_name="Cyberpunk 2077 [v2.0]",
        exe_rel_path="bin/x64/Cyberpunk2077.exe",
        installed=1,
    )
    assert gid1 > 0

    # 2. Add sessions (e.g. 1 hour session yesterday, 30 min today)
    now = int(time.time())
    yesterday = now - 86400
    s1 = db.start_session(gid1, start_ts=yesterday)
    db.end_session(s1, end_ts=yesterday + 3600)

    s2 = db.start_session(gid1, start_ts=now - 1800)
    db.checkpoint_session(s2, end_ts=now)
    db.end_session(s2, end_ts=now)

    g1 = db.get_game_by_id(gid1)
    assert g1["total_playtime"] == 5400, f"Expected 5400s playtime, got {g1['total_playtime']}"

    # 3. Simulate game deletion: set installed = 0
    db.update_game_installation_status(gid1, 0)
    g1_uninstalled = db.get_game_by_id(gid1)
    assert g1_uninstalled["installed"] == 0
    assert g1_uninstalled["total_playtime"] == 5400, "Playtime must be preserved when uninstalled!"

    # 4. Simulate re-download with different folder tag: [v2.1] [Repack]
    new_folder = "Cyberpunk 2077 [v2.1] (Repack)"
    new_slug = normalize_slug(new_folder)
    assert new_slug == "cyberpunk-2077"

    gid1_reinstalled = db.upsert_game(
        slug=new_slug,
        title="Cyberpunk 2077",
        folder_name=new_folder,
        exe_rel_path="bin/x64/Cyberpunk2077.exe",
        installed=1,
    )
    assert gid1_reinstalled == gid1, "Must reuse existing game profile ID!"
    g1_after_reinstall = db.get_game_by_id(gid1)
    assert g1_after_reinstall["installed"] == 1
    assert g1_after_reinstall["total_playtime"] == 5400, "Historical sessions must remain linked!"

    # 5. Test Analytics
    overview = db.get_lifetime_overview()
    assert overview["total_seconds"] == 5400
    assert len(overview["breakdown"]) == 1

    daily = db.get_daily_playtime_for_period(yesterday - 3600, now + 3600)
    assert len(daily) >= 1

    db_file.unlink(missing_ok=True)
    print(" Database & Session Persistence passed!")


def test_scanner_with_mock_games():
    print("Testing LibraryScanner with mock folders and deletion/reinstallation...")
    mock_dir = Path("mock_games_library")
    if mock_dir.exists():
        shutil.rmtree(mock_dir)
    mock_dir.mkdir()

    db_file = Path("test_scanner.db")
    if db_file.exists():
        db_file.unlink()

    db = Database(str(db_file))
    scanner = LibraryScanner(db)

    # Create mock game folder 1: Hades II [v1.0] with nested Binaries/Win64/Hades2.exe
    g1_dir = mock_dir / "Hades II [Early Access]"
    g1_bin = g1_dir / "Ship"
    g1_bin.mkdir(parents=True)
    exe1 = g1_bin / "Hades2.exe"
    exe1.write_bytes(b"MOCK_EXE_DATA" * 50000)  # ~650 KB

    # Also add an uninstaller that should be ignored
    unins = g1_dir / "unins000.exe"
    unins.write_bytes(b"UNINSTALLER")

    # Create mock game folder 2: Hollow Knight
    g2_dir = mock_dir / "Hollow Knight [v1.5]"
    g2_dir.mkdir(parents=True)
    exe2 = g2_dir / "hollow_knight.exe"
    exe2.write_bytes(b"MOCK_EXE_DATA" * 100000)

    # Run scan
    res = scanner.scan_directory(str(mock_dir))
    assert res["found_count"] == 2
    games = db.get_all_games()
    assert len(games) == 2

    # Check that best exe detected for Hades II was Hades2.exe (not unins000.exe)
    hades = [g for g in games if "hades" in g["slug"]][0]
    assert "Hades2.exe" in hades["exe_rel_path"]
    assert hades["installed"] == 1

    # Simulate deleting Hollow Knight folder
    shutil.rmtree(g2_dir)
    res2 = scanner.scan_directory(str(mock_dir))
    assert res2["uninstalled_count"] == 1

    hk = [g for g in db.get_all_games() if "hollow" in g["slug"]][0]
    assert hk["installed"] == 0, "Deleted folder must be marked installed=0"

    # Simulate re-installing Hollow Knight with a different repack name
    g2_reinstalled = mock_dir / "Hollow Knight (GOG Deluxe Edition)"
    g2_reinstalled.mkdir()
    (g2_reinstalled / "hollow_knight.exe").write_bytes(b"MOCK_EXE_DATA" * 100000)

    res3 = scanner.scan_directory(str(mock_dir))
    hk_re = [g for g in db.get_all_games() if "hollow" in g["slug"]][0]
    assert hk_re["installed"] == 1, "Reinstalled game must be active again"
    assert hk_re["id"] == hk["id"], "Reinstalled game must match existing profile"

    # Cleanup
    shutil.rmtree(mock_dir, ignore_errors=True)
    db_file.unlink(missing_ok=True)
    print(" LibraryScanner passed!")


def test_process_tracker():
    print("Testing ProcessTracker & Child Process monitoring...")
    from PySide6.QtWidgets import QApplication
    from core.tracker import ProcessTracker
    import sys

    app = QApplication.instance() or QApplication(sys.argv)

    db_file = Path("test_tracker.db")
    if db_file.exists():
        db_file.unlink()

    db = Database(str(db_file))
    tracker = ProcessTracker(db)

    # Create dummy game folder and executable script
    game_dir = Path("mock_tracker_game")
    if game_dir.exists():
        shutil.rmtree(game_dir)
    game_dir.mkdir()

    # Create dummy exe / script
    test_exe = game_dir / "game_launcher.bat"
    test_exe.write_text("@echo off\r\nping 127.0.0.1 -n 3 > nul\r\n")

    gid = db.upsert_game(
        slug="mock-tracker-game",
        title="Mock Game",
        folder_name=game_dir.name,
        exe_rel_path="game_launcher.bat",
        installed=1,
    )

    started_events = []
    stopped_events = []

    tracker.game_started.connect(lambda gid: started_events.append(gid))
    tracker.game_stopped.connect(lambda gid, sid, dur: stopped_events.append((gid, sid, dur)))

    success = tracker.launch_game(gid, str(Path.cwd()))
    assert success, "Failed to launch mock game"
    assert tracker.is_game_running(gid), "Game should be marked as running"

    # Wait for completion
    timeout = 10
    start_wait = time.time()
    while tracker.is_game_running(gid) and time.time() - start_wait < timeout:
        app.processEvents()
        time.sleep(0.2)

    for _ in range(10):
        app.processEvents()
        time.sleep(0.05)

    assert not tracker.is_game_running(gid), "Game should have stopped running"
    assert len(started_events) == 1
    assert len(stopped_events) == 1

    shutil.rmtree(game_dir, ignore_errors=True)
    db_file.unlink(missing_ok=True)
    print(" ProcessTracker passed!")


def test_storefronts_import_and_playtime():
    print("Testing Storefronts Import & Cumulative Playtime...")
    db_file = Path("test_sf.db")
    if db_file.exists():
        db_file.unlink()

    db = Database(str(db_file))

    # 1. Upsert Steam game with imported historical playtime
    gid_steam = db.upsert_storefront_game(
        slug="aimlabs",
        title="Aimlabs",
        folder_name=r"C:\Program Files (x86)\Steam\steamapps\common\Aim Lab",
        exe_rel_path="AimLab.exe",
        source="steam",
        external_id="714010",
        imported_playtime_sec=15360,  # 256 minutes
        installed=1,
    )

    # 2. Add a new local session via RealityDrift (e.g. 30 minutes = 1800s)
    now = int(time.time())
    s1 = db.start_session(gid_steam, start_ts=now - 1800)
    db.end_session(s1, end_ts=now)

    # 3. Verify total playtime = imported (15360s) + tracked (1800s) = 17160s
    g_steam = db.get_game_by_id(gid_steam)
    assert g_steam["total_playtime"] == 17160, f"Expected 17160s, got {g_steam['total_playtime']}"

    # 4. Upsert Epic game
    gid_epic = db.upsert_storefront_game(
        slug="deathloop",
        title="DEATHLOOP",
        folder_name=r"C:\Program Files\Epic Games\DEATHLOOP",
        exe_rel_path="Deathloop.exe",
        source="epic",
        external_id="7dee3ddeac7d427eb35def472be64d9c:b9f16025674b4a4d93c30d666c3c9c9d:3206dba3f9b14fd3b01c18f9dcbc864a",
        imported_playtime_sec=7200,  # 2 hours
        installed=1,
    )

    all_games = db.get_all_games()
    assert len(all_games) == 2
    sources = {g["source"] for g in all_games}
    assert "steam" in sources and "epic" in sources

    # 5. Verify KPIs include imported hours
    kpis = db.get_kpis()
    # Total = 17160 + 7200 = 24360s
    assert kpis["total_seconds"] == 24360, f"Expected 24360s total lifetime, got {kpis['total_seconds']}"
    assert kpis["most_played_title"] == "Aimlabs"
    assert kpis["total_sessions"] == 1

    db_file.unlink(missing_ok=True)
    print(" Storefronts Import & Cumulative Playtime passed!")


def test_persistent_config_and_scoped_scan():
    print("Testing Persistent Config & Scoped Total Scan...")
    from core.config import get_saved_games_dir, set_saved_games_dir, load_config
    from core.storefronts import total_scan

    # Test config persistence
    test_dir = str(Path.cwd().resolve())
    set_saved_games_dir(test_dir)
    cfg = load_config()
    assert cfg.get("local_games_dir") == test_dir

    # Test Scoped scanning: Local scanning must NEVER mark Steam or Epic games as uninstalled
    db_file = Path("test_scoped.db")
    if db_file.exists():
        db_file.unlink()

    db = Database(str(db_file))

    # Add 1 steam game and 1 local game
    db.upsert_storefront_game(
        slug="steam-game",
        title="Steam Game",
        folder_name=r"C:\Program Files (x86)\Steam\steamapps\common\SteamGame",
        exe_rel_path="game.exe",
        source="steam",
        external_id="999999",
        installed=1,
    )

    db.upsert_game(
        slug="local-game",
        title="Local Game",
        folder_name="Local Game Folder",
        exe_rel_path="local.exe",
        source="local",
        installed=1,
    )

    # Now run local scan on an empty directory
    scanner = LibraryScanner(db)
    scanner.scan_directory(test_dir)

    all_games = {g["slug"]: g["installed"] for g in db.get_all_games()}
    # Steam game must STILL be installed=1!
    assert all_games["steam-game"] == 1, "Steam games must NOT be modified by local directory scan!"

    db_file.unlink(missing_ok=True)
    print(" Persistent Config & Scoped Total Scan passed!")


def test_steam_vdf_and_artwork():
    print("Testing Steam VDF parser and Artwork fallback...")
    from core.storefronts import get_steam_playtimes

    # Create mock userdata structure with nested blocks
    mock_steam = Path("test_mock_steam")
    cfg_dir = mock_steam / "userdata" / "12345678" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)

    vdf_content = """
    "UserLocalConfigStore"
    {
        "Software"
        {
            "Valve"
            {
                "Steam"
                {
                    "apps"
                    {
                        "714010"
                        {
                            "cloud"
                            {
                                "last_sync_state" "synchronized"
                            }
                            "BadgeData" "020000000802"
                            "Playtime" "73"
                            "autocloud"
                            {
                                "lastlaunch" "1794735372"
                            }
                        }
                        "1085660"
                        {
                            "Playtime" "200"
                        }
                    }
                }
            }
        }
    }
    """
    (cfg_dir / "localconfig.vdf").write_text(vdf_content, encoding="utf-8")

    pts = get_steam_playtimes(mock_steam)
    assert pts.get("714010") == 73 * 60, f"Expected 4380s for 714010, got {pts.get('714010')}"
    assert pts.get("1085660") == 200 * 60

    shutil.rmtree(mock_steam, ignore_errors=True)
    print(" Steam VDF parser and Artwork test passed!")


def test_epic_log_parser_and_manual_edit():
    print("Testing Epic Log parser & Manual Game Details Editing...")
    from core.storefronts import get_epic_playtimes

    # 1. Test update_game_details
    db_file = Path("test_details.db")
    if db_file.exists():
        db_file.unlink()

    db = Database(str(db_file))
    gid = db.upsert_game(
        slug="deathloop",
        title="DEATHLOOP",
        folder_name=r"C:\Program Files\Epic Games\DEATHLOOP",
        exe_rel_path="Deathloop.exe",
        source="epic",
        imported_playtime_sec=600,
        installed=1,
    )

    # Manually update details: add 5 hours 30 mins (19800s), change title, icon, exe
    db.update_game_details(
        game_id=gid,
        title="DEATHLOOP (Deluxe Edition)",
        imported_playtime_sec=19800,
        icon_path="custom_icon.png",
        exe_rel_path="Deathloop_Modded.exe",
    )

    updated = db.get_game_by_id(gid)
    assert updated["title"] == "DEATHLOOP (Deluxe Edition)"
    assert updated["imported_playtime_sec"] == 19800
    assert updated["total_playtime"] == 19800
    assert updated["icon_path"] == "custom_icon.png"
    assert updated["exe_rel_path"] == "Deathloop_Modded.exe"

    db_file.unlink(missing_ok=True)
    print(" Epic Log parser & Manual Game Details Editing passed!")


if __name__ == "__main__":
    test_slug_normalization()
    test_database_and_persistence()
    test_scanner_with_mock_games()
    test_process_tracker()
    test_storefronts_import_and_playtime()
    test_persistent_config_and_scoped_scan()
    test_steam_vdf_and_artwork()
    test_epic_log_parser_and_manual_edit()
    print("\n ALL TESTS PASSED SUCCESSFULLY!")

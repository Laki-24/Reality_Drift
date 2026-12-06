# RealityDrift — Windows Desktop Game Launcher & Playtime Tracker

RealityDrift is a modern, lightweight, frameless Windows desktop game launcher and playtime tracker built with **Python 3**, **PySide6**, **psutil**, **SQLite3**, and **Matplotlib**. It features a modern Windows 11 Fluent aesthetic, ultra-compact local storage, resilient process tree tracking, automatic Steam and Epic Games storefront synchronization (including historical playtime), and a full-screen interactive analytics dashboard.

---

## 🌟 Key Features

### 1. Unified Silent "Total Scan"
- **Scoped by Source**: Local directory scanning only checks and updates games with `source='local'`. Steam and Epic games are managed independently by their respective storefront sync routines, preventing games from overwriting or hiding each other.
- **Single "Rescan" Button**: Combines local folder scanning, Steam scanning, and Epic Games scanning into a unified, non-blocking background routine.
- **Zero Popup Alerts**: Scans run silently in the background and refresh the game library grid immediately without modal popups.

### 2. Persistent Selected Games Folder
- Settings are saved to `%LOCALAPPDATA%\RealityDrift\config.json`.
- **First-Run Behavior**: Initializes `local_games_dir` to the application directory and persists it immediately.
- **Persistence Across Reboots**: Selecting a new folder via the folder picker immediately saves the path to `config.json`. All future app launches automatically load this saved path.
- **Safe Data Storage**: `launcher_data.db` and `config.json` reside permanently in `%LOCALAPPDATA%\RealityDrift\`, safe from application rebuilds or updates.

### 3. Custom High-Resolution App Logo
- Automatically converts the high-resolution master PNG logo (`Gemini_Generated_Image_*.png`) into:
  - `assets/realitydrift.ico`: Multi-resolution Windows ICO ($256, 128, 64, 48, 32, 16\text{ px}$).
  - `assets/realitydrift.png`: Crisp PNG for Qt UI components.
- Integrated everywhere:
  - Windows Taskbar (`AppUserModelID("RealityDrift.Launcher.App")`)
  - Application Window Title Icon
  - Top-Left "RealityDrift" Brand Home Button
  - Windows Start Menu & Desktop Shortcuts
  - Bundled via a reliable `resource_path()` helper with `sys._MEIPASS` fallback for PyInstaller.

### 4. Standalone Windows Packaging & Shortcuts
- One-click build and install via `python build_app.py` or double-clicking `build.bat`.
- Compiles via PyInstaller (`--onedir --windowed`) into a standalone binary with zero terminal dependency.
- Installs to `%LOCALAPPDATA%\Programs\RealityDrift\`.
- Automatically generates Windows `.lnk` shortcuts with the custom icon in:
  - **Start Menu**: `%APPDATA%\Microsoft\Windows\Start Menu\Programs\RealityDrift.lnk` (searchable via Windows Search).
  - **Desktop**: `%USERPROFILE%\Desktop\RealityDrift.lnk`.
- Registers in Windows Settings -> Apps -> Installed Apps (`HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\RealityDrift`).

### 5. Responsive Centered Card Grid
- Automatically recalculates columns and centers all game cards on screen across windowed and maximized modes.
- Badges for game source (`Local`, `Steam`, `Epic`), installation status, and cumulative playtime.

### 6. Full-Screen Analytics Dashboard
- Seamlessly accessible via the top-bar **📊 Analytics** button or top-left **RealityDrift** home button.
- Top KPI row, interactive Weekly/Monthly bar chart with high-contrast `<` and `>` navigation arrows, game contribution donut breakdown, and dynamic drill-down session history table.

---

## 📂 Project Architecture

```
RealityDrift/
├── assets/
│   ├── realitydrift.ico    # Multi-resolution Windows application icon
│   └── realitydrift.png    # High-res companion PNG icon
├── core/
│   ├── __init__.py
│   ├── config.py           # Persistent configuration (%LOCALAPPDATA%\RealityDrift\config.json)
│   ├── db.py               # Ultra-compact SQLite layer with WAL mode & source scoping
│   ├── icon_extractor.py   # Native icon extraction via icoextract/win32 and monogram fallback
│   ├── resource.py         # Resource path resolution (sys._MEIPASS fallback) & logo converter
│   ├── scanner.py          # Local folder scanner scoped strictly to source='local'
│   ├── storefronts.py      # Steam & Epic Games discovery & unified total_scan()
│   └── tracker.py          # Process tree watcher with psutil & 30s incremental checkpoints
├── ui/
│   ├── __init__.py
│   ├── analytics_view.py   # Full-Screen Analytics Dashboard with KPI row, charts & drill-down
│   ├── library_grid.py     # Responsive centered game cards grid
│   ├── main_window.py      # Frameless window orchestrator with persistent settings
│   ├── settings_bar.py     # Integrated top header bar (brand button, utility tools & window controls)
│   └── themes.py           # Fluent Dark & Light QSS and Matplotlib color palettes
├── tests/
│   └── test_all.py         # Automated test suite (slugs, DB persistence, scanner, tracker, storefronts, config)
├── build_app.py            # Standalone PyInstaller build, shortcut installer & registry setup
├── build.bat               # Double-clickable Windows build script
├── main.py                 # Application entry point with high-DPI scaling & AppUserModelID
└── README.md
```

---

## 🚀 Installation & Running

### 1. Launching from Python
```powershell
python main.py
```

### 2. Building & Installing the Standalone Windows App
Run the build script:
```powershell
python build_app.py
```
*(or double-click `build.bat` in Windows Explorer).*

Once built, you can launch RealityDrift directly by:
1. Typing **RealityDrift** into the Windows Search bar or Start Menu.
2. Double-clicking the **RealityDrift** shortcut on your Desktop.

### 3. Running Automated Tests
```powershell
python tests/test_all.py
```

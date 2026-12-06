"""
One-click standalone Windows build and installer for RealityDrift.
1. Compiles the app using PyInstaller (--onedir --windowed) with the custom icon.
2. Copies the standalone app to %LOCALAPPDATA%\\Programs\\RealityDrift.
3. Automatically creates Start Menu and Desktop shortcuts via pywin32.
4. Registers RealityDrift in Windows Installed Apps (HKCU Uninstall registry).
"""

import os
import sys
import shutil
import subprocess
import winreg
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.resource import ensure_app_logo


def build_and_install():
    print("=" * 65)
    print("       RealityDrift Standalone Windows Build & Installer")
    print("=" * 65)

    # 1. Ensure icons are generated from master PNG
    print("\n[1/4] Preparing application branding and icons...")
    png_logo, ico_logo = ensure_app_logo()
    print(f"  • PNG Logo: {png_logo}")
    print(f"  • ICO Icon: {ico_logo}")

    assets_dir = PROJECT_ROOT / "assets"

    # 2. Compile with PyInstaller
    print("\n[2/4] Compiling standalone executable via PyInstaller...")
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--onedir",
        "--windowed",
        "--name=RealityDrift",
        f"--icon={ico_logo}",
        f"--add-data={assets_dir};assets",
        "main.py",
    ]
    print(f"  Running: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=str(PROJECT_ROOT))
    if result.returncode != 0:
        print("\nERROR: PyInstaller compilation failed!")
        sys.exit(result.returncode)

    dist_dir = PROJECT_ROOT / "dist" / "RealityDrift"
    if not dist_dir.exists():
        print(f"\nERROR: Dist directory not found at {dist_dir}")
        sys.exit(1)

    # 3. Copy to %LOCALAPPDATA%\Programs\RealityDrift
    local_app_data = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    install_target = local_app_data / "Programs" / "RealityDrift"
    print(f"\n[3/4] Installing application into:\n  {install_target}")

    install_target.parent.mkdir(parents=True, exist_ok=True)
    if install_target.exists():
        try:
            shutil.rmtree(install_target)
        except Exception:
            # If in use, copy over files with dirs_exist_ok
            pass

    shutil.copytree(dist_dir, install_target, dirs_exist_ok=True)

    installed_exe = install_target / "RealityDrift.exe"
    installed_ico = install_target / "assets" / "realitydrift.ico"
    if not installed_ico.exists():
        installed_ico = installed_exe

    # 4. Create Windows Shortcuts (Start Menu & Desktop)
    print("\n[4/4] Creating Windows Start Menu, Desktop shortcuts, and registry entries...")
    try:
        import win32com.client
        shell = win32com.client.Dispatch("WScript.Shell")

        # Start Menu Shortcut
        start_menu_raw = shell.SpecialFolders("Programs")
        start_menu_programs = Path(start_menu_raw) if start_menu_raw else (
            Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
            / "Microsoft"
            / "Windows"
            / "Start Menu"
            / "Programs"
        )
        start_menu_programs.mkdir(parents=True, exist_ok=True)
        start_menu_lnk = start_menu_programs / "RealityDrift.lnk"

        s1 = shell.CreateShortCut(str(start_menu_lnk))
        s1.Targetpath = str(installed_exe)
        s1.WorkingDirectory = str(install_target)
        s1.IconLocation = f"{installed_ico},0"
        s1.Description = "RealityDrift — Game Launcher & Playtime Tracker"
        s1.save()
        print(f"  • Start Menu Shortcut: {start_menu_lnk}")

        # Desktop Shortcut (supports OneDrive redirection and standard desktop)
        desktop_raw = shell.SpecialFolders("Desktop")
        desktop_dir = Path(desktop_raw) if desktop_raw else (Path(os.environ.get("USERPROFILE", Path.home())) / "Desktop")
        desktop_lnk = desktop_dir / "RealityDrift.lnk"

        s2 = shell.CreateShortCut(str(desktop_lnk))
        s2.Targetpath = str(installed_exe)
        s2.WorkingDirectory = str(install_target)
        s2.IconLocation = f"{installed_ico},0"
        s2.Description = "RealityDrift — Game Launcher & Playtime Tracker"
        s2.save()
        print(f"  • Desktop Shortcut:    {desktop_lnk}")

        # If user profile desktop exists and is different from redirected desktop, create there too
        userprofile_desktop = Path(os.environ.get("USERPROFILE", Path.home())) / "Desktop"
        if userprofile_desktop.exists() and userprofile_desktop.resolve() != desktop_dir.resolve():
            try:
                s3 = shell.CreateShortCut(str(userprofile_desktop / "RealityDrift.lnk"))
                s3.Targetpath = str(installed_exe)
                s3.WorkingDirectory = str(install_target)
                s3.IconLocation = f"{installed_ico},0"
                s3.save()
            except Exception:
                pass
            print(f"  • Desktop Shortcut:    {desktop_lnk}")

    except Exception as e:
        print(f"  Warning: Could not create shortcuts via pywin32: {e}")

    # Register in Windows Settings -> Apps -> Installed Apps (HKCU Uninstall)
    try:
        reg_path = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\RealityDrift"
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, reg_path) as key:
            winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, "RealityDrift")
            winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, "1.0.0")
            winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, "RealityDrift Team")
            winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, str(install_target))
            winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, f"{installed_exe},0")
            winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, f'cmd.exe /c rmdir /s /q "{install_target}"')
            print("  • Registered in Windows Installed Apps registry successfully!")
    except Exception as e:
        print(f"  Warning: Could not register in Windows Uninstall registry: {e}")

    print("\n" + "=" * 65)
    print(" BUILD & INSTALL COMPLETE!")
    print(f" Executable: {installed_exe}")
    print(" You can now launch RealityDrift directly from:")
    print("   1. Windows Search / Start Menu (search 'RealityDrift')")
    print("   2. Desktop shortcut")
    print("=" * 65)


if __name__ == "__main__":
    build_and_install()

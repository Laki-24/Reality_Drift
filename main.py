import sys
import os
import ctypes
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon

from ui.main_window import MainWindow
from core.resource import ensure_app_logo, resource_path


def main():
    # Set Windows AppUserModelID so taskbar displays the custom icon properly
    if sys.platform == "win32":
        try:
            myappid = "RealityDrift.Launcher.App.1"
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
        except Exception:
            pass

    # Enable high-DPI scaling
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("RealityDrift")
    app.setApplicationDisplayName("RealityDrift — Game Launcher & Playtime Tracker")

    # Ensure application logos exist and load icon cleanly
    png_logo, ico_logo = ensure_app_logo()

    if ico_logo.exists():
        app.setWindowIcon(QIcon(str(ico_logo)))
    elif png_logo.exists():
        app.setWindowIcon(QIcon(str(png_logo)))

    # Start main window loading persistent saved games folder
    window = MainWindow()
    if ico_logo.exists():
        window.setWindowIcon(QIcon(str(ico_logo)))
    elif png_logo.exists():
        window.setWindowIcon(QIcon(str(png_logo)))
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()

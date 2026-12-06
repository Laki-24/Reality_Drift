import sys
from pathlib import Path
from typing import Tuple
from PIL import Image


def get_app_root() -> Path:
    """Returns the root directory where the application is located."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


def resource_path(relative_path: str) -> Path:
    """
    Resolves relative resource paths cleanly both in development mode and
    when packaged into a standalone PyInstaller executable (via sys._MEIPASS).
    """
    rel = Path(relative_path)
    if getattr(sys, "frozen", False):
        # PyInstaller temp unpack folder
        meipass_base = getattr(sys, "_MEIPASS", None)
        if meipass_base:
            candidate = Path(meipass_base) / rel
            if candidate.exists():
                return candidate
        # Fallback to exe directory
        exe_candidate = Path(sys.executable).parent / rel
        if exe_candidate.exists():
            return exe_candidate

    return get_app_root() / rel


def ensure_app_logo() -> Tuple[Path, Path]:
    """
    Detects the master PNG logo in the project root folder (e.g. Gemini_Generated_Image_*.png
    or any root .png), converts it into a multi-resolution Windows .ico (assets/realitydrift.ico)
    and a companion PNG (assets/realitydrift.png), and returns (png_path, ico_path).
    """
    root = get_app_root()
    assets_dir = root / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    target_ico = assets_dir / "realitydrift.ico"
    target_png = assets_dir / "realitydrift.png"

    # 1. Look for custom PNG in project root
    candidate_pngs = []
    for f in root.glob("*.png"):
        if not f.name.startswith("."):
            candidate_pngs.append(f)

    # Prefer Gemini_Generated_Image or large pngs if multiple exist
    master_png = None
    if candidate_pngs:
        # Sort by file size descending so the highest resolution image is used
        candidate_pngs.sort(key=lambda p: p.stat().st_size, reverse=True)
        master_png = candidate_pngs[0]
    elif (assets_dir / "logo.png").exists():
        master_png = assets_dir / "logo.png"

    if master_png and master_png.exists():
        try:
            with Image.open(master_png) as img:
                img_rgba = img.convert("RGBA")

                # Save 512x512 PNG
                img_512 = img_rgba.resize((512, 512), Image.Resampling.LANCZOS)
                img_512.save(str(target_png), "PNG")

                # Generate multi-resolution Windows ICO
                ico_sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
                img_rgba.save(str(target_ico), format="ICO", sizes=ico_sizes)
                return target_png, target_ico
        except Exception as e:
            print(f"Warning: failed to convert master PNG to ICO: {e}")

    # Fallback to existing asset paths if available
    fallback_png = assets_dir / "logo.png"
    fallback_ico = assets_dir / "logo.ico"
    return (fallback_png if fallback_png.exists() else target_png,
            fallback_ico if fallback_ico.exists() else target_ico)

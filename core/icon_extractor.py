import os
import hashlib
from pathlib import Path
from typing import Optional
from PIL import Image, ImageDraw, ImageFont

try:
    import icoextract
    HAS_ICOEXTRACT = True
except ImportError:
    HAS_ICOEXTRACT = False

try:
    import win32gui
    import win32ui
    from PIL import ImageWin
    HAS_WIN32 = True
except ImportError:
    HAS_WIN32 = False


class IconExtractor:
    def __init__(self, cache_dir: Optional[str] = None):
        if cache_dir is None:
            self.cache_dir = Path.cwd() / "icons_cache"
        else:
            self.cache_dir = Path(cache_dir).resolve()
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def get_cached_icon_path(self, slug: str) -> Path:
        return self.cache_dir / f"{slug}.png"

    def extract_icon(self, exe_path: str, slug: str, game_title: str = "") -> str:
        """
        Attempts to extract the high-res icon from exe_path.
        Saves as PNG in cache_dir / f"{slug}.png" and returns relative or absolute path.
        If extraction fails or no icon exists, generates a sleek monogram/gradient icon.
        """
        target_png = self.get_cached_icon_path(slug)

        exe_p = Path(exe_path)
        if exe_p.exists() and exe_p.suffix.lower() == ".exe":
            # Method 1: Try icoextract (uses pefile, very reliable for PE binaries)
            if HAS_ICOEXTRACT:
                try:
                    extractor = icoextract.IconExtractor(str(exe_p))
                    # Extract icon to memory stream / file
                    temp_ico = self.cache_dir / f"_temp_{slug}.ico"
                    extractor.export_icon(str(temp_ico))
                    if temp_ico.exists() and temp_ico.stat().st_size > 0:
                        with Image.open(temp_ico) as img:
                            img = img.convert("RGBA")
                            # Resize cleanly if very large or small
                            img.save(str(target_png), "PNG")
                        try:
                            temp_ico.unlink(missing_ok=True)
                        except Exception:
                            pass
                        return str(target_png)
                except Exception:
                    pass

            # Method 2: Try pywin32 ExtractIconEx
            if HAS_WIN32:
                try:
                    large, small = win32gui.ExtractIconEx(str(exe_p), 0)
                    hicon = None
                    if large:
                        hicon = large[0]
                    elif small:
                        hicon = small[0]

                    if hicon:
                        hdc = win32ui.CreateDCFromHandle(win32gui.GetDC(0))
                        hbmp = win32ui.CreateBitmap()
                        hbmp.CreateCompatibleBitmap(hdc, 32, 32)
                        hdc_mem = hdc.CreateCompatibleDC()
                        hdc_mem.SelectObject(hbmp)
                        win32gui.DrawIconEx(hdc_mem.GetSafeHdc(), 0, 0, hicon, 32, 32, 0, None, 3)

                        bmpinfo = hbmp.GetInfo()
                        bmpstr = hbmp.GetBitmapBits(True)
                        img = Image.frombuffer(
                            "RGBA",
                            (bmpinfo["bmWidth"], bmpinfo["bmHeight"]),
                            bmpstr,
                            "raw",
                            "BGRA",
                            0,
                            1,
                        )
                        img.save(str(target_png), "PNG")

                        # Cleanup win32 resources
                        for h in large:
                            win32gui.DestroyIcon(h)
                        for h in small:
                            win32gui.DestroyIcon(h)
                        return str(target_png)
                except Exception:
                    pass

        # Fallback: Generate attractive monogram icon
        self.generate_placeholder_icon(slug, game_title or slug, target_png)
        return str(target_png)

    def generate_placeholder_icon(self, slug: str, title: str, output_path: Path, size: int = 128):
        """
        Generates a modern, sleek gradient rounded icon with initials.
        """
        # Pick vibrant colors based on hash of slug
        h = int(hashlib.md5(slug.encode("utf-8")).hexdigest()[:6], 16)
        hue1 = (h % 360) / 360.0
        
        # Color palettes in RGB
        palettes = [
            ((30, 41, 59), (99, 102, 241)),    # Slate to Indigo
            ((15, 23, 42), (59, 130, 246)),    # Dark Blue to Sky
            ((24, 24, 27), (236, 72, 153)),    # Zinc to Pink
            ((17, 24, 39), (16, 185, 129)),    # Gray to Emerald
            ((30, 27, 75), (168, 85, 247)),    # Deep Purple to Violet
            ((45, 10, 10), (239, 68, 68)),     # Crimson to Red
            ((19, 78, 74), (20, 184, 166)),    # Teal
            ((67, 20, 7), (249, 115, 22)),     # Dark Amber to Orange
        ]
        col_start, col_end = palettes[h % len(palettes)]

        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Draw smooth linear gradient rounded rect
        for y in range(size):
            blend = y / float(size)
            r = int(col_start[0] * (1 - blend) + col_end[0] * blend)
            g = int(col_start[1] * (1 - blend) + col_end[1] * blend)
            b = int(col_start[2] * (1 - blend) + col_end[2] * blend)
            draw.line([(0, y), (size, y)], fill=(r, g, b, 255))

        # Create rounded mask
        mask = Image.new("L", (size, size), 0)
        mask_draw = ImageDraw.Draw(mask)
        mask_draw.rounded_rectangle([0, 0, size, size], radius=int(size * 0.22), fill=255)

        img.putalpha(mask)

        # Draw monogram text (up to 2 letters)
        clean_words = [w for w in title.split() if w]
        if len(clean_words) >= 2:
            initials = (clean_words[0][0] + clean_words[1][0]).upper()
        elif len(clean_words) == 1:
            initials = clean_words[0][:2].upper()
        else:
            initials = "GM"

        draw = ImageDraw.Draw(img)
        # Draw game initials
        try:
            # Try default font scaled or fallback
            font = ImageFont.load_default()
        except Exception:
            font = None

        # Draw a clean centered symbol or text
        # Since default PIL font is small, let's draw large initials or a geometric gaming crest
        # We can draw nice gaming glyphs / initials
        draw.text((size // 2, size // 2), initials, fill=(255, 255, 255, 230), anchor="mm")

        # Subtle inner border
        draw.rounded_rectangle([1, 1, size - 2, size - 2], radius=int(size * 0.22), outline=(255, 255, 255, 40), width=2)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(output_path), "PNG")

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter


def generate_app_logo(output_dir: str = "assets") -> tuple[Path, Path]:
    """
    Generates high-resolution RealityDrift application icons:
    - assets/logo.png (512x512 transparent PNG)
    - assets/logo.ico (multi-resolution Windows ICO)
    """
    out_dir = Path(output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    png_path = out_dir / "logo.png"
    ico_path = out_dir / "logo.ico"

    size = 512
    # Create high-res canvas
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 1. Outer rounded container with rich dark gradient
    bg_pad = 28
    bg_size = size - 2 * bg_pad
    bg_mask = Image.new("L", (size, size), 0)
    bg_mask_draw = ImageDraw.Draw(bg_mask)
    bg_mask_draw.rounded_rectangle(
        [bg_pad, bg_pad, size - bg_pad, size - bg_pad],
        radius=110,
        fill=255,
    )

    # Gradient background: deep cosmic dark blue to dark slate
    bg_gradient = Image.new("RGBA", (size, size), (15, 23, 42, 255))
    grad_draw = ImageDraw.Draw(bg_gradient)
    for y in range(size):
        ratio = y / size
        r = int(15 * (1 - ratio) + 20 * ratio)
        g = int(23 * (1 - ratio) + 25 * ratio)
        b = int(42 * (1 - ratio) + 55 * ratio)
        grad_draw.line([(0, y), (size, y)], fill=(r, g, b, 255))

    img.paste(bg_gradient, (0, 0), bg_mask)

    # 2. Subtle outer glowing neon rim
    border_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    border_draw = ImageDraw.Draw(border_layer)
    border_draw.rounded_rectangle(
        [bg_pad + 2, bg_pad + 2, size - bg_pad - 2, size - bg_pad - 2],
        radius=108,
        outline=(56, 189, 248, 120),  # vibrant sky blue
        width=4,
    )
    img = Image.alpha_composite(img, border_layer)

    # 3. Geometric "RD" Drift Polygon Shapes
    # Design: Two intersecting dynamic futuristic angular polygons
    # Left wing (Cyan / Azure)
    left_wing_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    lw_draw = ImageDraw.Draw(left_wing_layer)
    # Hexagonal / isometric gaming crest points
    p1 = (130, 160)
    p2 = (250, 100)
    p3 = (290, 150)
    p4 = (190, 310)
    p5 = (130, 240)
    lw_draw.polygon([p1, p2, p3, p4, p5], fill=(14, 165, 233, 240))  # Vivid Sky Blue

    # Right wing (Neon Purple / Violet)
    rw_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    rw_draw = ImageDraw.Draw(rw_layer)
    q1 = (270, 180)
    q2 = (370, 120)
    q3 = (390, 280)
    q4 = (290, 410)
    q5 = (230, 340)
    rw_draw.polygon([q1, q2, q3, q4, q5], fill=(168, 85, 247, 240))  # Violet

    # Center Drift Core (Prism Chevron in Bright Cyan & White)
    core_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    core_draw = ImageDraw.Draw(core_layer)
    c1 = (256, 140)
    c2 = (330, 256)
    c3 = (256, 370)
    c4 = (182, 256)
    core_draw.polygon([c1, c2, c3, c4], fill=(56, 189, 248, 220))

    # Inner core highlight
    core_draw.polygon(
        [(256, 180), (305, 256), (256, 330), (207, 256)],
        fill=(255, 255, 255, 230),
    )

    # Forward drift slash accent
    slash_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(slash_layer)
    s_draw.line([(150, 380), (360, 130)], fill=(255, 255, 255, 240), width=10)
    s_draw.line([(180, 410), (390, 160)], fill=(99, 102, 241, 200), width=6)

    # Composite layers
    img = Image.alpha_composite(img, left_wing_layer)
    img = Image.alpha_composite(img, rw_layer)
    img = Image.alpha_composite(img, core_layer)
    img = Image.alpha_composite(img, slash_layer)

    # Save PNG
    img.save(str(png_path), "PNG")

    # Generate multi-resolution Windows ICO
    ico_sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    img.save(str(ico_path), format="ICO", sizes=ico_sizes)

    return png_path, ico_path


if __name__ == "__main__":
    p_png, p_ico = generate_app_logo()
    print(f"App logo generated:\n  PNG: {p_png}\n  ICO: {p_ico}")

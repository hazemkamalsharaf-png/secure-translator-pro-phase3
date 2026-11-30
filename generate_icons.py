"""Generate the application icon (``data/assets/app.ico``).

The in-app navigation icons are drawn at runtime (see ``ui/icon_factory.py``);
this script only produces the Windows icon used by the window and installer.
"""

from __future__ import annotations

import os

from PIL import Image, ImageDraw

from ui.icon_factory import render_icon

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "assets")
BACKGROUND = "#4f46e5"
SIZES = [16, 24, 32, 48, 64, 128, 256]


def build_icon(size: int = 256) -> Image.Image:
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    margin = max(1, size // 16)
    draw.rounded_rectangle(
        (margin, margin, size - margin, size - margin),
        radius=size // 4,
        fill=BACKGROUND,
    )

    glyph = render_icon("translate", "#ffffff", size)
    if glyph is not None:
        canvas.alpha_composite(glyph)

    # Soft highlight in the top-left corner for depth.
    highlight = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    highlight_draw = ImageDraw.Draw(highlight)
    highlight_draw.ellipse(
        (-size // 3, -size // 3, size // 2, size // 2),
        fill=(255, 255, 255, 26),
    )
    canvas.alpha_composite(highlight)
    return canvas


def main() -> None:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    base = build_icon(256)
    ico_path = os.path.join(OUTPUT_DIR, "app.ico")
    base.save(ico_path, format="ICO", sizes=[(s, s) for s in SIZES])
    png_path = os.path.join(OUTPUT_DIR, "app.png")
    base.save(png_path, format="PNG")
    print(f"Wrote {ico_path}")
    print(f"Wrote {png_path}")


if __name__ == "__main__":
    main()

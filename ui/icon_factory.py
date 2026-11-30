"""Vector icon set drawn with Pillow.

Icons are rendered at 8x and downsampled with Lanczos, so they stay crisp on
HiDPI screens and in the frozen build without shipping PNG assets. All shapes
are line art with round caps to match the rest of the interface.
"""

from __future__ import annotations

import math

from PIL import Image, ImageColor, ImageDraw

_SS = 8  # supersampling factor


def _rgba(color: str):
    return ImageColor.getrgb(color) + (255,)


def _line(d, p1, p2, c, w):
    d.line([p1, p2], fill=c, width=max(1, int(round(w))))
    r = w / 2
    for x, y in (p1, p2):
        d.ellipse((x - r, y - r, x + r, y + r), fill=c)


def _outline(d, pts, c, w, closed=True):
    seq = pts + [pts[0]] if closed else pts
    d.line(seq, fill=c, width=max(1, int(round(w))), joint="curve")
    r = w / 2
    for x, y in pts:
        d.ellipse((x - r, y - r, x + r, y + r), fill=c)


def _arc(d, box, start, end, c, w):
    d.arc(box, start=start, end=end, fill=c, width=max(1, int(round(w))))


def _rounded(d, box, radius, c, w):
    d.rounded_rectangle(box, radius=radius, outline=c, width=max(1, int(round(w))))


def _pct(v, s):
    return (v * s) if isinstance(v, float) else v


# ---------------------------------------------------------------------------
# Individual icons
# ---------------------------------------------------------------------------
def _book(d, s, c):
    w = s * 0.070
    left = [(0.50, 0.28), (0.30, 0.20), (0.09, 0.26), (0.09, 0.78), (0.30, 0.72), (0.50, 0.80)]
    right = [(1 - x, y) for x, y in left]
    for page in (left, right):
        _outline(d, [(x * s, y * s) for x, y in page], c, w)
    _line(d, (0.50 * s, 0.28 * s), (0.50 * s, 0.80 * s), c, w * 0.9)


def _glossary(d, s, c):
    w = s * 0.070
    _rounded(d, (0.20 * s, 0.10 * s, 0.80 * s, 0.90 * s), s * 0.10, c, w)
    for y in (0.34, 0.50, 0.66):
        _line(d, (0.34 * s, y * s), (0.66 * s, y * s), c, w * 0.8)


def _settings(d, s, c):
    cx = cy = s / 2
    n = 8
    big_r, small_r = s * 0.44, s * 0.33
    step = 2 * math.pi / n
    pts = []
    for i in range(n):
        a = i * step - math.pi / 2
        for da, rad in ((-0.30, small_r), (-0.17, big_r), (0.17, big_r), (0.30, small_r)):
            ang = a + da * step
            pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        mid = a + 0.5 * step
        pts.append((cx + small_r * math.cos(mid), cy + small_r * math.sin(mid)))
    d.polygon(pts, fill=c)
    d.ellipse((cx - small_r, cy - small_r, cx + small_r, cy + small_r), fill=c)
    hole = s * 0.15
    d.ellipse((cx - hole, cy - hole, cx + hole, cy + hole), fill=(0, 0, 0, 0))


def _info(d, s, c):
    w = s * 0.070
    d.ellipse((0.12 * s, 0.12 * s, 0.88 * s, 0.88 * s), outline=c, width=int(w))
    _line(d, (0.50 * s, 0.44 * s), (0.50 * s, 0.68 * s), c, w * 1.2)
    d.ellipse((0.47 * s, 0.29 * s, 0.53 * s, 0.35 * s), fill=c)


def _sun(d, s, c):
    w = s * 0.070
    cx = cy = s / 2
    r = s * 0.18
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=c, width=int(w))
    for i in range(8):
        a = i * math.pi / 4
        x1, y1 = cx + s * 0.29 * math.cos(a), cy + s * 0.29 * math.sin(a)
        x2, y2 = cx + s * 0.42 * math.cos(a), cy + s * 0.42 * math.sin(a)
        _line(d, (x1, y1), (x2, y2), c, w)


def _moon(d, s, c):
    w = s * 0.070
    d.ellipse((0.18 * s, 0.10 * s, 0.82 * s, 0.90 * s), outline=c, width=int(w))
    d.ellipse((0.34 * s, 0.04 * s, 0.98 * s, 0.72 * s), fill=(0, 0, 0, 0))


def _plus(d, s, c):
    w = s * 0.085
    _line(d, (0.50 * s, 0.20 * s), (0.50 * s, 0.80 * s), c, w)
    _line(d, (0.20 * s, 0.50 * s), (0.80 * s, 0.50 * s), c, w)


def _search(d, s, c):
    w = s * 0.080
    d.ellipse((0.14 * s, 0.14 * s, 0.66 * s, 0.66 * s), outline=c, width=int(w))
    _line(d, (0.62 * s, 0.62 * s), (0.86 * s, 0.86 * s), c, w * 1.15)


def _upload(d, s, c):
    w = s * 0.075
    _line(d, (0.50 * s, 0.72 * s), (0.50 * s, 0.18 * s), c, w)
    _line(d, (0.30 * s, 0.37 * s), (0.50 * s, 0.17 * s), c, w)
    _line(d, (0.70 * s, 0.37 * s), (0.50 * s, 0.17 * s), c, w)
    _line(d, (0.18 * s, 0.70 * s), (0.18 * s, 0.84 * s), c, w)
    _line(d, (0.18 * s, 0.84 * s), (0.82 * s, 0.84 * s), c, w)
    _line(d, (0.82 * s, 0.84 * s), (0.82 * s, 0.70 * s), c, w)


def _download(d, s, c):
    w = s * 0.075
    _line(d, (0.50 * s, 0.18 * s), (0.50 * s, 0.70 * s), c, w)
    _line(d, (0.30 * s, 0.52 * s), (0.50 * s, 0.72 * s), c, w)
    _line(d, (0.70 * s, 0.52 * s), (0.50 * s, 0.72 * s), c, w)
    _line(d, (0.18 * s, 0.80 * s), (0.82 * s, 0.80 * s), c, w)


def _edit(d, s, c):
    w = s * 0.075
    _outline(d, [(0.20 * s, 0.80 * s), (0.27 * s, 0.58 * s), (0.68 * s, 0.17 * s),
                 (0.83 * s, 0.32 * s), (0.42 * s, 0.73 * s)], c, w)
    _line(d, (0.27 * s, 0.58 * s), (0.42 * s, 0.73 * s), c, w)


def _trash(d, s, c):
    w = s * 0.070
    _line(d, (0.20 * s, 0.28 * s), (0.80 * s, 0.28 * s), c, w)
    _line(d, (0.40 * s, 0.20 * s), (0.60 * s, 0.20 * s), c, w)
    _outline(d, [(0.26 * s, 0.30 * s), (0.32 * s, 0.86 * s), (0.68 * s, 0.86 * s),
                 (0.74 * s, 0.30 * s)], c, w, closed=False)
    _line(d, (0.42 * s, 0.42 * s), (0.44 * s, 0.74 * s), c, w * 0.8)
    _line(d, (0.58 * s, 0.42 * s), (0.56 * s, 0.74 * s), c, w * 0.8)


def _play(d, s, c):
    d.polygon([(0.32 * s, 0.18 * s), (0.82 * s, 0.50 * s), (0.32 * s, 0.82 * s)], fill=c)


def _folder(d, s, c):
    w = s * 0.070
    _outline(d, [(0.10 * s, 0.28 * s), (0.42 * s, 0.28 * s), (0.50 * s, 0.38 * s),
                 (0.90 * s, 0.38 * s), (0.90 * s, 0.82 * s), (0.10 * s, 0.82 * s)], c, w)


def _file(d, s, c):
    w = s * 0.070
    _outline(d, [(0.24 * s, 0.12 * s), (0.60 * s, 0.12 * s), (0.78 * s, 0.32 * s),
                 (0.78 * s, 0.88 * s), (0.24 * s, 0.88 * s)], c, w, closed=False)
    _line(d, (0.60 * s, 0.12 * s), (0.60 * s, 0.32 * s), c, w * 0.9)
    _line(d, (0.60 * s, 0.32 * s), (0.78 * s, 0.32 * s), c, w * 0.9)


def _check(d, s, c):
    w = s * 0.095
    _line(d, (0.18 * s, 0.53 * s), (0.42 * s, 0.76 * s), c, w)
    _line(d, (0.42 * s, 0.76 * s), (0.84 * s, 0.25 * s), c, w)


def _x(d, s, c):
    w = s * 0.085
    _line(d, (0.22 * s, 0.22 * s), (0.78 * s, 0.78 * s), c, w)
    _line(d, (0.78 * s, 0.22 * s), (0.22 * s, 0.78 * s), c, w)


def _external(d, s, c):
    w = s * 0.070
    _outline(d, [(0.18 * s, 0.34 * s), (0.18 * s, 0.86 * s), (0.70 * s, 0.86 * s),
                 (0.70 * s, 0.64 * s)], c, w, closed=False)
    _line(d, (0.44 * s, 0.56 * s), (0.84 * s, 0.16 * s), c, w)
    _line(d, (0.60 * s, 0.16 * s), (0.84 * s, 0.16 * s), c, w)
    _line(d, (0.84 * s, 0.16 * s), (0.84 * s, 0.40 * s), c, w)


def _refresh(d, s, c):
    w = s * 0.080
    _arc(d, (0.18 * s, 0.18 * s, 0.82 * s, 0.82 * s), 40, 320, c, w)
    _line(d, (0.72 * s, 0.22 * s), (0.82 * s, 0.36 * s), c, w)
    _line(d, (0.72 * s, 0.22 * s), (0.58 * s, 0.30 * s), c, w)


def _terminal(d, s, c):
    w = s * 0.070
    _rounded(d, (0.10 * s, 0.18 * s, 0.90 * s, 0.82 * s), s * 0.09, c, w)
    _line(d, (0.24 * s, 0.38 * s), (0.38 * s, 0.50 * s), c, w)
    _line(d, (0.38 * s, 0.50 * s), (0.24 * s, 0.62 * s), c, w)
    _line(d, (0.48 * s, 0.62 * s), (0.68 * s, 0.62 * s), c, w)


def _swap(d, s, c):
    w = s * 0.075
    _line(d, (0.18 * s, 0.38 * s), (0.82 * s, 0.38 * s), c, w)
    _line(d, (0.68 * s, 0.24 * s), (0.82 * s, 0.38 * s), c, w)
    _line(d, (0.68 * s, 0.52 * s), (0.82 * s, 0.38 * s), c, w)
    _line(d, (0.82 * s, 0.64 * s), (0.18 * s, 0.64 * s), c, w)
    _line(d, (0.32 * s, 0.50 * s), (0.18 * s, 0.64 * s), c, w)
    _line(d, (0.32 * s, 0.78 * s), (0.18 * s, 0.64 * s), c, w)


def _shield(d, s, c):
    w = s * 0.070
    _outline(d, [(0.50 * s, 0.10 * s), (0.84 * s, 0.24 * s), (0.80 * s, 0.58 * s),
                 (0.50 * s, 0.88 * s), (0.20 * s, 0.58 * s), (0.16 * s, 0.24 * s)], c, w)
    _line(d, (0.35 * s, 0.48 * s), (0.46 * s, 0.60 * s), c, w)
    _line(d, (0.46 * s, 0.60 * s), (0.66 * s, 0.38 * s), c, w)


def _sparkle(d, s, c):
    cx = cy = s / 2
    pts = []
    for i in range(8):
        a = i * math.pi / 4 - math.pi / 2
        rad = s * (0.44 if i % 2 == 0 else 0.16)
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    d.polygon(pts, fill=c)


def _clock(d, s, c):
    w = s * 0.070
    d.ellipse((0.14 * s, 0.14 * s, 0.86 * s, 0.86 * s), outline=c, width=int(w))
    _line(d, (0.50 * s, 0.32 * s), (0.50 * s, 0.52 * s), c, w)
    _line(d, (0.50 * s, 0.52 * s), (0.66 * s, 0.60 * s), c, w)


def _translate(d, s, c):
    w = s * 0.062
    _line(d, (0.10 * s, 0.28 * s), (0.46 * s, 0.28 * s), c, w)
    _line(d, (0.28 * s, 0.18 * s), (0.28 * s, 0.28 * s), c, w)
    _line(d, (0.36 * s, 0.28 * s), (0.14 * s, 0.56 * s), c, w)
    _line(d, (0.14 * s, 0.28 * s), (0.40 * s, 0.52 * s), c, w)
    _line(d, (0.54 * s, 0.72 * s), (0.90 * s, 0.72 * s), c, w)
    _line(d, (0.66 * s, 0.50 * s), (0.90 * s, 0.72 * s), c, w)
    _line(d, (0.66 * s, 0.90 * s), (0.90 * s, 0.72 * s), c, w)


_DRAWERS = {
    "book": _book,
    "translate": _translate,
    "glossary": _glossary,
    "settings": _settings,
    "info": _info,
    "sun": _sun,
    "moon": _moon,
    "plus": _plus,
    "search": _search,
    "upload": _upload,
    "download": _download,
    "edit": _edit,
    "trash": _trash,
    "play": _play,
    "folder": _folder,
    "file": _file,
    "check": _check,
    "x": _x,
    "close": _x,
    "external": _external,
    "refresh": _refresh,
    "terminal": _terminal,
    "swap": _swap,
    "shield": _shield,
    "sparkle": _sparkle,
    "clock": _clock,
}


def has_icon(name: str) -> bool:
    return name in _DRAWERS


def render_icon(name: str, color: str, px: int = 40):
    """Return a square RGBA PIL image, or ``None`` for an unknown icon name."""
    drawer = _DRAWERS.get(name)
    if drawer is None:
        return None
    s = px * _SS
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    drawer(d, s, _rgba(color))
    return img.resize((px, px), Image.Resampling.LANCZOS)


__all__ = ["has_icon", "render_icon"]

"""The JJJ mascot (gray cat in a blue hard hat) and the webtoon cast made by recoloring it.

Pose files live in assets/mascot. Other cast members reuse the same drawing with a different
hat and fur color, so every character shares one style.
"""
from __future__ import annotations

from functools import lru_cache

from PIL import Image

from . import config

POSE_FILES = {"기본": "정면.png", "휴대폰": "휴대폰2.png", "앉음": "휴대폰1.png"}
HAT = (57, 113, 255)
FUR = (210, 206, 212)
STRIPE = (155, 156, 170)
CAST = {  # name: (hat, fur, stripe)
    config.MASCOT_NAME: None,
    "반장": ((255, 196, 0), (226, 178, 122), (184, 128, 72)),
    "신입": ((255, 255, 255), (250, 235, 214), (232, 196, 150)),
    "경리": ((255, 120, 150), (60, 60, 66), (30, 30, 34)),
}


def available() -> bool:
    return any((config.MASCOT_DIR / f).exists() for f in POSE_FILES.values())


def _pose_path(pose: str):
    for name in (POSE_FILES.get(pose), POSE_FILES["기본"]):
        if name and (config.MASCOT_DIR / name).exists():
            return config.MASCOT_DIR / name
    pngs = sorted(config.MASCOT_DIR.glob("*.png"))
    return pngs[0] if pngs else None


def _near(c, ref, tol) -> bool:
    return abs(c[0] - ref[0]) + abs(c[1] - ref[1]) + abs(c[2] - ref[2]) <= tol


def _recolor(im: Image.Image, colors) -> Image.Image:
    hat, fur, stripe = colors
    px = list(im.getdata())
    out = []
    for r, g, b, a in px:
        if a == 0:
            out.append((r, g, b, a))
            continue
        c = (r, g, b)
        if b > 150 and b - r > 90:  # blue hat, including anti-aliased edges
            k = (r + g + b) / sum(HAT)
            out.append((min(255, int(hat[0] * k)), min(255, int(hat[1] * k)), min(255, int(hat[2] * k)), a))
        elif _near(c, FUR, 30):
            out.append((*fur, a))
        elif _near(c, STRIPE, 30):
            out.append((*stripe, a))
        else:
            out.append((r, g, b, a))
    new = Image.new("RGBA", im.size)
    new.putdata(out)
    return new


@lru_cache(maxsize=64)
def get(who: str, pose: str, height: int, flip: bool = False) -> Image.Image | None:
    """Cropped, resized RGBA image of a cast member, or None if no mascot files exist."""
    p = _pose_path(pose)
    if p is None:
        return None
    im = Image.open(p).convert("RGBA")
    im = im.crop(im.getchannel("A").getbbox())
    w = max(1, int(im.width * height / im.height))
    im = im.resize((w, height), Image.LANCZOS)
    colors = CAST.get(who, CAST["신입"]) if who != config.MASCOT_NAME else None
    if colors:
        im = _recolor(im, colors)
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    return im

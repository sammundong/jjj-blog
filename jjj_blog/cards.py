"""JJJ card design system. Every card is drawn by these functions so the look never drifts.

Canvas 1080x1350 JPEG. Warm white background, navy text, safety-yellow accent, rounded corners.
Letter spacing (tr) and line height (1.26x) are fixed in code. Titles shrink to fit the width.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import config

W, H = 1080, 1350
M = 70            # outer margin
INX = M + 64      # inner left edge of text
BG = (255, 251, 242)
NAVY = (31, 41, 51)
YEL = (255, 196, 0)
YTINT = (255, 243, 205)
GRAY = (130, 130, 130)
WHITE = (255, 255, 255)
LINE = (238, 232, 220)
SKIN = (247, 216, 182)
VEST = (255, 168, 38)
BODY = (55, 55, 55)
CAPTION = (165, 120, 0)
DOT_OFF = (226, 221, 211)
STRIKE = (175, 175, 175)

TITLE_TRACK = -1.5
BODY_TRACK = -0.5
TITLE_LINE = 1.26
BODY_LINE = 1.32

# Worker mascot position (used on the title card and the source card).
MASCOT_S = 58
MASCOT_CX = W - M - 200
MASCOT_CY = H - M - 430
MASCOT_LEFT = int(MASCOT_CX - 1.45 * MASCOT_S)


# ---------------------------------------------------------------- fonts
_REPO_FILES = {
    "bold": ["NotoSansKR-Bold.ttf"],
    "medium": ["NotoSansKR-Medium.ttf", "NotoSansKR-Regular.ttf"],
    "regular": ["NotoSansKR-Regular.ttf"],
}
_SYSTEM_FILES = {
    "bold": [
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "KR"),
        ("/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc", "KR"),
        ("C:/Windows/Fonts/malgunbd.ttf", None),
        ("/System/Library/Fonts/AppleSDGothicNeo.ttc", "Bold"),
    ],
    "medium": [
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc", "KR"),
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "KR"),
        ("/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc", "KR"),
        ("C:/Windows/Fonts/malgun.ttf", None),
        ("/System/Library/Fonts/AppleSDGothicNeo.ttc", "Medium"),
    ],
    "regular": [
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "KR"),
        ("/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc", "KR"),
        ("C:/Windows/Fonts/malgun.ttf", None),
        ("/System/Library/Fonts/AppleSDGothicNeo.ttc", "Regular"),
    ],
}


def _collection_index(path: str, want: str | None) -> int:
    for i in range(32):
        try:
            face = ImageFont.truetype(path, 20, index=i)
        except Exception:
            break
        family, style = face.getname()
        if want == "KR" and "KR" in (family or ""):
            return i
        if want not in (None, "KR") and (style or "").lower() == want.lower():
            return i
    return 0


class Fonts:
    """Finds Korean fonts once: repo fonts/ folder first, then system fonts."""

    def __init__(self) -> None:
        self.spec = {w: self._find(w) for w in ("bold", "medium", "regular")}
        self._cache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}

    @staticmethod
    def _find(weight: str) -> tuple[str, int]:
        for name in _REPO_FILES[weight]:
            p = config.FONTS_DIR / name
            if p.exists():
                return str(p), 0
        for path, want in _SYSTEM_FILES[weight]:
            if Path(path).exists():
                idx = _collection_index(path, want) if path.lower().endswith(".ttc") else 0
                return path, idx
        raise RuntimeError(
            "한글 글꼴을 찾지 못했습니다. fonts 폴더에 NotoSansKR-Bold/Medium/Regular.ttf를 넣어 주세요."
        )

    def get(self, weight: str, size: int) -> ImageFont.FreeTypeFont:
        key = (weight, size)
        if key not in self._cache:
            path, idx = self.spec[weight]
            self._cache[key] = ImageFont.truetype(path, size, index=idx)
        return self._cache[key]

    def describe(self) -> str:
        return ", ".join(f"{w}={Path(p).name}#{i}" for w, (p, i) in self.spec.items())


# ---------------------------------------------------------------- text helpers
def tlen(d: ImageDraw.ImageDraw, text: str, font, tr: float) -> float:
    if not text:
        return 0.0
    return sum(d.textlength(c, font=font) + tr for c in text) - tr


def dtext(d: ImageDraw.ImageDraw, x: float, y: float, text: str, font, fill, tr: float = 0.0) -> float:
    for c in text:
        d.text((x, y), c, font=font, fill=fill)
        x += d.textlength(c, font=font) + tr
    return x


def wrap(d: ImageDraw.ImageDraw, text: str, font, maxw: float, tr: float) -> list[str]:
    lines: list[str] = []
    for raw in text.split("\n"):
        cur = ""
        for ch in raw:
            if tlen(d, cur + ch, font, tr) <= maxw:
                cur += ch
            else:
                # avoid starting a line with a space
                lines.append(cur.rstrip())
                cur = ch.lstrip()
        lines.append(cur)
    return [ln for ln in lines if ln != ""] or [""]


def fit_title(d, F: Fonts, title: str, maxw: float, maxlines: int, tr: float):
    size = 92
    while size >= 54:
        f = F.get("bold", size)
        lines = wrap(d, title, f, maxw, tr)
        if len(lines) <= maxlines and all(tlen(d, ln, f, tr) <= maxw for ln in lines):
            return f, lines, size
        size -= 4
    f = F.get("bold", 54)
    return f, wrap(d, title, f, maxw, tr)[:maxlines], 54


def fit_line(d, F: Fonts, weight: str, text: str, start: int, minimum: int, maxw: float, tr: float = 0.0):
    size = start
    while size >= minimum:
        f = F.get(weight, size)
        if tlen(d, text, f, tr) <= maxw:
            return f, text
        size -= 2
    f = F.get(weight, minimum)
    t = text
    while t and tlen(d, t + "…", f, tr) > maxw:
        t = t[:-1]
    return f, (t + "…") if t != text else t


# ---------------------------------------------------------------- drawings
def hardhat(d, cx: float, cy: float, s: float, color=YEL, edge=NAVY) -> None:
    w = max(3, int(s * 0.12))
    d.pieslice([cx - s, cy - s * 0.75, cx + s, cy + s * 1.05], 180, 360, fill=color, outline=edge, width=w)
    d.rounded_rectangle([cx - s * 1.3, cy + s * 0.2, cx + s * 1.3, cy + s * 0.52], radius=s * 0.16, fill=color, outline=edge, width=w)
    d.line([cx, cy - s * 0.75, cx, cy + s * 0.25], fill=edge, width=w)


def worker(d, cx: float, cy: float, s: float) -> None:
    """The single JJJ worker character. Always drawn the same way."""
    lw = max(2, int(0.11 * s))
    d.rounded_rectangle([cx - 1.45 * s, cy + 0.15 * s, cx + 1.45 * s, cy + 2.35 * s], radius=0.55 * s, fill=NAVY)
    d.polygon([(cx - 1.15 * s, cy + 0.25 * s), (cx - 0.28 * s, cy + 0.25 * s), (cx - 0.5 * s, cy + 2.15 * s), (cx - 1.15 * s, cy + 2.15 * s)], fill=VEST)
    d.polygon([(cx + 1.15 * s, cy + 0.25 * s), (cx + 0.28 * s, cy + 0.25 * s), (cx + 0.5 * s, cy + 2.15 * s), (cx + 1.15 * s, cy + 2.15 * s)], fill=VEST)
    d.line([(cx - 0.95 * s, cy + 1.25 * s), (cx - 0.55 * s, cy + 1.25 * s)], fill=WHITE, width=lw)
    d.line([(cx + 0.95 * s, cy + 1.25 * s), (cx + 0.55 * s, cy + 1.25 * s)], fill=WHITE, width=lw)
    d.ellipse([cx + 1.15 * s, cy + 0.85 * s, cx + 1.95 * s, cy + 1.6 * s], fill=SKIN, outline=NAVY, width=lw)
    d.rounded_rectangle([cx + 1.42 * s, cy + 0.45 * s, cx + 1.72 * s, cy + 0.95 * s], radius=0.14 * s, fill=SKIN, outline=NAVY, width=lw)
    d.ellipse([cx - 0.9 * s, cy - 1.15 * s, cx + 0.9 * s, cy + 0.62 * s], fill=SKIN, outline=NAVY, width=lw)
    hardhat(d, cx, cy - 0.88 * s, 0.95 * s)
    d.ellipse([cx - 0.46 * s, cy - 0.2 * s, cx - 0.24 * s, cy + 0.02 * s], fill=NAVY)
    d.ellipse([cx + 0.24 * s, cy - 0.2 * s, cx + 0.46 * s, cy + 0.02 * s], fill=NAVY)
    d.arc([cx - 0.33 * s, cy - 0.12 * s, cx + 0.33 * s, cy + 0.35 * s], 20, 160, fill=NAVY, width=lw)


def _frame(d, F: Fonts, cat: str, caption: str, page: int, total: int) -> None:
    """Panel, header (hard hat + wordmark + category pill), caption strip, page dots, slogan."""
    d.rounded_rectangle([M, M, W - M, H - M], radius=54, fill=WHITE, outline=LINE, width=3)
    hy = M + 112
    hardhat(d, INX + 30, hy, 38)
    dtext(d, INX + 90, hy - 42, "직직직", F.get("bold", 62), NAVY, tr=-1)

    right = W - M - 64
    cf, cat_txt = fit_line(d, F, "bold", cat, 34, 26, 360)
    cw = d.textlength(cat_txt, font=cf)
    d.rounded_rectangle([right - cw - 56, hy - 36, right, hy + 36], radius=36, fill=YEL)
    d.text((right - cw - 28, hy - cf.size * 0.8), cat_txt, font=cf, fill=NAVY)

    cy = H - M - 236
    d.rounded_rectangle([INX - 18, cy, right, cy + 100], radius=30, fill=YTINT)
    capf, cap_txt = fit_line(d, F, "medium", caption, 42, 32, (right - 20) - (INX + 20), BODY_TRACK)
    dtext(d, INX + 20, cy + 50 - capf.size * 0.52, cap_txt, capf, CAPTION, tr=BODY_TRACK)

    fy = H - M - 98
    dx = INX
    for i in range(total):
        d.ellipse([dx, fy + 8, dx + 22, fy + 30], fill=(YEL if i == page - 1 else DOT_OFF))
        dx += 34
    slf = F.get("regular", 30)
    sw = tlen(d, config.SLOGAN, slf, -0.3)
    dtext(d, right - sw, fy, config.SLOGAN, slf, GRAY, tr=-0.3)


def _new():
    img = Image.new("RGB", (W, H), BG)
    return img, ImageDraw.Draw(img)


def _title_block(d, F: Fonts, title: str, highlight_last: bool, maxlines: int = 3) -> int:
    maxw = W - 2 * M - 128
    tf, lines, tsz = fit_title(d, F, title, maxw, maxlines, TITLE_TRACK)
    lh = int(tsz * TITLE_LINE)
    ty = M + 250
    for i, ln in enumerate(lines):
        if highlight_last and i == len(lines) - 1 and len(lines) > 1:
            lw = tlen(d, ln, tf, TITLE_TRACK)
            d.rounded_rectangle([INX - 10, ty + tsz * 0.12, INX + lw + 18, ty + tsz * 1.06], radius=18, fill=YEL)
        dtext(d, INX, ty, ln, tf, NAVY, tr=TITLE_TRACK)
        ty += lh
    return ty


def card(F: Fonts, cat: str, title: str, subs: list[str], caption: str, page: int, total: int,
         path: Path, highlight_last: bool = False, mascot: bool = False) -> Path:
    img, d = _new()
    _frame(d, F, cat, caption, page, total)
    ty = _title_block(d, F, title, highlight_last) + 28

    maxw = W - 2 * M - 128 - 40
    if mascot:
        maxw = min(maxw, MASCOT_LEFT - (INX + 42) - 24)
    sf = F.get("medium", 47)
    slh = int(47 * BODY_LINE)
    for s in subs:
        if not s:
            continue
        d.ellipse([INX, ty + 16, INX + 20, ty + 36], fill=YEL)
        for sl in wrap(d, s, sf, maxw, BODY_TRACK):
            dtext(d, INX + 42, ty, sl, sf, BODY, tr=BODY_TRACK)
            ty += slh
        ty += 16
    if mascot:
        worker(d, MASCOT_CX, MASCOT_CY, MASCOT_S)
    img.save(path, "JPEG", quality=92)
    return path


def number_card(F: Fonts, cat: str, label: str, before: str, after: str, caption: str,
                page: int, total: int, path: Path) -> Path:
    """Before -> after number card in the same design (for '30일 -> 14일' style news)."""
    img, d = _new()
    _frame(d, F, cat, caption, page, total)
    ty = _title_block(d, F, label, highlight_last=False, maxlines=2) + 36
    maxw = W - 2 * M - 128

    bf, btxt = fit_line(d, F, "bold", before, 100, 60, maxw, -1)
    bw = tlen(d, btxt, bf, -1)
    dtext(d, INX, ty, btxt, bf, STRIKE, tr=-1)
    sy = ty + int(bf.size * 0.7)
    d.line([INX - 6, sy, INX + bw + 6, sy], fill=STRIKE, width=max(6, bf.size // 14))
    ty += int(bf.size * 1.35)

    ax = INX + 40
    d.polygon([(ax - 32, ty), (ax + 32, ty), (ax, ty + 42)], fill=YEL)
    ty += 72

    af, atxt = fit_line(d, F, "bold", after, 170, 90, maxw - 30, -2)
    aw = tlen(d, atxt, af, -2)
    d.rounded_rectangle([INX - 12, ty + af.size * 0.18, INX + aw + 20, ty + af.size * 1.08], radius=24, fill=YEL)
    dtext(d, INX, ty, atxt, af, NAVY, tr=-2)
    img.save(path, "JPEG", quality=92)
    return path


def build_strip(paths: list[Path], out: Path) -> Path:
    """Stack all cards vertically into one image, for a single upload."""
    imgs = [Image.open(p) for p in paths]
    strip = Image.new("RGB", (W, H * len(imgs)), BG)
    for k, im in enumerate(imgs):
        strip.paste(im, (0, k * H))
    strip.save(out, "JPEG", quality=90)
    return out

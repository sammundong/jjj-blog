"""JJJ card design system, built around the mascot (gray cat in a blue hard hat).

Canvas 1080x1350 JPEG. Mascot blue, navy text, yellow highlight, thick black 'sticker' outlines
like the mascot drawing. Pretendard font (fonts/ folder). Words are never split across lines.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import config
from . import mascot as cast

W, H = 1080, 1350
M = 64            # outer margin
BLUE = (57, 113, 255)
BLUE_DARK = (34, 78, 200)
BLUE_TINT = (236, 242, 255)
NAVY = (23, 33, 58)
INK = (17, 17, 17)
YEL = (255, 212, 59)
WHITE = (255, 255, 255)
BG = (247, 248, 252)
GRAY = (128, 134, 150)
STRIKE = (170, 176, 190)
OUTLINE = 6

TITLE_TRACK = -2.0
BODY_TRACK = -0.6


# ---------------------------------------------------------------- fonts
_REPO_FILES = {
    "extrabold": ["Pretendard-ExtraBold.otf", "NotoSansKR-Bold.ttf"],
    "bold": ["Pretendard-Bold.otf", "NotoSansKR-Bold.ttf"],
    "semibold": ["Pretendard-SemiBold.otf", "NotoSansKR-Medium.ttf"],
    "medium": ["Pretendard-Medium.otf", "NotoSansKR-Medium.ttf", "NotoSansKR-Regular.ttf"],
    "regular": ["Pretendard-Regular.otf", "NotoSansKR-Regular.ttf"],
}
_BOLD_SYS = [
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "KR"),
    ("/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc", "KR"),
    ("C:/Windows/Fonts/malgunbd.ttf", None),
    ("/System/Library/Fonts/AppleSDGothicNeo.ttc", "Bold"),
]
_REG_SYS = [
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "KR"),
    ("/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc", "KR"),
    ("C:/Windows/Fonts/malgun.ttf", None),
    ("/System/Library/Fonts/AppleSDGothicNeo.ttc", "Regular"),
]
_SYSTEM_FILES = {"extrabold": _BOLD_SYS, "bold": _BOLD_SYS, "semibold": _BOLD_SYS,
                 "medium": _REG_SYS, "regular": _REG_SYS}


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

    WEIGHTS = ("extrabold", "bold", "semibold", "medium", "regular")

    def __init__(self) -> None:
        self.spec = {w: self._find(w) for w in self.WEIGHTS}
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
        raise RuntimeError("한글 글꼴을 찾지 못했습니다. fonts 폴더에 Pretendard 글꼴을 넣어 주세요.")

    def get(self, weight: str, size: int) -> ImageFont.FreeTypeFont:
        key = (weight, size)
        if key not in self._cache:
            path, idx = self.spec[weight]
            self._cache[key] = ImageFont.truetype(path, size, index=idx)
        return self._cache[key]

    def describe(self) -> str:
        return ", ".join(f"{w}={Path(p).name}" for w, (p, i) in self.spec.items() if w in ("extrabold", "bold", "regular"))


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


def _char_wrap(d, text: str, font, maxw: float, tr: float) -> list[str]:
    lines, cur = [], ""
    for ch in text:
        if tlen(d, cur + ch, font, tr) <= maxw:
            cur += ch
        else:
            lines.append(cur)
            cur = ch
    return lines + [cur]


def wrap(d: ImageDraw.ImageDraw, text: str, font, maxw: float, tr: float) -> list[str]:
    """Wrap at spaces so Korean words stay whole; split letters only for a word wider than the line."""
    out: list[str] = []
    for raw in text.split("\n"):
        cur = ""
        for w in raw.split(" "):
            cand = (cur + " " + w).strip()
            if tlen(d, cand, font, tr) <= maxw:
                cur = cand
                continue
            if cur:
                out.append(cur)
            if tlen(d, w, font, tr) <= maxw:
                cur = w
            else:
                parts = _char_wrap(d, w, font, maxw, tr)
                out += parts[:-1]
                cur = parts[-1]
        out.append(cur)
    return [x for x in out if x] or [""]


def fit_title(d, F: Fonts, title: str, maxw: float, maxlines: int, tr: float, start: int = 100, minimum: int = 60):
    size = start
    while size >= minimum:
        f = F.get("extrabold", size)
        lines = wrap(d, title, f, maxw, tr)
        if len(lines) <= maxlines:
            return f, lines, size
        size -= 4
    f = F.get("extrabold", minimum)
    return f, wrap(d, title, f, maxw, tr)[:maxlines], minimum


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
def hardhat(d, cx: float, cy: float, s: float, color=BLUE, edge=INK) -> None:
    w = max(3, int(s * 0.14))
    d.pieslice([cx - s, cy - s * 0.8, cx + s, cy + s * 1.0], 180, 360, fill=color, outline=edge, width=w)
    d.rounded_rectangle([cx - s * 1.25, cy + s * 0.1, cx + s * 1.25, cy + s * 0.42], radius=s * 0.14, fill=color, outline=edge, width=w)
    d.line([cx - s * 0.22, cy - s * 0.78, cx - s * 0.22, cy + s * 0.1], fill=edge, width=w)
    d.line([cx + s * 0.22, cy - s * 0.78, cx + s * 0.22, cy + s * 0.1], fill=edge, width=w)


def logo(d, F: Fonts, x: int, y: int, on_blue: bool) -> None:
    hardhat(d, x + 30, y + 30, 28, color=(WHITE if on_blue else BLUE))
    dtext(d, x + 76, y - 6, "직직직", F.get("extrabold", 50), WHITE if on_blue else NAVY, tr=-1)


def pill(d, F: Fonts, right: int, y: int, text: str, fill, color, outline=None) -> None:
    f, t = fit_line(d, F, "bold", text, 32, 24, 380)
    w = d.textlength(t, font=f)
    d.rounded_rectangle([right - w - 56, y, right, y + 64], radius=32, fill=fill, outline=outline, width=4 if outline else 0)
    d.text((right - w - 28, y + 32), t, font=f, fill=color, anchor="lm")


def paste_mascot(img: Image.Image, pose: str, height: int, right: int, bottom: int) -> int:
    """Paste the mascot so its bottom-right corner sits at (right, bottom). Returns its left edge."""
    m = cast.get(config.MASCOT_NAME, pose, height)
    if m is None:
        return right
    img.paste(m, (right - m.width, bottom - m.height), m)
    return right - m.width


def _dots(d, F: Fonts, page: int, total: int, x: int, y: int, on_blue: bool) -> None:
    for i in range(total):
        on = i == page - 1
        col = (WHITE if on else (120, 155, 255)) if on_blue else (BLUE if on else (205, 212, 228))
        w = 44 if on else 16
        d.rounded_rectangle([x, y, x + w, y + 16], radius=8, fill=col)
        x += w + 10


def _new(color=BG):
    img = Image.new("RGB", (W, H), color)
    return img, ImageDraw.Draw(img)


# ---------------------------------------------------------------- cards
def _cover(F: Fonts, cat: str, title: str, caption: str, page: int, total: int, path: Path) -> Path:
    img, d = _new(BLUE)
    for k in range(6):  # soft rings behind the mascot
        r = 760 - k * 110
        d.ellipse([W - r // 2 - 40, H - r // 2 - 120, W + r // 2 - 40, H + r // 2 - 120], outline=(74, 127, 255), width=3)
    logo(d, F, M, M + 6, on_blue=True)
    pill(d, F, W - M, M + 4, cat, WHITE, BLUE_DARK)

    maxw = W - 2 * M - 20
    f, lines, size = fit_title(d, F, title, maxw, 3, TITLE_TRACK, start=112, minimum=72)
    y = M + 210
    for i, ln in enumerate(lines):
        last = i == len(lines) - 1 and len(lines) > 1
        if last:
            lw = tlen(d, ln, f, TITLE_TRACK)
            d.rounded_rectangle([M - 14, y + size * 0.1, M + lw + 18, y + size * 1.14], radius=14, fill=YEL, outline=INK, width=OUTLINE)
        dtext(d, M, y, ln, f, NAVY if last else WHITE, tr=TITLE_TRACK)
        y += int(size * 1.3)

    paste_mascot(img, "기본", 600, W - 30, H - 30)
    if caption:
        cf, ct = fit_line(d, F, "bold", caption, 40, 30, 520, BODY_TRACK)
        cw = tlen(d, ct, cf, BODY_TRACK)
        d.rounded_rectangle([M, H - M - 190, M + cw + 56, H - M - 110], radius=40, fill=WHITE, outline=INK, width=OUTLINE - 1)
        dtext(d, M + 28, H - M - 150 - cf.size * 0.6, ct, cf, NAVY, tr=BODY_TRACK)
    _dots(d, F, page, total, M, H - M - 40, on_blue=True)
    img.save(path, "JPEG", quality=92)
    return path


def _content_frame(d, F: Fonts, cat: str) -> None:
    d.rectangle([0, 0, W, 170], fill=BLUE)
    logo(d, F, M, 58, on_blue=True)
    pill(d, F, W - M, 54, cat, WHITE, BLUE_DARK)


def _content_title(d, F: Fonts, title: str, y: int, maxw: int) -> int:
    f, lines, size = fit_title(d, F, title, maxw, 2, TITLE_TRACK, start=84, minimum=58)
    for ln in lines:
        lw = tlen(d, ln, f, TITLE_TRACK)
        d.rectangle([M - 4, y + size * 0.72, M + lw + 6, y + size * 1.06], fill=YEL)
        dtext(d, M, y, ln, f, NAVY, tr=TITLE_TRACK)
        y += int(size * 1.28)
    return y


def _fill_mascot(img, y_end: int) -> None:
    """Mascot in the free space at the bottom right, never over the content above it."""
    if not cast.available():
        return
    bottom = H - M - 96
    h = min(400, bottom - (y_end + 16))
    if h >= 180:
        paste_mascot(img, "휴대폰", h, W - 30, bottom)


def _caption(d, F: Fonts, caption: str, page: int, total: int) -> None:
    y = H - M - 70
    _dots(d, F, page, total, M, y + 26, on_blue=False)
    if caption:
        cf, ct = fit_line(d, F, "semibold", caption, 34, 26, 560, BODY_TRACK)
        cw = tlen(d, ct, cf, BODY_TRACK)
        d.rounded_rectangle([W - M - cw - 52, y, W - M, y + 68], radius=34, fill=NAVY)
        dtext(d, W - M - cw - 26, y + 34 - cf.size * 0.62, ct, cf, WHITE, tr=BODY_TRACK)


def card(F: Fonts, cat: str, title: str, subs: list[str], caption: str, page: int, total: int,
         path: Path, highlight_last: bool = False, mascot: bool = False) -> Path:
    if page == 1:
        return _cover(F, cat, title, caption, page, total, path)
    img, d = _new()
    _content_frame(d, F, cat)
    y = _content_title(d, F, title, 240, W - 2 * M) + 34

    box_right = W - M
    tf = F.get("bold", 50)
    lh = 66
    for i, s in enumerate([x for x in subs if x], 1):
        maxw = (box_right - M) - 170
        lines = wrap(d, s, tf, maxw, BODY_TRACK)[:3]
        bh = max(136, 56 + lh * len(lines))
        d.rounded_rectangle([M, y, box_right, y + bh], radius=30, fill=WHITE, outline=INK, width=OUTLINE - 1)
        cx, cy = M + 66, y + bh / 2
        d.ellipse([cx - 34, cy - 34, cx + 34, cy + 34], fill=BLUE, outline=INK, width=4)
        d.text((cx, cy), str(i), font=F.get("extrabold", 40), fill=WHITE, anchor="mm")
        ty = y + (bh - lh * len(lines)) / 2 + 2
        for ln in lines:
            dtext(d, M + 128, ty, ln, tf, NAVY, tr=BODY_TRACK)
            ty += lh
        y += bh + 24
    _fill_mascot(img, y)
    _caption(d, F, caption, page, total)
    img.save(path, "JPEG", quality=92)
    return path


def number_card(F: Fonts, cat: str, label: str, before: str, after: str, caption: str,
                page: int, total: int, path: Path) -> Path:
    """Before -> after number card ('30일 -> 14일' style news)."""
    img, d = _new()
    _content_frame(d, F, cat)
    y = _content_title(d, F, label, 240, W - 2 * M) + 50
    maxw = W - 2 * M - 60

    d.rounded_rectangle([M, y, W - M, y + 600], radius=40, fill=WHITE, outline=INK, width=OUTLINE)
    d.text((M + 48, y + 40), "이전", font=F.get("bold", 34), fill=GRAY)
    bf, btxt = fit_line(d, F, "extrabold", before, 96, 56, maxw - 60, -1)
    bw = tlen(d, btxt, bf, -1)
    dtext(d, M + 48, y + 90, btxt, bf, STRIKE, tr=-1)
    sy = y + 90 + int(bf.size * 0.62)
    d.line([M + 40, sy, M + 56 + bw, sy], fill=STRIKE, width=max(6, bf.size // 12))

    ay = y + 120 + int(bf.size * 1.2)
    d.polygon([(M + 70, ay), (M + 130, ay), (M + 100, ay + 40)], fill=BLUE)
    d.text((M + 48, ay + 64), "이후", font=F.get("bold", 34), fill=BLUE)
    af, atxt = fit_line(d, F, "extrabold", after, 150, 80, maxw - 60, -2)
    aw = tlen(d, atxt, af, -2)
    ty = ay + 110
    d.rounded_rectangle([M + 36, ty + af.size * 0.16, M + 64 + aw, ty + af.size * 1.12], radius=20, fill=YEL)
    dtext(d, M + 48, ty, atxt, af, NAVY, tr=-2)
    _fill_mascot(img, y + 600)
    _caption(d, F, caption, page, total)
    img.save(path, "JPEG", quality=92)
    return path


def build_strip(paths: list[Path], out: Path) -> Path:
    """Stack all images vertically into one, for a single upload."""
    imgs = [Image.open(p) for p in paths]
    strip = Image.new("RGB", (max(im.width for im in imgs), sum(im.height for im in imgs)), WHITE)
    y = 0
    for im in imgs:
        strip.paste(im, (0, y))
        y += im.height
    strip.save(out, "JPEG", quality=88)
    return out

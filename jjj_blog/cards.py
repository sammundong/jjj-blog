"""JJJ card design system, built around the mascot (gray cat in a blue hard hat).

Canvas 1080x810 (4:3) JPEG for the blog body, Pretendard font, words never split across lines.
The cards sit between paragraphs of a Naver blog post, so they are landscape and about half the
height of a phone screen instead of filling it.
Rules from the design review (card-news designer, webtoon artist, mobile-UX reviewer):
- Text >= 30px everywhere (about 11px on a phone); body 34px+; key numbers and dates 56px+.
- Text contrast >= 4.5:1. Brand BLUE is for fills only; text uses BLUE_TEXT, NAVY or WHITE on BLUE_BG.
- Only NAVY text on YEL. Content boxes use thin 3px outlines; the 6px outline is for the cover title only.
- No page counter: each card stands alone next to its paragraph. Content grows to fill the card
  before the mascot is placed.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import config
from . import mascot as cast

W, H = 1080, 810
M = 56  # outer margin
BLUE = (57, 113, 255)  # mascot hat blue: fills and accents only
BLUE_BG = (47, 99, 232)  # cover and header background (white text 4.8:1)
BLUE_TEXT = (37, 88, 230)  # blue text on white/tint (5.8:1)
BLUE_DARK = (34, 78, 200)
BLUE_TINT = (236, 242, 255)
NAVY = (23, 33, 58)
INK = (17, 17, 17)
YEL = (255, 212, 59)
WHITE = (255, 255, 255)
BG = (247, 248, 252)
GRAY = (92, 99, 117)  # secondary text (5.7:1)
LINE = (148, 156, 176)  # box outlines (2.6:1 on BG, visible outdoors)
LABEL_BG = (238, 241, 247)
STRIKE = (150, 156, 170)
OUTLINE = 6  # cover title block and mascot-scale elements
BOX = 3  # content boxes

TITLE_TRACK = -2.0
BODY_TRACK = -0.6
HEADER_H = 92
CAPTION_H = 60
CAPTION_Y = H - 36 - CAPTION_H  # top of the caption bar
LIMIT = CAPTION_Y - 22  # content must end above this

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
    for raw in str(text).split("\n"):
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


def logo(d, F: Fonts, x: int, y: int, on_blue: bool, size: int = 46) -> None:
    hardhat(d, x + 26, y + size * 0.62, size * 0.55, color=(WHITE if on_blue else BLUE))
    dtext(d, x + 66, y, "직직직", F.get("extrabold", size), WHITE if on_blue else NAVY, tr=-1)


def pill(d, F: Fonts, right: int, y: int, text: str, fill, color, h: int = 60) -> None:
    f, t = fit_line(d, F, "bold", text, 34, 30, 420)
    w = d.textlength(t, font=f)
    d.rounded_rectangle([right - w - 52, y, right, y + h], radius=h // 2, fill=fill)
    d.text((right - w - 26, y + h / 2), t, font=f, fill=color, anchor="lm")


def paste_mascot(img: Image.Image, pose: str, height: int, right: int, bottom: int) -> int:
    """Paste the mascot so its bottom-right corner sits at (right, bottom). Returns its left edge."""
    m = cast.get(config.MASCOT_NAME, pose, height)
    if m is None:
        return right
    img.paste(m, (right - m.width, bottom - m.height), m)
    return right - m.width


def _new(color=BG):
    img = Image.new("RGB", (W, H), color)
    return img, ImageDraw.Draw(img)


# ---------------------------------------------------------------- shared frame for content cards
def content_frame(d, F: Fonts, cat: str) -> None:
    d.rectangle([0, 0, W, HEADER_H], fill=BLUE_BG)
    logo(d, F, M, 24, on_blue=True, size=40)
    pill(d, F, W - M, 16, cat, WHITE, NAVY)


def content_title(d, F: Fonts, title: str, sub: str = "", y: int = HEADER_H + 40) -> int:
    """Title (one line, two if it must) with a yellow marker under each line, then an optional gray subtitle."""
    one = " ".join(str(title).split())
    f, lines, size = fit_title(d, F, one, W - 2 * M, 1, TITLE_TRACK, start=64, minimum=50)
    if tlen(d, lines[0], f, TITLE_TRACK) > W - 2 * M:
        f, lines, size = fit_title(d, F, title, W - 2 * M, 2, TITLE_TRACK, start=58, minimum=46)
    for ln in lines:
        lw = tlen(d, ln, f, TITLE_TRACK)
        d.rectangle([M - 4, y + size * 0.74, M + lw + 6, y + size * 1.06], fill=YEL)
        dtext(d, M, y, ln, f, NAVY, tr=TITLE_TRACK)
        y += int(size * 1.22)
    if sub:
        sf, st = fit_line(d, F, "semibold", " ".join(str(sub).split()), 32, 30, W - 2 * M, BODY_TRACK)
        dtext(d, M, y + 6, st, sf, GRAY, tr=BODY_TRACK)
        y += 46
    return y + 30


POSES = ("휴대폰", "기본", "앉음")


def fill_mascot(img, y_end: int, page: int) -> bool:
    """Mascot (190~260px) in the bottom-right free space, never over content. Rotates poses by page."""
    space = CAPTION_Y - 10 - y_end - 12
    if not cast.available() or space < 190:
        return False
    paste_mascot(img, POSES[page % len(POSES)], min(260, space), W - 32, CAPTION_Y - 10)
    return True


def caption_bar(d, F: Fonts, caption: str, page: int, total: int) -> None:
    """Small brand mark on the left, caption pill on the right. No page counter: cards sit between paragraphs."""
    y = CAPTION_Y
    bf = F.get("bold", 28)
    dtext(d, M, y + CAPTION_H / 2 - 28 * 0.62, "직직직 · 3jik.com", bf, GRAY, tr=BODY_TRACK)
    if caption:
        cf, ct = fit_line(d, F, "bold", caption, 34, 30, W - 2 * M - 300, BODY_TRACK)
        cw = tlen(d, ct, cf, BODY_TRACK)
        d.rounded_rectangle([W - M - cw - 52, y, W - M, y + CAPTION_H], radius=CAPTION_H // 2, fill=NAVY)
        dtext(d, W - M - cw - 26, y + CAPTION_H / 2 - cf.size * 0.62, ct, cf, WHITE, tr=BODY_TRACK)


# ---------------------------------------------------------------- cover
def cover(F: Fonts, cat: str, title: str, caption: str, page: int, total: int, path: Path, kicker: str = "") -> Path:
    img, d = _new(BLUE_BG)
    # light rays behind the mascot
    import math
    cx, cy = W - 220, H - 280
    for k in range(12):
        a1, a2 = math.radians(k * 30), math.radians(k * 30 + 12)
        d.polygon([(cx, cy), (cx + 1400 * math.cos(a1), cy + 1400 * math.sin(a1)),
                   (cx + 1400 * math.cos(a2), cy + 1400 * math.sin(a2))], fill=(40, 90, 225))
    logo(d, F, M, 40, on_blue=True, size=44)
    pill(d, F, W - M, 34, cat, WHITE, NAVY)
    tw = W - 2 * M - 370  # the mascot owns the right side
    y = 150
    if kicker:
        kf = F.get("bold", 34)
        dtext(d, M, y, kicker, kf, WHITE, tr=BODY_TRACK)
        y += 60
    f, lines, size = fit_title(d, F, title, tw, 3, TITLE_TRACK, start=100, minimum=64)
    for i, ln in enumerate(lines):
        last = i == len(lines) - 1 and len(lines) > 1
        if last:
            lw = tlen(d, ln, f, TITLE_TRACK)
            d.rounded_rectangle([M - 14, y + size * 0.08, M + lw + 18, y + size * 1.16], radius=14, fill=YEL, outline=INK, width=OUTLINE)
        dtext(d, M, y, ln, f, NAVY if last else WHITE, tr=TITLE_TRACK)
        y += int(size * 1.28)
    if caption:
        sf = F.get("semibold", 36)
        y += 24
        for ln in wrap(d, caption, sf, tw, BODY_TRACK)[:2]:
            dtext(d, M, y, ln, sf, WHITE, tr=BODY_TRACK)
            y += 48
    paste_mascot(img, "기본", 500, W + 10, H + 10)
    img.save(path, "JPEG", quality=92)
    return path


# ---------------------------------------------------------------- list card (points) and source card
def boxes(d, F: Fonts, y0: int, items: list, icon: str, limit: int = LIMIT) -> int:
    """Numbered or checkbox rows. Items are strings or {"text", "sub"}. Picks the largest size that fits."""
    norm = [(it.get("text", ""), it.get("sub", "")) if isinstance(it, dict) else (str(it), "") for it in items]
    gap = 14
    textw = W - 2 * M - 140
    for size in (46, 42, 40, 38, 36, 34, 32):
        tf, sf = F.get("bold", size), F.get("medium", max(28, size - 8))
        lh, slh = int(size * 1.28), int(max(28, size - 8) * 1.3)
        y = y0
        layout = []
        for text, sub in norm:
            lines = wrap(d, text, tf, textw, BODY_TRACK)[:3]
            slines = wrap(d, sub, sf, textw, BODY_TRACK)[:2] if sub else []
            bh = max(int(size * 2.0), 30 + lh * len(lines) + slh * len(slines))
            layout.append((lines, slines, y, bh))
            y += bh + gap
        if y - gap <= limit or size == 32:
            break
    slack = limit - (y - gap)
    if 0 < slack < 300 and len(layout) > 1:  # no room for the mascot: spread rows to fill the card
        extra = min(40, slack // (len(layout) - 1))
        layout = [(a, b, by + k * extra, bh) for k, (a, b, by, bh) in enumerate(layout)]
    elif 0 < slack < 300 and layout:
        a, b, by, bh = layout[0]
        layout = [(a, b, by + slack // 3, bh)]
    for i, (lines, slines, by, bh) in enumerate(layout, 1):
        d.rounded_rectangle([M, by, W - M, by + bh], radius=22, fill=WHITE, outline=LINE, width=BOX)
        cx, cy = M + 54, by + bh / 2
        if icon == "check":
            d.rounded_rectangle([cx - 25, cy - 25, cx + 25, cy + 25], radius=8, fill=BLUE_TEXT)
            d.line([(cx - 12, cy + 1), (cx - 3, cy + 10), (cx + 13, cy - 10)], fill=WHITE, width=7, joint="curve")
        else:
            d.ellipse([cx - 27, cy - 27, cx + 27, cy + 27], fill=BLUE)
            d.text((cx, cy), str(i), font=F.get("extrabold", 32), fill=WHITE, anchor="mm")
        ty = by + (bh - lh * len(lines) - slh * len(slines)) / 2
        for ln in lines:
            dtext(d, M + 104, ty, ln, tf, NAVY, tr=BODY_TRACK)
            ty += lh
        for ln in slines:
            dtext(d, M + 104, ty + 2, ln, sf, GRAY, tr=BODY_TRACK)
            ty += slh
    return layout[-1][2] + layout[-1][3] if layout else y0


def card(F: Fonts, cat: str, title: str, subs: list, caption: str, page: int, total: int,
         path: Path, highlight_last: bool = False, mascot: bool = False, kicker: str = "") -> Path:
    if page == 1:
        return cover(F, cat, title, caption, page, total, path, kicker)
    img, d = _new()
    content_frame(d, F, cat)
    y = content_title(d, F, title)
    end = boxes(d, F, y, [s for s in subs if s][:5], "num", limit=LIMIT - (260 if mascot else 0))
    fill_mascot(img, end, page)
    caption_bar(d, F, caption, page, total)
    img.save(path, "JPEG", quality=92)
    return path


def source_card(F: Fonts, items: list[str], page: int, total: int, path: Path) -> Path:
    """Closing card: sources as short lines, then a blue call-to-action block."""
    img, d = _new()
    content_frame(d, F, "출처·안내")
    y = content_title(d, F, "자세한 내용은 원문에서", "숫자와 날짜는 모두 공공기관 원문에서 확인했어요")
    cta_h = 170
    cta_top = CAPTION_Y - 22 - cta_h
    for it in [s for s in items if s][:3]:
        if y + 48 > cta_top - 20:
            break
        f, t = fit_line(d, F, "semibold", str(it), 34, 28, W - 2 * M - 40, BODY_TRACK)
        d.ellipse([M + 4, y + 16, M + 18, y + 30], fill=BLUE)
        dtext(d, M + 34, y, t, f, NAVY, tr=BODY_TRACK)
        y += 54
    d.rounded_rectangle([M, cta_top, W - M, cta_top + cta_h], radius=30, fill=BLUE_BG)
    paste_mascot(img, "휴대폰", 230, W - M - 10, cta_top + cta_h)
    dtext(d, M + 40, cta_top + 34, "네이버에서 '직직직' 검색", F.get("extrabold", 46), WHITE, tr=-1)
    x = dtext(d, M + 40, cta_top + 104, "건설 구인구직 공고 무료 등록 · ", F.get("semibold", 34), (220, 230, 255), tr=BODY_TRACK)
    dtext(d, x, cta_top + 104, "3jik.com", F.get("bold", 34), YEL, tr=BODY_TRACK)
    caption_bar(d, F, "이웃추가하면 월·수·금 소식", page, total)
    img.save(path, "JPEG", quality=92)
    return path


def number_card(F: Fonts, cat: str, label: str, before: str, after: str, caption: str,
                page: int, total: int, path: Path) -> Path:
    """Before -> after side by side, with the words 이전/이후 so meaning never relies on color alone."""
    img, d = _new()
    content_frame(d, F, cat)
    y = content_title(d, F, label)
    half = (W - 2 * M) // 2
    bf, btxt = fit_line(d, F, "bold", before, 84, 44, half - 100, -1)
    af, atxt = fit_line(d, F, "extrabold", after, 120, 56, half - 80, -2)
    bh = min(LIMIT - y, 112 + int(af.size * 1.3) + 40)
    if 0 < LIMIT - y - bh < 190:  # too little room for the mascot: center the box instead of leaving a gap
        y += (LIMIT - y - bh) // 2
    rx = M + half
    d.rounded_rectangle([M, y, W - M, y + bh], radius=30, fill=WHITE, outline=LINE, width=BOX)
    d.rounded_rectangle([rx, y, W - M, y + bh], radius=30, fill=BLUE_TINT)
    d.rectangle([rx, y, rx + 30, y + bh], fill=BLUE_TINT)
    d.rounded_rectangle([M, y, W - M, y + bh], radius=30, outline=LINE, width=BOX)
    lab = F.get("bold", 32)
    # left: before
    d.rounded_rectangle([M + 36, y + 32, M + 136, y + 82], radius=25, fill=LABEL_BG)
    d.text((M + 86, y + 57), "이전", font=lab, fill=GRAY, anchor="mm")
    vy = y + 112 + (af.size * 1.3 - bf.size * 1.2) / 2
    bw = tlen(d, btxt, bf, -1)
    dtext(d, M + 40, vy, btxt, bf, STRIKE, tr=-1)
    sy = vy + int(bf.size * 0.64)
    d.line([M + 32, sy, M + 48 + bw, sy], fill=STRIKE, width=max(5, bf.size // 12))
    # arrow on the seam
    mid = y + 112 + af.size * 0.65
    d.ellipse([rx - 30, mid - 30, rx + 30, mid + 30], fill=BLUE_TEXT)
    d.polygon([(rx - 10, mid - 16), (rx - 10, mid + 16), (rx + 16, mid)], fill=WHITE)
    # right: after
    d.rounded_rectangle([rx + 50, y + 32, rx + 150, y + 82], radius=25, fill=BLUE)
    d.text((rx + 100, y + 57), "이후", font=lab, fill=WHITE, anchor="mm")
    aw = tlen(d, atxt, af, -2)
    ty = y + 104
    d.rectangle([rx + 46, ty + af.size * 0.98, rx + 62 + aw, ty + af.size * 1.1], fill=YEL)
    dtext(d, rx + 54, ty, atxt, af, BLUE_TEXT, tr=-2)
    fill_mascot(img, y + bh, page)
    caption_bar(d, F, caption, page, total)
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

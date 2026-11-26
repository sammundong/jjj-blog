"""Webtoon panels ('직직툰'). Same colors and fonts as the cards.

Each panel is 1080x1080. The mascot comes from assets/mascot/*.png when present
(default.png, surprised.png, explain.png, thumbsup.png); otherwise a drawn worker stands in.
Other cast members (반장, 신입) are always drawn in code so they look the same every time.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from . import cards, config
from .cards import BG, NAVY, YEL, YTINT, WHITE, LINE, SKIN, CAPTION, Fonts, dtext, tlen, wrap

PW, PH = 1080, 1080
PAD = 40
SKY = (236, 244, 250)
GROUND = (232, 224, 210)
SCAFF = (205, 212, 220)
MOOD_FILES = {"기본": "default", "놀람": "surprised", "설명": "explain", "엄지": "thumbsup"}
CAST_COLORS = {  # hat, vest
    "반장": ((225, 75, 60), (255, 168, 38)),
    "신입": ((250, 250, 250), (90, 180, 120)),
    "경리": ((120, 170, 230), (120, 170, 230)),
}
FEET_Y = PH - PAD - 70
SLOT_X = {"left": 290, "right": PW - 290, "center": PW // 2}


def wordwrap(d, text: str, font, maxw: float, tr: float) -> list[str]:
    """Wrap at spaces so Korean words are not split; fall back to letters for a too-long word."""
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
                parts = wrap(d, w, font, maxw, tr)
                out += parts[:-1]
                cur = parts[-1]
        out.append(cur)
    return [x for x in out if x] or [""]


# ---------------------------------------------------------------- characters
def _mascot_image(mood: str) -> Image.Image | None:
    d = config.MASCOT_DIR
    for name in (MOOD_FILES.get(mood, "default"), "default"):
        p = d / f"{name}.png"
        if p.exists():
            return Image.open(p).convert("RGBA")
    pngs = sorted(d.glob("*.png")) if d.exists() else []
    return Image.open(pngs[0]).convert("RGBA") if pngs else None


def _person(d, cx: float, cy: float, s: float, hat, vest) -> None:
    """Drawn worker (same shape as cards.worker) with cast colors."""
    lw = max(2, int(0.11 * s))
    d.rounded_rectangle([cx - 1.45 * s, cy + 0.15 * s, cx + 1.45 * s, cy + 2.35 * s], radius=0.55 * s, fill=NAVY)
    d.polygon([(cx - 1.15 * s, cy + 0.25 * s), (cx - 0.28 * s, cy + 0.25 * s), (cx - 0.5 * s, cy + 2.15 * s), (cx - 1.15 * s, cy + 2.15 * s)], fill=vest)
    d.polygon([(cx + 1.15 * s, cy + 0.25 * s), (cx + 0.28 * s, cy + 0.25 * s), (cx + 0.5 * s, cy + 2.15 * s), (cx + 1.15 * s, cy + 2.15 * s)], fill=vest)
    d.line([(cx - 0.95 * s, cy + 1.25 * s), (cx - 0.55 * s, cy + 1.25 * s)], fill=WHITE, width=lw)
    d.line([(cx + 0.95 * s, cy + 1.25 * s), (cx + 0.55 * s, cy + 1.25 * s)], fill=WHITE, width=lw)
    d.ellipse([cx - 0.9 * s, cy - 1.15 * s, cx + 0.9 * s, cy + 0.62 * s], fill=SKIN, outline=NAVY, width=lw)
    cards.hardhat(d, cx, cy - 0.88 * s, 0.95 * s, color=hat)
    d.ellipse([cx - 0.46 * s, cy - 0.2 * s, cx - 0.24 * s, cy + 0.02 * s], fill=NAVY)
    d.ellipse([cx + 0.24 * s, cy - 0.2 * s, cx + 0.46 * s, cy + 0.02 * s], fill=NAVY)
    d.arc([cx - 0.33 * s, cy - 0.12 * s, cx + 0.33 * s, cy + 0.35 * s], 20, 160, fill=NAVY, width=lw)


def _draw_character(img: Image.Image, d, who: str, mood: str, slot: str, flip: bool) -> tuple[int, int]:
    """Draw one character standing on the ground. Returns the (x, y) point a speech tail should aim at."""
    cx = SLOT_X[slot]
    if who == config.MASCOT_NAME:
        m = _mascot_image(mood)
        if m is not None:
            h = 470
            w = int(m.width * h / m.height)
            if w > 440:
                w, h = 440, int(m.height * 440 / m.width)
            m = m.resize((w, h), Image.LANCZOS)
            if flip:
                m = m.transpose(Image.FLIP_LEFT_RIGHT)
            img.paste(m, (int(cx - w / 2), FEET_Y - h), m)
            return cx, FEET_Y - h + 10
        hat, vest = YEL, (255, 168, 38)
    else:
        hat, vest = CAST_COLORS.get(who, CAST_COLORS["신입"])
    s = 118
    cy = FEET_Y - 2.35 * s
    _person(d, cx, cy, s, hat, vest)
    return cx, int(cy - 1.2 * s)


def _name_tag(d, F: Fonts, who: str, x: int) -> None:
    f = F.get("bold", 30)
    w = d.textlength(who, font=f)
    d.rounded_rectangle([x - w / 2 - 16, FEET_Y - 4, x + w / 2 + 16, FEET_Y + 40], radius=20, fill=NAVY)
    d.text((x - w / 2, FEET_Y + 1), who, font=f, fill=WHITE)


# ---------------------------------------------------------------- panel parts
def _backdrop(d) -> None:
    d.rectangle([PAD, PAD, PW - PAD, PH - PAD], fill=SKY)
    gy = FEET_Y - 40
    # scaffolding in the back, always the same
    for x in range(PAD + 60, PW - PAD, 150):
        d.line([x, PAD + 260, x, gy], fill=SCAFF, width=8)
    for y in range(PAD + 300, gy, 130):
        d.line([PAD, y, PW - PAD, y], fill=SCAFF, width=8)
    d.rectangle([PAD, gy, PW - PAD, PH - PAD], fill=GROUND)


def _narration(d, F: Fonts, text: str) -> int:
    if not text:
        return PAD + 30
    f = F.get("medium", 38)
    lines = wordwrap(d, text, f, PW - 2 * PAD - 120, -0.5)[:2]
    h = 30 + len(lines) * 52
    d.rounded_rectangle([PAD + 30, PAD + 30, PW - PAD - 30, PAD + 30 + h], radius=18, fill=YTINT, outline=YEL, width=4)
    y = PAD + 44
    for ln in lines:
        dtext(d, PAD + 60, y, ln, f, CAPTION, tr=-0.5)
        y += 52
    return PAD + 30 + h + 24


def _bubble(d, F: Fonts, text: str, top: int, side: str, target: tuple[int, int]) -> int:
    f = F.get("bold", 44)
    maxw = 560
    lines = wordwrap(d, text, f, maxw, -1)[:4]
    tw = max(tlen(d, ln, f, -1) for ln in lines)
    bw, bh = int(tw + 72), int(len(lines) * 60 + 44)
    x0 = PAD + 40 if side == "left" else (PW - PAD - 40 - bw if side == "right" else (PW - bw) // 2)
    box = [x0, top, x0 + bw, top + bh]
    # tail toward the speaker's head
    tx, ty = target
    bx = min(max(tx, x0 + 60), x0 + bw - 60)
    tail_end_y = min(ty - 10, top + bh + 90)
    d.polygon([(bx - 26, top + bh - 4), (bx + 26, top + bh - 4), (tx * 0.35 + bx * 0.65, tail_end_y)], fill=WHITE, outline=NAVY, width=5)
    d.rounded_rectangle(box, radius=36, fill=WHITE, outline=NAVY, width=5)
    d.rectangle([bx - 20, top + bh - 8, bx + 20, top + bh + 2], fill=WHITE)  # hide outline where tail joins
    y = top + 22
    for ln in lines:
        lw = tlen(d, ln, f, -1)
        dtext(d, x0 + (bw - lw) / 2, y, ln, f, NAVY, tr=-1)
        y += 60
    return top + bh + 34


def _frame(img: Image.Image) -> None:
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([PAD, PAD, PW - PAD, PH - PAD], radius=28, outline=NAVY, width=6)


# ---------------------------------------------------------------- public
def title_panel(F: Fonts, series: str, title: str, subtitle: str, path: Path) -> Path:
    img = Image.new("RGB", (PW, PH), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([PAD, PAD, PW - PAD, PH - PAD], fill=WHITE)
    cards.hardhat(d, PAD + 100, PAD + 120, 40)
    dtext(d, PAD + 160, PAD + 78, series, F.get("bold", 58), NAVY, tr=-1)
    f, lines, size = cards.fit_title(d, F, title, PW - 2 * PAD - 120, 3, -1.5)
    y = PAD + 260
    for i, ln in enumerate(lines):
        if i == len(lines) - 1 and len(lines) > 1:
            lw = tlen(d, ln, f, -1.5)
            d.rounded_rectangle([PAD + 50, y + size * 0.12, PAD + 78 + lw, y + size * 1.06], radius=18, fill=YEL)
        dtext(d, PAD + 60, y, ln, f, NAVY, tr=-1.5)
        y += int(size * 1.26)
    if subtitle:
        sf = F.get("medium", 40)
        for ln in wordwrap(d, subtitle, sf, 560, -0.5)[:3]:
            dtext(d, PAD + 60, y + 20, ln, sf, CAPTION, tr=-0.5)
            y += 56
    _draw_character(img, d, config.MASCOT_NAME, "엄지", "right", False)
    _frame(img)
    img.save(path, "JPEG", quality=92)
    return path


def build_strip(paths: list[Path], out: Path) -> Path:
    imgs = [Image.open(p) for p in paths]
    strip = Image.new("RGB", (PW, sum(im.height for im in imgs)), BG)
    y = 0
    for im in imgs:
        strip.paste(im, (0, y))
        y += im.height
    strip.save(out, "JPEG", quality=88)
    return out


def panel(F: Fonts, p: dict, path: Path) -> Path:
    """p = {"narration": str, "mood": str, "lines": [{"who": str, "text": str}], "cast": [str]}"""
    img = Image.new("RGB", (PW, PH), BG)
    d = ImageDraw.Draw(img)
    _backdrop(d)
    lines = [ln for ln in (p.get("lines") or []) if ln.get("text")][:2]
    cast: list[str] = []
    for who in [ln.get("who") or config.MASCOT_NAME for ln in lines] + list(p.get("cast") or []):
        if who not in cast:
            cast.append(who)
    cast = cast[:2] or [config.MASCOT_NAME]
    slots = ["left", "right"] if len(cast) == 2 else ["left"]
    heads: dict[str, tuple[int, int]] = {}
    for who, slot in zip(cast, slots):
        heads[who] = _draw_character(img, d, who, str(p.get("mood") or "기본"), slot, flip=(slot == "right"))
        _name_tag(d, F, who, SLOT_X[slot])
    top = _narration(d, F, str(p.get("narration") or ""))
    for ln in lines:
        who = ln.get("who") or config.MASCOT_NAME
        side = "left" if heads.get(who, (0, 0))[0] < PW / 2 else "right"
        if len(cast) == 1:
            side = "right"
        top = _bubble(d, F, str(ln["text"]), top, side, heads.get(who, (PW // 2, FEET_Y - 400)))
    _frame(img)
    img.save(path, "JPEG", quality=92)
    return path

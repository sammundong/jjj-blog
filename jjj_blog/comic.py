"""Webtoon panels ('직직툰') in the mascot's style: flat colors, thick black outlines.

Panel fields (from the JSON):
  narration  caption box text
  lines      [{"who", "text"}], at most 2 speech bubbles (read top-left, then lower-right)
  cast       extra characters to show (wide shot: up to 3)
  mood       기본 | 놀람 | 궁금 | 설명 | 엄지 | 기쁨 | 난처 | 휴대폰  (face/effect on the first speaker)
  shot       two | close | solo | ots | wide | board   (chosen automatically when missing)
  bg         현장 | 사무실 | 강조 | 단색 | 집중
  board      {"title", "text"} for an explanation board panel

Panel height depends on the shot, so the scroll has rhythm (design review: webtoon artist).
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

from . import config
from . import mascot as cast_img
from .cards import (BLUE, BLUE_BG, BLUE_TINT, INK, NAVY, OUTLINE, WHITE, YEL, Fonts, dtext,
                    fit_line, fit_title, hardhat, tlen, wrap)

PW = 1080
GUT = 36
SKY = (214, 231, 255)
BUILD = (196, 206, 224)
BUILD_WIN = (226, 233, 245)
GROUND = (236, 228, 214)
WALL = (250, 244, 232)
FLOOR = (226, 212, 192)
CONE = (255, 128, 40)
BUBBLE_FONT = 48
BUBBLE_LH = 64
HEIGHTS = {"two": 960, "close": 1150, "solo": 900, "ots": 1000, "wide": 1150}
MOUTH = (0.5, 0.516)          # mouth position inside the cropped mascot image (relative)
CHEEKS = ((0.27, 0.55), (0.73, 0.55))


# ---------------------------------------------------------------- backgrounds
def _rays(d, cx, cy, color, n=36, width_deg=4, r=1600) -> None:
    for k in range(n):
        a1, a2 = math.radians(k * 360 / n), math.radians(k * 360 / n + width_deg)
        d.polygon([(cx, cy), (cx + r * math.cos(a1), cy + r * math.sin(a1)),
                   (cx + r * math.cos(a2), cy + r * math.sin(a2))], fill=color)


def _cone(d, x, y) -> None:
    d.polygon([(x, y - 90), (x - 34, y), (x + 34, y)], fill=CONE, outline=INK, width=4)
    d.polygon([(x - 13, y - 52), (x + 13, y - 52), (x + 20, y - 34), (x - 20, y - 34)], fill=WHITE)
    d.rounded_rectangle([x - 48, y - 8, x + 48, y + 8], radius=4, fill=CONE, outline=INK, width=4)


def _bg(d, box, kind: str) -> None:
    x0, y0, x1, y1 = box
    if kind == "강조":
        d.rectangle(box, fill=BLUE_BG)
        _rays(d, (x0 + x1) / 2, (y0 + y1) / 2 - 80, (40, 90, 225))
        return
    if kind == "집중":  # flat tint with speed lines, for emotion beats
        d.rectangle(box, fill=(255, 243, 196))
        for k in range(14):
            yy = y0 + 60 + k * ((y1 - y0 - 120) / 13)
            d.line([x0 + 30 + (k % 3) * 60, yy, x0 + 260 + (k % 4) * 40, yy], fill=(255, 226, 120), width=8)
            d.line([x1 - 260 - (k % 4) * 40, yy, x1 - 30 - (k % 3) * 60, yy], fill=(255, 226, 120), width=8)
        return
    if kind == "단색":
        d.rectangle(box, fill=BLUE_TINT)
        for yy in range(y0 + 30, y1, 54):
            for xx in range(x0 + 30, x1, 54):
                d.ellipse([xx - 4, yy - 4, xx + 4, yy + 4], fill=(214, 225, 252))
        return
    if kind == "사무실":
        d.rectangle(box, fill=WALL)
        d.rounded_rectangle([x0 + 60, y0 + 150, x0 + 330, y0 + 400], radius=12, fill=SKY, outline=INK, width=5)
        d.line([x0 + 195, y0 + 150, x0 + 195, y0 + 400], fill=INK, width=5)
        d.rounded_rectangle([x1 - 300, y0 + 190, x1 - 90, y0 + 330], radius=8, fill=WHITE, outline=INK, width=4)
        for k in range(3):
            d.line([x1 - 270, y0 + 225 + k * 32, x1 - 130, y0 + 225 + k * 32], fill=(200, 205, 215), width=6)
        d.rectangle([x0, y1 - 200, x1, y1], fill=FLOOR)
        d.line([x0, y1 - 200, x1, y1 - 200], fill=INK, width=5)
        return
    # 현장 (default): sky, building under construction with scaffold, crane, cones
    d.rectangle(box, fill=SKY)
    gy = y1 - 170
    for bx, bw, bh in ((x0 + 30, 280, 560), (x1 - 330, 300, 680)):
        top = max(y0 + 60, gy - bh)
        d.rectangle([bx, top, bx + bw, gy], fill=BUILD)
        for wy in range(top + 40, gy - 40, 90):
            for wx in range(bx + 30, bx + bw - 40, 80):
                d.rectangle([wx, wy, wx + 44, wy + 50], fill=BUILD_WIN)
    for sx in range(x1 - 330, x1 - 20, 100):  # scaffold
        d.line([sx, max(y0, gy - 680), sx, gy], fill=(172, 182, 204), width=6)
    for sy in range(int(max(y0, gy - 680)), gy, 120):
        d.line([x1 - 330, sy, x1 - 30, sy], fill=(172, 182, 204), width=6)
    cx = x0 + 430
    d.line([cx, gy, cx, y0 + 110], fill=(160, 172, 196), width=14)
    d.line([cx - 120, y0 + 120, cx + 330, y0 + 120], fill=(160, 172, 196), width=12)
    d.line([cx + 280, y0 + 120, cx + 280, y0 + 300], fill=(160, 172, 196), width=4)
    d.rectangle([x0, gy, x1, y1], fill=GROUND)
    d.line([x0, gy, x1, gy], fill=INK, width=5)
    _cone(d, x0 + 90, gy + 70)


# ---------------------------------------------------------------- characters and faces
class Placed:
    def __init__(self, who, left, top, w, h):
        self.who, self.left, self.top, self.w, self.h = who, left, top, w, h

    def at(self, rx, ry):
        return self.left + rx * self.w, self.top + ry * self.h

    @property
    def cx(self):
        return self.left + self.w / 2


def _place(img, who: str, pose: str, height: int, cx: int, bottom: int, flip: bool = False, tilt: float = 0) -> Placed:
    m = cast_img.get(who, pose, height, flip)
    if m is None:
        return Placed(who, cx - height // 3, bottom - height, height * 2 // 3, height)
    if tilt:
        m = m.rotate(tilt, resample=Image.BICUBIC, expand=True)
    left, top = int(cx - m.width / 2), bottom - m.height
    img.paste(m, (left, top), m)
    return Placed(who, left, top, m.width, m.height)


def _face(d, p: Placed, mood: str) -> None:
    """Small face edits on top of the fixed poses: open mouth, blush, sweat."""
    s = p.w / 1000
    mx, my = p.at(*MOUTH)
    lw = max(3, int(9 * s))
    if mood in ("놀람", "궁금"):
        rw, rh = 80 * s, 50 * s
        d.ellipse([mx - rw, my - rh, mx + rw, my + rh], fill=WHITE)
        ow, oh = 36 * s, 48 * s
        d.ellipse([mx - ow, my - oh * 0.7, mx + ow, my + oh * 1.3], fill=(110, 36, 48), outline=INK, width=lw)
        d.chord([mx - ow * 0.7, my + oh * 0.3, mx + ow * 0.7, my + oh * 1.2], 200, 340, fill=(255, 140, 160))
    if mood == "난처":
        rw, rh = 80 * s, 50 * s
        d.ellipse([mx - rw, my - rh, mx + rw, my + rh], fill=WHITE)
        seg = 26 * s
        for k in range(3):
            x = mx - 1.5 * seg + k * seg
            d.arc([x, my - seg / 2, x + seg, my + seg / 2], 180 if k % 2 == 0 else 0, 360 if k % 2 == 0 else 180, fill=INK, width=lw)
    if mood in ("기쁨", "엄지", "난처"):
        for rx, ry in CHEEKS:
            x, y = p.at(rx, ry)
            d.ellipse([x - 52 * s, y - 22 * s, x + 52 * s, y + 22 * s], fill=(255, 182, 196))
    if mood == "난처":
        x, y = p.at(0.9, 0.3)
        r = 60 * s
        d.polygon([(x, y - 70 * s), (x - r, y + 6 * s), (x + r, y + 6 * s)], fill=(140, 200, 255), outline=INK)
        d.ellipse([x - r, y - 26 * s, x + r, y + 42 * s], fill=(140, 200, 255), outline=INK, width=max(2, int(6 * s)))


def _star(d, cx, cy, r, fill=YEL) -> None:
    pts = []
    for k in range(8):
        rr = r if k % 2 == 0 else r * 0.38
        a = math.radians(k * 45 - 90)
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=fill, outline=INK, width=4)


def _effect(d, F: Fonts, mood: str, p: Placed, box) -> None:
    hx, hy = p.cx, p.top + p.h * 0.08
    w = p.w
    if mood == "놀람" and p.h < 900:
        for a in (-155, -125, -90, -55, -25):
            r1, r2 = w * 0.52, w * 0.68
            d.line([hx + r1 * math.cos(math.radians(a)), hy + 60 + r1 * math.sin(math.radians(a)),
                    hx + r2 * math.cos(math.radians(a)), hy + 60 + r2 * math.sin(math.radians(a))], fill=INK, width=10)
    elif mood == "궁금":
        f = F.get("extrabold", 120)
        x = min(hx + w * 0.38, box[2] - 90)
        d.text((x, hy - 40), "?", font=f, fill=WHITE, stroke_width=8, stroke_fill=INK)
    elif mood in ("설명", "엄지", "기쁨"):
        _star(d, min(hx + w * 0.46, box[2] - 50), hy + 10, 42)
        _star(d, min(hx + w * 0.58, box[2] - 40), hy + 100, 24)
        if mood != "설명":
            _star(d, max(hx - w * 0.48, box[0] + 50), hy + 40, 30)


# ---------------------------------------------------------------- text boxes
def _narration(d, F: Fonts, text: str, x: int, y: int, maxw: int) -> int:
    if not text:
        return y
    f = F.get("semibold", 40)
    lines = wrap(d, text, f, maxw - 64, -0.5)[:2]
    w = max(tlen(d, ln, f, -0.5) for ln in lines) + 64
    h = 30 + 54 * len(lines)
    d.rounded_rectangle([x, y, x + w, y + h], radius=12, fill=NAVY)
    d.rounded_rectangle([x, y, x + 12, y + h], radius=6, fill=YEL)
    ty = y + 14
    for ln in lines:
        dtext(d, x + 36, ty, ln, f, WHITE, tr=-0.5)
        ty += 54
    return y + h


def _measure_bubble(d, F: Fonts, text: str, maxw: int):
    f = F.get("bold", BUBBLE_FONT)
    lines = wrap(d, text, f, maxw, -1)[:4]
    tw = max(tlen(d, ln, f, -1) for ln in lines)
    return f, lines, int(tw + 84), int(len(lines) * BUBBLE_LH + 60)


def _bubble(d, F: Fonts, who: str, text: str, x: int, y: int, maxw: int, target, box) -> tuple:
    f, lines, bw, bh = _measure_bubble(d, F, text, maxw)
    x = int(max(box[0] + 24, min(x, box[2] - 24 - bw)))
    rect = (x, y, x + bw, y + bh)
    tx, ty = target
    tail = ty > y + bh + 24
    if tail:
        bx = max(x + 60, min(tx + (30 if tx < x + bw / 2 else -30), x + bw - 60))
        ty = min(ty, y + bh + 150)
        tip = (bx + (tx - bx) * 0.5, ty)
        d.polygon([(bx - 22, y + bh - 10), (bx + 22, y + bh - 10), tip], fill=WHITE, outline=INK, width=OUTLINE)
    d.rounded_rectangle(rect, radius=min(56, bh // 2), fill=WHITE, outline=INK, width=OUTLINE)
    if tail:
        d.polygon([(bx - 14, y + bh - 14), (bx + 14, y + bh - 14), (bx, y + bh + 4)], fill=WHITE)
    ty2 = y + 32
    for ln in lines:
        lw = tlen(d, ln, f, -1)
        dtext(d, x + (bw - lw) / 2, ty2, ln, f, NAVY, tr=-1)
        ty2 += BUBBLE_LH
    nf = F.get("bold", 36)
    nw = d.textlength(who, font=nf)
    d.rounded_rectangle([x + 24, y - 28, x + 24 + nw + 36, y + 28], radius=28, fill=NAVY)
    d.text((x + 42, y), who, font=nf, fill=WHITE, anchor="lm")
    return rect


def _overlaps(a, b) -> bool:
    return not (a[2] + 12 < b[0] or b[2] + 12 < a[0] or a[3] + 40 < b[1] or b[3] + 40 < a[1])


# ---------------------------------------------------------------- canvas
def _canvas(h: int):
    img = Image.new("RGB", (PW, h), WHITE)
    return img, ImageDraw.Draw(img), (GUT, GUT, PW - GUT, h - GUT)


def _clip(img: Image.Image, box) -> None:
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box
    d.rectangle([0, 0, PW, y0 - 1], fill=WHITE)
    d.rectangle([0, y1 + 1, PW, img.height], fill=WHITE)
    d.rectangle([0, 0, x0 - 1, img.height], fill=WHITE)
    d.rectangle([x1 + 1, 0, PW, img.height], fill=WHITE)
    d.rectangle(box, outline=INK, width=OUTLINE + 1)


# ---------------------------------------------------------------- panels
def title_panel(F: Fonts, series: str, title: str, subtitle: str, path: Path) -> Path:
    img, d, box = _canvas(1200)
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=BLUE_BG)
    _rays(d, x1 - 250, y1 - 380, (40, 90, 225), n=24, width_deg=7)
    sf = F.get("extrabold", 44)
    sw = d.textlength(series, font=sf)
    d.rounded_rectangle([x0 + 50, y0 + 56, x0 + 50 + sw + 120, y0 + 140], radius=42, fill=WHITE, outline=INK, width=OUTLINE)
    hardhat(d, x0 + 100, y0 + 96, 22)
    d.text((x0 + 140, y0 + 98), series, font=sf, fill=NAVY, anchor="lm")
    f, lines, size = fit_title(d, F, title, x1 - x0 - 110, 3, -2, start=120, minimum=80)
    y = y0 + 200
    for i, ln in enumerate(lines):
        last = i == len(lines) - 1 and len(lines) > 1
        if last:
            lw = tlen(d, ln, f, -2)
            d.rounded_rectangle([x0 + 40, y + size * 0.08, x0 + 76 + lw, y + size * 1.16], radius=16, fill=YEL, outline=INK, width=OUTLINE)
        dtext(d, x0 + 56, y, ln, f, NAVY if last else WHITE, tr=-2)
        y += int(size * 1.3)
    if subtitle:
        sf2 = F.get("bold", 44)
        for ln in wrap(d, subtitle, sf2, 470, -0.5)[:3]:
            dtext(d, x0 + 56, y + 24, ln, sf2, WHITE, tr=-0.5)
            y += 60
    p = _place(img, config.MASCOT_NAME, "기본", 620, x1 - 250, y1 + 10)
    _face(d, p, "기쁨")
    _effect(d, F, "엄지", p, box)
    _clip(img, box)
    img.save(path, "JPEG", quality=92)
    return path


def _board_panel(F: Fonts, p: dict, path: Path) -> Path:
    img, d, box = _canvas(1100)
    x0, y0, x1, y1 = box
    _bg(d, box, "단색")
    top = _narration(d, F, p.get("narration", ""), x0 + 24, y0 + 24, 900) + 50
    board = p["board"]
    bx0, bx1 = x0 + 60, x1 - 60
    tf, tt = fit_line(d, F, "extrabold", str(board.get("title", "")), 68, 44, bx1 - bx0 - 80, -1.5)
    bf = F.get("bold", 56)
    body = wrap(d, str(board.get("text", "")), bf, bx1 - bx0 - 100, -1)[:4]
    bh = 170 + 76 * len(body) + 60
    d.rounded_rectangle([bx0 + 10, top + 12, bx1 + 10, top + bh + 12], radius=34, fill=INK)
    d.rounded_rectangle([bx0, top, bx1, top + bh], radius=34, fill=WHITE, outline=INK, width=OUTLINE)
    d.rounded_rectangle([bx0, top, bx1, top + 130], radius=34, fill=BLUE_BG, outline=INK, width=OUTLINE)
    d.rectangle([bx0 + OUTLINE, top + 70, bx1 - OUTLINE, top + 130 - OUTLINE // 2], fill=BLUE_BG)
    d.line([bx0, top + 130, bx1, top + 130], fill=INK, width=OUTLINE)
    dtext(d, (bx0 + bx1) / 2 - tlen(d, tt, tf, -1.5) / 2, top + 65 - tf.size * 0.62, tt, tf, WHITE, tr=-1.5)
    ty = top + 182
    for ln in body:
        dtext(d, (bx0 + bx1) / 2 - tlen(d, ln, bf, -1) / 2, ty, ln, bf, NAVY, tr=-1)
        ty += 76
    m = _place(img, config.MASCOT_NAME, "앉음", 540, x1 - 250, y1 + 40)
    _face(d, m, "기쁨")
    _effect(d, F, "설명", m, box)
    for ln in [ln for ln in (p.get("lines") or []) if ln.get("text")][:1]:
        _, _, bw2, bh2 = _measure_bubble(d, F, ln["text"], 440)
        by2 = top + bh + 70
        _bubble(d, F, ln.get("who") or config.MASCOT_NAME, ln["text"], x0 + 50, by2, 440,
                (m.left + m.w * 0.1, by2 + bh2 + 120), box)
    _clip(img, box)
    img.save(path, "JPEG", quality=92)
    return path


def panel(F: Fonts, p: dict, path: Path) -> Path:
    if isinstance(p.get("board"), dict) and p["board"].get("title"):
        return _board_panel(F, p, path)
    lines = [ln for ln in (p.get("lines") or []) if ln.get("text")][:2]
    who_list: list[str] = []
    for who in [ln.get("who") or config.MASCOT_NAME for ln in lines] + list(p.get("cast") or []):
        if who not in who_list:
            who_list.append(who)
    who_list = who_list or [config.MASCOT_NAME]
    shot = p.get("shot") or ("two" if len(who_list) >= 2 else "solo")
    if shot in ("two", "ots") and len(who_list) < 2:
        shot = "solo"
    if shot != "wide":
        who_list = who_list[:2]
    mood = str(p.get("mood") or "기본")
    pose = "휴대폰" if mood == "휴대폰" else "기본"
    face_mood = "기본" if mood == "휴대폰" else mood

    h = HEIGHTS.get(shot, 960)
    img, d, box = _canvas(h)
    x0, y0, x1, y1 = box
    _bg(d, box, str(p.get("bg") or ("강조" if mood == "놀람" else "현장")))

    placed: dict[str, Placed] = {}
    first = who_list[0]
    if shot == "two":
        for who, cx, flip in ((who_list[0], 300, True), (who_list[1], PW - 300, False)):
            placed[who] = _place(img, who, pose if who == first else "기본", 540, cx, y1 + 30, flip)
    elif shot == "ots":  # listener big in the foreground (cut off), speaker smaller behind
        speaker, listener = who_list[0], who_list[1]
        placed[speaker] = _place(img, speaker, pose, 500, 330, y1 - 40, True)
        placed[listener] = _place(img, listener, "기본", 980, PW - 140, y1 + 420, False)
    elif shot == "wide":
        n = min(3, len(who_list))
        xs = {1: [PW // 2], 2: [330, PW - 330], 3: [230, PW // 2, PW - 230]}[n]
        order = who_list[:n]
        if n == 3:  # speaker in the middle, one step forward
            order = [order[1], order[0], order[2]]
        for who, cx in zip(order, xs):
            big = who == first
            placed[who] = _place(img, who, pose if big else "기본", 450 if big else 380, cx,
                                 y1 - (20 if big else 70), flip=cx < PW // 2)
    elif shot == "close":
        tilt = 4 if mood == "놀람" else 0
        placed[first] = _place(img, first, pose, 1080, 360, y1 + 360, flip=True, tilt=tilt)
    else:
        placed[first] = _place(img, first, pose, 640, 340, y1 + 20, flip=True)
    _face(d, placed[first], face_mood)
    if shot == "wide":
        for who, pl in placed.items():
            if who != first:
                _face(d, pl, "기쁨" if face_mood in ("기쁨", "엄지") else "기본")
    _effect(d, F, mood, placed[first], box)

    top = _narration(d, F, str(p.get("narration") or ""), x0 + 24, y0 + 24, 900) + 50
    rects: list[tuple] = []
    for i, ln in enumerate(lines):
        who = ln.get("who") or config.MASCOT_NAME
        pl = placed.get(who, placed[first])
        if shot in ("two", "wide"):
            maxw = 480
            x = int(pl.cx - 240) if pl.cx < PW / 2 else int(pl.cx - 300)
        elif shot == "ots" and who != first:
            maxw, x = 460, x1 - 520
        else:
            maxw, x = 520, x1 - 40 - 600
        _, _, bw, bh = _measure_bubble(d, F, ln["text"], maxw)
        head_top = int(pl.top + pl.h * 0.03)
        y = max(top + (70 if i == 1 else 0), head_top - bh - 110)   # close to the speaker, diagonal order
        rect = (x, y, x + bw, y + bh)
        for r in rects:
            if _overlaps(rect, r):
                y = r[3] + 46
                rect = (x, y, x + bw, y + bh)
        target = (pl.cx, int(max(head_top - 20, y + bh + 40)))
        rects.append(_bubble(d, F, who, ln["text"], x, y, maxw, target, box))
    _clip(img, box)
    img.save(path, "JPEG", quality=92)
    return path


def build_strip(paths: list[Path], out: Path) -> Path:
    imgs = [Image.open(p) for p in paths]
    strip = Image.new("RGB", (PW, sum(im.height for im in imgs)), WHITE)
    y = 0
    for im in imgs:
        strip.paste(im, (max(0, (PW - im.width) // 2), y))
        y += im.height
    strip.save(out, "JPEG", quality=88)
    return out

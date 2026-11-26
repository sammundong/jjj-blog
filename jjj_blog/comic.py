"""Webtoon panels ('직직툰'), drawn in the mascot's style: flat colors and thick black outlines.

Panel fields (from the JSON):
  narration  caption box text
  lines      [{"who", "text"}], at most 2 speech bubbles
  cast       extra characters to show
  mood       기본 | 놀람 | 궁금 | 설명 | 엄지 | 난처 | 휴대폰  (effect drawn on the first speaker)
  shot       two | close | solo | board   (chosen automatically when missing)
  bg         현장 | 사무실 | 강조 | 단색
  board      {"title", "text"} for an explanation board panel
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

from . import config
from . import mascot as cast_img
from .cards import (BLUE, BLUE_DARK, BLUE_TINT, INK, NAVY, OUTLINE, WHITE, YEL, Fonts, dtext,
                    fit_line, fit_title, hardhat, tlen, wrap)

PW = 1080
GUT = 36                      # white gutter around each panel
SKY = (214, 231, 255)
BUILD = (196, 206, 224)
BUILD_WIN = (226, 233, 245)
GROUND = (236, 228, 214)
WALL = (250, 244, 232)
FLOOR = (226, 212, 192)
BUBBLE_FONT = 48
BUBBLE_LH = 64


# ---------------------------------------------------------------- backgrounds
def _bg(d, box, kind: str) -> None:
    x0, y0, x1, y1 = box
    if kind == "강조":
        d.rectangle(box, fill=BLUE)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 - 80
        for k in range(36):
            a1, a2 = k * 10, k * 10 + 4
            r = 1400
            p1 = (cx + r * math.cos(math.radians(a1)), cy + r * math.sin(math.radians(a1)))
            p2 = (cx + r * math.cos(math.radians(a2)), cy + r * math.sin(math.radians(a2)))
            d.polygon([(cx, cy), p1, p2], fill=(88, 138, 255))
        return
    if kind == "단색":
        d.rectangle(box, fill=BLUE_TINT)
        for yy in range(y0 + 30, y1, 54):
            for xx in range(x0 + 30, x1, 54):
                d.ellipse([xx - 4, yy - 4, xx + 4, yy + 4], fill=(214, 225, 252))
        return
    if kind == "사무실":
        d.rectangle(box, fill=WALL)
        d.rounded_rectangle([x1 - 380, y0 + 90, x1 - 90, y0 + 380], radius=12, fill=SKY, outline=INK, width=5)
        d.line([x1 - 235, y0 + 90, x1 - 235, y0 + 380], fill=INK, width=5)
        d.rectangle([x0, y1 - 200, x1, y1], fill=FLOOR)
        d.line([x0, y1 - 200, x1, y1 - 200], fill=INK, width=5)
        return
    # 현장 (default): sky, building under construction, crane, ground
    d.rectangle(box, fill=SKY)
    gy = y1 - 190
    for bx, bw, bh in ((x0 + 40, 260, 520), (x1 - 330, 300, 620)):
        d.rectangle([bx, gy - bh, bx + bw, gy], fill=BUILD)
        for wy in range(gy - bh + 40, gy - 40, 90):
            for wx in range(bx + 30, bx + bw - 40, 80):
                d.rectangle([wx, wy, wx + 44, wy + 50], fill=BUILD_WIN)
    cx = x0 + 420
    d.line([cx, gy, cx, y0 + 110], fill=(160, 172, 196), width=14)
    d.line([cx - 120, y0 + 120, cx + 330, y0 + 120], fill=(160, 172, 196), width=12)
    d.line([cx + 280, y0 + 120, cx + 280, y0 + 300], fill=(160, 172, 196), width=4)
    d.rectangle([x0, gy, x1, y1], fill=GROUND)
    d.line([x0, gy, x1, gy], fill=INK, width=5)


# ---------------------------------------------------------------- effects
def _star(d, cx, cy, r, fill=YEL) -> None:
    pts = []
    for k in range(8):
        rr = r if k % 2 == 0 else r * 0.38
        a = math.radians(k * 45 - 90)
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=fill, outline=INK, width=4)


def _effect(d, F: Fonts, mood: str, head: tuple[int, int], w: int) -> None:
    hx, hy = head
    if mood == "놀람":
        for a in (-150, -120, -90, -60, -30):
            r1, r2 = w * 0.55, w * 0.75
            d.line([hx + r1 * math.cos(math.radians(a)), hy + 40 + r1 * math.sin(math.radians(a)),
                    hx + r2 * math.cos(math.radians(a)), hy + 40 + r2 * math.sin(math.radians(a))], fill=INK, width=9)
    elif mood == "궁금":
        f = F.get("extrabold", 110)
        x, y = hx + w * 0.42, hy - 70
        d.text((x, y), "?", font=f, fill=WHITE, stroke_width=8, stroke_fill=INK)
    elif mood in ("설명", "엄지"):
        _star(d, hx + w * 0.48, hy - 10, 42)
        _star(d, hx + w * 0.62, hy + 70, 24)
        if mood == "엄지":
            _star(d, hx - w * 0.5, hy + 20, 30)
    elif mood == "난처":
        x, y = hx + w * 0.45, hy + 40
        d.polygon([(x, y - 46), (x - 26, y + 6), (x + 26, y + 6)], fill=(140, 200, 255), outline=INK)
        d.ellipse([x - 27, y - 22, x + 27, y + 32], fill=(140, 200, 255), outline=INK, width=4)


# ---------------------------------------------------------------- characters
def _place(img, who: str, pose: str, height: int, cx: int, bottom: int, flip: bool) -> tuple[tuple[int, int], int]:
    m = cast_img.get(who, pose, height, flip)
    if m is None:
        return (cx, bottom - height), height
    img.paste(m, (int(cx - m.width / 2), bottom - m.height), m)
    return (cx, bottom - m.height), m.width


# ---------------------------------------------------------------- text boxes
def _narration(d, F: Fonts, text: str, x: int, y: int, maxw: int) -> int:
    if not text:
        return y
    f = F.get("semibold", 34)
    lines = wrap(d, text, f, maxw - 48, -0.5)[:2]
    w = max(tlen(d, ln, f, -0.5) for ln in lines) + 48
    h = 26 + 46 * len(lines)
    d.rectangle([x, y, x + w, y + h], fill=INK)
    ty = y + 13
    for ln in lines:
        dtext(d, x + 24, ty, ln, f, WHITE, tr=-0.5)
        ty += 46
    return y + h


def _measure_bubble(d, F: Fonts, text: str, maxw: int):
    f = F.get("bold", BUBBLE_FONT)
    lines = wrap(d, text, f, maxw, -1)[:4]
    tw = max(tlen(d, ln, f, -1) for ln in lines)
    return f, lines, int(tw + 84), int(len(lines) * BUBBLE_LH + 56)


def _bubble(d, F: Fonts, who: str, text: str, x: int, y: int, maxw: int, target, box) -> tuple[int, int, int, int]:
    f, lines, bw, bh = _measure_bubble(d, F, text, maxw)
    x = max(box[0] + 24, min(x, box[2] - 24 - bw))
    rect = (x, y, x + bw, y + bh)
    tx, ty = target
    bx = max(x + 70, min(tx, x + bw - 70))
    if ty > y + bh + 20:
        tip = (bx + (tx - bx) * 0.45, min(ty - 16, y + bh + 110))
        d.polygon([(bx - 30, y + bh - 10), (bx + 30, y + bh - 10), tip], fill=WHITE, outline=INK, width=OUTLINE)
    d.rounded_rectangle(rect, radius=min(56, bh // 2), fill=WHITE, outline=INK, width=OUTLINE)
    if ty > y + bh + 20:
        d.polygon([(bx - 24, y + bh - 14), (bx + 24, y + bh - 14), (bx, y + bh + 4)], fill=WHITE)
    ty2 = y + 28
    for ln in lines:
        lw = tlen(d, ln, f, -1)
        dtext(d, x + (bw - lw) / 2, ty2, ln, f, NAVY, tr=-1)
        ty2 += BUBBLE_LH
    # speaker name chip on the top-left border
    nf = F.get("bold", 26)
    nw = d.textlength(who, font=nf)
    d.rounded_rectangle([x + 26, y - 20, x + 26 + nw + 28, y + 22], radius=21, fill=NAVY)
    d.text((x + 40, y + 1), who, font=nf, fill=WHITE, anchor="lm")
    return rect


def _overlaps(a, b) -> bool:
    return not (a[2] + 12 < b[0] or b[2] + 12 < a[0] or a[3] + 12 < b[1] or b[3] + 12 < a[1])


# ---------------------------------------------------------------- panels
def _canvas(h: int):
    img = Image.new("RGB", (PW, h), WHITE)
    return img, ImageDraw.Draw(img), (GUT, GUT, PW - GUT, h - GUT)


def _border(d, box) -> None:
    d.rectangle(box, outline=INK, width=OUTLINE + 1)


def _clip(img: Image.Image, box) -> None:
    """Wipe anything drawn outside the panel back to the white gutter."""
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box
    d.rectangle([0, 0, PW, y0 - 1], fill=WHITE)
    d.rectangle([0, y1 + 1, PW, img.height], fill=WHITE)
    d.rectangle([0, 0, x0 - 1, img.height], fill=WHITE)
    d.rectangle([x1 + 1, 0, PW, img.height], fill=WHITE)


def title_panel(F: Fonts, series: str, title: str, subtitle: str, path: Path) -> Path:
    img, d, box = _canvas(1200)
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=BLUE)
    for k in range(7):
        r = 900 - k * 120
        d.ellipse([x1 - r // 2 - 60, y1 - r // 2 - 40, x1 + r // 2 - 60, y1 + r // 2 - 40], outline=(84, 134, 255), width=3)
    # series sticker
    sf = F.get("extrabold", 44)
    sw = d.textlength(series, font=sf)
    d.rounded_rectangle([x0 + 50, y0 + 56, x0 + 50 + sw + 120, y0 + 140], radius=42, fill=WHITE, outline=INK, width=OUTLINE)
    hardhat(d, x0 + 100, y0 + 96, 22)
    d.text((x0 + 140, y0 + 98), series, font=sf, fill=NAVY, anchor="lm")

    f, lines, size = fit_title(d, F, title, x1 - x0 - 110, 3, -2, start=116, minimum=76)
    y = y0 + 210
    for i, ln in enumerate(lines):
        last = i == len(lines) - 1 and len(lines) > 1
        if last:
            lw = tlen(d, ln, f, -2)
            d.rounded_rectangle([x0 + 40, y + size * 0.1, x0 + 74 + lw, y + size * 1.14], radius=14, fill=YEL, outline=INK, width=OUTLINE)
        dtext(d, x0 + 56, y, ln, f, NAVY if last else WHITE, tr=-2)
        y += int(size * 1.3)
    if subtitle:
        sf2 = F.get("semibold", 38)
        for ln in wrap(d, subtitle, sf2, 430, -0.5)[:3]:
            dtext(d, x0 + 56, y + 24, ln, sf2, WHITE, tr=-0.5)
            y += 54
    head, w = _place(img, config.MASCOT_NAME, "기본", 580, x1 - 215, y1 + 20, False)
    _effect(d, F, "엄지", (head[0], head[1] + 40), w)
    _clip(img, box)
    _border(d, box)
    img.save(path, "JPEG", quality=92)
    return path


def _board_panel(F: Fonts, p: dict, path: Path) -> Path:
    img, d, box = _canvas(1080)
    x0, y0, x1, y1 = box
    _bg(d, box, "단색")
    top = _narration(d, F, p.get("narration", ""), x0, y0, 900) + 50
    board = p["board"]
    bx0, bx1 = x0 + 60, x1 - 60
    tf, tt = fit_line(d, F, "extrabold", str(board.get("title", "")), 64, 40, bx1 - bx0 - 80, -1.5)
    bf = F.get("bold", 56)
    body = wrap(d, str(board.get("text", "")), bf, bx1 - bx0 - 100, -1)[:4]
    bh = 170 + 76 * len(body) + 70
    d.rounded_rectangle([bx0 + 10, top + 12, bx1 + 10, top + bh + 12], radius=34, fill=INK)
    d.rounded_rectangle([bx0, top, bx1, top + bh], radius=34, fill=WHITE, outline=INK, width=OUTLINE)
    d.rounded_rectangle([bx0, top, bx1, top + 130], radius=34, fill=BLUE, outline=INK, width=OUTLINE)
    d.rectangle([bx0 + OUTLINE, top + 70, bx1 - OUTLINE, top + 130 - OUTLINE // 2], fill=BLUE)
    d.line([bx0, top + 130, bx1, top + 130], fill=INK, width=OUTLINE)
    dtext(d, (bx0 + bx1) / 2 - tlen(d, tt, tf, -1.5) / 2, top + 65 - tf.size * 0.62, tt, tf, WHITE, tr=-1.5)
    ty = top + 185
    for ln in body:
        dtext(d, (bx0 + bx1) / 2 - tlen(d, ln, bf, -1) / 2, ty, ln, bf, NAVY, tr=-1)
        ty += 76
    head, w = _place(img, config.MASCOT_NAME, "휴대폰", 500, x1 - 220, y1 + 40, False)
    _effect(d, F, "설명", (head[0], head[1] + 30), w)
    lines = [ln for ln in (p.get("lines") or []) if ln.get("text")][:1]
    for ln in lines:
        _bubble(d, F, ln.get("who") or config.MASCOT_NAME, ln["text"], x0 + 50, max(top + bh + 80, y1 - 330), 440,
                (head[0], head[1] + 60), box)
    _clip(img, box)
    _border(d, box)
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
    who_list = who_list[:2] or [config.MASCOT_NAME]
    shot = p.get("shot") or ("two" if len(who_list) == 2 else "solo")
    if shot == "two" and len(who_list) < 2:
        shot = "solo"
    mood = str(p.get("mood") or "기본")
    pose = "휴대폰" if mood == "휴대폰" else "기본"

    h = 1080
    img, d, box = _canvas(h)
    x0, y0, x1, y1 = box
    _bg(d, box, str(p.get("bg") or ("강조" if mood == "놀람" else "현장")))

    heads: dict[str, tuple[tuple[int, int], int]] = {}
    if shot == "two":
        for who, cx, flip in ((who_list[0], 285, False), (who_list[1], PW - 285, True)):
            heads[who] = _place(img, who, pose if who == who_list[0] else "기본", 560, cx, y1 + 30, flip)
    elif shot == "close":
        who = who_list[0]
        heads[who] = _place(img, who, pose, 1050, 330, y1 + 330, False)
    else:
        who = who_list[0]
        heads[who] = _place(img, who, pose, 680, 330, y1 + 20, False)
    first = who_list[0]
    hd, w = heads[first]
    _effect(d, F, mood, (hd[0], hd[1] + 60), w)

    top = _narration(d, F, str(p.get("narration") or ""), x0, y0, 900) + 46
    placed: list[tuple[int, int, int, int]] = []
    for i, ln in enumerate(lines):
        who = ln.get("who") or config.MASCOT_NAME
        (hx, hy), hw = heads.get(who, heads[first])
        if shot == "two":
            maxw = 470
            x = hx - 260 if hx < PW / 2 else hx - 220
        else:
            maxw = 520
            x = x1 - 40 - 600
        _, _, bw, bh = _measure_bubble(d, F, ln["text"], maxw)
        y = top
        rect = (x, y, x + bw, y + bh)
        for r in placed:
            if _overlaps(rect, r):
                y = r[3] + 26
                rect = (x, y, x + bw, y + bh)
        target = (hx, hy + int(hw * 0.12))
        placed.append(_bubble(d, F, who, ln["text"], x, y, maxw, target, box))
    _clip(img, box)
    _border(d, box)
    img.save(path, "JPEG", quality=92)
    return path


def build_strip(paths: list[Path], out: Path) -> Path:
    imgs = [Image.open(p) for p in paths]
    strip = Image.new("RGB", (PW, sum(im.height for im in imgs)), WHITE)
    y = 0
    for im in imgs:
        strip.paste(im, (0, y))
        y += im.height
    strip.save(out, "JPEG", quality=88)
    return out

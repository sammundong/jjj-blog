"""Information cards: points, stat, number, timeline, checklist, compare, qa, summary.

All use the shared frame from cards.py. Each card picks the largest text size that still fits above
the caption bar, so cards fill the space with information instead of leaving it empty.
"""
from __future__ import annotations

from pathlib import Path

from .cards import (BG, BLUE, BLUE_BG, BLUE_TEXT, BLUE_TINT, BODY_TRACK, BOX, GRAY, LABEL_BG, LIMIT, LINE, M,
                    NAVY, STRIKE, W, WHITE, YEL, Fonts, _new, boxes, caption_bar, content_frame, content_title,
                    fill_mascot, fit_line, number_card, tlen, dtext, wrap)

TR = BODY_TRACK
TYPES = ("points", "stat", "timeline", "checklist", "compare", "qa", "number", "summary")


def _start(F: Fonts, cat: str, c: dict):
    img, d = _new()
    content_frame(d, F, cat)
    y = content_title(d, F, str(c.get("title") or ""), str(c.get("subtitle") or ""))
    return img, d, y


def _finish(img, d, F, c, page, total, path, y_end, mascot_ok=True) -> Path:
    if mascot_ok:
        fill_mascot(img, y_end, page)
    caption_bar(d, F, str(c.get("caption") or ""), page, total)
    img.save(path, "JPEG", quality=92)
    return path


# ---------------------------------------------------------------- stat
def stat_card(F: Fonts, c: dict, cat: str, page: int, total: int, path: Path) -> Path:
    img, d, y = _start(F, cat, c)
    subs = [s for s in (c.get("sub") or []) if isinstance(s, dict) and s.get("value")][:3]
    vf, vt = fit_line(d, F, "extrabold", str(c.get("value", "")), 200, 96, W - 2 * M - 100, -4)
    lf = F.get("bold", 46)
    llines = wrap(d, str(c.get("label", "")), lf, W - 2 * M - 100, TR)[:2]
    box_h = 60 + int(vf.size * 1.3) + 62 * len(llines) + 40
    d.rounded_rectangle([M, y, W - M, y + box_h], radius=34, fill=WHITE, outline=LINE, width=BOX)
    vy = y + 44
    vw = tlen(d, vt, vf, -4)
    d.rectangle([M + 46, vy + vf.size * 1.16, M + 54 + vw, vy + vf.size * 1.26], fill=YEL)
    dtext(d, M + 50, vy, vt, vf, BLUE_TEXT, tr=-4)
    ly = vy + int(vf.size * 1.34) + 10
    for ln in llines:
        dtext(d, M + 50, ly, ln, lf, NAVY, tr=TR)
        ly += 62
    y += box_h + 26
    if c.get("note"):
        nf = F.get("medium", 38)
        for ln in wrap(d, str(c["note"]), nf, W - 2 * M, TR)[:2]:
            dtext(d, M + 6, y, ln, nf, GRAY, tr=TR)
            y += 52
        y += 16
    if subs:
        gap = 20
        tw = (W - 2 * M - gap * (len(subs) - 1)) // len(subs)
        sf = F.get("semibold", 40)
        lab_lines = [wrap(d, str(s.get("label", "")), sf, tw - 44, TR)[:2] for s in subs]
        th = 60 + 64 + 52 * max(len(x) for x in lab_lines) + 10
        for i, s in enumerate(subs):
            x = M + i * (tw + gap)
            d.rounded_rectangle([x, y, x + tw, y + th], radius=26, fill=BLUE_TINT)
            vf2, vt2 = fit_line(d, F, "extrabold", str(s["value"]), 60, 40, tw - 44, -1.5)
            dtext(d, x + 22, y + 30, vt2, vf2, BLUE_TEXT, tr=-1.5)
            yy = y + 40 + vf2.size + 12
            for ln in lab_lines[i]:
                dtext(d, x + 22, yy, ln, sf, NAVY, tr=TR)
                yy += 52
        y += th
    return _finish(img, d, F, c, page, total, path, y)


# ---------------------------------------------------------------- timeline
def timeline_card(F: Fonts, c: dict, cat: str, page: int, total: int, path: Path) -> Path:
    items = [i for i in (c.get("items") or []) if isinstance(i, dict) and i.get("text")][:5]
    for size in (52, 48, 44, 40):
        img, d, y0 = _start(F, cat, c)
        tf, sf = F.get("bold", size), F.get("medium", 36)
        lh = int(size * 1.3)
        gap = 30
        y = y0
        rows = []
        for it in items:
            lines = wrap(d, str(it["text"]), tf, W - 2 * M - 130, TR)[:3]
            sub = wrap(d, str(it.get("sub") or ""), sf, W - 2 * M - 130, TR)[:2] if it.get("sub") else []
            h = 100 + lh * len(lines) + 48 * len(sub)
            rows.append((it, lines, sub, y, h))
            y += h + gap
        if y - gap <= LIMIT or size == 40:
            break
    slack = LIMIT - (y - gap)
    if 0 < slack < 340 and len(rows) > 1:
        extra = min(90, slack // (len(rows) - 1))
        rows = [(it, ln, sb, ry + k * extra, h) for k, (it, ln, sb, ry, h) in enumerate(rows)]
    lx = M + 30
    if rows:
        d.line([lx, rows[0][3] + 32, lx, rows[-1][3] + 32], fill=NAVY, width=4)
    for it, lines, sub, ry, h in rows:
        now = bool(it.get("now"))
        d.ellipse([lx - 22, ry + 10, lx + 22, ry + 54], fill=YEL if now else NAVY, outline=NAVY, width=4)
        df, dt = fit_line(d, F, "bold", str(it.get("date", "")), 44, 38, 560, TR)
        dw = tlen(d, dt, df, TR)
        d.rounded_rectangle([lx + 56, ry, lx + 56 + dw + 44, ry + 64], radius=32, fill=YEL if now else NAVY)
        dtext(d, lx + 78, ry + 32 - df.size * 0.62, dt, df, NAVY if now else WHITE, tr=TR)
        ty = ry + 100
        for ln in lines:
            dtext(d, lx + 60, ty, ln, tf, NAVY, tr=TR)
            ty += lh
        for ln in sub:
            dtext(d, lx + 60, ty, ln, sf, GRAY, tr=TR)
            ty += 48
    end = rows[-1][3] + rows[-1][4] if rows else y0
    return _finish(img, d, F, c, page, total, path, end)


# ---------------------------------------------------------------- points / checklist
def list_card(F: Fonts, c: dict, cat: str, page: int, total: int, path: Path, icon: str = "num") -> Path:
    items = [x for x in (c.get("items") or []) if x][:5]
    img, d, y = _start(F, cat, c)
    y = boxes(d, F, y, items, icon)
    return _finish(img, d, F, c, page, total, path, y)


# ---------------------------------------------------------------- compare
def compare_card(F: Fonts, c: dict, cat: str, page: int, total: int, path: Path) -> Path:
    rows = [r for r in (c.get("rows") or []) if isinstance(r, list) and len(r) >= 2][:5]
    labeled = any(len(r) >= 3 for r in rows)
    img, d, y = _start(F, cat, c)
    x0, x1 = M, W - M
    lab_w = 230 if labeled else 0
    col_w = int((x1 - x0 - lab_w) * 0.45)
    col_r = (x1 - x0 - lab_w) - col_w
    head_h = 100
    for size in (48, 44, 40):
        lf_, rf_, labf = F.get("semibold", size), F.get("extrabold", size), F.get("bold", max(36, size - 6))
        lh = int(size * 1.3)
        heights = []
        for r in rows:
            n = max(len(wrap(d, str(r[-2]), lf_, col_w - 48, TR)[:3]), len(wrap(d, str(r[-1]), rf_, col_r - 48, TR)[:3]))
            if labeled:
                n = max(n, len(wrap(d, str(r[0]), labf, lab_w - 40, TR)[:3]))
            heights.append(44 + lh * n)
        if y + head_h + sum(heights) <= LIMIT or size == 40:
            break
    slack = LIMIT - (y + head_h + sum(heights))
    if 0 < slack < 340 and heights:
        heights = [h + min(60, slack // len(heights)) for h in heights]
    total_h = head_h + sum(heights)
    lx, rx = x0 + lab_w, x0 + lab_w + col_w
    d.rounded_rectangle([x0, y, x1, y + total_h], radius=30, fill=WHITE, outline=LINE, width=BOX)
    d.rounded_rectangle([rx, y, x1, y + total_h], radius=30, fill=BLUE_TINT)
    d.rectangle([rx, y, rx + 30, y + total_h], fill=BLUE_TINT)
    d.rounded_rectangle([x0, y, x1, y + total_h], radius=30, outline=LINE, width=BOX)
    hf = F.get("extrabold", 42)
    for text, cx, fill, color in ((str(c.get("left") or "이전"), lx + col_w / 2, LABEL_BG, NAVY),
                                  (str(c.get("right") or "이후"), rx + col_r / 2, BLUE_BG, WHITE)):
        tw = d.textlength(text, font=hf)
        d.rounded_rectangle([cx - tw / 2 - 26, y + 20, cx + tw / 2 + 26, y + head_h - 20], radius=30, fill=fill)
        d.text((cx, y + head_h / 2), text, font=hf, fill=color, anchor="mm")
    yy = y + head_h
    for i, (r, h) in enumerate(zip(rows, heights)):
        d.line([x0 + 14, yy, x1 - 14, yy], fill=LINE, width=3)
        if labeled:
            ty = yy + 22
            for ln in wrap(d, str(r[0]), labf, lab_w - 40, TR)[:3]:
                dtext(d, x0 + 24, ty, ln, labf, GRAY, tr=TR)
                ty += lh
        for v, cx, f, color, cw in ((r[-2], lx, lf_, NAVY, col_w), (r[-1], rx, rf_, BLUE_TEXT, col_r)):
            ty = yy + 22
            for ln in wrap(d, str(v), f, cw - 48, TR)[:3]:
                dtext(d, cx + 24, ty, ln, f, color, tr=TR)
                ty += lh
        yy += h
    return _finish(img, d, F, c, page, total, path, y + total_h)


# ---------------------------------------------------------------- qa
def qa_card(F: Fonts, c: dict, cat: str, page: int, total: int, path: Path) -> Path:
    pairs = [p for p in (c.get("pairs") or []) if isinstance(p, dict) and p.get("q")][:2]
    if not pairs and c.get("q"):
        pairs = [{"q": c.get("q"), "a": c.get("a", "")}]
    c = dict(c, title=c.get("title") or "자주 묻는 질문")
    for qs, as_ in ((46, 42), (44, 40), (42, 38), (40, 36)):
        img, d, y0 = _start(F, cat, c)
        qf, af = F.get("bold", qs), F.get("semibold", as_)
        alh = int(as_ * 1.5)
        y = y0
        blocks = []
        for p in pairs:
            ql = wrap(d, str(p["q"]), qf, W - 2 * M - 150, TR)[:3]
            al = wrap(d, str(p.get("a", "")), af, W - 2 * M - 150, TR)[:6]
            qh = 44 + int(qs * 1.3) * len(ql)
            ah = 40 + alh * len(al)
            blocks.append((ql, al, y, qh, ah))
            y += qh + ah + 40
        if y - 40 <= LIMIT or as_ == 36:
            break
    slack = LIMIT - (blocks[-1][2] + blocks[-1][3] + blocks[-1][4]) if blocks else 0
    if 0 < slack < 340:
        blocks = [(ql, al, by + slack // 2, qh, ah) for ql, al, by, qh, ah in blocks]
    for ql, al, by, qh, ah in blocks:
        d.rounded_rectangle([M, by, W - M, by + qh + ah], radius=28, fill=WHITE, outline=LINE, width=BOX)
        d.rounded_rectangle([M, by, W - M, by + qh], radius=28, fill=BLUE_TINT)
        d.rectangle([M + BOX, by + qh - 28, W - M - BOX, by + qh], fill=BLUE_TINT)
        for ch, yy, fill, color in (("Q", by + qh / 2, BLUE_BG, WHITE), ("A", by + qh + 22 + alh / 2 - 6, YEL, NAVY)):
            d.ellipse([M + 30, yy - 32, M + 94, yy + 32], fill=fill)
            d.text((M + 62, yy), ch, font=F.get("extrabold", 38), fill=color, anchor="mm")
        ty = by + 22
        for ln in ql:
            dtext(d, M + 120, ty, ln, qf, NAVY, tr=TR)
            ty += int(qs * 1.3)
        ty = by + qh + 22
        for ln in al:
            dtext(d, M + 120, ty, ln, af, NAVY, tr=TR)
            ty += alh
    end = blocks[-1][2] + blocks[-1][3] + blocks[-1][4] if blocks else y0
    return _finish(img, d, F, c, page, total, path, end)


# ---------------------------------------------------------------- summary (2x2 key facts)
def summary_card(F: Fonts, c: dict, cat: str, page: int, total: int, path: Path) -> Path:
    items = [i for i in (c.get("items") or []) if isinstance(i, dict) and i.get("value")][:4]
    c = dict(c, title=c.get("title") or "한눈에 정리")
    img, d, y = _start(F, cat, c)
    gap = 24
    cols = 2
    tw = (W - 2 * M - gap) // cols
    rows_n = (len(items) + 1) // 2
    th = min(330, (LIMIT - y - gap * (rows_n - 1)) // max(1, rows_n))
    lf = F.get("bold", 38)
    for i, it in enumerate(items):
        x = M + (i % 2) * (tw + gap)
        yy = y + (i // 2) * (th + gap)
        d.rounded_rectangle([x, yy, x + tw, yy + th], radius=30, fill=WHITE, outline=LINE, width=BOX)
        d.rounded_rectangle([x + 30, yy + 30, x + 30 + 14, yy + 74], radius=7, fill=BLUE)
        for k, ln in enumerate(wrap(d, str(it.get("label", "")), lf, tw - 90, TR)[:2]):
            dtext(d, x + 60, yy + 28 + k * 50, ln, lf, GRAY, tr=TR)
        vf, vt = fit_line(d, F, "extrabold", str(it["value"]), 76, 44, tw - 60, -2)
        dtext(d, x + 30, yy + th - 40 - vf.size * 1.1, vt, vf, BLUE_TEXT if i % 3 == 0 else NAVY, tr=-2)
    end = y + rows_n * (th + gap)
    return _finish(img, d, F, c, page, total, path, end, mascot_ok=False)


def render(F: Fonts, c: dict, cat: str, page: int, total: int, path: Path) -> Path:
    t = c.get("type")
    if t == "stat":
        return stat_card(F, c, cat, page, total, path)
    if t == "timeline":
        return timeline_card(F, c, cat, page, total, path)
    if t == "checklist":
        return list_card(F, c, cat, page, total, path, icon="check")
    if t == "compare":
        return compare_card(F, c, cat, page, total, path)
    if t == "qa":
        return qa_card(F, c, cat, page, total, path)
    if t == "summary":
        return summary_card(F, c, cat, page, total, path)
    if t == "number":
        return number_card(F, cat, str(c.get("title") or c.get("label") or ""), str(c.get("before", "")),
                           str(c.get("after", "")), str(c.get("caption", "")), page, total, path)
    return list_card(F, c, cat, page, total, path, icon="num")

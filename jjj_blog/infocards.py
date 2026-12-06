"""Information cards: points, stat, number, timeline, checklist, compare, qa, summary.

All use the shared 4:3 frame from cards.py. Each card picks the largest text size that still fits above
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
    note = str(c.get("note") or "")
    lf, nf, sf = F.get("bold", 38), F.get("medium", 32), F.get("semibold", 32)
    gap = 18
    tw = (W - 2 * M - gap * (len(subs) - 1)) // len(subs) if subs else 0
    for vs, maxl in ((120, 2), (104, 2), (92, 2), (80, 1), (72, 1)):
        vf, vt = fit_line(d, F, "extrabold", str(c.get("value", "")), vs, 64, W - 2 * M - 90, -4)
        llines = wrap(d, str(c.get("label", "")), lf, W - 2 * M - 90, TR)[:maxl]
        box_h = 36 + int(vf.size * 1.28) + 50 * len(llines) + 26
        nlines = wrap(d, note, nf, W - 2 * M, TR)[:1] if note else []
        lab_lines = [wrap(d, str(s.get("label", "")), sf, tw - 40, TR)[:maxl] for s in subs]
        th = 28 + 56 + 10 + 42 * max((len(x) for x in lab_lines), default=0) + 18
        need = box_h + 18 + 46 * len(nlines) + ((10 + th) if subs else 0)
        if y + need <= LIMIT:
            break
    d.rounded_rectangle([M, y, W - M, y + box_h], radius=30, fill=WHITE, outline=LINE, width=BOX)
    vy = y + 30
    vw = tlen(d, vt, vf, -4)
    d.rectangle([M + 40, vy + vf.size * 1.12, M + 50 + vw, vy + vf.size * 1.22], fill=YEL)
    dtext(d, M + 44, vy, vt, vf, BLUE_TEXT, tr=-4)
    ly = vy + int(vf.size * 1.3) + 6
    for ln in llines:
        dtext(d, M + 44, ly, ln, lf, NAVY, tr=TR)
        ly += 50
    y += box_h + 18
    for ln in nlines:
        dtext(d, M + 6, y, ln, nf, GRAY, tr=TR)
        y += 46
    if subs:
        y += 10
        for i, s in enumerate(subs):
            x = M + i * (tw + gap)
            d.rounded_rectangle([x, y, x + tw, y + th], radius=24, fill=BLUE_TINT)
            vf2, vt2 = fit_line(d, F, "extrabold", str(s["value"]), 52, 36, tw - 40, -1.5)
            dtext(d, x + 20, y + 26, vt2, vf2, BLUE_TEXT, tr=-1.5)
            yy = y + 30 + vf2.size + 12
            for ln in lab_lines[i]:
                dtext(d, x + 20, yy, ln, sf, NAVY, tr=TR)
                yy += 42
        y += th
    return _finish(img, d, F, c, page, total, path, y)


# ---------------------------------------------------------------- timeline (date column + text)
def timeline_card(F: Fonts, c: dict, cat: str, page: int, total: int, path: Path) -> Path:
    items = [i for i in (c.get("items") or []) if isinstance(i, dict) and i.get("text")][:4]
    for size in (42, 40, 38, 36, 34, 32):
        img, d, y0 = _start(F, cat, c)
        tf, sf = F.get("bold", size), F.get("medium", max(28, size - 6))
        lh, slh = int(size * 1.28), int(max(28, size - 6) * 1.3)
        df = F.get("bold", 34)
        lx = M + 18
        dcol = min(300, max((tlen(d, str(it.get("date", "")), df, TR) for it in items), default=120) + 44)
        tx = lx + 40 + dcol + 26
        textw = W - M - tx
        gap = 24
        y = y0
        rows = []
        for it in items:
            lines = wrap(d, str(it["text"]), tf, textw, TR)[:3]
            sub = wrap(d, str(it.get("sub") or ""), sf, textw, TR)[:2] if it.get("sub") else []
            h = max(60, 6 + lh * len(lines) + slh * len(sub))
            rows.append((it, lines, sub, y, h))
            y += h + gap
        if y - gap <= LIMIT or size == 32:
            break
    slack = LIMIT - (y - gap)
    if 0 < slack < 300 and len(rows) > 1:
        extra = min(50, slack // (len(rows) - 1))
        rows = [(it, ln, sb, ry + k * extra, h) for k, (it, ln, sb, ry, h) in enumerate(rows)]
    if rows:
        d.line([lx, rows[0][3] + 30, lx, rows[-1][3] + 30], fill=NAVY, width=4)
    for it, lines, sub, ry, h in rows:
        now = bool(it.get("now"))
        d.ellipse([lx - 18, ry + 12, lx + 18, ry + 48], fill=YEL if now else NAVY, outline=NAVY, width=4)
        dfit, dt = fit_line(d, F, "bold", str(it.get("date", "")), 34, 28, dcol - 40, TR)
        dw = tlen(d, dt, dfit, TR)
        d.rounded_rectangle([lx + 40, ry, lx + 40 + dw + 40, ry + 60], radius=30, fill=YEL if now else NAVY)
        dtext(d, lx + 60, ry + 30 - dfit.size * 0.62, dt, dfit, NAVY if now else WHITE, tr=TR)
        ty = ry + 4
        for ln in lines:
            dtext(d, tx, ty, ln, tf, NAVY, tr=TR)
            ty += lh
        for ln in sub:
            dtext(d, tx, ty, ln, sf, GRAY, tr=TR)
            ty += slh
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
    if labeled:  # 라벨 없는 2칸 행은 라벨 칸을 비워 두어, 첫 값이 라벨과 왼쪽 칸에 두 번 그려지지 않게 한다
        rows = [[""] + list(r) if len(r) == 2 else r for r in rows]
    img, d, y = _start(F, cat, c)
    x0, x1 = M, W - M
    lab_w = 210 if labeled else 0
    col_w = int((x1 - x0 - lab_w) * 0.45)
    col_r = (x1 - x0 - lab_w) - col_w
    head_h = 76
    for size in (42, 40, 38, 36, 34, 32):
        lf_, rf_, labf = F.get("semibold", size), F.get("extrabold", size), F.get("bold", max(30, size - 6))
        lh = int(size * 1.26)
        heights = []
        for r in rows:
            n = max(len(wrap(d, str(r[-2]), lf_, col_w - 44, TR)[:3]), len(wrap(d, str(r[-1]), rf_, col_r - 44, TR)[:3]))
            if labeled:
                n = max(n, len(wrap(d, str(r[0]), labf, lab_w - 36, TR)[:3]))
            heights.append(28 + lh * n)
        if y + head_h + sum(heights) <= LIMIT or size == 32:
            break
    slack = LIMIT - (y + head_h + sum(heights))
    if 0 < slack < 300 and heights:
        heights = [h + min(40, slack // len(heights)) for h in heights]
    total_h = head_h + sum(heights)
    lx, rx = x0 + lab_w, x0 + lab_w + col_w
    d.rounded_rectangle([x0, y, x1, y + total_h], radius=28, fill=WHITE, outline=LINE, width=BOX)
    d.rounded_rectangle([rx, y, x1, y + total_h], radius=28, fill=BLUE_TINT)
    d.rectangle([rx, y, rx + 28, y + total_h], fill=BLUE_TINT)
    d.rounded_rectangle([x0, y, x1, y + total_h], radius=28, outline=LINE, width=BOX)
    hf = F.get("extrabold", 36)
    for text, cx, fill, color in ((str(c.get("left") or "이전"), lx + col_w / 2, LABEL_BG, NAVY),
                                  (str(c.get("right") or "이후"), rx + col_r / 2, BLUE_BG, WHITE)):
        tw = d.textlength(text, font=hf)
        d.rounded_rectangle([cx - tw / 2 - 22, y + 14, cx + tw / 2 + 22, y + head_h - 14], radius=24, fill=fill)
        d.text((cx, y + head_h / 2), text, font=hf, fill=color, anchor="mm")
    yy = y + head_h
    for r, h in zip(rows, heights):
        d.line([x0 + 14, yy, x1 - 14, yy], fill=LINE, width=3)
        if labeled:
            ty = yy + 14
            for ln in wrap(d, str(r[0]), labf, lab_w - 36, TR)[:3]:
                dtext(d, x0 + 22, ty, ln, labf, GRAY, tr=TR)
                ty += lh
        for v, cx, f, color, cw in ((r[-2], lx, lf_, NAVY, col_w), (r[-1], rx, rf_, BLUE_TEXT, col_r)):
            ty = yy + 14
            for ln in wrap(d, str(v), f, cw - 44, TR)[:3]:
                dtext(d, cx + 22, ty, ln, f, color, tr=TR)
                ty += lh
        yy += h
    return _finish(img, d, F, c, page, total, path, y + total_h)


# ---------------------------------------------------------------- qa
def qa_card(F: Fonts, c: dict, cat: str, page: int, total: int, path: Path) -> Path:
    pairs = [p for p in (c.get("pairs") or []) if isinstance(p, dict) and p.get("q")][:2]
    if not pairs and c.get("q"):
        pairs = [{"q": c.get("q"), "a": c.get("a", "")}]
    c = dict(c, title=c.get("title") or "자주 묻는 질문")
    done = False
    for use in ([pairs, pairs[:1]] if len(pairs) > 1 else [pairs]):
        for qs, as_ in ((42, 38), (40, 36), (38, 34), (36, 32), (34, 30), (32, 28)):
            img, d, y0 = _start(F, cat, c)
            qf, af = F.get("bold", qs), F.get("semibold", as_)
            alh = int(as_ * 1.45)
            y = y0
            blocks = []
            for p in use:
                ql = wrap(d, str(p["q"]), qf, W - 2 * M - 130, TR)[:2]
                al = wrap(d, str(p.get("a", "")), af, W - 2 * M - 130, TR)[:4]
                qh = 28 + int(qs * 1.28) * len(ql)
                ah = 24 + alh * len(al)
                blocks.append((ql, al, y, qh, ah))
                y += qh + ah + 20
            if y - 20 <= LIMIT:
                done = True
                break
        if done:
            break
    slack = LIMIT - (blocks[-1][2] + blocks[-1][3] + blocks[-1][4]) if blocks else 0
    if 0 < slack < 300:
        blocks = [(ql, al, by + slack // 2, qh, ah) for ql, al, by, qh, ah in blocks]
    for ql, al, by, qh, ah in blocks:
        d.rounded_rectangle([M, by, W - M, by + qh + ah], radius=26, fill=WHITE, outline=LINE, width=BOX)
        d.rounded_rectangle([M, by, W - M, by + qh], radius=26, fill=BLUE_TINT)
        d.rectangle([M + BOX, by + qh - 26, W - M - BOX, by + qh], fill=BLUE_TINT)
        for ch, yy, fill, color in (("Q", by + qh / 2, BLUE_BG, WHITE), ("A", by + qh + 12 + alh / 2, YEL, NAVY)):
            d.ellipse([M + 26, yy - 28, M + 82, yy + 28], fill=fill)
            d.text((M + 54, yy), ch, font=F.get("extrabold", 34), fill=color, anchor="mm")
        ty = by + 14
        for ln in ql:
            dtext(d, M + 104, ty, ln, qf, NAVY, tr=TR)
            ty += int(qf.size * 1.28)
        ty = by + qh + 12
        for ln in al:
            dtext(d, M + 104, ty, ln, af, NAVY, tr=TR)
            ty += alh
    end = blocks[-1][2] + blocks[-1][3] + blocks[-1][4] if blocks else y0
    return _finish(img, d, F, c, page, total, path, end)


# ---------------------------------------------------------------- summary (2x2 key facts)
def summary_card(F: Fonts, c: dict, cat: str, page: int, total: int, path: Path) -> Path:
    items = [i for i in (c.get("items") or []) if isinstance(i, dict) and i.get("value")][:4]
    c = dict(c, title=c.get("title") or "한눈에 정리")
    img, d, y = _start(F, cat, c)
    gap = 20
    tw = (W - 2 * M - gap) // 2
    rows_n = (len(items) + 1) // 2
    th = min(300, (LIMIT - y - gap * (rows_n - 1)) // max(1, rows_n))
    lf = F.get("bold", 32)
    maxl = 2 if th >= 240 else 1
    for i, it in enumerate(items):
        x = M + (i % 2) * (tw + gap)
        yy = y + (i // 2) * (th + gap)
        d.rounded_rectangle([x, yy, x + tw, yy + th], radius=26, fill=WHITE, outline=LINE, width=BOX)
        d.rounded_rectangle([x + 26, yy + 26, x + 38, yy + 64], radius=6, fill=BLUE)
        for k, ln in enumerate(wrap(d, str(it.get("label", "")), lf, tw - 80, TR)[:maxl]):
            dtext(d, x + 54, yy + 24 + k * 44, ln, lf, GRAY, tr=TR)
        vf, vt = fit_line(d, F, "extrabold", str(it["value"]), 64, 40, tw - 52, -2)
        dtext(d, x + 26, yy + th - 26 - vf.size * 1.1, vt, vf, BLUE_TEXT if i % 3 == 0 else NAVY, tr=-2)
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

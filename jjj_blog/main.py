"""Entry point: python -m jjj_blog [--sample] [--date YYYY-MM-DD] [--week] [--rerender DIR] [--no-notify]

One run = one blog post (--week: Mon/Wed/Fri posts of the coming week, for Naver scheduled publishing). Output goes to output/YYYY-MM-DD/ (or output_sample/ with --sample).
This program never logs in to or posts on Naver. A person pastes and publishes.
"""
from __future__ import annotations

import argparse
import json
import os
import traceback
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from . import archive, cards, checks, comic, compose, config, infocards, ledger, notify, research

READY, CHECK, DUP, BLOCK, SKIP = "준비됨", "확인 필요", "중복 의심", "게시 금지", "주제 없음"
EMOJI = {READY: "✅", CHECK: "⚠️", DUP: "🔁", BLOCK: "⛔", SKIP: "⏸️"}


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and v and k not in os.environ:
            os.environ[k] = v


def today_kst(override: str | None) -> date:
    if override:
        return date.fromisoformat(override)
    return datetime.now(ZoneInfo(config.TIMEZONE)).date()


def unique_dir(base: Path) -> Path:
    if not base.exists():
        return base
    n = 2
    while (base.parent / f"{base.name}-{n}").exists():
        n += 1
    return base.parent / f"{base.name}-{n}"


def _strip_marks(v):
    """Text drawn on cards and webtoon panels: emphasis marks (**, ==, __) would show up literally."""
    if isinstance(v, str):
        return compose.plain(v)
    if isinstance(v, list):
        return [_strip_marks(x) for x in v]
    if isinstance(v, dict):
        return {k: _strip_marks(x) for k, x in v.items()}
    return v


def normalize(raw: dict) -> dict:
    d = dict(raw)
    d["skip"] = bool(d.get("skip"))
    d["category"] = d.get("category") if d.get("category") in config.CATEGORIES else "현장 꿀팁"
    for k in ("what", "when_who", "todo", "hashtags", "numbers", "sources", "rejected", "faq"):
        v = d.get(k)
        d[k] = [] if v is None else ([v] if isinstance(v, (str, dict)) else list(v))
    for k in ("topic", "title", "hook", "key_line", "closing", "skip_reason"):
        d[k] = str(d.get(k) or "").strip()
    d["title"] = compose.plain(d["title"])
    for k in ("card", "cards", "comic"):
        if d.get(k) is not None:
            d[k] = _strip_marks(d[k])

    def nl(s) -> str:
        return str(s or "").replace("\\n", "\n").strip()

    c = dict(d.get("card") or {})
    c["title"] = nl(c.get("title") or d["title"])
    c["todo_title"] = nl(c.get("todo_title") or "현장에서\n할 일")
    for k in ("points", "todo_points", "source_points"):
        v = c.get(k)
        c[k] = [v] if isinstance(v, str) else [str(x) for x in (v or []) if x]
    for k in ("caption1", "caption2", "caption3"):
        c[k] = str(c.get(k) or "").strip()
    num = c.get("number")
    c["number"] = num if isinstance(num, dict) and num.get("before") and num.get("after") else None
    d["card"] = c

    d["format"] = d.get("format") if d.get("format") in config.FORMATS else "newsletter"
    cm = d.get("comic") if isinstance(d.get("comic"), dict) else {}
    panels = []
    for p in cm.get("panels") or []:
        if not isinstance(p, dict):
            continue
        lines = [{"who": str(x.get("who") or config.MASCOT_NAME), "text": nl(x.get("text"))}
                 for x in (p.get("lines") or []) if isinstance(x, dict) and x.get("text")]
        board = p.get("board") if isinstance(p.get("board"), dict) and p["board"].get("title") else None
        panels.append({"narration": nl(p.get("narration")), "mood": str(p.get("mood") or "기본"),
                       "lines": lines, "cast": [str(x) for x in (p.get("cast") or [])],
                       "shot": str(p.get("shot") or ""), "bg": str(p.get("bg") or ""),
                       "board": {"title": nl(board.get("title")), "text": nl(board.get("text"))} if board else None})
    d["comic"] = {"title": nl(cm.get("title") or c["title"]), "subtitle": nl(cm.get("subtitle")), "panels": panels}
    if d["format"] == "webtoon" and len(panels) < 3:
        d["format"] = "newsletter"
    t = d.get("summary_table") if isinstance(d.get("summary_table"), dict) else {}
    rows = [[str(x) for x in r] for r in (t.get("rows") or []) if isinstance(r, list)]
    d["summary_table"] = {"title": str(t.get("title") or ""), "headers": [str(x) for x in (t.get("headers") or [])],
                          "rows": rows} if rows else {}
    info = []
    for c in d.get("cards") or []:
        if not isinstance(c, dict) or c.get("type") not in infocards.TYPES:
            continue
        c = {k: (nl(v) if isinstance(v, str) else v) for k, v in c.items()}
        if c["type"] in ("points", "checklist"):
            c["items"] = [x if isinstance(x, dict) else nl(x) for x in (c.get("items") or []) if x]
        info.append(c)
    d["cards"] = info[:7]
    v = d.get("safety")
    d["safety"] = [] if not v else ([v] if isinstance(v, str) else [str(x) for x in v if x])
    for k in ("next_teaser", "comment_question"):
        d[k] = str(d.get(k) or "").strip()
    return d


def produce(today: date, recent: list[dict], client, written_on: date | None = None) -> tuple[dict, dict, list[str]]:
    """Research (with one retry if the topic duplicates), then fix banned words once."""
    system = config.PROMPT_PATH.read_text(encoding="utf-8")
    usage = research.empty_usage()
    notes: list[str] = []
    exclude: list[str] = []
    data: dict = {}
    for attempt in (1, 2):
        user = research.build_user_message(today, recent, exclude, written_on)
        raw_data, u, _ = research.research_once(client, system, user)
        research.add_usage(usage, u)
        data = normalize(raw_data)
        if data["skip"]:
            return data, usage, notes
        sim, hit = checks.most_similar(data["topic"], data["title"], recent)
        if hit and sim >= config.DUP_THRESHOLD and attempt == 1:
            notes.append(f"처음 고른 '{data['topic']}'이 지난 글 '{hit['title']}'과 겹쳐(유사도 {sim:.2f}) 다시 조사했습니다.")
            exclude.append(data["topic"])
            continue
        break
    hits = checks.scan(config.BANNED_PATTERNS, checks.prose_strings(data))
    if hits:
        notes.append(f"금지 표현({', '.join(hits)})이 나와 문장을 한 번 고쳐 썼습니다.")
        fixed, u = research.rewrite_banned(client, data, hits)
        research.add_usage(usage, u)
        data = normalize(fixed)
    return data, usage, notes


def judge(data: dict, recent: list[dict]) -> dict:
    prose = checks.prose_strings(data)
    r = {
        "banned": checks.scan(config.BANNED_PATTERNS, prose),
        "caution": checks.scan(config.CAUTION_PATTERNS, prose),
        "primary": [s for s in data["sources"] if checks.is_primary(s.get("url", ""))],
        "nonprimary": [s for s in data["sources"] if not checks.is_primary(s.get("url", ""))],
        "bad_numbers": [n for n in data["numbers"] if not checks.is_primary(n.get("source_url", ""))],
        "title_len": len(data["title"]),
    }
    r["sim"], r["sim_hit"] = checks.most_similar(data["topic"], data["title"], recent)
    if r["banned"] or not r["primary"]:
        r["status"] = BLOCK
    elif r["sim_hit"] and r["sim"] >= config.DUP_THRESHOLD:
        r["status"] = DUP
    elif r["caution"] or r["nonprimary"] or r["bad_numbers"] or r["title_len"] > config.TITLE_MAX:
        r["status"] = CHECK
    else:
        r["status"] = READY
    return r


def render(data: dict, run_dir: Path, today: date | None = None) -> tuple[list[Path], str]:
    F = cards.Fonts()
    for old in run_dir.glob("card_*.jpg"):
        old.unlink()
    info = data.get("cards") or []
    if data["format"] == "webtoon":
        cm = data["comic"]
        seq = [comic.title_panel(F, "직직툰", cm["title"], cm["subtitle"], run_dir / "card_1.jpg")]
        for p in cm["panels"][:10]:
            seq.append(comic.panel(F, p, run_dir / f"card_{len(seq) + 1}.jpg"))
        for k, c in enumerate(info[:3], 1):  # summary cards after the comic
            seq.append(infocards.render(F, c, "직직툰 정리", k, len(info[:3]), run_dir / f"card_{len(seq) + 1}.jpg"))
        comic.build_strip(seq, run_dir / "strip.jpg")
        return seq, F.describe()
    c = data["card"]
    if not info:  # older JSON without "cards": build the same middle cards from the "card" fields
        cat2, title2 = compose.CARD2.get(data["category"], compose.CARD2["현장 꿀팁"])
        info = [{"type": "points", "title": title2, "items": c["points"], "caption": c["caption2"] or "핵심만 정리했어요"}]
        if c["number"]:
            n = c["number"]
            info.append({"type": "number", "title": str(n.get("label") or "숫자로 보기"), "before": n["before"],
                         "after": n["after"], "caption": str(n.get("caption") or "숫자로 한눈에")})
        info.append({"type": "checklist", "title": c["todo_title"], "items": c["todo_points"],
                     "caption": c["caption3"] or "순서대로만 하면 됩니다"})
    kicker = f"부울경 건설현장 · {today.strftime('%Y.%m.%d')}" if today else "부울경 건설현장"
    total = len(info) + 2
    seq = [cards.card(F, data["category"], c["title"], [], c["caption1"] or "이번 달 현장에서 꼭 확인하세요",
                      1, total, run_dir / "card_1.jpg", kicker=kicker)]
    for k, ic in enumerate(info, 2):
        seq.append(infocards.render(F, ic, data["category"], k, total, run_dir / f"card_{k}.jpg"))
    src = c["source_points"][:3] or [s.get("org", "") for s in data["sources"]][:3]
    seq.append(cards.source_card(F, src, total, total, run_dir / f"card_{total}.jpg"))
    cards.build_strip(seq, run_dir / "strip.jpg")
    return seq, F.describe()


def write_review(run_dir: Path, today: date, data: dict, r: dict, usage: dict, notes: list[str],
                 images: list[Path], fonts: str, sample: bool) -> None:
    title = compose.full_title(data, today)
    L = [f"# 검수표 ({today.isoformat()})", "", f"**상태: {EMOJI[r['status']]} {r['status']}**", ""]
    if sample:
        L += ["> 샘플 실행입니다. 실제 글이 아니므로 올리지 마세요.", ""]
    L += [f"- 형식: {'웹툰(직직툰)' if data['format'] == 'webtoon' else '뉴스레터'}", f"- 분류: {data['category']}", f"- 주제: {data['topic']}", f"- 제목: {title} ({r['title_len']}자, {config.TITLE_MAX}자 이내 권장)", ""]
    L += ["## 자동 검사", ""]
    L.append("- 금지 표현: " + ("통과" if not r["banned"] else "발견 " + ", ".join(r["banned"]) + " → 게시 금지"))
    L.append("- 주의 표현(사람이 문맥 확인): " + (", ".join(r["caution"]) if r["caution"] else "없음"))
    L.append(f"- 1차 출처: {len(r['primary'])}개" + ("" if r["primary"] else " → 1차 출처가 없어 게시 금지"))
    if r["nonprimary"]:
        L.append("- 1차 출처가 아닌 링크(빼거나 1차 출처로 바꾸기): " + ", ".join(s.get("url", "") for s in r["nonprimary"]))
    if r["sim_hit"]:
        L.append(f"- 가장 비슷한 지난 글: {r['sim_hit']['date']} 「{r['sim_hit']['title']}」 (유사도 {r['sim']:.2f}, {config.DUP_THRESHOLD} 이상이면 중복 의심)")
    else:
        L.append("- 중복: 지난 8주 기록과 겹치지 않음")
    L.append(f"- 사진: 프로그램이 그린 이미지 {len(images)}장과 strip.jpg 1장 (뉴스 사진·실존 인물 없음)")
    L.append(f"- 사용 글꼴: {fonts}")
    if notes:
        L += ["", "## 실행 중 처리한 일", ""] + [f"- {n}" for n in notes]
    L += ["", "## 숫자와 출처 대조 (원문을 열어 한 번씩 확인)", "", "| 숫자 | 의미 | 출처 | 1차 출처 |", "|---|---|---|---|"]
    for n in data["numbers"]:
        ok = "예" if checks.is_primary(n.get("source_url", "")) else "아니오"
        L.append(f"| {n.get('value', '')} | {n.get('meaning', '')} | {n.get('source_url', '')} | {ok} |")
    if not data["numbers"]:
        L.append("| (숫자 없음) | | | |")
    L += ["", "## 출처", ""] + [f"- {s.get('org', '')}, 「{s.get('title', '')}」 {s.get('url', '')} ({s.get('license', '')})" for s in data["sources"]]
    if data["rejected"]:
        L += ["", "## 버린 후보", ""] + [f"- {x.get('topic', '')}: {x.get('reason', '')}" for x in data["rejected"] if isinstance(x, dict)]
    cost = research.estimate_cost(usage, config.MODEL)
    if usage.get("input_tokens"):
        L += ["", "## 비용(추정)", "",
              f"- 모델 {config.MODEL}, 입력 {usage['input_tokens']:,} 토큰, 출력 {usage['output_tokens']:,} 토큰, "
              f"검색 {usage['web_search_requests']}회, 원문 열기 {usage['web_fetch_requests']}회"
              + (f" → 약 ${cost:.2f}" if cost is not None else "")]
    L += ["", "## 올리는 법", "",
          "1. 숫자와 출처 대조표를 원문과 한 번 확인한다.",
          "2. post.html을 브라우저로 열고 [제목 복사] → 네이버 제목 칸, [본문 복사] → 본문 칸에 붙여넣는다. 사진도 함께 들어간다.",
          f"3. 사진이 안 들어가면 {compose.IMAGE_MARK} 자리에 card_1~card_{len(images)}.jpg를 순서대로 올린다.",
          "4. 카테고리를 고르고, 발행 옆 ▾에서 '예약'으로 날짜·시간을 지정해 발행한다."]
    (run_dir / "review.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def publish_label(d: date) -> str:
    return f"{d.isoformat()}({research.WEEKDAYS[d.weekday()]}) {config.PUBLISH_TIME}"


def write_outputs(data: dict, today: date, run_dir: Path, publish_at: str) -> tuple[list[Path], str]:
    images, fonts = render(data, run_dir, today)
    (run_dir / "post.txt").write_text(compose.compose_text(data, today, len(images)), encoding="utf-8")
    (run_dir / "post.html").write_text(compose.compose_html(data, today, images, publish_at), encoding="utf-8")
    return images, fonts


def run_one(today: date, args, written_on: date | None = None, publish_at: str = "") -> tuple[str, Path, str]:
    """Make one post. Returns (status, folder, title)."""
    out_root = config.SAMPLE_OUTPUT_DIR if args.sample else config.OUTPUT_DIR
    run_dir = unique_dir(out_root / today.isoformat())
    run_dir.mkdir(parents=True)
    ledger_path = out_root / "ledger.md"
    recent = ledger.read_recent(ledger_path, today, config.LEDGER_WINDOW_DAYS)
    say = (lambda m, files=None: None) if (args.no_notify or args.sample) else notify.discord
    print(f"[시작] {today} / 결과 폴더: {run_dir}")

    try:
        if args.sample:
            src = config.SAMPLE_WEBTOON_JSON if getattr(args, "sample_webtoon", False) else config.SAMPLE_JSON
            data, usage, notes = normalize(json.loads(src.read_text(encoding="utf-8"))), research.empty_usage(), []
        else:
            data, usage, notes = produce(today, recent, research.make_client(), written_on)
        (run_dir / "raw.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

        if data["skip"]:
            (run_dir / "review.md").write_text(
                f"# 검수표 ({today.isoformat()})\n\n**상태: {EMOJI[SKIP]} {SKIP}**\n\n- 이유: {data['skip_reason']}\n", encoding="utf-8")
            print(f"[완료] 쓸 주제가 없습니다: {data['skip_reason']}")
            say(f"{EMOJI[SKIP]} 직직직 블로그 ({today}): 쓸 주제가 없습니다. 이유: {data['skip_reason']}")
            return SKIP, run_dir, ""

        r = judge(data, recent)
        images, fonts = write_outputs(data, today, run_dir, publish_at)
        write_review(run_dir, today, data, r, usage, notes, images, fonts, args.sample)
        ledger.append(ledger_path, {
            "date": today.isoformat(), "status": r["status"], "category": data["category"], "title": data["title"],
            "topic": data["topic"], "sources": " ".join(s.get("url", "") for s in r["primary"]),
        })
        title = compose.full_title(data, today)
        print(f"[완료] {EMOJI[r['status']]} {r['status']}: {title}")
        guide = ("post.html을 열어 [제목 복사]·[본문 복사]로 네이버에 붙여넣고 예약 발행하세요."
                 if r["status"] in (READY, CHECK) else "검수표(review.md)를 먼저 확인하세요. 이 상태로는 올리지 않습니다.")
        say(f"{EMOJI[r['status']]} 직직직 블로그 글 준비 ({today})\n제목: {title}\n상태: {r['status']}\n"
            + (f"예약: {publish_at}\n" if publish_at else "")
            + f"폴더: {notify.folder_link(run_dir.name)}\n{guide}",
            files=[run_dir / "strip.jpg", run_dir / "post.txt"] if r["status"] in (READY, CHECK) else None)
        return r["status"], run_dir, title
    except Exception as e:
        (run_dir / "error.txt").write_text(traceback.format_exc(), encoding="utf-8")
        print(f"[실패] {e}")
        say(f"❌ 직직직 블로그 글 만들기 실패 ({today}): {e}")
        return "실패", run_dir, ""


def week_dates(today: date) -> list[date]:
    monday = today + timedelta(days=7 - today.weekday())
    return [monday + timedelta(days=k) for k in config.WEEK_DAYS]


def write_week_page(out_root: Path, monday: date, rows: list[tuple[date, str, Path, str]]) -> Path:
    import html as h
    items = []
    for d, status, folder, title in rows:
        emoji = EMOJI.get(status, "❌")
        ok = status in (READY, CHECK)
        link = f'<a href="{folder.name}/post.html">post.html 열기</a>' if ok else f'<a href="{folder.name}/review.md">검수표 보기</a>'
        items.append(f"<tr><td><b>{h.escape(publish_label(d))}</b></td><td>{emoji} {h.escape(status)}</td>"
                     f"<td>{h.escape(title or '-')}</td><td>{link}</td></tr>")
    page = out_root / f"week_{monday.isoformat()}.html"
    page.write_text(f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>직직직 {monday} 주간 글</title>
<style>body{{font-family:"Malgun Gothic",sans-serif;background:#f5f3ee;padding:24px;color:#1f2933}}
.box{{max-width:900px;margin:0 auto 16px;background:#fff;border-radius:16px;padding:20px 24px}}
table{{border-collapse:collapse;width:100%}}td{{border-bottom:1px solid #eee;padding:12px 8px}}</style></head><body>
<div class="box"><p><a href="index.html">← 순번별 콘텐츠 전체 보기</a></p><h2>직직직 블로그 · {monday} 주간 예약 발행</h2>
<p>한 편씩 post.html을 열어 <b>[제목 복사] → 제목 칸</b>, <b>[본문 복사] → 본문 칸</b>에 붙여넣고, 발행 옆 ▾ → <b>예약</b>에 아래 날짜·시간을 넣습니다. ⛔·🔁 글은 올리지 않습니다.</p>
<table>{''.join(items)}</table></div></body></html>
""", encoding="utf-8")
    return page


def rerender(folder: Path) -> int:
    data = normalize(json.loads((folder / "raw.json").read_text(encoding="utf-8")))
    today = date.fromisoformat(folder.name[:10])
    images, _ = write_outputs(data, today, folder, publish_label(today))
    print(f"[완료] 이미지 {len(images)}장과 post.html을 다시 만들었습니다: {folder}")
    update_index(folder.parent)
    return 0


def update_index(out_root: Path) -> None:
    """Rebuild output/index.html (content page in posting order). Never fails the run."""
    try:
        print(f"[목록] {archive.build(out_root)}")
    except Exception as e:  # the posts matter more than the index page
        print(f"[목록 실패] {e}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="jjj_blog", description="직직직 네이버 블로그 글과 카드 이미지를 만든다.")
    ap.add_argument("--sample", action="store_true", help="API 없이 샘플 데이터로 만든다(output_sample 폴더)")
    ap.add_argument("--sample-webtoon", action="store_true", help="--sample과 함께: 웹툰 샘플로 만든다")
    ap.add_argument("--date", help="날짜를 직접 지정한다(YYYY-MM-DD)")
    ap.add_argument("--week", action="store_true", help="다음 주 월·수·금 글 3편을 한 번에 만든다(네이버 예약 발행용)")
    ap.add_argument("--rerender", metavar="DIR", help="결과 폴더의 raw.json으로 이미지와 post.html만 다시 만든다(API 안 씀)")
    ap.add_argument("--no-notify", action="store_true", help="디스코드 알림을 보내지 않는다")
    ap.add_argument("--index", action="store_true", help="순번별 콘텐츠 페이지(output/index.html)만 다시 만든다(API 안 씀)")
    args = ap.parse_args(argv)

    load_dotenv(config.ROOT / ".env")
    if args.rerender:
        return rerender(Path(args.rerender))
    out_root = config.SAMPLE_OUTPUT_DIR if args.sample else config.OUTPUT_DIR
    if args.index:
        print(f"[목록] {archive.build(out_root)}")
        return 0
    today = today_kst(args.date)
    if not args.week:
        status, _, _ = run_one(today, args)
        update_index(out_root)
        return 1 if status == "실패" else 0

    rows = []
    for d in week_dates(today):
        if (out_root / d.isoformat() / "post.html").exists() and not args.sample:
            print(f"[건너뜀] {d}는 이미 만들어져 있습니다.")
            folder = out_root / d.isoformat()
            first = (folder / "review.md").read_text(encoding="utf-8").split("상태: ", 1)[-1].split("**")[0]
            st = first.split(" ", 1)[-1].strip()
            rows.append((d, st, folder, json.loads((folder / "raw.json").read_text(encoding="utf-8")).get("title", "")))
            continue
        status, folder, title = run_one(d, args, written_on=today, publish_at=publish_label(d))
        rows.append((d, status, folder, title))
    page = write_week_page(out_root, week_dates(today)[0], rows)
    print(f"[주간 완료] {page}")
    update_index(out_root)
    return 1 if any(r[1] == "실패" for r in rows) else 0

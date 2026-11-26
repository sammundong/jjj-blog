"""Entry point: python -m jjj_blog [--sample] [--date YYYY-MM-DD] [--no-notify]

One run = one blog post. Output goes to output/YYYY-MM-DD/ (or output_sample/ with --sample).
This program never logs in to or posts on Naver. A person pastes and publishes.
"""
from __future__ import annotations

import argparse
import json
import os
import traceback
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from . import cards, checks, compose, config, ledger, notify, research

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


def normalize(raw: dict) -> dict:
    d = dict(raw)
    d["skip"] = bool(d.get("skip"))
    d["category"] = d.get("category") if d.get("category") in config.CATEGORIES else "현장 꿀팁"
    for k in ("what", "when_who", "todo", "hashtags", "numbers", "sources", "rejected", "faq"):
        v = d.get(k)
        d[k] = [] if v is None else ([v] if isinstance(v, (str, dict)) else list(v))
    for k in ("topic", "title", "hook", "key_line", "closing", "skip_reason"):
        d[k] = str(d.get(k) or "").strip()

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
    return d


def produce(today: date, recent: list[dict], client) -> tuple[dict, dict, list[str]]:
    """Research (with one retry if the topic duplicates), then fix banned words once."""
    system = config.PROMPT_PATH.read_text(encoding="utf-8")
    usage = research.empty_usage()
    notes: list[str] = []
    exclude: list[str] = []
    data: dict = {}
    for attempt in (1, 2):
        user = research.build_user_message(today, recent, exclude)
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


def render(data: dict, run_dir: Path) -> tuple[list[Path], str]:
    F = cards.Fonts()
    c = data["card"]
    total = 4 + (1 if c["number"] else 0)
    seq: list[Path] = []

    def nxt() -> tuple[int, Path]:
        return len(seq) + 1, run_dir / f"card_{len(seq) + 1}.jpg"

    page, p = nxt()
    seq.append(cards.card(F, data["category"], c["title"], [], c["caption1"] or "이번 달 현장에서 꼭 확인하세요",
                          page, total, p, highlight_last=True, mascot=True))
    cat2, title2 = compose.CARD2.get(data["category"], compose.CARD2["현장 꿀팁"])
    page, p = nxt()
    seq.append(cards.card(F, cat2, title2, c["points"][:3], c["caption2"] or "핵심만 정리했어요", page, total, p))
    if c["number"]:
        n = c["number"]
        page, p = nxt()
        seq.append(cards.number_card(F, "숫자로 보기", str(n.get("label") or "숫자로 보기"), str(n["before"]),
                                     str(n["after"]), str(n.get("caption") or "숫자로 한눈에"), page, total, p))
    page, p = nxt()
    seq.append(cards.card(F, "현장에서 할 일", c["todo_title"], c["todo_points"][:3], c["caption3"] or "순서대로만 하면 됩니다",
                          page, total, p))
    src = c["source_points"][:2] or [s.get("org", "") for s in data["sources"]][:2]
    page, p = nxt()
    seq.append(cards.card(F, "출처·안내", "자세한 내용은\n원문에서", src + ["직직직 블로그에 전문 정리"],
                          "공고는 직직직에서 무료로", page, total, p, mascot=True))
    cards.build_strip(seq, run_dir / "strip.jpg")
    return seq, F.describe()


def write_review(run_dir: Path, today: date, data: dict, r: dict, usage: dict, notes: list[str],
                 images: list[Path], fonts: str, sample: bool) -> None:
    title = compose.full_title(data, today)
    L = [f"# 검수표 ({today.isoformat()})", "", f"**상태: {EMOJI[r['status']]} {r['status']}**", ""]
    if sample:
        L += ["> 샘플 실행입니다. 실제 글이 아니므로 올리지 마세요.", ""]
    L += [f"- 분류: {data['category']}", f"- 주제: {data['topic']}", f"- 제목: {title} ({r['title_len']}자, {config.TITLE_MAX}자 이내 권장)", ""]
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
    L.append(f"- 사진: 프로그램이 그린 카드 {len(images)}장과 strip.jpg 1장 (뉴스 사진·실존 인물 없음)")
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
          "1. post.html을 브라우저로 열고 [본문 복사]를 누른 뒤 네이버 글쓰기에 붙여넣는다. 서식이 안 따라오면 post.txt를 복사한다.",
          f"2. {compose.IMAGE_MARK} 줄을 지우고, 그 자리에 strip.jpg를 올린다. 사이사이에 넣고 싶으면 card_1~card_{len(images)}.jpg를 소제목마다 올린다.",
          "3. ▶ 줄에 형광펜이 없으면 형광펜을 친다.",
          "4. 숫자와 출처 대조표를 원문과 한 번 확인하고, 카테고리를 고른 뒤 발행한다."]
    (run_dir / "review.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="jjj_blog", description="직직직 네이버 블로그 글과 카드 이미지를 만든다.")
    ap.add_argument("--sample", action="store_true", help="API 없이 샘플 데이터로 만든다(output_sample 폴더)")
    ap.add_argument("--date", help="날짜를 직접 지정한다(YYYY-MM-DD)")
    ap.add_argument("--no-notify", action="store_true", help="디스코드 알림을 보내지 않는다")
    args = ap.parse_args(argv)

    load_dotenv(config.ROOT / ".env")
    today = today_kst(args.date)
    out_root = config.SAMPLE_OUTPUT_DIR if args.sample else config.OUTPUT_DIR
    run_dir = unique_dir(out_root / today.isoformat())
    run_dir.mkdir(parents=True)
    ledger_path = out_root / "ledger.md"
    recent = ledger.read_recent(ledger_path, today, config.LEDGER_WINDOW_DAYS)
    say = (lambda m, files=None: None) if (args.no_notify or args.sample) else notify.discord
    print(f"[시작] {today} / 결과 폴더: {run_dir}")

    try:
        if args.sample:
            data, usage, notes = normalize(json.loads(config.SAMPLE_JSON.read_text(encoding="utf-8"))), research.empty_usage(), []
        else:
            data, usage, notes = produce(today, recent, research.make_client())
        (run_dir / "raw.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

        if data["skip"]:
            (run_dir / "review.md").write_text(
                f"# 검수표 ({today.isoformat()})\n\n**상태: {EMOJI[SKIP]} {SKIP}**\n\n- 이유: {data['skip_reason']}\n", encoding="utf-8")
            print(f"[완료] 오늘은 쓸 주제가 없습니다: {data['skip_reason']}")
            say(f"{EMOJI[SKIP]} 직직직 블로그 ({today}): 오늘은 쓸 주제가 없습니다. 이유: {data['skip_reason']}")
            return 0

        r = judge(data, recent)
        images, fonts = render(data, run_dir)
        (run_dir / "post.txt").write_text(compose.compose_text(data, today), encoding="utf-8")
        (run_dir / "post.html").write_text(compose.compose_html(data, today), encoding="utf-8")
        write_review(run_dir, today, data, r, usage, notes, images, fonts, args.sample)
        ledger.append(ledger_path, {
            "date": today.isoformat(), "status": r["status"], "category": data["category"], "title": data["title"],
            "topic": data["topic"], "sources": " ".join(s.get("url", "") for s in r["primary"]),
        })
        title = compose.full_title(data, today)
        print(f"[완료] {EMOJI[r['status']]} {r['status']}: {title}")
        guide = ("첨부한 post.txt 내용을 네이버 글쓰기에 붙여넣고, strip.jpg를 올린 뒤 발행하세요."
                 if r["status"] in (READY, CHECK) else "검수표(review.md)를 먼저 확인하세요. 이 상태로는 올리지 않습니다.")
        say(f"{EMOJI[r['status']]} 직직직 블로그 글 준비 ({today})\n제목: {title}\n상태: {r['status']}\n"
            f"폴더: {notify.folder_link(run_dir.name)}\n{guide}",
            files=[run_dir / "strip.jpg", run_dir / "post.txt"] if r["status"] in (READY, CHECK) else None)
        return 0
    except Exception as e:
        (run_dir / "error.txt").write_text(traceback.format_exc(), encoding="utf-8")
        print(f"[실패] {e}")
        say(f"❌ 직직직 블로그 글 만들기 실패 ({today}): {e}")
        return 1

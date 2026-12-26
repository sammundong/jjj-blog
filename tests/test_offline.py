"""Offline tests. No API key or network needed.

Run:  python tests/test_offline.py      (or: python -m pytest -q)
"""
from __future__ import annotations

import json
import sys
import traceback
from datetime import date
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from jjj_blog import checks, compose, config, main, research  # noqa: E402


def _payload() -> dict:
    return json.loads(config.SAMPLE_JSON.read_text(encoding="utf-8"))


def _usage(i=1000, o=100, s=1, f=1):
    return SimpleNamespace(input_tokens=i, output_tokens=o, cache_creation_input_tokens=0, cache_read_input_tokens=0,
                           server_tool_use=SimpleNamespace(web_search_requests=s, web_fetch_requests=f))


def _text(t: str):
    return SimpleNamespace(type="text", text=t)


def _json_block(d: dict) -> str:
    return "```json\n" + json.dumps(d, ensure_ascii=False) + "\n```"


class PauseThenAnswer:
    """Fake client: the first research call pauses (pause_turn), the next returns the JSON."""

    def __init__(self, payload: dict, rewrite: dict | None = None):
        self.payload, self.rewrite, self.calls = payload, rewrite, []
        self.messages = self

    def create(self, **kw):
        self.calls.append(kw)
        if "tools" not in kw:  # rewrite / repair call
            return SimpleNamespace(stop_reason="end_turn", usage=_usage(10, 10, 0, 0), content=[_text(_json_block(self.rewrite or self.payload))])
        research_calls = sum(1 for c in self.calls if "tools" in c)
        if research_calls % 2 == 1:
            return SimpleNamespace(stop_reason="pause_turn", usage=_usage(),
                                   content=[_text("조사 중입니다. "), SimpleNamespace(type="server_tool_use", id="srvtoolu_1", name="web_search", input={"query": "x"})])
        return SimpleNamespace(stop_reason="end_turn", usage=_usage(), content=[_text("정리했습니다.\n" + _json_block(self.payload))])


def test_extract_json():
    assert research.extract_json('조사 결과\n```json\n{"a": 1, "b": {"c": 2}}\n```\n끝') == {"a": 1, "b": {"c": 2}}
    assert research.extract_json('앞 {"x": "y"} 뒤') == {"x": "y"}


def test_banned_patterns():
    assert checks.scan(config.BANNED_PATTERNS, ["근로자를 지원하기 위해 마련한 제도예요"]) == []
    hits = checks.scan(config.BANNED_PATTERNS, ["지금 지원하기 버튼을 누르세요", "취업 연계 서비스", "수수료 없이"])
    assert {"지원하기(버튼 표현)", "취업 연계", "수수료"} <= set(hits), hits


def test_primary_domains():
    assert checks.is_primary("https://www.moel.go.kr/news/1")
    assert checks.is_primary("https://opinion.lawmaking.go.kr/x")
    assert not checks.is_primary("https://www.1gada.com/blog")
    assert not checks.is_primary("https://notmoel.go.kr/")
    assert not checks.is_primary("https://moel.go.kr.example.com/")


def test_dday():
    today = date(2026, 11, 26)
    assert compose.dday_suffix("2026-12-01", today) == " (D-5)"
    assert compose.dday_suffix("2026-11-26", today) == " (D-DAY)"
    assert compose.dday_suffix("2026-12-30", today) == ""
    assert compose.dday_suffix(None, today) == ""


def test_similarity():
    assert checks.similarity("퇴직공제 신고 기한 단축", "퇴직공제 신고기한 단축") > 0.8
    assert checks.similarity("퇴직공제 신고 기한 단축", "겨울철 한랭질환 예방") < 0.2


def test_hashtags_keep_required():
    d = main.normalize(_payload())
    d["hashtags"] = [f"#태그{i}" for i in range(20)]
    tags = compose.hashtags(d)
    assert len(tags) == config.MAX_TAGS and "#직직직" in tags and "#경남건설" in tags


def test_pause_turn_loop():
    fc = PauseThenAnswer(_payload())
    data, usage, _ = research.research_once(fc, "system", "user")
    assert data["topic"] == _payload()["topic"]
    assert len(fc.calls) == 2
    msgs = fc.calls[1]["messages"]
    assert [m["role"] for m in msgs] == ["user", "assistant"]
    assert fc.calls[1]["tools"] == fc.calls[0]["tools"]
    assert usage["input_tokens"] == 2000 and usage["web_search_requests"] == 2


def test_banned_words_get_rewritten():
    bad = _payload()
    bad["hook"] = "취업 연계까지 도와드려요."
    good = dict(bad, hook="현장 마감하느라 서류는 늘 뒤로 밀리죠.")
    fc = PauseThenAnswer(bad, rewrite=good)
    data, _, notes = main.produce(date(2026, 11, 30), [], fc)
    assert "취업 연계" not in data["hook"]
    assert any("금지 표현" in n for n in notes)
    assert data["sources"] == bad["sources"]


def test_duplicate_topic_triggers_one_retry():
    p = _payload()
    recent = [{"date": "2026-11-20", "status": "준비됨", "category": "제도 변경", "title": p["title"], "topic": p["topic"]}]
    fc = PauseThenAnswer(p)
    data, _, notes = main.produce(date(2026, 11, 30), recent, fc)
    research_calls = [c for c in fc.calls if "tools" in c]
    assert len(research_calls) == 4  # two research runs, each paused once
    assert "이번에 특히 제외할 주제" in research_calls[2]["messages"][0]["content"]
    assert main.judge(data, recent)["status"] == main.DUP


def test_no_primary_source_blocks():
    d = main.normalize(_payload())
    d["sources"] = [{"org": "가다", "title": "뉴스레터", "url": "https://www.1gada.com/x"}]
    assert main.judge(d, [])["status"] == main.BLOCK


def test_sample_run_end_to_end():
    import tempfile
    saved = config.SAMPLE_OUTPUT_DIR
    config.SAMPLE_OUTPUT_DIR = Path(tempfile.mkdtemp(prefix="jjj_sample_"))
    try:
        assert main.main(["--sample", "--date", "2026-11-30"]) == 0
        d = config.SAMPLE_OUTPUT_DIR / "2026-11-30"
        for name in ("post.txt", "post.html", "strip.jpg", "review.md", "raw.json", "card_1.jpg", "card_5.jpg"):
            assert (d / name).exists(), name
        txt = (d / "post.txt").read_text(encoding="utf-8")
        assert compose.IMAGE_MARK in txt and "#직직직" in txt and "📎 출처" in txt
        assert "준비됨" in (d / "review.md").read_text(encoding="utf-8")
        assert (config.SAMPLE_OUTPUT_DIR / "ledger.md").exists()

        # same topic again on the same day: new folder, and the ledger flags it as a duplicate
        assert main.main(["--sample", "--date", "2026-11-30"]) == 0
        d2 = config.SAMPLE_OUTPUT_DIR / "2026-11-30-2"
        assert d2.exists()
        assert "중복 의심" in (d2 / "review.md").read_text(encoding="utf-8")
    finally:
        config.SAMPLE_OUTPUT_DIR = saved


def test_webtoon_sample_and_rerender():
    import tempfile
    saved = config.SAMPLE_OUTPUT_DIR
    config.SAMPLE_OUTPUT_DIR = Path(tempfile.mkdtemp(prefix="jjj_webtoon_"))
    try:
        assert main.main(["--sample", "--sample-webtoon", "--date", "2026-12-02"]) == 0
        d = config.SAMPLE_OUTPUT_DIR / "2026-12-02"
        cards_made = sorted(d.glob("card_*.jpg"))
        assert len(cards_made) == 10, cards_made  # title panel + 7 panels + 2 summary cards
        html_text = (d / "post.html").read_text(encoding="utf-8")
        assert html_text.count("data:image/jpeg;base64,") == 10 and "제목 복사" in html_text
        assert "<table" in html_text and "다음 편 예고" in html_text
        assert main.main(["--rerender", str(d)]) == 0
        assert len(sorted(d.glob("card_*.jpg"))) == 10
    finally:
        config.SAMPLE_OUTPUT_DIR = saved


def test_week_dates_and_message():
    thu = date(2026, 11, 26)
    assert main.week_dates(thu) == [date(2026, 11, 30), date(2026, 12, 2), date(2026, 12, 4)]
    assert main.week_dates(date(2026, 11, 30))[0] == date(2026, 12, 7)
    msg = research.build_user_message(date(2026, 12, 4), [], [], written_on=thu)
    assert "예약 발행" in msg and "2026-11-26" in msg


def test_archive_index_page():
    import tempfile
    from jjj_blog import archive
    root = Path(tempfile.mkdtemp(prefix="jjj_index_"))
    for name, status, fmt in (("2026-11-30", "✅ 준비됨", "newsletter"), ("2026-12-02", "⛔ 게시 금지", "webtoon"),
                              ("2026-12-02-2", "⚠️ 확인 필요", "newsletter")):
        d = root / name
        d.mkdir()
        (d / "raw.json").write_text(json.dumps({"title": f"제목 {name}", "topic": "주제", "category": "제도 변경",
                                                "format": fmt}, ensure_ascii=False), encoding="utf-8")
        (d / "review.md").write_text(f"# 검수표\n\n**상태: {status}**\n", encoding="utf-8")
        (d / "post.html").write_text("x", encoding="utf-8")
    (root / "not-a-date").mkdir()
    entries = archive.collect(root)
    assert [e["folder"] for e in entries] == ["2026-11-30", "2026-12-02", "2026-12-02-2"]
    assert [e["status"] for e in entries] == ["준비됨", "게시 금지", "확인 필요"]
    page = archive.build(root).read_text(encoding="utf-8")
    # postable posts get the next number by themselves; the blocked one gets none
    assert 'data-seq="1"' in page and 'data-seq="2"' in page and 'data-seq="3"' not in page
    assert "제목 2026-12-02-2" in page and "올리지 않는 글" in page and 'data-state="done"' not in page
    order = root / archive.ORDER_FILE
    listed = [x for x in order.read_text(encoding="utf-8").splitlines() if x and x[0] not in "#-"]
    assert listed == ["제목 2026-11-30", "제목 2026-12-02-2"]  # one post title per line, no folder names
    # a post above the mark line is already on Naver
    order.write_text("제목 2026-12-02-2\n" + archive.ORDER_MARK + "\n제목 2026-11-30\n", encoding="utf-8")
    page = archive.build(root).read_text(encoding="utf-8")
    assert page.count('data-state="done"') == 1 and page.count('data-state="todo"') == 1
    assert 'id="post-2026-12-02-2" data-seq="1" data-state="done"' in page


if __name__ == "__main__":
    tests = [(k, v) for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"통과  {name}")
        except Exception:
            failed += 1
            print(f"실패  {name}")
            traceback.print_exc()
    print(f"\n{len(tests) - failed}/{len(tests)} 통과")
    sys.exit(1 if failed else 0)

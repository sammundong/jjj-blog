"""Build the paste-ready post (post.txt plain text, post.html rich text with a copy button)."""
from __future__ import annotations

import base64
import html
import re
from datetime import date
from pathlib import Path

from . import config

HEADINGS = {
    "제도 변경": ("📌 무엇이 바뀌나요", "🗓 언제부터, 누가 해당되나요"),
    "이번 주 사건": ("📌 무슨 일이 있었나요", "🗓 우리 현장과는 어떤 관련이 있나요"),
    "계약서·서류": ("📌 어떤 서류인가요", "🗓 언제, 누가 챙겨야 하나요"),
    "현장 꿀팁": ("📌 핵심만 먼저", "🗓 언제, 누구에게 필요한가요"),
    "경남 현장 동향": ("📌 무슨 소식인가요", "🗓 경남 현장에는 언제, 어떻게 닿나요"),
}
CARD2 = {
    "제도 변경": ("무엇이 바뀌나", "달라지는 점"),
    "이번 주 사건": ("무슨 일이", "사건 요약"),
    "계약서·서류": ("어떤 서류", "꼭 챙길 점"),
    "현장 꿀팁": ("핵심 정리", "꼭 알아둘 점"),
    "경남 현장 동향": ("경남 소식", "핵심 정리"),
}
IMAGE_MARK = "[여기에 카드 이미지 올리기]"
FOOTER = [
    "이 글은 AI로 초안을 쓰고 직직직 팀이 검수했습니다.",
    f"경남 현장 구인구직은 직직직에서 무료로 올릴 수 있어요 → {config.LANDING_URL}",
    "이웃추가 해 두시면 바뀌는 제도를 월·수·금에 정리해 드려요.",
]


def dday_suffix(effective: str | None, today: date) -> str:
    if not effective:
        return ""
    try:
        eff = date.fromisoformat(str(effective)[:10])
    except ValueError:
        return ""
    n = (eff - today).days
    if 0 < n <= config.DDAY_WINDOW:
        return f" (D-{n})"
    if n == 0:
        return " (D-DAY)"
    return ""


def full_title(data: dict, today: date) -> str:
    return data["title"] + dday_suffix(data.get("effective_date"), today)


def hashtags(data: dict) -> list[str]:
    out: list[str] = []
    for t in list(data.get("hashtags") or []) + config.REQUIRED_TAGS:
        t = "#" + str(t).strip().lstrip("#").replace(" ", "")
        if len(t) > 1 and t not in out:
            out.append(t)
    # keep the required tags even when trimming
    extra = [t for t in out if t not in config.REQUIRED_TAGS][: config.MAX_TAGS - len(config.REQUIRED_TAGS)]
    return extra + config.REQUIRED_TAGS


def _source_line(s: dict) -> str:
    meta = ", ".join(x for x in (s.get("license"), s.get("year")) if x)
    head = f"- {s.get('org', '')}, 「{s.get('title', '')}」" + (f" ({meta})" if meta else "")
    return head + f"\n  {s.get('url', '')}"


WEBTOON_HEADINGS = ("📌 웹툰 보고 정리하기", "🗓 우리 현장에서는")


def _blocks(data: dict, today: date) -> list[tuple[str, object]]:
    """The post as an ordered list of blocks, shared by the text and HTML versions."""
    webtoon = data.get("format") == "webtoon"
    h_what, h_when = WEBTOON_HEADINGS if webtoon else HEADINGS.get(data["category"], HEADINGS["현장 꿀팁"])
    B: list[tuple[str, object]] = [("p", data["hook"]), ("images", None), ("h", h_what)]
    B += [("p", p) for p in data["what"]]
    if data["when_who"]:
        B.append(("h", h_when))
        B += [("p", p) for p in data["when_who"]]
    t = data.get("summary_table") or {}
    if t.get("rows"):
        B += [("h", "🧾 " + (t.get("title") or "한눈에 보기")), ("table", t)]
    if data["key_line"]:
        B.append(("key", data["key_line"]))
    if data["todo"]:
        B += [("h", "✅ 현장에서 할 일"), ("ol", data["todo"])]
    if data.get("safety"):
        B += [("h", "⚠️ 현장에서 기억할 안전 포인트"), ("ul", data["safety"])]
    if data["faq"]:
        B += [("h", "💬 자주 묻는 것"), ("faq", data["faq"])]
    if data.get("next_teaser"):
        teaser = re.sub(r"^\s*다음\s*편\s*예고\s*[:：]\s*", "", data["next_teaser"])
        B += [("h", "👀 다음 편 예고"), ("p", teaser)]
    if data.get("comment_question"):
        B.append(("p", "💭 " + data["comment_question"]))
    B += [("h", "📎 출처"), ("sources", data["sources"]), ("p", data["closing"]), ("footer", FOOTER),
          ("p", " ".join(hashtags(data)))]
    return [b for b in B if b[1] or b[0] == "images"]


def compose_text(data: dict, today: date, n_images: int = 0) -> str:
    L: list[str] = [full_title(data, today), ""]
    for kind, v in _blocks(data, today):
        if kind == "images":
            L += [IMAGE_MARK + (f" (card_1~card_{n_images}.jpg 순서대로)" if n_images else ""), ""]
        elif kind == "h":
            L.append(str(v))
        elif kind == "p":
            L += [str(v), ""]
        elif kind == "key":
            L += [f"▶ {v}", ""]
        elif kind == "ol":
            L += [f"{i}. {x}" for i, x in enumerate(v, 1)] + [""]
        elif kind == "ul":
            L += [f"- {x}" for x in v] + [""]
        elif kind == "faq":
            for f in v:
                L += [f"Q. {f.get('q', '')}", f"A. {f.get('a', '')}", ""]
        elif kind == "table":
            L += [" | ".join(v.get("headers") or [])] + [" | ".join(str(c) for c in r) for r in v["rows"]] + [""]
        elif kind == "sources":
            L += [_source_line(s) for s in v] + [""]
        elif kind == "footer":
            L += list(v) + [""]
    return "\n".join(L).strip() + "\n"


def _img_tag(p: Path) -> str:
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f'<p style="text-align:center"><img src="data:image/jpeg;base64,{b64}" style="width:100%;max-width:720px"></p>'


def _body_html(data: dict, today: date, images: list[Path]) -> str:
    e = html.escape
    parts: list[str] = []
    for kind, v in _blocks(data, today):
        if kind == "images":
            parts += [_img_tag(p) for p in images] or [f'<p style="color:#999">{e(IMAGE_MARK)}</p>']
        elif kind == "h":
            parts.append(f"<h3>{e(str(v))}</h3>")
        elif kind == "p":
            parts.append(f"<p>{e(str(v))}</p>")
        elif kind == "key":
            parts.append(f'<p><b><span style="background-color:#FFE58A">▶ {e(str(v))}</span></b></p>')
        elif kind == "ol":
            parts.append("<ol>" + "".join(f"<li>{e(str(x))}</li>" for x in v) + "</ol>")
        elif kind == "ul":
            parts.append("<ul>" + "".join(f"<li>{e(str(x))}</li>" for x in v) + "</ul>")
        elif kind == "faq":
            parts += [f"<p><b>Q. {e(f.get('q', ''))}</b><br>A. {e(f.get('a', ''))}</p>" for f in v]
        elif kind == "table":
            head = "".join(f'<th style="border:1px solid #ccc;padding:8px;background:#FFF3CD">{e(str(h))}</th>'
                           for h in v.get("headers") or [])
            rows = "".join("<tr>" + "".join(f'<td style="border:1px solid #ccc;padding:8px">{e(str(c))}</td>' for c in r)
                           + "</tr>" for r in v["rows"])
            parts.append(f'<table style="border-collapse:collapse;width:100%"><tr>{head}</tr>{rows}</table>')
        elif kind == "sources":
            items = []
            for s in v:
                meta = ", ".join(x for x in (s.get("license"), s.get("year")) if x)
                url = e(s.get("url", ""))
                items.append(f'<li>{e(s.get("org", ""))}, 「{e(s.get("title", ""))}」{f" ({e(meta)})" if meta else ""}<br>'
                             f'<a href="{url}">{url}</a></li>')
            parts.append("<ul>" + "".join(items) + "</ul>")
        elif kind == "footer":
            parts.append("<p>" + "<br>".join(e(x) for x in v).replace(
                e(config.LANDING_URL), f'<a href="{e(config.LANDING_URL)}">{e(config.LANDING_URL)}</a>') + "</p>")
    return "\n".join(parts)


def compose_html(data: dict, today: date, images: list[Path] | None = None, publish_at: str = "") -> str:
    e = html.escape
    title = full_title(data, today)
    body = _body_html(data, today, images or [])
    when = f"예약 발행: <b>{e(publish_at)}</b>" if publish_at else ""
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><title>{e(data['title'])}</title>
<style>
body{{font-family:-apple-system,"Malgun Gothic","Noto Sans KR",sans-serif;background:#f5f3ee;margin:0;padding:24px;color:#1f2933}}
.box{{max-width:720px;margin:0 auto 14px;background:#fff;border-radius:16px;padding:18px 22px}}
.row{{display:flex;gap:12px;align-items:center;flex-wrap:wrap}}
button{{background:#FFC400;border:0;border-radius:10px;padding:12px 18px;font-size:16px;font-weight:700;cursor:pointer}}
#title{{font-size:22px;font-weight:700;margin:6px 0 0}}
#post{{max-width:720px;margin:0 auto;background:#fff;padding:32px;border-radius:16px;line-height:1.8;font-size:16px}}
.msg{{color:#555}} ol.steps{{margin:8px 0 0;padding-left:20px;line-height:1.7}}
</style></head><body>
<div class="box"><b>네이버에 올리는 순서</b> {when}
<ol class="steps"><li>[제목 복사] → 네이버 글쓰기 제목 칸에 붙여넣기</li>
<li>[본문 복사] → 본문 칸에 붙여넣기 (사진도 함께 들어갑니다)</li>
<li>발행 버튼 옆 ▾ → '예약' → 날짜·시간 지정 → 발행</li></ol></div>
<div class="box"><div class="row"><button onclick="copyEl('title',this)">제목 복사</button><span class="msg">제목 칸에 붙여넣기</span></div>
<p id="title">{e(title)}</p></div>
<div class="box"><div class="row"><button onclick="copyEl('post',this)">본문 복사 (사진 포함)</button>
<span class="msg" id="msg">사진이 안 따라오면 아래 사진을 드래그해서 넣으세요.</span></div></div>
<div id="post">
{body}
</div>
<script>
function copyEl(id,btn){{
  const el=document.getElementById(id);const r=document.createRange();r.selectNodeContents(el);
  const s=window.getSelection();s.removeAllRanges();s.addRange(r);let ok=false;
  try{{ok=document.execCommand('copy');}}catch(e){{}}
  s.removeAllRanges();
  const old=btn.textContent;btn.textContent=ok?'복사했습니다 ✓':'복사 실패: 드래그해서 복사하세요';
  setTimeout(()=>btn.textContent=old,2500);
}}
</script></body></html>
"""

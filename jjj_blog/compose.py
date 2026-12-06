"""Build the paste-ready post (post.txt plain text, post.html rich text with a copy button)."""
from __future__ import annotations

import base64
import hashlib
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
    "부울경 현장 동향": ("📌 무슨 소식인가요", "🗓 부울경 현장에는 언제, 어떻게 닿나요"),
    "경남 현장 동향": ("📌 무슨 소식인가요", "🗓 부울경 현장에는 언제, 어떻게 닿나요"),  # 예전 글 호환
}
CARD2 = {
    "제도 변경": ("무엇이 바뀌나", "달라지는 점"),
    "이번 주 사건": ("무슨 일이", "사건 요약"),
    "계약서·서류": ("어떤 서류", "꼭 챙길 점"),
    "현장 꿀팁": ("핵심 정리", "꼭 알아둘 점"),
    "부울경 현장 동향": ("부울경 소식", "핵심 정리"),
    "경남 현장 동향": ("부울경 소식", "핵심 정리"),  # 예전 글 호환
}
IMAGE_MARK = "[여기에 카드 이미지 올리기]"
FOOTER = [
    "이 글은 AI로 초안을 쓰고 직직직 팀이 검수했습니다.",
    "이 글은 일반 정보이며 법률 자문이 아닙니다. 내 현장에 맞는 판단은 고용노동부(국번 없이 1350)·건설근로자공제회(1666-1122)·안전보건공단에 확인해 주세요.",
    f"부울경 건설 일자리 정보, 직직직에서 무료로 확인하고 올려 보세요 → {config.LANDING_URL}",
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

# Pictures are linked as real .jpg files on the GitHub Pages site, not base64: Naver's editor only keeps
# pasted images that come from a normal image URL, and a 1MB+ base64 page often fails to copy at all.
PAGES_URL = getattr(config, "PAGES_URL", "https://sammundong.github.io/jjj-blog").rstrip("/")

# Where each info card goes in a newsletter post, so pictures sit next to the paragraph they explain
# instead of piling up at the top. Missing sections fall back to the nearest earlier one.
CARD_ANCHOR = {"points": "what", "stat": "when", "number": "when", "timeline": "when", "compare": "table",
               "checklist": "todo", "qa": "faq", "summary": "recap"}
ANCHORS = ("what", "when", "table", "todo", "faq", "recap")

# Inline emphasis written by the model in body text: **bold**, ==highlighter==, __underline__.
MARK_RE = re.compile(r"\*\*(.+?)\*\*|==(.+?)==|__(.+?)__")
# Numbers and dates readers must remember, emphasized automatically when a paragraph has no marks.
NUM_RE = re.compile(r"(\d{4}년\s?\d{1,2}월\s?\d{1,2}일|\d{4}\.\s?\d{1,2}\.\s?\d{1,2}\.?|\d{1,2}월\s?\d{1,2}일"
                    r"|\d[\d,.]*\s?(?:만\s?원|억\s?원|원|%|개월|일|년|시간|명|회|배|세|주))")
BLUE_TEXT, HIGHLIGHT, KEY_BG = "#2558E6", "#FFF176", "#FFE58A"


def plain(s) -> str:
    """Body text without emphasis marks (post.txt, alt text)."""
    out = MARK_RE.sub(lambda m: m.group(1) or m.group(2) or m.group(3), str(s or ""))
    return out.replace("**", "").replace("==", "")  # 짝이 안 맞아 남은 기호도 지운다


def fmt(s, auto: bool = True) -> str:
    """Escape, then turn marks into Naver-friendly inline styles (bold, highlighter, underline)."""
    s = str(s or "")
    out, last = [], 0
    for m in MARK_RE.finditer(s):
        out.append(_auto(s[last:m.start()], False))
        if m.group(1):
            out.append(f"<b>{html.escape(m.group(1))}</b>")
        elif m.group(2):
            out.append(f'<b><span style="background-color:{HIGHLIGHT}">{html.escape(m.group(2))}</span></b>')
        else:
            out.append(f"<u><b>{html.escape(m.group(3))}</b></u>")
        last = m.end()
    has_marks = last > 0
    out.append(_auto(s[last:], auto and not has_marks))
    return "".join(out)


def _auto(s: str, on: bool) -> str:
    if not on:
        return html.escape(s)
    out, last = [], 0
    for m in NUM_RE.finditer(s):
        out.append(html.escape(s[last:m.start()]))
        out.append(f'<b><span style="color:{BLUE_TEXT}">{html.escape(m.group(0))}</span></b>')
        last = m.end()
    out.append(html.escape(s[last:]))
    return "".join(out)


def card_types(data: dict) -> list[str]:
    """Info-card types in the order main.render draws them (between the cover and the source card)."""
    info = [c.get("type") for c in (data.get("cards") or []) if isinstance(c, dict)]
    if info:
        return [str(t) for t in info]
    c = data.get("card") or {}
    return ["points"] + (["number"] if c.get("number") else []) + ["checklist"]


def _card_captions(data: dict) -> list[str]:
    info = [c for c in (data.get("cards") or []) if isinstance(c, dict)]
    if info:
        return [str(c.get("caption") or "") for c in info]
    c = data.get("card") or {}
    n = c.get("number") if isinstance(c.get("number"), dict) else None
    return [str(c.get("caption2") or "")] + ([str(n.get("caption") or "")] if n else []) + [str(c.get("caption3") or "")]


def _summary_points(data: dict) -> list[str]:
    """Up to 4 one-line takeaways for the '30초 요약' box, taken from the points/summary card."""
    for c in data.get("cards") or []:
        if isinstance(c, dict) and c.get("type") == "points" and c.get("items"):
            return [x.get("text", "") if isinstance(x, dict) else str(x) for x in c["items"]][:4]
    for c in data.get("cards") or []:
        if isinstance(c, dict) and c.get("type") == "summary" and c.get("items"):
            return [f"{x.get('label', '')}: {x.get('value', '')}" for x in c["items"] if isinstance(x, dict)][:4]
    return [str(x) for x in ((data.get("card") or {}).get("points") or [])][:4]


def _place_images(data: dict, images: list) -> tuple[list, dict, list]:
    """Split (image, caption) pairs into (top, by_anchor, end). Webtoons stay together: they are read in order."""
    if not images:
        return [], {}, []
    if data.get("format") == "webtoon" or len(images) < 3:
        return [(x, "") for x in images], {}, []
    middle, by = list(images[1:-1]), {}
    caps = _card_captions(data) + [""] * len(middle)
    for img, t, cap in zip(middle, card_types(data) + ["points"] * len(middle), caps):
        by.setdefault(CARD_ANCHOR.get(t, "what"), []).append((img, cap))
    cover_cap = str((data.get("card") or {}).get("caption1") or "")
    return [(images[0], cover_cap)], by, [(images[-1], "출처와 직직직 안내")]


def _blocks(data: dict, today: date, images: list | None = None) -> list[tuple[str, object]]:
    """The post as an ordered list of blocks, shared by the text and HTML versions.
    ("img", (x, caption)) blocks carry one picture each; with no pictures a single ("images", None) marker is kept."""
    webtoon = data.get("format") == "webtoon"
    h_what, h_when = WEBTOON_HEADINGS if webtoon else HEADINGS.get(data["category"], HEADINGS["현장 꿀팁"])
    top, by, end = _place_images(data, images or [])
    present = {"what": True, "when": bool(data["when_who"]),
               "table": bool((data.get("summary_table") or {}).get("rows")) or bool(data["key_line"]),
               "todo": bool(data["todo"]), "faq": bool(data["faq"]), "recap": True}
    pending: dict[str, list] = {}
    carry: list = []
    for a in ANCHORS:  # cards whose section is missing move to the nearest earlier section that exists
        if present[a]:
            pending[a] = carry + by.get(a, [])
            carry = []
        else:
            carry += by.get(a, [])
    if carry:
        pending["recap"] = pending.get("recap", []) + carry

    def pics(anchor: str) -> list[tuple[str, object]]:
        return [("img", x) for x in pending.get(anchor, [])]

    B: list[tuple[str, object]] = [("hook", data["hook"])]
    B += [("img", x) for x in top] if top else [("images", None)]
    if not webtoon:
        B.append(("summary", _summary_points(data)))
    B.append(("h", h_what))
    B += [("p", p) for p in data["what"]] + pics("what")
    if data["when_who"]:
        B.append(("h", h_when))
        B += [("p", p) for p in data["when_who"]] + pics("when")
    t = data.get("summary_table") or {}
    if t.get("rows"):
        B += [("h", "🧾 " + (t.get("title") or "한눈에 보기")), ("table", t)]
    if data["key_line"]:
        B.append(("key", data["key_line"]))
    B += pics("table")
    if data["todo"]:
        B += [("h", "✅ 현장에서 할 일"), ("ol", data["todo"])] + pics("todo")
    if data.get("safety"):
        B += [("h", "⚠️ 현장에서 기억할 안전 포인트"), ("ul", data["safety"])]
    if data["faq"]:
        B += [("h", "💬 자주 묻는 것"), ("faq", data["faq"])] + pics("faq")
    B += pics("recap")
    if data.get("next_teaser"):
        teaser = re.sub(r"^\s*다음\s*편\s*예고\s*[:：]\s*", "", data["next_teaser"])
        B += [("h", "👀 다음 편 예고"), ("p", teaser)]
    if data.get("comment_question"):
        B.append(("p", "💭 " + data["comment_question"]))
    B += [("hr", True), ("h", "📎 출처"), ("sources", data["sources"]), ("closing", data["closing"]), ("footer", FOOTER)]
    B += [("img", x) for x in end]
    B.append(("tags", " ".join(hashtags(data))))
    return [b for b in B if b[1] or b[0] == "images"]


def compose_text(data: dict, today: date, n_images: int = 0) -> str:
    names = [f"card_{i}.jpg" for i in range(1, n_images + 1)]
    L: list[str] = [full_title(data, today), ""]
    for kind, v in _blocks(data, today, names):
        if kind == "images":
            L += [IMAGE_MARK, ""]
        elif kind == "img":
            L += [f"{IMAGE_MARK} {v[0]}"] + ([f"▲ {v[1]}"] if v[1] else []) + [""]
        elif kind == "summary":
            L += ["💡 30초 요약"] + [f"✔ {plain(x)}" for x in v] + [""]
        elif kind == "h":
            L.append(str(v))
        elif kind in ("p", "hook", "closing", "tags"):
            L += [plain(v), ""]
        elif kind == "key":
            L += [f"▶ {plain(v)}", ""]
        elif kind == "ol":
            L += [f"{i}. {plain(x)}" for i, x in enumerate(v, 1)] + [""]
        elif kind == "ul":
            L += [f"- {plain(x)}" for x in v] + [""]
        elif kind == "faq":
            for f in v:
                L += [f"Q. {plain(f.get('q', ''))}", f"A. {plain(f.get('a', ''))}", ""]
        elif kind == "table":
            L += [" | ".join(v.get("headers") or [])] + [" | ".join(plain(c) for c in r) for r in v["rows"]] + [""]
        elif kind == "sources":
            L += [_source_line(s) for s in v] + [""]
        elif kind == "footer":
            L += list(v) + [""]
    return "\n".join(L).strip() + "\n"


def image_url(p: Path) -> str:
    """Public .jpg address on the Pages site for files under output/; base64 only for sample runs."""
    try:
        is_output = p.parent.parent.resolve() == config.OUTPUT_DIR.resolve()
    except Exception:
        is_output = False
    if is_output:
        # 같은 파일명을 다시 그려도 캐시된 옛 사진이 붙지 않도록 내용 해시를 붙인다.
        v = hashlib.md5(p.read_bytes()).hexdigest()[:8]
        return f"{PAGES_URL}/{p.parent.name}/{p.name}?v={v}"
    return "data:image/jpeg;base64," + base64.b64encode(p.read_bytes()).decode("ascii")


def _img_tag(p: Path, caption: str = "") -> str:
    alt = html.escape(caption or p.stem)
    tag = f'<p style="text-align:center"><img src="{html.escape(image_url(p))}" alt="{alt}" style="width:100%;max-width:720px"></p>'
    if caption:
        tag += f'<p style="text-align:center"><span style="font-size:13px;color:#8A8F99">▲ {html.escape(caption)}</span></p>'
    return tag


def _h(text: str) -> str:
    return (f'<p>&nbsp;</p><h3 style="font-size:20px;color:#17213A">'
            f'<span style="color:{BLUE_TEXT}">┃</span> <b>{html.escape(str(text))}</b></h3>')


def _body_html(data: dict, today: date, images: list[Path]) -> str:
    e = html.escape
    parts: list[str] = []
    for kind, v in _blocks(data, today, images):
        if kind == "images":
            parts.append(f'<p style="color:#999">{e(IMAGE_MARK)}</p>')
        elif kind == "img":
            parts.append(_img_tag(*v))
        elif kind == "hook":
            parts.append(f'<p><span style="font-size:17px"><b>{fmt(v, auto=False)}</b></span></p>')
        elif kind == "summary":
            items = "".join(f'<p>✔ {fmt(x)}</p>' for x in v)
            parts.append('<table style="width:100%;border-collapse:collapse"><tr>'
                         '<td style="background-color:#EEF3FF;border:1px solid #C9D6FF;padding:14px 18px">'
                         f'<p><b><span style="color:{BLUE_TEXT}">💡 30초 요약</span></b></p>{items}</td></tr></table>')
        elif kind == "h":
            parts.append(_h(str(v)))
        elif kind == "p":
            parts.append(f"<p>{fmt(v)}</p>")
        elif kind == "key":
            parts.append(f'<p><span style="font-size:17px"><b><u><span style="background-color:{KEY_BG}">'
                         f'▶ {e(plain(v))}</span></u></b></span></p>')
        elif kind == "ol":
            parts.append("<ol>" + "".join(f"<li>{fmt(x)}</li>" for x in v) + "</ol>")
        elif kind == "ul":
            parts.append("<ul>" + "".join(f"<li>{fmt(x)}</li>" for x in v) + "</ul>")
        elif kind == "faq":
            parts += [f'<p><b><span style="color:{BLUE_TEXT}">Q. {e(plain(f.get("q", "")))}</span></b><br>'
                      f'A. {fmt(f.get("a", ""))}</p>' for f in v]
        elif kind == "table":
            head = "".join(f'<th style="border:1px solid #ccc;padding:8px;background-color:#FFF3CD">{e(str(h))}</th>'
                           for h in v.get("headers") or [])
            rows = "".join("<tr>" + "".join(f'<td style="border:1px solid #ccc;padding:8px">{fmt(c)}</td>' for c in r)
                           + "</tr>" for r in v["rows"])
            parts.append(f'<table style="border-collapse:collapse;width:100%"><tr>{head}</tr>{rows}</table>')
        elif kind == "hr":
            parts.append('<p>&nbsp;</p><hr style="border:0;border-top:1px solid #DDDDDD">')
        elif kind == "sources":
            items = []
            for s in v:
                meta = ", ".join(x for x in (s.get("license"), s.get("year")) if x)
                raw_url = str(s.get("url", "") or "").strip()
                url = e(raw_url)
                link = f'<a href="{url}">{url}</a>' if raw_url.startswith(("https://", "http://")) else url
                items.append(f'<li>{e(s.get("org", ""))}, 「{e(s.get("title", ""))}」{f" ({e(meta)})" if meta else ""}<br>'
                             f'{link}</li>')
            parts.append("<ul>" + "".join(items) + "</ul>")
        elif kind == "closing":
            parts.append(f'<p><b>{fmt(v, auto=False)}</b></p>')
        elif kind == "footer":
            parts.append('<p><span style="font-size:13px;color:#8A8F99">' + "<br>".join(e(x) for x in v).replace(
                e(config.LANDING_URL), f'<a href="{e(config.LANDING_URL)}">{e(config.LANDING_URL)}</a>') + "</span></p>")
        elif kind == "tags":
            parts.append(f'<p><span style="color:{BLUE_TEXT}">{e(str(v))}</span></p>')
    return "\n".join(parts)


def compose_html(data: dict, today: date, images: list[Path] | None = None, publish_at: str = "") -> str:
    e = html.escape
    title = full_title(data, today)
    images = images or []
    body = _body_html(data, today, images)
    when = f"예약 발행: <b>{e(publish_at)}</b>" if publish_at else ""
    files = " ".join(f'<a href="{e(p.name)}" download>{e(p.name)}</a>' for p in images)
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><title>{e(data['title'])}</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
body{{font-family:-apple-system,"Malgun Gothic","Noto Sans KR",sans-serif;background:#f5f3ee;margin:0;padding:24px;color:#1f2933}}
.box{{max-width:720px;margin:0 auto 14px;background:#fff;border-radius:16px;padding:18px 22px}}
.row{{display:flex;gap:12px;align-items:center;flex-wrap:wrap}}
button{{background:#FFC400;border:0;border-radius:10px;padding:12px 18px;font-size:16px;font-weight:700;cursor:pointer}}
#title{{font-size:22px;font-weight:700;margin:6px 0 0}}
#post{{max-width:720px;margin:0 auto;background:#fff;padding:32px;border-radius:16px;line-height:1.8;font-size:16px}}
.msg{{color:#555}} ol.steps{{margin:8px 0 0;padding-left:20px;line-height:1.7}} .files a{{margin-right:10px}}
</style></head><body>
<div class="box"><b>네이버에 올리는 순서</b> {when}
<ol class="steps"><li>[제목 복사] → 네이버 글쓰기 제목 칸에 붙여넣기</li>
<li>[본문 복사] → 본문 칸에 붙여넣기 (사진·형광펜·굵게가 함께 들어갑니다)</li>
<li>발행 버튼 옆 ▾ → '예약' → 날짜·시간 지정 → 발행</li></ol></div>
<div class="box"><div class="row"><button onclick="copyEl('title',this)">제목 복사</button><span class="msg">제목 칸에 붙여넣기</span></div>
<p id="title">{e(title)}</p></div>
<div class="box"><div class="row"><button onclick="copyEl('post',this)">본문 복사 (사진 포함)</button>
<span class="msg" id="msg">사진이 안 따라오면 아래 jpg 파일을 내려받아 같은 자리에 넣으세요.</span></div>
<p class="files">사진 파일(jpg): {files}</p></div>
<div id="post">
{body}
</div>
<script>
async function copyEl(id,btn){{
const el=document.getElementById(id);let ok=false;
try{{if(navigator.clipboard&&window.ClipboardItem){{
await navigator.clipboard.write([new ClipboardItem({{'text/html':new Blob([el.innerHTML],{{type:'text/html'}}),
'text/plain':new Blob([el.innerText],{{type:'text/plain'}})}})]);ok=true;}}}}catch(e){{}}
if(!ok){{const r=document.createRange();r.selectNodeContents(el);const s=window.getSelection();
s.removeAllRanges();s.addRange(r);try{{ok=document.execCommand('copy');}}catch(e){{}}s.removeAllRanges();}}
const old=btn.textContent;btn.textContent=ok?'복사했습니다 ✓':'복사 실패: 드래그해서 복사하세요';
setTimeout(()=>btn.textContent=old,2500);
}}
</script></body></html>
"""

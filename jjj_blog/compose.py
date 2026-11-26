"""Build the paste-ready post (post.txt plain text, post.html rich text with a copy button)."""
from __future__ import annotations

import html
from datetime import date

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
IMAGE_MARK = "[여기에 strip.jpg 올리기]"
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


def compose_text(data: dict, today: date) -> str:
    h_what, h_when = HEADINGS.get(data["category"], HEADINGS["현장 꿀팁"])
    L: list[str] = [full_title(data, today), "", data["hook"], "", IMAGE_MARK, "", h_what]
    for p in data["what"]:
        L += [p, ""]
    L.append(h_when)
    for p in data["when_who"]:
        L += [p, ""]
    if data["key_line"]:
        L += [f"▶ {data['key_line']}", ""]
    L.append("✅ 현장에서 할 일")
    L += [f"{i}. {t}" for i, t in enumerate(data["todo"], 1)]
    if data["faq"]:
        L += ["", "💬 자주 묻는 것"]
        for f in data["faq"]:
            L += [f"Q. {f.get('q', '')}", f"A. {f.get('a', '')}", ""]
    else:
        L.append("")
    L.append("📎 출처")
    L += [_source_line(s) for s in data["sources"]]
    L += ["", data["closing"], ""] + FOOTER + ["", " ".join(hashtags(data))]
    return "\n".join(L).strip() + "\n"


def compose_html(data: dict, today: date) -> str:
    e = html.escape
    h_what, h_when = HEADINGS.get(data["category"], HEADINGS["현장 꿀팁"])
    parts = [f"<h2>{e(full_title(data, today))}</h2>", f"<p>{e(data['hook'])}</p>",
             f'<p style="color:#999">{e(IMAGE_MARK)}</p>', f"<h3>{e(h_what)}</h3>"]
    parts += [f"<p>{e(p)}</p>" for p in data["what"]]
    parts.append(f"<h3>{e(h_when)}</h3>")
    parts += [f"<p>{e(p)}</p>" for p in data["when_who"]]
    if data["key_line"]:
        parts.append(f'<p><b><span style="background-color:#FFE58A">▶ {e(data["key_line"])}</span></b></p>')
    parts.append("<h3>✅ 현장에서 할 일</h3><ol>" + "".join(f"<li>{e(t)}</li>" for t in data["todo"]) + "</ol>")
    if data["faq"]:
        parts.append("<h3>💬 자주 묻는 것</h3>")
        for f in data["faq"]:
            parts.append(f"<p><b>Q. {e(f.get('q', ''))}</b><br>A. {e(f.get('a', ''))}</p>")
    parts.append("<h3>📎 출처</h3><ul>")
    for s in data["sources"]:
        meta = ", ".join(x for x in (s.get("license"), s.get("year")) if x)
        url = e(s.get("url", ""))
        parts.append(f'<li>{e(s.get("org", ""))}, 「{e(s.get("title", ""))}」{f" ({e(meta)})" if meta else ""}<br>'
                     f'<a href="{url}">{url}</a></li>')
    parts.append("</ul>")
    parts.append(f"<p>{e(data['closing'])}</p>")
    parts.append("<p>" + "<br>".join(e(x) for x in FOOTER).replace(
        e(config.LANDING_URL), f'<a href="{e(config.LANDING_URL)}">{e(config.LANDING_URL)}</a>') + "</p>")
    parts.append(f"<p>{e(' '.join(hashtags(data)))}</p>")
    body = "\n".join(parts)
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><title>{e(data['title'])}</title>
<style>
body{{font-family:-apple-system,"Malgun Gothic","Noto Sans KR",sans-serif;background:#f5f3ee;margin:0;padding:24px;color:#1f2933}}
.bar{{max-width:720px;margin:0 auto 14px;display:flex;gap:12px;align-items:center;flex-wrap:wrap}}
button{{background:#FFC400;border:0;border-radius:10px;padding:12px 18px;font-size:16px;font-weight:700;cursor:pointer}}
#post{{max-width:720px;margin:0 auto;background:#fff;padding:32px;border-radius:16px;line-height:1.8;font-size:16px}}
.preview{{max-width:720px;margin:24px auto}} .preview img{{width:100%;border-radius:12px}}
</style></head><body>
<div class="bar"><button onclick="copyPost()">본문 복사</button>
<span id="msg">복사한 뒤 네이버 글쓰기에 붙여넣으세요. 사진(strip.jpg)은 따로 올립니다.</span></div>
<div id="post">
{body}
</div>
<div class="preview"><p>미리보기: strip.jpg (이 그림은 복사되지 않습니다)</p><img src="strip.jpg" alt="카드 미리보기"></div>
<script>
function copyPost(){{
  const el=document.getElementById('post');const r=document.createRange();r.selectNodeContents(el);
  const s=window.getSelection();s.removeAllRanges();s.addRange(r);let ok=false;
  try{{ok=document.execCommand('copy');}}catch(e){{}}
  s.removeAllRanges();
  document.getElementById('msg').textContent=ok?'복사했습니다. 네이버 글쓰기에 붙여넣으세요.':'자동 복사가 안 됩니다. 본문을 드래그해서 복사하세요.';
}}
</script></body></html>
"""

"""Content archive page in posting order: output/index.html.

Scans every output/YYYY-MM-DD[-n]/ folder and builds one page that lists all posts by their number in the
posting order (1번째, 2번째, ...), with status/format/category filters and search. The order, and which posts
are already on Naver, come from output/order.txt, which people can edit. Rebuilt automatically after every run;
also: python -m jjj_blog --index
"""
from __future__ import annotations

import html
import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

from . import config

FOLDER_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:-(\d+))?$")
WEEKDAYS = "월화수목금토일"
STATUS_STYLE = {  # status -> (emoji, css class)
    "준비됨": ("✅", "ok"), "확인 필요": ("⚠️", "check"), "중복 의심": ("🔁", "dup"),
    "게시 금지": ("⛔", "block"), "주제 없음": ("⏸️", "skip"), "실패": ("❌", "fail"),
}
POSTABLE = {"준비됨", "확인 필요"}


def _status(folder: Path) -> str:
    if (folder / "error.txt").exists() and not (folder / "post.html").exists():
        return "실패"
    review = folder / "review.md"
    if not review.exists():
        return "실패"
    m = re.search(r"상태:\s*\S+\s+([^*\n]+)", review.read_text(encoding="utf-8"))
    return m.group(1).strip() if m else "확인 필요"


def _cost(folder: Path) -> str:
    review = folder / "review.md"
    if not review.exists():
        return ""
    m = re.search(r"약 \$([\d.]+)", review.read_text(encoding="utf-8"))
    return f"${m.group(1)}" if m else ""


def _card_no(p: Path) -> int:
    m = re.search(r"(\d+)", p.stem)
    return int(m.group(1)) if m else 0


def collect(out_root: Path) -> list[dict]:
    """One dict per result folder, oldest first."""
    entries = []
    if not out_root.exists():
        return entries
    for folder in out_root.iterdir():
        m = FOLDER_RE.match(folder.name)
        if not folder.is_dir() or not m:
            continue
        try:
            d = date.fromisoformat(m.group(1))
        except ValueError:
            continue
        raw = {}
        if (folder / "raw.json").exists():
            try:
                raw = json.loads((folder / "raw.json").read_text(encoding="utf-8"))
            except (ValueError, OSError):
                raw = {}
        cards = sorted(folder.glob("card_*.jpg"), key=_card_no)
        status = _status(folder)
        entries.append({
            "date": d, "folder": folder.name, "status": status,
            "title": str(raw.get("title") or raw.get("skip_reason") or "(제목 없음)"),
            "topic": str(raw.get("topic") or ""),
            "category": str(raw.get("category") or ""),
            "format": "webtoon" if raw.get("format") == "webtoon" else "newsletter",
            "cards": len(cards), "thumb": f"{folder.name}/{cards[0].name}" if cards else "",
            "has_post": (folder / "post.html").exists(), "has_strip": (folder / "strip.jpg").exists(),
            "has_review": (folder / "review.md").exists(), "cost": _cost(folder),
            "sources": len(raw.get("sources") or []),
        })
    entries.sort(key=lambda e: (e["date"], e["folder"]))
    return entries


def _e(s) -> str:
    return html.escape(str(s), quote=True)


ORDER_FILE = "order.txt"
ORDER_MARK = "---- 여기까지 네이버에 올림 ----"
ORDER_HEADER = """# 글 순번표. 위에서부터 1번째, 2번째, ... 입니다.
# '올림' 줄보다 위에 있는 글은 네이버에 올린 글이고, 아래에 있는 글은 올릴 차례를 기다리는 글입니다.
# 글을 올리면 '올림' 줄을 그 글 아래로 내립니다. '올림' 줄 아래의 줄 순서를 바꾸면 올릴 차례가 바뀝니다.
# 새로 만든 글은 프로그램이 맨 아래에 자동으로 붙입니다.
# 한 줄에 글 제목 하나를 그대로 적습니다. 글 제목을 고치면 이 줄도 같이 고칩니다."""


def load_order(out_root: Path, entries: list[dict]) -> None:
    """Give each entry its number in the posting order (seq) and whether it is already on Naver (posted).

    The order lives in output/order.txt so people can change it: one post title per line (a folder name also
    works). Postable posts that are not listed yet are added at the end, so a new post gets the next number
    by itself. A line that matches no post still keeps its number, so the numbers of other posts never move.
    """
    path = out_root / ORDER_FILE
    by_folder = {e["folder"]: e for e in entries}
    by_title: dict[str, str] = {}
    for e in sorted(entries, key=lambda x: x["status"] in POSTABLE):  # a postable post wins a shared title
        by_title[" ".join(e["title"].split())] = e["folder"]
    for e in entries:
        e["seq"], e["posted"] = None, False
    existed = path.exists()
    lines = path.read_text(encoding="utf-8-sig").splitlines() if existed else []
    slots: list = []  # one per line: the folder it points to, or None when it matches no post
    marker = None
    for line in lines:
        s = " ".join(line.split())
        if not s or s.startswith("#"):
            continue
        if s.startswith("-"):  # the mark line: everything above it is already on Naver
            if marker is None:
                marker = len(slots)
            continue
        first = s.split()[0]
        folder = first if first in by_folder else by_title.get(s)
        slots.append(folder if folder and folder not in slots else None)
    new = [e for e in entries if e["status"] in POSTABLE and e["folder"] not in slots]
    if new or not existed:
        out = lines if existed else ORDER_HEADER.splitlines() + [ORDER_MARK]
        out = out + [" ".join(e["title"].split()) for e in new]
        path.write_text("\n".join(out) + "\n", encoding="utf-8")
    slots += [e["folder"] for e in new]
    for i, name in enumerate(slots, 1):
        if name:
            by_folder[name]["seq"] = i
            by_folder[name]["posted"] = i <= (marker or 0)


def _entry(e: dict) -> str:
    emoji, cls = STATUS_STYLE.get(e["status"], ("❌", "fail"))
    fmt = "직직툰" if e["format"] == "webtoon" else "카드뉴스"
    seq = e.get("seq")
    state = "hold" if not seq else ("done" if e.get("posted") else "todo")
    thumb = (f'<a class="thumb" href="{_e(e["folder"])}/post.html" tabindex="-1"><img loading="lazy" src="{_e(e["thumb"])}" alt=""></a>'
             if e["thumb"] and e["has_post"] else '<div class="thumb empty">이미지 없음</div>')
    links = []
    if e["has_post"]:
        links.append(f'<a class="btn primary" href="{_e(e["folder"])}/post.html">본문 열기</a>')
    if e["has_review"]:
        links.append(f'<a class="btn" href="{_e(e["folder"])}/review.md">검수표</a>')
    if e["has_strip"]:
        links.append(f'<a class="btn" href="{_e(e["folder"])}/strip.jpg">한 장 이미지</a>')
    links.append(f'<a class="btn ghost" href="{_e(e["folder"])}/">폴더</a>')
    meta = [f"{e['cards']}장"] if e["cards"] else []
    if e["sources"]:
        meta.append(f"출처 {e['sources']}개")
    if e["cost"]:
        meta.append(f"비용 {e['cost']}")
    if state == "done":
        when = f"<b>{seq}</b><span>번째</span><small>올린 글</small>"
        mark = '<span class="done">✔ 네이버에 올림</span>'
    elif state == "todo":
        when = f"<b>{seq}</b><span>번째</span><small>올릴 차례</small>"
        mark = '<span class="done">올릴 차례</span>'
    else:
        when = "<b>-</b><span>순번 없음</span>"
        mark = '<span class="noup">올리지 않는 글</span>'
    seq_text = f"{seq}번째" if seq else "순번 없음"
    seq_attr = str(seq) if seq else ""
    search = " ".join([e["title"], e["topic"], e["category"], fmt, e["status"], seq_text])
    done_cls = " is-done" if state == "done" else ""
    cat_tag = f'<span class="tag cat">{_e(e["category"])}</span>' if e["category"] else ""
    topic = f'<p class="topic">{_e(e["topic"])}</p>' if e["topic"] and e["topic"] != e["title"] else ""
    meta_text = " · ".join(meta)
    links_html = "".join(links)
    return f"""<article class="post st-{cls}{done_cls}" id="post-{_e(e['folder'])}" data-seq="{seq_attr}" data-state="{state}"
 data-format="{e['format']}" data-category="{_e(e['category'])}" data-search="{_e(search.lower())}">
  <div class="when">{when}</div>
  {thumb}
  <div class="body">
    <div class="tags"><span class="tag {cls}">{emoji} {_e(e['status'])}</span><span class="tag fmt-{e['format']}">{fmt}</span>{cat_tag}</div>
    <h3>{_e(e['title'])}</h3>
    {topic}
    <div class="meta">{meta_text}</div>
    <div class="actions">{links_html}{mark}</div>
  </div>
</article>"""


def build(out_root: Path | None = None) -> Path:
    out_root = out_root or config.OUTPUT_DIR
    out_root.mkdir(parents=True, exist_ok=True)
    entries = collect(out_root)
    load_order(out_root, entries)
    queue = sorted((e for e in entries if e["seq"] and not e["posted"]), key=lambda e: e["seq"])
    posted = sorted((e for e in entries if e["seq"] and e["posted"]), key=lambda e: e["seq"], reverse=True)
    hold = sorted((e for e in entries if not e["seq"]), key=lambda e: e["folder"], reverse=True)
    groups = [("queue", "올릴 차례", queue), ("posted", "올린 글", posted), ("hold", "순번 없는 글", hold)]
    sections = []
    nav = []
    for gid, label, items in groups:
        if not items:
            continue
        posts = "".join(_entry(e) for e in items)
        sections.append(f'<section class="group week" id="{gid}"><h4><span>{label}</span>'
                        f'<small>{len(items)}편</small></h4>{posts}</section>')
        nav.append(f'<a href="#{gid}">{label}</a>')

    cnt = defaultdict(int)
    for e in entries:
        cnt[e["status"]] += 1
    categories = sorted({e["category"] for e in entries if e["category"]})
    cat_opts = "".join(f'<option value="{_e(c)}">{_e(c)}</option>' for c in categories)
    body = "".join(sections) if sections else '<p class="none">아직 만들어진 글이 없습니다.</p>'

    page = out_root / "index.html"
    page.write_text(PAGE.format(
        total=len(entries), ok=cnt["준비됨"], check=cnt["확인 필요"],
        hold=cnt["중복 의심"] + cnt["게시 금지"] + cnt["주제 없음"] + cnt["실패"],
        postable=len(queue), done=len(posted), cat_opts=cat_opts, month_nav="".join(nav), body=body,
        updated=date.today().isoformat(),
    ), encoding="utf-8")
    return page


PAGE = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>직직직 블로그 · 순번별 콘텐츠</title>
<style>
@font-face{{font-family:Pretendard;font-weight:400;src:url(../fonts/Pretendard-Regular.otf)}}
@font-face{{font-family:Pretendard;font-weight:600;src:url(../fonts/Pretendard-SemiBold.otf)}}
@font-face{{font-family:Pretendard;font-weight:800;src:url(../fonts/Pretendard-ExtraBold.otf)}}
:root{{--bg:#f5f3ee;--card:#fff;--ink:#1f2933;--sub:#5b6672;--line:#e7e3da;--blue:#2558E6;--navy:#1b2a4a;--yellow:#ffd23f;
--ok:#1f8a4c;--ok-bg:#e3f4ea;--check:#9a6700;--check-bg:#fff3cd;--dup:#7a4fc2;--dup-bg:#efe8fb;--block:#c0392b;--block-bg:#fde8e6;--skip:#5b6672;--skip-bg:#eceff2}}
*{{box-sizing:border-box}}
body{{margin:0;font-family:Pretendard,"Malgun Gothic",sans-serif;background:var(--bg);color:var(--ink);line-height:1.5;font-size:15px}}
a{{color:inherit}}
header.top{{position:sticky;top:0;z-index:5;background:rgba(245,243,238,.94);backdrop-filter:blur(6px);border-bottom:1px solid var(--line)}}
.wrap{{max-width:1180px;margin:0 auto;padding:0 20px}}
.titlebar{{display:flex;align-items:center;gap:16px;flex-wrap:wrap;padding:16px 0 10px}}
.titlebar h1{{font-size:22px;margin:0;font-weight:800;color:var(--navy)}}
.titlebar h1 span{{background:var(--yellow);padding:0 6px;border-radius:6px;margin-right:6px}}
.stats{{display:flex;gap:8px;flex-wrap:wrap;margin-left:auto}}
.stat{{background:var(--card);border:1px solid var(--line);border-radius:999px;padding:4px 12px;font-size:13px;color:var(--sub)}}
.stat b{{color:var(--ink);font-size:15px;margin-left:4px}}
.toolbar{{display:flex;gap:8px;flex-wrap:wrap;align-items:center;padding:0 0 12px}}
.toolbar input[type=search],.toolbar select{{font:inherit;padding:8px 12px;border:1px solid var(--line);border-radius:10px;background:#fff}}
.toolbar input[type=search]{{flex:1;min-width:200px}}
.chips{{display:flex;gap:4px;background:#fff;border:1px solid var(--line);border-radius:10px;padding:3px}}
.chips button{{font:inherit;font-size:13px;border:0;background:none;padding:5px 10px;border-radius:7px;cursor:pointer;color:var(--sub)}}
.chips button.on{{background:var(--navy);color:#fff}}
.monthnav{{display:flex;gap:4px;font-size:13px}}
.monthnav a{{text-decoration:none;padding:5px 9px;border-radius:7px;background:#fff;border:1px solid var(--line)}}
.next{{margin:20px auto 0;background:var(--navy);color:#fff;border-radius:16px;padding:16px 20px;display:flex;gap:16px;align-items:center;flex-wrap:wrap}}
.next .lbl{{background:var(--yellow);color:var(--navy);font-weight:800;border-radius:8px;padding:2px 8px;font-size:13px}}
.next b{{font-size:17px}}.next a{{margin-left:auto;background:#fff;color:var(--navy);text-decoration:none;font-weight:600;padding:8px 14px;border-radius:10px}}
.month{{display:grid;grid-template-columns:260px 1fr;gap:24px;margin:28px 0;align-items:start}}
.month aside{{position:sticky;top:130px;background:var(--card);border-radius:16px;padding:16px;border:1px solid var(--line)}}
.month h2{{margin:0;font-size:20px;font-weight:800;color:var(--navy)}}
.count{{margin:0 0 10px;color:var(--sub);font-size:13px}}
.cal-head,.cal-row{{display:grid;grid-template-columns:repeat(7,1fr);gap:2px;text-align:center}}
.cal-head em{{font-style:normal;font-size:11px;color:var(--sub);padding:2px 0}}
.cal-head em:nth-child(6),.cal-head em:nth-child(7){{color:#b0756a}}
.day{{display:flex;flex-direction:column;align-items:center;justify-content:flex-start;height:38px;border-radius:8px;font-size:13px;text-decoration:none;padding-top:3px}}
.day.out{{color:#c8c3b8}}
.day.has{{background:#eef2fd;font-weight:800;color:var(--blue)}}
.day.out.has{{background:#f3f5fc;color:#8aa3ea}}
.day.has:hover{{background:var(--blue);color:#fff}}
.day.today{{outline:2px solid var(--yellow);outline-offset:-2px}}
.day b{{display:flex;gap:2px;margin-top:2px}}
.dot{{width:6px;height:6px;border-radius:50%;background:var(--ok)}}
.dot.check{{background:#e0a800}}.dot.dup{{background:var(--dup)}}.dot.block,.dot.fail{{background:var(--block)}}.dot.skip{{background:var(--skip)}}
.week{{margin-bottom:18px}}
.week h4{{display:flex;align-items:baseline;gap:10px;margin:0 0 8px;font-size:15px;color:var(--navy)}}
.week h4 small{{color:var(--sub);font-weight:400;font-size:13px}}
.wk-rel:empty{{display:none}}.wk-rel.badge{{background:var(--yellow);color:var(--navy)!important;font-weight:700!important;padding:0 7px;border-radius:6px}}
.weeklink{{margin-left:auto;font-size:13px;font-weight:600;color:var(--blue)}}
.post{{display:grid;grid-template-columns:78px 120px 1fr;gap:16px;background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px;margin-bottom:10px;border-left:6px solid var(--ok)}}
.post.st-check{{border-left-color:#e0a800}}.post.st-dup{{border-left-color:var(--dup)}}.post.st-block,.post.st-fail{{border-left-color:var(--block)}}.post.st-skip{{border-left-color:var(--skip)}}
.post.is-done{{opacity:.62}}
.post.is-done h3{{text-decoration:none}}
.post:target{{box-shadow:0 0 0 3px var(--yellow)}}
.when{{display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;border-right:1px dashed var(--line);padding-right:12px}}
.when b{{font-size:24px;font-weight:800;color:var(--navy);line-height:1.1}}
.when span{{font-size:13px;color:var(--sub)}}.when small{{font-size:12px;color:var(--sub)}}
.dday{{font-style:normal;font-size:12px;font-weight:700;margin-top:4px;padding:1px 7px;border-radius:999px;background:#eef2fd;color:var(--blue)}}
.dday:empty{{display:none}}.dday.past{{background:#eceff2;color:var(--sub)}}.dday.soon{{background:var(--yellow);color:var(--navy)}}
.thumb{{display:block;width:120px;height:120px;border-radius:10px;overflow:hidden;background:#eee}}
.thumb img{{width:100%;height:100%;object-fit:cover;display:block}}
.thumb.empty{{display:flex;align-items:center;justify-content:center;font-size:12px;color:var(--sub)}}
.body{{min-width:0}}
.tags{{display:flex;gap:6px;flex-wrap:wrap}}
.tag{{font-size:12px;font-weight:600;padding:2px 8px;border-radius:6px;background:#f1efe9;color:var(--sub)}}
.tag.ok{{background:var(--ok-bg);color:var(--ok)}}.tag.check{{background:var(--check-bg);color:var(--check)}}
.tag.dup{{background:var(--dup-bg);color:var(--dup)}}.tag.block,.tag.fail{{background:var(--block-bg);color:var(--block)}}.tag.skip{{background:var(--skip-bg);color:var(--skip)}}
.tag.fmt-webtoon{{background:#fff3cd;color:#7a5a00}}.tag.fmt-newsletter{{background:#eef2fd;color:var(--blue)}}
.post h3{{margin:6px 0 2px;font-size:18px;font-weight:800;line-height:1.35}}
.topic{{margin:0;color:var(--sub);font-size:14px}}
.meta{{font-size:12px;color:var(--sub);margin-top:4px}}
.actions{{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-top:10px}}
.btn{{font-size:13px;text-decoration:none;padding:6px 12px;border-radius:8px;border:1px solid var(--line);background:#fff;font-weight:600}}
.btn:hover{{border-color:var(--blue);color:var(--blue)}}
.btn.primary{{background:var(--blue);border-color:var(--blue);color:#fff}}.btn.primary:hover{{background:#1d47bd;color:#fff}}
.btn.ghost{{border-color:transparent;color:var(--sub)}}
.done{{margin-left:auto;font-size:13px;display:flex;gap:6px;align-items:center;cursor:pointer;user-select:none;padding:6px 10px;border-radius:8px;background:#f6f5f1}}
.done input{{width:16px;height:16px;accent-color:var(--ok)}}
.noup{{margin-left:auto;font-size:12px;color:var(--block)}}
.hidden{{display:none!important}}
.none{{padding:60px 0;text-align:center;color:var(--sub)}}
footer{{padding:30px 0 50px;color:var(--sub);font-size:12px;text-align:center}}
@media (max-width:860px){{.month{{grid-template-columns:1fr}}.month aside{{position:static}}
.post{{grid-template-columns:64px 1fr}}.thumb{{display:none}}.done,.noup{{margin-left:0}}.stats{{margin-left:0}}
header.top{{position:static}}.wrap{{padding:0 12px}}.toolbar input[type=search]{{min-width:0;flex-basis:100%}}
.chips,.monthnav{{max-width:100%;overflow-x:auto}}.chips button{{white-space:nowrap}}.stat{{padding:3px 9px}}
.next{{flex-direction:column;align-items:flex-start;gap:6px}}.next a{{margin-left:0}}.post{{gap:10px;padding:12px}}}}
.group{{margin-top:28px}}.group h4{{font-size:18px}}
</style></head><body>
<header class="top"><div class="wrap">
  <div class="titlebar"><h1><span>직직직</span>블로그 순번별 콘텐츠</h1>
    <div class="stats"><span class="stat">전체<b>{total}</b></span><span class="stat">올릴 차례<b>{postable}</b></span>
    <span class="stat">올린 글<b>{done}</b></span><span class="stat">✅ 준비됨<b>{ok}</b></span><span class="stat">⚠️ 확인<b>{check}</b></span><span class="stat">보류<b>{hold}</b></span></div></div>
  <div class="toolbar">
    <input type="search" id="q" placeholder="제목·주제·순번으로 찾기 (예: 퇴직공제, 5번째)">
    <div class="chips" data-filter="state"><button class="on" data-v="all">전체</button><button data-v="todo">올릴 차례</button><button data-v="done">올린 글</button><button data-v="hold">보류</button></div>
    <div class="chips" data-filter="format"><button class="on" data-v="all">모든 형식</button><button data-v="newsletter">카드뉴스</button><button data-v="webtoon">직직툰</button></div>
    <select id="cat"><option value="">모든 분류</option>{cat_opts}</select>
    <nav class="monthnav">{month_nav}</nav>
  </div>
</div></header>
<main class="wrap">
  <div class="next hidden" id="next"><span class="lbl">다음 차례</span><b id="nextTitle"></b><span id="nextWhen"></span><a id="nextLink" href="#">본문 열기</a></div>
  {body}
  <p class="none hidden" id="empty">조건에 맞는 글이 없습니다.</p>
</main>
<footer>프로그램이 글을 만들 때마다 자동으로 다시 만들어지는 페이지입니다. 순번과 '올림' 표시는 output/order.txt에서 고칩니다.</footer>
<script>
(function(){{
  var posts=[].slice.call(document.querySelectorAll('.post'));
  var next=document.querySelector('.post[data-state=todo]');
  if(next){{
    document.getElementById('next').classList.remove('hidden');
    document.getElementById('nextTitle').textContent=next.dataset.seq+'번째 · '+next.querySelector('h3').textContent;
    var a=next.querySelector('.btn.primary');document.getElementById('nextLink').href=a?a.getAttribute('href'):'#'+next.id;
  }}
  var f={{state:'all',format:'all'}};
  [].forEach.call(document.querySelectorAll('.chips'),function(g){{g.addEventListener('click',function(ev){{var b=ev.target.closest('button');if(!b)return;
    [].forEach.call(g.children,function(x){{x.classList.toggle('on',x===b)}});f[g.dataset.filter]=b.dataset.v;apply()}})}});
  var q=document.getElementById('q'),cat=document.getElementById('cat');q.addEventListener('input',apply);cat.addEventListener('change',apply);
  function apply(){{
    var s=q.value.trim().toLowerCase(),c=cat.value,shown=0;
    posts.forEach(function(p){{
      var ok=true;
      if(f.state!=='all')ok=p.dataset.state===f.state;
      if(ok&&f.format!=='all')ok=p.dataset.format===f.format;
      if(ok&&c)ok=p.dataset.category===c;
      if(ok&&s)ok=p.dataset.search.indexOf(s)>=0;
      p.classList.toggle('hidden',!ok);if(ok)shown++;
    }});
    [].forEach.call(document.querySelectorAll('.group'),function(g){{g.classList.toggle('hidden',!g.querySelector('.post:not(.hidden)'))}});
    document.getElementById('empty').classList.toggle('hidden',shown>0);
  }}
  apply();
}})();
</script>
</body></html>
"""

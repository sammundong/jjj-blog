"""Automatic checks: banned expressions, primary-source domains, duplicate topics."""
from __future__ import annotations

import re
from urllib.parse import urlparse

from . import config

# Fields that are our own prose. Source titles and URLs are not scanned for banned words.
PROSE_KEYS = ("title", "hook", "what", "when_who", "key_line", "todo", "faq", "closing", "hashtags", "card",
              "comic", "summary_table", "safety", "next_teaser", "comment_question")


def iter_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from iter_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from iter_strings(v)


def prose_strings(data: dict) -> list[str]:
    return [s for k in PROSE_KEYS for s in iter_strings(data.get(k))]


def scan(patterns: dict[str, str], texts: list[str]) -> list[str]:
    hits = []
    for label, pat in patterns.items():
        rx = re.compile(pat)
        if any(rx.search(t) for t in texts):
            hits.append(label)
    return hits


def hostname(url: str) -> str:
    try:
        return (urlparse(url or "").hostname or "").lower()
    except ValueError:
        return ""


def is_primary(url: str) -> bool:
    h = hostname(url)
    return bool(h) and any(h == d or h.endswith("." + d) for d in config.PRIMARY_DOMAINS)


def _norm(s: str) -> str:
    return re.sub(r"[\s\W_]+", "", s or "").lower()


def similarity(a: str, b: str) -> float:
    """Character-bigram Jaccard similarity. Works well enough for short Korean topics."""
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return 0.0
    sa = {a[i:i + 2] for i in range(len(a) - 1)} or {a}
    sb = {b[i:i + 2] for i in range(len(b) - 1)} or {b}
    return len(sa & sb) / len(sa | sb)


def most_similar(topic: str, title: str, recent: list[dict]) -> tuple[float, dict | None]:
    best: tuple[float, dict | None] = (0.0, None)
    for r in recent:
        s = max(similarity(topic, r.get("topic", "")), similarity(title, r.get("title", "")))
        if s > best[0]:
            best = (s, r)
    return best

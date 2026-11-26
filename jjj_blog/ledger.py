"""Publishing ledger (output/ledger.md): one line per generated post, used to avoid duplicate topics."""
from __future__ import annotations

from datetime import date
from pathlib import Path

HEADER = (
    "# 발행대장\n\n"
    "프로그램이 글을 만들 때마다 한 줄씩 자동으로 적습니다. 지난 8주 주제와 겹치지 않게 고를 때 씁니다.\n"
    "형식: 날짜 | 상태 | 분류 | 제목 | 주제 | 출처\n\n"
)


def read_recent(path: Path, today: date, days: int) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("- "):
            continue
        parts = [p.strip() for p in line[2:].split(" | ")]
        if len(parts) < 5:
            continue
        try:
            d = date.fromisoformat(parts[0])
        except ValueError:
            continue
        if parts[1].startswith("게시 금지"):
            continue
        if (today - d).days <= days:
            out.append({"date": parts[0], "status": parts[1], "category": parts[2], "title": parts[3], "topic": parts[4]})
    return out


def append(path: Path, entry: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(HEADER, encoding="utf-8")

    def clean(v) -> str:
        return str(v).replace("|", "/").replace("\n", " ").strip()

    keys = ("date", "status", "category", "title", "topic", "sources")
    line = "- " + " | ".join(clean(entry.get(k, "")) for k in keys) + "\n"
    with path.open("a", encoding="utf-8") as f:
        f.write(line)

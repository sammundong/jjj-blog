"""Optional Discord notification. Does nothing unless DISCORD_WEBHOOK_URL is set.

When files are given (strip.jpg, post.txt), they are attached so the post can be made from a phone.
"""
from __future__ import annotations

import json
import mimetypes
import os
import urllib.request
import uuid
from pathlib import Path

MAX_ATTACH_BYTES = 9 * 1024 * 1024  # stay under Discord's default upload limit


def _multipart(message: str, files: list[Path]) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    parts: list[bytes] = []

    def field(headers: str, body: bytes) -> None:
        parts.append(f"--{boundary}\r\n{headers}\r\n\r\n".encode("utf-8") + body + b"\r\n")

    field('Content-Disposition: form-data; name="payload_json"\r\nContent-Type: application/json',
          json.dumps({"content": message[:1900]}, ensure_ascii=False).encode("utf-8"))
    for i, p in enumerate(files):
        ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        field(f'Content-Disposition: form-data; name="files[{i}]"; filename="{p.name}"\r\nContent-Type: {ctype}', p.read_bytes())
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def discord(message: str, files: list[Path] | None = None) -> None:
    url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not url:
        return
    files = [p for p in (files or []) if p.exists()]
    if files and sum(p.stat().st_size for p in files) <= MAX_ATTACH_BYTES:
        body, ctype = _multipart(message, files)
    else:
        body, ctype = json.dumps({"content": message[:1900]}, ensure_ascii=False).encode("utf-8"), "application/json"
    req = urllib.request.Request(url, data=body, headers={"Content-Type": ctype, "User-Agent": "jjj-blog/1.0"})
    try:
        urllib.request.urlopen(req, timeout=30).read()
    except Exception as e:  # a failed notification must not fail the run
        print(f"[알림] 디스코드 전송 실패: {e}")


def folder_link(folder_name: str) -> str:
    server = os.environ.get("GITHUB_SERVER_URL")
    repo = os.environ.get("GITHUB_REPOSITORY")
    ref = os.environ.get("GITHUB_REF_NAME")
    if server and repo and ref:
        return f"{server}/{repo}/tree/{ref}/output/{folder_name}"
    return f"output/{folder_name}"

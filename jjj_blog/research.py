"""Claude API calls: research with web search/fetch, JSON extraction and repair, banned-word rewrite."""
from __future__ import annotations

import json
import re
from datetime import date

from . import config

WEEKDAYS = "월화수목금토일"
USAGE_KEYS = ("input_tokens", "output_tokens", "cache_creation_input_tokens",
              "cache_read_input_tokens", "web_search_requests", "web_fetch_requests")


class ResearchError(Exception):
    pass


def make_client():
    try:
        import anthropic
    except ImportError as e:  # pragma: no cover
        raise ResearchError("anthropic 패키지가 없습니다. pip install -r requirements.txt 를 먼저 실행하세요.") from e
    import os
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise ResearchError("ANTHROPIC_API_KEY가 없습니다. .env 파일이나 GitHub Secrets에 넣어 주세요.")
    return anthropic.Anthropic(max_retries=3, timeout=900)


def _get(obj, key, default=0):
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(key, default) or default
    return getattr(obj, key, default) or default


def empty_usage() -> dict:
    return {k: 0 for k in USAGE_KEYS}


def add_usage(total: dict, part: dict) -> dict:
    for k in USAGE_KEYS:
        total[k] = total.get(k, 0) + part.get(k, 0)
    return total


def usage_of(resp) -> dict:
    u = getattr(resp, "usage", None)
    out = empty_usage()
    for k in USAGE_KEYS[:4]:
        out[k] = _get(u, k)
    stu = _get(u, "server_tool_use", None)
    out["web_search_requests"] = _get(stu, "web_search_requests")
    out["web_fetch_requests"] = _get(stu, "web_fetch_requests")
    return out


def text_of(content) -> str:
    return "".join(getattr(b, "text", "") for b in content if getattr(b, "type", None) == "text")


def extract_json(text: str) -> dict:
    candidates = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S)[::-1]
    if not candidates:
        s, e = text.find("{"), text.rfind("}")
        if s != -1 and e > s:
            candidates = [text[s:e + 1]]
    for c in candidates:
        try:
            data = json.loads(c)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            continue
    raise ValueError("답변에서 JSON을 찾지 못했습니다.")


def build_user_message(today: date, recent: list[dict], exclude: list[str], written_on: date | None = None) -> str:
    if written_on and written_on != today:
        lines = [f"이 글은 {today.isoformat()}({WEEKDAYS[today.weekday()]}) 아침에 예약 발행됩니다. "
                 f"실제로 조사하는 날은 {written_on.isoformat()}({WEEKDAYS[written_on.weekday()]})입니다. "
                 "발행일에도 유효한 내용만 고르고, 발행일 전에 끝나는 기한은 다루지 마세요. 직직직 블로그 글 1편을 위한 조사를 시작하세요."]
    else:
        lines = [f"오늘은 {today.isoformat()}({WEEKDAYS[today.weekday()]})입니다. 직직직 블로그 글 1편을 위한 조사를 시작하세요."]
    if today.weekday() in config.WEBTOON_DAYS:
        lines += ["", "이번 글은 웹툰(직직툰) 형식으로 씁니다. format은 webtoon으로 하고, 현장 용어·안전 수칙·서류 절차처럼 "
                      "이야기로 풀기 좋은 주제를 고르세요. 시의성 있는 제도 소식이 아니어도 됩니다."]
    lines += ["", "최근 8주 동안 이미 다룬 주제와 같은 주에 예약된 글입니다. 겹치는 주제는 고르지 마세요:"]
    lines += [f"- {r['date']} | {r['title']} | {r['topic']}" for r in recent] or ["- 없음"]
    if exclude:
        lines += ["", "이번에 특히 제외할 주제입니다(방금 고른 주제가 지난 글과 겹쳤습니다):"]
        lines += [f"- {t}" for t in exclude]
    lines += ["", "지시대로 조사한 뒤, 마지막에 JSON 코드블록 하나만 출력하세요."]
    return "\n".join(lines)


def research_once(client, system: str, user_text: str, max_continues: int = 6) -> tuple[dict, dict, str]:
    tools = [config.WEB_SEARCH_TOOL, config.WEB_FETCH_TOOL]
    messages: list[dict] = [{"role": "user", "content": user_text}]
    usage = empty_usage()
    texts: list[str] = []
    for _ in range(max_continues + 1):
        resp = client.messages.create(model=config.MODEL, max_tokens=config.MAX_TOKENS,
                                      system=system, messages=messages, tools=tools)
        add_usage(usage, usage_of(resp))
        texts.append(text_of(resp.content))
        if resp.stop_reason == "pause_turn":
            # Send the paused turn back unchanged, with the same tools, to let it continue.
            messages.append({"role": "assistant", "content": resp.content})
            continue
        if resp.stop_reason == "max_tokens":
            raise ResearchError("답변이 길어 중간에 끊겼습니다. config.py의 MAX_TOKENS를 늘리세요.")
        break
    else:
        raise ResearchError("조사가 너무 길어져 멈췄습니다(pause_turn 반복).")
    raw = "\n".join(texts)
    try:
        data = extract_json(raw)
    except ValueError:
        data, u2 = repair_json(client, raw)
        add_usage(usage, u2)
    return data, usage, raw


def repair_json(client, broken: str) -> tuple[dict, dict]:
    resp = client.messages.create(
        model=config.MODEL, max_tokens=config.MAX_TOKENS,
        system="너는 JSON 정리 도구다. 입력에서 블로그 글 JSON 객체 하나를 찾아 문법이 올바른 JSON으로만 출력한다. 내용은 바꾸지 않는다.",
        messages=[{"role": "user", "content": broken[-40000:]}],
    )
    return extract_json(text_of(resp.content)), usage_of(resp)


def rewrite_banned(client, data: dict, hits: list[str]) -> tuple[dict, dict]:
    prompt = (
        "아래 JSON의 문자열 값에서 다음 금지 표현을 쓰지 않도록, 해당 문장만 자연스럽게 고쳐라. "
        "사실, 숫자, 날짜, URL, 키 이름, sources와 numbers 항목은 바꾸지 마라. "
        "같은 구조의 JSON 하나만 ```json 코드블록으로 출력하라.\n"
        f"금지 표현: {', '.join(hits)}\n\n" + json.dumps(data, ensure_ascii=False)
    )
    resp = client.messages.create(model=config.MODEL, max_tokens=config.MAX_TOKENS,
                                  messages=[{"role": "user", "content": prompt}])
    fixed = extract_json(text_of(resp.content))
    # never let a rewrite touch the evidence
    fixed["sources"] = data.get("sources", [])
    fixed["numbers"] = data.get("numbers", [])
    return fixed, usage_of(resp)


def estimate_cost(usage: dict, model: str) -> float | None:
    p = config.PRICES.get(model)
    if not p:
        return None
    m = 1_000_000
    return (usage.get("input_tokens", 0) * p["input"] / m
            + usage.get("cache_creation_input_tokens", 0) * p["cache_write"] / m
            + usage.get("cache_read_input_tokens", 0) * p["cache_read"] / m
            + usage.get("output_tokens", 0) * p["output"] / m
            + usage.get("web_search_requests", 0) * config.WEB_SEARCH_PRICE)

"""Settings for the JJJ blog generator. Change values here, not in the other modules."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = ROOT / "output"
SAMPLE_OUTPUT_DIR = ROOT / "output_sample"
PROMPT_PATH = ROOT / "prompts" / "system.md"
SAMPLE_JSON = ROOT / "samples" / "sample_post.json"
SAMPLE_WEBTOON_JSON = ROOT / "samples" / "sample_webtoon.json"
FONTS_DIR = ROOT / "fonts"

# Mascot images for webtoon panels. Put transparent PNGs here (see assets/mascot/README.md).
MASCOT_DIR = ROOT / "assets" / "mascot"
MASCOT_NAME = "직직이"
FORMATS = ["newsletter", "webtoon"]

# Weekly batch: posts are made for these weekdays (0=Mon) of the coming week, to be reserved on Naver.
WEEK_DAYS = [0, 2, 4]
WEBTOON_DAYS = [2]  # weekdays whose post is a webtoon (직직툰)
PUBLISH_TIME = "07:00"

TIMEZONE = "Asia/Seoul"

# Model and output length. Override the model with the JJJ_MODEL env var.
MODEL = os.environ.get("JJJ_MODEL") or "claude-sonnet-5-5"
MAX_TOKENS = 20000

# Primary sources: the only domains web_fetch may open. Subdomains are included automatically.
PRIMARY_DOMAINS = [
    "korea.kr",          # 정책브리핑
    "moel.go.kr",        # 고용노동부
    "molit.go.kr",       # 국토교통부
    "pps.go.kr",         # 조달청
    "gyeongnam.go.kr",   # 경상남도
    "busan.go.kr",       # 부산광역시
    "ulsan.go.kr",       # 울산광역시
    "law.go.kr",         # 국가법령정보센터
    "moleg.go.kr",       # 법제처
    "lawmaking.go.kr",   # 국민참여입법센터(입법예고)
    "scourt.go.kr",      # 법원(종합법률정보 포함)
    "kosha.or.kr",       # 안전보건공단
    "cw.or.kr",          # 건설근로자공제회
    "comwel.or.kr",      # 근로복지공단
    "work24.go.kr",      # 고용24
    "data.go.kr",        # 공공데이터포털
    "korean.go.kr",      # 국립국어원(현장 용어 순화어)
]

# Search is open (news and competitor newsletters are used for topic discovery only).
WEB_SEARCH_TOOL = {
    "type": "web_search_20250305",
    "name": "web_search",
    "max_uses": 6,
    "user_location": {
        "type": "approximate",
        "city": "Changwon",
        "region": "Gyeongsangnam-do",
        "country": "KR",
        "timezone": "Asia/Seoul",
    },
}

# Fetch is locked to primary-source domains, so facts can only come from them.
WEB_FETCH_TOOL = {
    "type": "web_fetch_20250910",
    "name": "web_fetch",
    "max_uses": 5,
    "allowed_domains": PRIMARY_DOMAINS,
    "max_content_tokens": 8000,
}

# Expressions that block publishing (checked on our own prose only, not on source titles).
BANNED_PATTERNS = {
    "알선": r"알선",
    "소개해 드림": r"소개해\s*드",
    "취업 추천": r"취업\s*추천",
    "취업 지원": r"취업\s*지원",
    "취업 연계": r"취업\s*연계",
    "인력 공급": r"인력\s*공급",
    "수수료": r"수수료",
    "일자리 보장": r"일자리\s*보장",
    "바로 취업": r"바로\s*취업",
    "지원하기(버튼 표현)": r"지원하기(?!\s*위)",
}

# Expressions a human should look at once (do not block).
CAUTION_PATTERNS = {
    "인력사무소": r"인력사무소",
    "보통인부": r"보통인부",
    "중개": r"중개",
    "매칭": r"매칭",
}

CATEGORIES = ["제도 변경", "이번 주 사건", "계약서·서류", "현장 꿀팁", "부울경 현장 동향", "경남 현장 동향"]

LANDING_URL = "https://www.3jik.com/landing/jik"
SLOGAN = "건설 인력 직접 찾고, 직접 보고, 직접 뽑고"
REQUIRED_TAGS = ["#직직직", "#부울경건설"]
MAX_TAGS = 12
TITLE_MAX = 28
LEDGER_WINDOW_DAYS = 56
DUP_THRESHOLD = 0.55
DDAY_WINDOW = 7

# Cost estimate (USD per million tokens, official price list as of 2026-11). Update if you change MODEL.
PRICES = {
    "claude-sonnet-5-5": {"input": 2.0, "output": 10.0, "cache_write": 2.5, "cache_read": 0.10},
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50, "cache_write": 0.125, "cache_read": 0.01},
    "claude-opus-5-5": {"input": 4.0, "output": 20.0, "cache_write": 5.0, "cache_read": 0.20},
}
WEB_SEARCH_PRICE = 0.01  # USD per search ($10 per 1,000)

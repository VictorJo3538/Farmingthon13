"""LLM 게이트웨이 설정. .env의 LLM_BASE_URL / LLM_MODEL / LLM_EFFORT를 따른다."""
import json
import os

from openai import AsyncOpenAI

import easytoon_app

DEFAULT_MODEL = "claude-sonnet-5-5"
DEFAULT_MAX_TOKENS = 8000  # 사고 토큰까지 포함되므로 넉넉히 잡는다


def make_client(api_key: str) -> AsyncOpenAI:
    if not easytoon_app.API_ENABLED:
        raise RuntimeError("API 호출이 꺼져 있습니다(easytoon_app/__init__.py의 API_ENABLED).")
    base_url = os.environ.get("LLM_BASE_URL")
    if not base_url:
        # 기본 주소를 두면 다른 서비스의 키가 엉뚱한 서버로 갈 수 있다.
        raise RuntimeError(".env에 LLM_BASE_URL을 넣어 주세요.")
    return AsyncOpenAI(api_key=api_key, base_url=base_url)


def model_name() -> str:
    return os.environ.get("LLM_MODEL") or DEFAULT_MODEL


def completion_options() -> dict:
    """모든 생성 호출에 공통으로 넣는 인자."""
    options: dict = {"model": model_name(), "max_tokens": DEFAULT_MAX_TOKENS}
    effort = os.environ.get("LLM_EFFORT")
    if effort:
        options["reasoning_effort"] = effort
    return options


def parse_json(text: str) -> dict:
    """응답에서 마크다운 코드 펜스를 걷어내고 JSON으로 파싱한다."""
    text = text.strip()
    if text.startswith("```"):
        parts = text.split("```")
        text = parts[1] if len(parts) > 1 else text
        if text.startswith("json"):
            text = text[4:]
    return json.loads(text.strip())

from openai import OpenAI

from easytoon.webtoon import config


def get_baze_text_client(api_key: str) -> OpenAI:
    """BAZE Gateway는 OpenAI SDK와 호환된다 (base_url만 변경)."""
    return OpenAI(api_key=api_key, base_url=config.BAZE_BASE_URL, timeout=300.0, max_retries=2)


def chat(
    client: OpenAI,
    messages: list[dict],
    model: str = config.TEXT_MODEL,
    temperature: float = config.TEXT_TEMPERATURE,
    max_tokens: int = config.TEXT_MAX_TOKENS,
) -> str:
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    choice = response.choices[0]
    content = choice.message.content or ""
    if choice.finish_reason == "length":
        raise RuntimeError(
            "대본 응답이 max_tokens에서 잘렸습니다. WEBTOON_TEXT_MAX_TOKENS를 늘려 주세요."
        )
    return content

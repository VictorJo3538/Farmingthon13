import json
import logging
import re

from pydantic import ValidationError

from easytoon.webtoon import config
from easytoon.webtoon.compositor import render_webtoon_png
from easytoon.webtoon.image_client import BazeImageClient
from easytoon.webtoon.image_pipeline import generate_character_references, generate_panel_images
from easytoon.webtoon.models import WebtoonScript
from easytoon.webtoon.prompt_builder import build_script_prompt
from easytoon.webtoon.text_client import chat, get_baze_text_client

log = logging.getLogger(__name__)

_CODE_BLOCK_RE = re.compile(r"```(?:json)?\s*(\{.*\})\s*```", re.DOTALL)


class ScriptGenerationError(RuntimeError):
    pass


def extract_json(text: str) -> dict:
    """```json``` 코드블록 → 없으면 첫 '{'부터 마지막 '}'까지를 JSON으로 파싱."""
    m = _CODE_BLOCK_RE.search(text)
    if m:
        raw = m.group(1)
    else:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("응답에서 JSON 객체를 찾지 못했습니다.")
        raw = text[start:end + 1]
    return json.loads(raw)


def generate_script(
    policy_raw_json: dict,
    api_key: str,
    visual_tone: str = "",
    text_model: str = config.TEXT_MODEL,
    max_attempts: int = 3,
) -> WebtoonScript:
    """대본 JSON 생성 + 스키마 검증. 형식이 틀리면 오류를 알려 주고 다시 받는다."""
    client = get_baze_text_client(api_key)
    messages = [{"role": "user", "content": build_script_prompt(policy_raw_json, visual_tone)}]
    last_error = None

    for attempt in range(1, max_attempts + 1):
        reply = chat(client, messages, model=text_model)
        try:
            return WebtoonScript.model_validate(extract_json(reply))
        except (ValueError, ValidationError) as e:  # json.JSONDecodeError는 ValueError의 하위 클래스
            last_error = e
            log.warning("대본 JSON 오류 (%d/%d): %s", attempt, max_attempts, e)
            messages += [
                {"role": "assistant", "content": reply},
                {"role": "user", "content": (
                    "출력이 요구한 JSON 스키마에 맞지 않습니다. 오류:\n"
                    f"{str(e)[:2000]}\n\n"
                    "내용과 모든 규칙은 그대로 유지하고, 오류만 고친 전체 JSON을 ```json 코드블록 하나로만 다시 출력하라."
                )},
            ]
    raise ScriptGenerationError(f"대본 JSON 생성 실패 ({max_attempts}회 시도): {last_error}")


def run_webtoon_pipeline(
    policy_raw_json: dict,
    api_key: str,
    visual_tone: str = "",
    output_path: str = "webtoon_output.png",
    text_model: str = config.TEXT_MODEL,
) -> dict:
    """정책 JSON → 프롬프트 → 대본(검증) → 캐릭터 레퍼런스 → 컷 원화 → 한글 합성 358px PNG"""
    script_model = generate_script(policy_raw_json, api_key, visual_tone, text_model)
    script = script_model.model_dump()

    with BazeImageClient(api_key) as image_client:
        reference_sheets = generate_character_references(script["characters"], image_client)
        panel_images = generate_panel_images(script, reference_sheets, image_client)

    final_path = render_webtoon_png(script, panel_images, output_path)

    return {
        "png_path": final_path,
        "title": script["title"],
        "one_liner": script["one_liner"],
        "script": script,
    }

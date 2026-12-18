"""
돈다바짜 etl/transform/llm_normalizer.py의 프롬프트와 LLM 클라이언트를 그대로 쓰되,
스키마 오류로 청년 혜택이 통째로 버려지는 것을 줄이는 얇은 래퍼.

기존 normalize_policy는 PolicySchema 검증이 실패하면 재시도 없이 None을 돌려준다.
예) LLM이 benefit_start_lag_days=730("2년 뒤 수혜")을 내면 상한(365) 초과로 정책 전체가 사라진다.
여기서는 (1) 범위를 벗어난 값을 보정하고 (2) 그래도 실패하면 오류 내용을 알려 주고 한 번 더 시도한다.
"""
import asyncio
import json
import os

from pydantic import ValidationError

from easytoon_app.llm_client import completion_options, make_client, parse_json
from easytoon_app.prompt import SYSTEM_PROMPT, _build_user_message, _get_known_exclusives_for
from easytoon_app.schema import PolicySchema


# 출력 토큰 절약 규칙. 돈다바짜 프롬프트(etl)는 수정하지 않고 뒤에 덧붙인다.
# 생략해도 되는 필드는 PolicySchema 기본값이 채우고, source_url·host_org·super_region은
# run.py의 to_policy가 어차피 API 값으로 덮어쓴다.
TOKEN_SAVING_RULES = """

[출력 토큰 절약 규칙 — 반드시 지킬 것]
- 설명·사고 과정 없이 JSON 객체 하나만, 들여쓰기·줄바꿈 없이 한 줄로 출력하세요.
- source_url, host_org, super_region은 출력하지 마세요(API 값을 대신 씁니다).
- 값이 null인 필드는 생략하세요. 단, title·category·benefit_type·income_type·is_supplementary·is_open_ended·confidence·tiers는 항상 출력하세요.
- 서술 필드는 핵심만 쓰고 원문을 옮겨 적지 마세요: situational_condition 200자, benefit_description 120자, income_standard 80자 이내."""

SYSTEM = SYSTEM_PROMPT + TOKEN_SAVING_RULES
MAX_TOKENS = 4000  # 기본 8000은 과하다. JSON은 보통 1000토큰 안쪽이다.

# 이번 실행에서 쓴 토큰 합계. 크레딧이 어디서 나가는지 눈으로 보려고 모은다.
USAGE = {"calls": 0, "prompt": 0, "completion": 0}


def _record_usage(response, name: str) -> None:
    usage = getattr(response, "usage", None)
    if usage is None:
        return
    USAGE["calls"] += 1
    USAGE["prompt"] += usage.prompt_tokens or 0
    USAGE["completion"] += usage.completion_tokens or 0
    print(f"  [토큰] {name[:20]}: 입력 {usage.prompt_tokens} / 출력 {usage.completion_tokens}")


def sanitize(data: dict) -> dict:
    """스키마 상한을 넘는 값을 상한으로 맞춘다. 의미가 바뀌는 값(금액 등)은 건드리지 않는다."""
    lag = data.get("benefit_start_lag_days")
    if isinstance(lag, (int, float)):
        data["benefit_start_lag_days"] = max(0, min(int(lag), 365))
    return data


async def normalize_one(client, raw_text: str, source_url: str, name: str, retries: int = 2):
    """성공하면 PolicySchema, 크레딧이 바닥나면 "CREDIT_EXHAUSTED", 그 외 실패는 None."""
    known = _get_known_exclusives_for(name)
    text_limits = [4000, 2000, 1000]
    feedback = ""

    for attempt in range(retries + 1):
        user_message = _build_user_message(raw_text, source_url, known, text_limits[min(attempt, 2)])
        try:
            response = await client.chat.completions.create(
                **{**completion_options(), "max_tokens": MAX_TOKENS},
                messages=[
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": user_message + feedback},
                ],
            )
            _record_usage(response, name)
            return PolicySchema(**sanitize(parse_json(response.choices[0].message.content)))
        except json.JSONDecodeError as e:
            print(f"  [JSON 재시도 {attempt + 1}] {name}: {e}")
        except ValidationError as e:
            first = e.errors()[0]
            print(f"  [스키마 재시도 {attempt + 1}] {name}: {first['loc']} {first['msg']}")
            feedback = f"\n\n[이전 응답의 오류: {first['loc']} {first['msg']}. 스키마 범위를 지켜 다시 작성하세요.]"
        except Exception as e:
            text = str(e)
            if "402" in text or "insufficient_quota" in text or "크레딧" in text:
                return "CREDIT_EXHAUSTED"
            if "429" in text:
                await asyncio.sleep(5)
                continue
            print(f"  [LLM 오류] {name}: {text[:200]}")
            return None
        await asyncio.sleep(1)
    print(f"  [최종 실패] {name}")
    return None


async def normalize_batch(items: list[tuple[str, str, str]], api_key: str,
                          concurrency: int = 2, checkpoint_path: str = "checkpoint.json"):
    """items: (본문, 출처 URL, 정책명). 돈다바짜 normalize_batch와 같은 시그니처·반환값."""
    checkpoint: dict[str, dict] = {}
    if os.path.exists(checkpoint_path):
        with open(checkpoint_path, encoding="utf-8") as f:
            checkpoint = json.load(f)
        print(f"  → 체크포인트 로드: {len(checkpoint)}개 이미 처리됨")

    client = make_client(api_key)
    semaphore = asyncio.Semaphore(concurrency)
    results: list[PolicySchema | None] = [None] * len(items)
    exhausted = False

    async def work(i: int, item: tuple[str, str, str]) -> None:
        nonlocal exhausted
        text, url, name = item
        if url in checkpoint:
            try:
                results[i] = PolicySchema(**checkpoint[url])
            except Exception:
                pass
            return
        async with semaphore:
            if exhausted:
                return
            result = await normalize_one(client, text, url, name)
            if result == "CREDIT_EXHAUSTED":
                exhausted = True
                return
            results[i] = result
            if isinstance(result, PolicySchema):
                checkpoint[url] = result.model_dump(mode="json", serialize_as_any=True)
                with open(checkpoint_path, "w", encoding="utf-8") as f:
                    json.dump(checkpoint, f, ensure_ascii=False, default=str)
            await asyncio.sleep(1.0)

    await asyncio.gather(*[work(i, it) for i, it in enumerate(items)])
    if USAGE["calls"]:
        print(f"  → LLM {USAGE['calls']}회 호출, 토큰 합계: 입력 {USAGE['prompt']} / 출력 {USAGE['completion']}")
    return results, exhausted

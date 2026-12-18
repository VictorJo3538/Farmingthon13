import os
import re
import uuid
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from dependencies.auth import get_current_user
from easytoon.webtoon import config
from easytoon.webtoon.orchestrator import ScriptGenerationError, run_webtoon_pipeline
from easytoon.webtoon.policy_loader import UnsupportedSourceError, load_policy_detail

router = APIRouter(prefix="/webtoon", tags=["청년이지툰 · 웹툰"])

os.makedirs(config.OUTPUT_DIR, exist_ok=True)
_FILENAME_RE = re.compile(r"^[0-9a-f]{32}\.png$")


class WebtoonFromSourceRequest(BaseModel):
    source: str  # "gov24" | "welfare_local" | "welfare_national"
    policy_id: str
    visual_tone: str = ""


class WebtoonFromRawRequest(BaseModel):
    policy_raw_json: dict
    visual_tone: str = ""


def _api_key() -> str:
    try:
        return config.get_api_key()
    except RuntimeError as e:
        raise HTTPException(500, str(e))


def _generate(policy_raw: dict, visual_tone: str) -> dict:
    api_key = _api_key()
    filename = f"{uuid.uuid4().hex}.png"
    try:
        result = run_webtoon_pipeline(
            policy_raw_json=policy_raw,
            api_key=api_key,
            visual_tone=visual_tone,
            output_path=os.path.join(config.OUTPUT_DIR, filename),
        )
    except ScriptGenerationError as e:
        raise HTTPException(502, f"대본 생성 실패: {e}")
    except Exception as e:
        raise HTTPException(500, f"웹툰 생성 실패: {type(e).__name__}: {e}")

    return {
        "title": result["title"],
        "one_liner": result["one_liner"],
        "png_url": f"/webtoon/file/{filename}",
        "official_links": result["script"]["official_links"],
        "script": result["script"],
    }


# 이미지 생성 API 비용이 들어서 생성 엔드포인트는 로그인(Supabase JWT)한 사용자만 호출할 수 있다.
# 파이프라인이 동기(블로킹)이고 수 분 걸리므로 async가 아닌 def로 둔다.
# FastAPI가 스레드풀에서 실행해 이벤트 루프를 막지 않고, Playwright sync API도 정상 동작한다.

@router.post("/generate/from-source")
def generate_from_source(req: WebtoonFromSourceRequest, _user_id: UUID = Depends(get_current_user)):
    """기존 공고 수집기로 정책 상세를 가져와 웹툰 생성."""
    try:
        policy_raw = load_policy_detail(req.source, req.policy_id)
    except UnsupportedSourceError as e:
        raise HTTPException(400, str(e))
    if not policy_raw:
        raise HTTPException(404, f"정책을 찾을 수 없습니다: {req.source}/{req.policy_id}")
    return _generate(policy_raw, req.visual_tone)


@router.post("/generate/from-raw")
def generate_from_raw(req: WebtoonFromRawRequest, _user_id: UUID = Depends(get_current_user)):
    """정책 JSON을 직접 넣어 웹툰 생성 (테스트, kstartup·LH 등 상세 API 없는 소스용)."""
    if not req.policy_raw_json:
        raise HTTPException(400, "policy_raw_json이 비어 있습니다.")
    return _generate(req.policy_raw_json, req.visual_tone)


@router.get("/file/{filename}")
def get_webtoon_file(filename: str):
    if not _FILENAME_RE.fullmatch(filename):
        raise HTTPException(400, "잘못된 파일 이름입니다.")
    path = os.path.join(config.OUTPUT_DIR, filename)
    if not os.path.isfile(path):
        raise HTTPException(404, "파일을 찾을 수 없습니다.")
    return FileResponse(path, media_type="image/png")

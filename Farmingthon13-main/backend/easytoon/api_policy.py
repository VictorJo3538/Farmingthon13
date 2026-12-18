"""기존 DB 정책(policies 테이블)과 청년이지툰 기능을 잇는 API.

- GET  /documents/checklist/{policy_id}        정책 설명에서 필요 서류를 뽑아 처리 방식까지 붙인 목록
- POST /webtoon/generate/from-policy/{policy_id} DB 정책 한 건으로 웹툰 생성 (로그인 필요, 결과 캐시)

웹툰 생성은 수 분 걸리므로 DB 세션은 정책을 읽자마자 닫는다
(PgBouncer 트랜잭션 풀에서 커넥션을 오래 잡고 있지 않도록).
"""
import hashlib
import json
import os
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import joinedload

from database import SessionLocal
from dependencies.auth import get_current_user
from models.policy import Policy

from easytoon.api_webtoon import _generate
from easytoon.normalizer import build_document_list
from easytoon.preprocessor import preprocess_notice
from easytoon.webtoon import config as webtoon_config

router = APIRouter(tags=["청년이지툰 · DB 정책 연동"])

_CATEGORY_KO = {
    "housing": "주거", "finance": "금융", "employment": "일자리", "education": "교육",
    "health": "건강", "culture": "문화", "welfare": "복지", "startup": "창업",
    "military": "병역", "rights": "권리", "scholarship": "장학금",
}
_BENEFIT_TYPE_KO = {
    "subsidy": "현금 지원금", "loan": "대출", "savings": "적금·자산형성", "voucher": "바우처",
    "interest_subsidy": "이자 지원", "goods": "현물", "cashback": "캐시백", "pass": "이용권",
    "training": "교육·훈련", "other": "기타",
}


def _ratio_text(value) -> str | None:
    """중위소득 비율(0.8) → '기준 중위소득 80%'"""
    if value is None:
        return None
    return f"기준 중위소득 {round(value * 100)}%"


def _load_policy(policy_id: UUID) -> tuple[dict, list[str]]:
    """정책 한 건을 웹툰·서류 모듈이 읽을 dict로 바꾼다. (policy_dict, 배타 정책명 목록)"""
    db = SessionLocal()
    try:
        p = (
            db.query(Policy)
            .options(joinedload(Policy.tiers))
            .filter(Policy.id == policy_id)
            .first()
        )
        if p is None:
            raise HTTPException(404, f"정책 ID {policy_id}를 찾을 수 없습니다.")

        exclusive_names: list[str] = []
        exclusive_ids = [str(x) for x in (p.exclusive_with or [])]
        if exclusive_ids:
            rows = db.query(Policy.id, Policy.title).filter(Policy.id.in_(exclusive_ids)).all()
            exclusive_names = [r.title for r in rows]

        # 값이 없으면 None 그대로 둔다. 웹툰 지시문은 null을 '정보 없음'으로 해석한다.
        policy = {
            "정책ID": str(p.id),
            "정책명": p.title,
            "분야": _CATEGORY_KO.get(p.category, p.category),
            "지원형태": _BENEFIT_TYPE_KO.get(p.benefit_type, p.benefit_type),
            "주관기관": p.host_org,
            "공식안내URL": p.source_url,
            "지역": p.super_region,
            "최소연령(만)": p.age_min,
            "최대연령(만)": p.age_max,
            "소득기준": p.income_standard,
            "소득상한": _ratio_text(p.income_threshold),
            "소득하한": _ratio_text(p.income_threshold_min),
            "부모소득상한": _ratio_text(p.parent_income_threshold),
            "소득산정방식": p.income_type,
            "미취업자만_대상": bool(p.target_unemployed_only),
            "기타_신청조건": p.situational_condition,
            "지원내용": p.benefit_description,
            "신청시작일": p.apply_start.isoformat() if p.apply_start else None,
            "신청마감일": p.apply_end.isoformat() if p.apply_end else None,
            "상시모집": bool(p.is_open_ended),
            "중복수혜_불가_정책": exclusive_names,
            "중복제한_범위": p.exclusive_scope,
            "자격조건_태그": list(p.condition_tags or []),
            "소득구간별_지원액": [
                {
                    "적용_소득상한": _ratio_text(t.max_income_ratio),
                    "월_지원액(원)": t.monthly_benefit,
                    "지원기간(개월)": t.duration_months,
                }
                for t in p.tiers
            ],
        }
        return policy, exclusive_names
    finally:
        db.close()


def _policy_text(policy: dict) -> str:
    """서류 추출용 평문. 값이 있는 항목만 이어 붙인다."""
    keys = ["정책명", "주관기관", "지원내용", "기타_신청조건", "소득기준"]
    return "\n".join(f"{k}: {policy[k]}" for k in keys if policy.get(k))


# ---------------------------------------------------------------- 서류 체크리스트

_checklist_cache: dict[str, dict] = {}


@router.get("/documents/checklist/{policy_id}")
def get_document_checklist(policy_id: UUID):
    """DB 정책의 설명 문장에서 서류명을 찾아 처리 방식(동의 생략/모의 발급/업로드)을 붙인다.
    서류가 명시되지 않은 정책은 '접수처 문의' 항목 하나만 돌려준다."""
    key = str(policy_id)
    if key in _checklist_cache:
        return _checklist_cache[key]

    policy, _ = _load_policy(policy_id)
    extracted = preprocess_notice(policy_id=key, notice_text=_policy_text(policy), title=policy["정책명"])
    documents = build_document_list(
        extracted.required_documents_raw,
        fallback_name="제출서류 미명시 (공식 공고 또는 접수처 문의 필요)",
    )
    result = {
        "policy_id": key,
        "title": policy["정책명"],
        "source_url": policy["공식안내URL"],
        "documents_found": bool(extracted.required_documents_raw),
        "document_list": [d.model_dump() for d in documents],
    }
    _checklist_cache[key] = result
    return result


# ---------------------------------------------------------------- 웹툰

class WebtoonFromPolicyRequest(BaseModel):
    visual_tone: str = ""
    force: bool = False  # true면 캐시를 무시하고 새로 생성


def _cache_path(policy_id: UUID, visual_tone: str) -> str:
    digest = hashlib.sha1(f"{policy_id}|{visual_tone.strip()}".encode()).hexdigest()[:16]
    return os.path.join(webtoon_config.OUTPUT_DIR, f"cache_{digest}.json")


@router.post("/webtoon/generate/from-policy/{policy_id}")
def generate_webtoon_from_policy(
    policy_id: UUID,
    req: WebtoonFromPolicyRequest,
    _user_id: UUID = Depends(get_current_user),
):
    """DB 정책 한 건으로 웹툰 생성. 같은 정책·톤은 저장된 결과를 바로 돌려준다(시연 전 미리 생성 권장)."""
    cache = _cache_path(policy_id, req.visual_tone)
    if not req.force and os.path.isfile(cache):
        with open(cache, encoding="utf-8") as f:
            cached = json.load(f)
        png_name = cached["png_url"].rsplit("/", 1)[-1]
        if os.path.isfile(os.path.join(webtoon_config.OUTPUT_DIR, png_name)):
            return {**cached, "cached": True}

    policy, _ = _load_policy(policy_id)
    result = _generate(policy, req.visual_tone)

    os.makedirs(webtoon_config.OUTPUT_DIR, exist_ok=True)
    with open(cache, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    return {**result, "cached": False}

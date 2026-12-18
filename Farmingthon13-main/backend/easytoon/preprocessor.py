import os
import json
import re
from easytoon.models import NoticeExtract, Eligibility

SYSTEM_PROMPT = """너는 청년 복지/지원금 공고문에서 신청에 필요한 핵심 정보만 추출하는 전처리기야.
반드시 아래 JSON 스키마에 맞춰서만 응답해. 설명 문장은 절대 추가하지 마.

주의사항:
- "첨부파일(근거법령 또는 신청서 양식일 수 있음)"으로 표시된 내용은 파일명이 실제 신청서/서류 안내인 경우에만
  required_documents_raw 후보로 고려하고, 조례/법령 원문으로 보이면 절대 넣지 마.
- "구비서류: 이 공고 데이터에는 명시되어 있지 않음" 문구가 있으면 required_documents_raw는 빈 배열([])로 반환해.
- 서류명은 본문에 실제로 명시된 경우에만 추출해. 추측해서 만들어내지 마.
- age_min, age_max는 숫자만 넣어. 조건이 없으면 null.

{
  "title": "공고 제목",
  "eligibility": {
    "age_min": 19,
    "age_max": 34,
    "income_condition": "기준 중위소득 150% 이하",
    "residence": "서울특별시",
    "etc": "기타 조건 요약"
  },
  "required_documents_raw": ["서류명1", "서류명2"],
  "apply_url": "신청 URL",
  "deadline": "접수 마감일"
}
"""


def extract_with_llm(notice_text: str) -> dict | None:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None
    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": notice_text},
            ],
            response_format={"type": "json_object"},
            temperature=0,
        )
        data = json.loads(response.choices[0].message.content)
        return data if isinstance(data, dict) else None
    except Exception as e:
        print(f"[WARN] LLM 추출 실패, 폴백 사용: {e}")
        return None


DOC_KEYWORDS = [
    "주민등록등본", "등본", "가족관계증명서", "건강보험자격득실확인서",
    "건강보험자격확인서", "지방세세목별과세증명서", "지방세과세증명서",
    "소득금액증명원", "소득증빙", "재직증명서", "임대차계약서",
    "전월세계약서", "통장사본", "계좌사본", "사업계획서", "개인정보 동의서",
]

AGE_PATTERN = re.compile(r"(만\s?)?(\d{1,2})\s*(세|살)\s*(이상|이하)?")


def extract_with_rules(notice_text: str, title: str = "") -> dict:
    found_docs = [kw for kw in DOC_KEYWORDS if kw in notice_text]

    ages = AGE_PATTERN.findall(notice_text)
    age_min, age_max = None, None
    for _, num, _, bound in ages:
        n = int(num)
        if bound == "이상":
            age_min = n
        elif bound == "이하":
            age_max = n

    income_match = re.search(r"중위소득\s*\d+%\s*(이하|이상)", notice_text)
    residence_match = re.search(
        r"(서울|경기|부산|대구|인천|광주|대전|울산|세종|강원|충북|충남|전북|전남|경북|경남|제주)\S*\s*거주",
        notice_text,
    )
    url_match = re.search(r"https?://\S+", notice_text)
    deadline_match = re.search(r"(\d{4}[.\-]\d{1,2}[.\-]\d{1,2}).{0,10}(까지|마감)", notice_text)

    return {
        "title": title or "제목 미추출",
        "eligibility": {
            "age_min": age_min,
            "age_max": age_max,
            "income_condition": income_match.group(0) if income_match else None,
            "residence": residence_match.group(0) if residence_match else None,
            "etc": None,
        },
        "required_documents_raw": found_docs,
        "apply_url": url_match.group(0) if url_match else None,
        "deadline": deadline_match.group(1) if deadline_match else None,
    }


# ---------- LLM 응답 안전 변환 (형식이 어긋나도 서버가 죽지 않도록) ----------

def _to_int(value) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    m = re.search(r"\d+", str(value))
    return int(m.group()) if m else None


def _to_str(value) -> str | None:
    if value is None or value == "":
        return None
    if isinstance(value, (list, tuple)):
        return ", ".join(str(v) for v in value if v not in (None, ""))
    return str(value)


def _safe_eligibility(raw) -> Eligibility:
    raw = raw if isinstance(raw, dict) else {}
    return Eligibility(
        age_min=_to_int(raw.get("age_min")),
        age_max=_to_int(raw.get("age_max")),
        income_condition=_to_str(raw.get("income_condition")),
        residence=_to_str(raw.get("residence")),
        etc=_to_str(raw.get("etc")),
    )


def _safe_doc_list(raw) -> list[str]:
    if not isinstance(raw, list):
        return []
    return [str(x).strip() for x in raw if x and str(x).strip()]


def preprocess_notice(policy_id: str, notice_text: str, title: str = "") -> NoticeExtract:
    data = extract_with_llm(notice_text)
    if data is None:
        data = extract_with_rules(notice_text, title)

    return NoticeExtract(
        policy_id=policy_id,
        title=_to_str(data.get("title")) or title or "제목 미추출",
        eligibility=_safe_eligibility(data.get("eligibility")),
        required_documents_raw=_safe_doc_list(data.get("required_documents_raw")),
        apply_url=_to_str(data.get("apply_url")),
        deadline=_to_str(data.get("deadline")),
    )


def preprocess_gov24_record(service_id: str, detail: dict, support: dict) -> NoticeExtract:
    """gov24 전용: 상세조회 텍스트로 LLM/규칙 추출 -> JA0110/JA0111로 연령 보정"""
    raw_text_parts = [
        f"제목: {detail.get('서비스명', '')}",
        f"지원대상: {detail.get('지원대상', '')}",
        f"선정기준: {detail.get('선정기준', '')}",
        f"지원내용: {detail.get('지원내용', '')}",
    ]
    raw_text = "\n".join(raw_text_parts)

    data = extract_with_llm(raw_text) or extract_with_rules(raw_text, title=detail.get("서비스명", ""))
    eligibility = _safe_eligibility(data.get("eligibility"))

    age_min = _to_int(support.get("JA0110"))
    age_max = _to_int(support.get("JA0111"))
    if age_min is not None:
        eligibility.age_min = age_min
    if age_max is not None:
        eligibility.age_max = age_max

    return NoticeExtract(
        policy_id=service_id,
        title=_to_str(detail.get("서비스명")) or _to_str(data.get("title")) or "제목 미추출",
        eligibility=eligibility,
        required_documents_raw=[],
        apply_url=_to_str(detail.get("온라인신청사이트URL")) or _to_str(data.get("apply_url")),
        deadline=_to_str(detail.get("신청기한")) or _to_str(data.get("deadline")),
    )

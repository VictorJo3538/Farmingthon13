# generate_project.py — 완성본 (Part 1 + 2 + 3 통합)
# 사용법:
#   python generate_project.py              -> ./youth_welfare_backend/ 폴더 + youth_welfare_backend.zip 생성
#   python generate_project.py my_dir       -> ./my_dir/ 폴더 + my_dir.zip 생성
# 요구사항: Python 3.10 이상 (str | None 타입 표기 사용)
import os
import sys
import zipfile

FILES = {}

FILES["app/__init__.py"] = r'''
'''

FILES["app/fetchers/__init__.py"] = r'''
'''

FILES["app/models.py"] = r'''
from pydantic import BaseModel
from typing import Optional
from enum import Enum


class DocMethod(str, Enum):
    EXEMPT_BY_CONSENT = "EXEMPT_BY_CONSENT"
    MOCK_AUTO_ISSUE = "MOCK_AUTO_ISSUE"
    MANUAL_UPLOAD = "MANUAL_UPLOAD"


class DocStatus(str, Enum):
    NEED_CONSENT = "NEED_CONSENT"
    NEED_UPLOAD = "NEED_UPLOAD"
    EXEMPTED = "EXEMPTED"
    ISSUED = "ISSUED"
    UPLOADED = "UPLOADED"
    UNKNOWN = "UNKNOWN"


class Eligibility(BaseModel):
    age_min: Optional[int] = None
    age_max: Optional[int] = None
    income_condition: Optional[str] = None
    residence: Optional[str] = None
    etc: Optional[str] = None


class NoticeExtract(BaseModel):
    policy_id: str
    title: str
    eligibility: Eligibility
    required_documents_raw: list[str] = []
    apply_url: Optional[str] = None
    deadline: Optional[str] = None


class DocumentItem(BaseModel):
    doc_key: str
    name: str
    method: DocMethod
    note: Optional[str] = None


class DocumentResult(BaseModel):
    status: DocStatus
    doc_key: str
    doc_name: str
    message: Optional[str] = None
    file_path: Optional[str] = None
'''

FILES["app/document_catalog.py"] = r'''
from app.models import DocMethod

DOC_CATALOG: dict[str, dict] = {
    "resident_register": {
        "name": "주민등록등본",
        "aliases": ["주민등록등본", "등본", "주민등록표등본"],
        "method": DocMethod.EXEMPT_BY_CONSENT,
    },
    "family_cert": {
        "name": "가족관계증명서",
        "aliases": ["가족관계증명서", "가족관계등록부등본"],
        "method": DocMethod.EXEMPT_BY_CONSENT,
    },
    "health_insurance_cert": {
        "name": "건강보험자격득실확인서",
        "aliases": ["건강보험자격득실확인서", "건강보험자격확인서", "건강보험증명서"],
        "method": DocMethod.EXEMPT_BY_CONSENT,
    },
    "local_tax_cert": {
        "name": "지방세 세목별 과세증명서",
        "aliases": ["지방세세목별과세증명서", "지방세과세증명서"],
        "method": DocMethod.EXEMPT_BY_CONSENT,
    },
    "income_cert": {
        "name": "소득금액증명원",
        "aliases": ["소득금액증명원", "소득증빙서류", "소득증빙"],
        "method": DocMethod.MOCK_AUTO_ISSUE,
    },
    "employment_cert": {
        "name": "재직증명서",
        "aliases": ["재직증명서", "재직증명"],
        "method": DocMethod.MANUAL_UPLOAD,
    },
    "lease_contract": {
        "name": "임대차계약서",
        "aliases": ["임대차계약서", "전월세계약서", "임대차계약서 사본"],
        "method": DocMethod.MANUAL_UPLOAD,
    },
    "bankbook_copy": {
        "name": "통장사본",
        "aliases": ["통장사본", "통장 사본", "계좌사본"],
        "method": DocMethod.MANUAL_UPLOAD,
    },
    "business_plan": {
        "name": "사업계획서",
        "aliases": ["사업계획서"],
        "method": DocMethod.MANUAL_UPLOAD,
    },
    "privacy_consent_form": {
        "name": "개인정보 동의서",
        "aliases": ["개인정보 동의서", "개인정보동의서"],
        "method": DocMethod.MANUAL_UPLOAD,
    },
}


def get_doc_info(doc_key: str) -> dict | None:
    return DOC_CATALOG.get(doc_key)
'''

FILES["app/normalizer.py"] = r'''
from app.document_catalog import DOC_CATALOG
from app.models import DocumentItem, DocMethod


def _clean(text: str) -> str:
    return text.replace(" ", "").strip()


def normalize_document_name(raw_name: str) -> str:
    cleaned = _clean(raw_name)
    for doc_key, info in DOC_CATALOG.items():
        aliases = [_clean(a) for a in info["aliases"]]
        if cleaned in aliases:
            return doc_key
    for doc_key, info in DOC_CATALOG.items():
        aliases = [_clean(a) for a in info["aliases"]]
        if any(alias in cleaned or cleaned in alias for alias in aliases):
            return doc_key
    return "unknown"


def build_document_list(
    raw_doc_names: list[str],
    fallback_name: str = "제출서류 미명시 (접수처 문의 필요)",
) -> list[DocumentItem]:
    if not raw_doc_names:
        return [
            DocumentItem(doc_key="contact_required", name=fallback_name, method=DocMethod.MANUAL_UPLOAD)
        ]

    result = []
    seen = set()
    for raw_name in raw_doc_names:
        doc_key = normalize_document_name(raw_name)
        # unknown 서류는 이름별로 따로 중복 체크 (서로 다른 미등록 서류가 하나로 합쳐지지 않도록)
        dedup_key = doc_key if doc_key != "unknown" else f"unknown::{raw_name}"
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        if doc_key == "unknown":
            result.append(DocumentItem(doc_key="unknown", name=raw_name, method=DocMethod.MANUAL_UPLOAD))
        else:
            info = DOC_CATALOG[doc_key]
            result.append(DocumentItem(doc_key=doc_key, name=info["name"], method=info["method"]))
    return result
'''

FILES["app/storage.py"] = r'''
from abc import ABC, abstractmethod
from pathlib import Path
import shutil


class Storage(ABC):
    @abstractmethod
    def save_bytes(self, user_id: str, doc_key: str, filename: str, data: bytes) -> str:
        ...

    @abstractmethod
    def save_file(self, user_id: str, doc_key: str, src_path: str) -> str:
        ...

    @abstractmethod
    def exists(self, user_id: str, doc_key: str) -> bool:
        ...


class LocalStorage(Storage):
    def __init__(self, base_dir: str = "./storage"):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _user_dir(self, user_id: str) -> Path:
        # 경로 조작(../) 방지: 파일명으로 쓸 수 없는 문자 제거
        safe_id = "".join(c for c in user_id if c.isalnum() or c in "-_") or "anonymous"
        d = self.base_dir / safe_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    def save_bytes(self, user_id: str, doc_key: str, filename: str, data: bytes) -> str:
        safe_name = Path(filename).name  # 디렉터리 부분 제거
        path = self._user_dir(user_id) / safe_name
        path.write_bytes(data)
        return str(path)

    def save_file(self, user_id: str, doc_key: str, src_path: str) -> str:
        src = Path(src_path)
        dst = self._user_dir(user_id) / f"{doc_key}_{src.name}"
        shutil.copy(src, dst)
        return str(dst)

    def exists(self, user_id: str, doc_key: str) -> bool:
        user_dir = self._user_dir(user_id)
        return any(p.stem.startswith(doc_key) for p in user_dir.glob("*"))


storage: Storage = LocalStorage()
'''

FILES["app/document_service.py"] = r'''
from datetime import datetime
import uuid

from app.models import DocMethod, DocStatus, DocumentResult
from app.storage import storage


def _mock_issue(user_id: str, doc_key: str, doc_name: str) -> str:
    content = (
        f"[모의 발급 문서 - 데모용]\n"
        f"서류명: {doc_name}\n"
        f"발급대상자: {user_id}\n"
        f"발급일시: {datetime.now().isoformat()}\n"
        f"발급번호: {uuid.uuid4()}\n"
        f"※ 해커톤 데모용 더미 데이터이며 실제 공적 효력이 없습니다.\n"
    )
    path = storage.save_bytes(
        user_id=user_id, doc_key=doc_key, filename=f"{doc_key}.txt", data=content.encode("utf-8")
    )
    return path


def process_document(
    user_id: str,
    doc_key: str,
    doc_name: str,
    method: DocMethod,
    consent: bool = False,
    uploaded_bytes: bytes | None = None,
    uploaded_filename: str | None = None,
) -> DocumentResult:
    if method == DocMethod.EXEMPT_BY_CONSENT:
        if not consent:
            return DocumentResult(
                status=DocStatus.NEED_CONSENT, doc_key=doc_key, doc_name=doc_name,
                message="행정정보 공동이용 동의가 필요합니다.",
            )
        return DocumentResult(
            status=DocStatus.EXEMPTED, doc_key=doc_key, doc_name=doc_name,
            message="행정정보 공동이용 동의로 서류 제출이 생략되었습니다.",
        )

    elif method == DocMethod.MOCK_AUTO_ISSUE:
        if not consent:
            return DocumentResult(
                status=DocStatus.NEED_CONSENT, doc_key=doc_key, doc_name=doc_name,
                message="자동 발급을 위한 정보 조회 동의가 필요합니다.",
            )
        path = _mock_issue(user_id, doc_key, doc_name)
        return DocumentResult(
            status=DocStatus.ISSUED, doc_key=doc_key, doc_name=doc_name,
            message="모의 자동 발급이 완료되었습니다. (데모용)", file_path=path,
        )

    elif method == DocMethod.MANUAL_UPLOAD:
        if uploaded_bytes is None:
            return DocumentResult(
                status=DocStatus.NEED_UPLOAD, doc_key=doc_key, doc_name=doc_name,
                message="직접 발급 후 업로드가 필요한 서류입니다.",
            )
        filename = uploaded_filename or f"{doc_key}.pdf"
        path = storage.save_bytes(user_id, doc_key, f"{doc_key}_{filename}", uploaded_bytes)
        return DocumentResult(
            status=DocStatus.UPLOADED, doc_key=doc_key, doc_name=doc_name,
            message="파일 업로드가 완료되었습니다.", file_path=path,
        )

    return DocumentResult(status=DocStatus.UNKNOWN, doc_key=doc_key, doc_name=doc_name)


def check_application_ready(results: list[DocumentResult]) -> dict:
    ready_statuses = {DocStatus.EXEMPTED, DocStatus.ISSUED, DocStatus.UPLOADED}
    all_ready = len(results) > 0 and all(r.status in ready_statuses for r in results)
    return {
        "ready": all_ready,
        "total": len(results),
        "completed": sum(1 for r in results if r.status in ready_statuses),
        "details": [r.model_dump() for r in results],
    }
'''

FILES["app/preprocessor.py"] = r'''
import os
import json
import re
from app.models import NoticeExtract, Eligibility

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
'''

FILES["app/gov24_documents.py"] = r'''
from app.models import DocumentItem, DocMethod
from app.document_catalog import DOC_CATALOG
from app.normalizer import normalize_document_name

NA_VALUES = {"해당없음", "없음", "-", "", None}


def _split_doc_field(raw: str | None) -> list[str]:
    if raw is None or raw.strip() in NA_VALUES:
        return []
    return [name.strip() for name in raw.split(",") if name.strip()]


def parse_gov24_documents(detail: dict) -> list[DocumentItem]:
    """serviceDetail -> 서류 목록 (행안부 공공서비스 전용 직접 파싱, LLM 불필요)

    우선순위:
      1) 공무원확인구비서류에 포함 -> EXEMPT_BY_CONSENT
      2) 그 외 -> 카탈로그 매칭되면 카탈로그 method, 안되면 MANUAL_UPLOAD
    """
    doc_names = _split_doc_field(detail.get("구비서류"))
    if not doc_names:
        return [
            DocumentItem(
                doc_key="contact_required",
                name="제출서류 미명시 (접수처 문의 필요)",
                method=DocMethod.MANUAL_UPLOAD,
            )
        ]

    gov_verified = set(_split_doc_field(detail.get("공무원확인구비서류")))
    self_verify_required = set(_split_doc_field(detail.get("본인확인필요구비서류")))

    results = []
    seen_keys = set()

    for raw_name in doc_names:
        is_gov_verified = any(raw_name in g or g in raw_name for g in gov_verified)
        is_self_verify = any(raw_name in s or s in raw_name for s in self_verify_required)

        doc_key = normalize_document_name(raw_name)

        if is_gov_verified:
            method = DocMethod.EXEMPT_BY_CONSENT
            note = "공무원이 행정정보로 직접 확인 가능 (제출 생략 대상)"
        elif doc_key != "unknown":
            method = DOC_CATALOG[doc_key]["method"]
            note = "자체 서류 카탈로그 기준 분류"
        else:
            method = DocMethod.MANUAL_UPLOAD
            note = "본인인증 후 제출 필요" if is_self_verify else None

        key = doc_key if doc_key != "unknown" else raw_name
        if key in seen_keys:
            continue
        seen_keys.add(key)

        display_name = DOC_CATALOG[doc_key]["name"] if doc_key != "unknown" else raw_name
        results.append(DocumentItem(doc_key=key, name=display_name, method=method, note=note))

    return results
'''

FILES["app/fetchers/base.py"] = r'''
from abc import ABC, abstractmethod
import os
import requests


def as_list(value) -> list:
    """XML/JSON 응답에서 1건이면 dict, 여러 건이면 list로 오는 필드 공통 처리"""
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def format_date_dots(raw: str) -> str:
    """'20261218' -> '2026.12.18' / 이미 '2026.12.18'이면 그대로"""
    if not raw:
        return ""
    if "." in raw:
        return raw
    if len(raw) == 8:
        return f"{raw[:4]}.{raw[4:6]}.{raw[6:]}"
    return raw


class NoticeFetcher(ABC):
    """공고 수집 API 공통 인터페이스"""

    def __init__(self, service_key: str | None = None, timeout: int = 10):
        self.service_key = service_key or os.getenv(self.ENV_KEY_NAME, "")
        if not self.service_key:
            print(f"[WARN] 환경변수 {self.ENV_KEY_NAME} 가 비어 있습니다. API 호출이 실패할 수 있습니다.")
        self.timeout = timeout

    @property
    @abstractmethod
    def ENV_KEY_NAME(self) -> str:
        ...

    @abstractmethod
    def fetch_list(self, **kwargs) -> list[dict]:
        ...

    @abstractmethod
    def to_raw_text(self, item: dict) -> str:
        ...

    def _get(self, url: str, params: dict) -> requests.Response:
        res = requests.get(url, params=params, timeout=self.timeout)
        res.raise_for_status()
        return res
'''

FILES["app/fetchers/gov24.py"] = r'''
from app.fetchers.base import NoticeFetcher


class Gov24ServiceFetcher(NoticeFetcher):
    """행정안전부_대한민국 공공서비스(혜택) 정보
    실제 확인된 구조:
      - 모든 응답이 평평한(flat) dict: {currentCount, data: [...], matchCount, page, perPage, totalCount}
      - serviceDetail에 구비서류/공무원확인구비서류/본인확인필요구비서류 필드 존재 (직접 파싱 가능)
      - supportConditions의 JA0110/JA0111 = 연령 하한/상한 (확인됨)
    """

    ENV_KEY_NAME = "GOV24_SERVICE_KEY"
    BASE_URL = "https://api.odcloud.kr/api/gov24/v3"

    def fetch_list(self, page: int = 1, per_page: int = 20, keyword: str = "청년") -> list[dict]:
        url = f"{self.BASE_URL}/serviceList"
        params = {
            "serviceKey": self.service_key,
            "page": page,
            "perPage": per_page,
            "cond[서비스명::LIKE]": keyword,
        }
        res = self._get(url, params)
        data = res.json()
        return data.get("data", [])

    def fetch_detail(self, service_id: str) -> dict:
        url = f"{self.BASE_URL}/serviceDetail"
        params = {"serviceKey": self.service_key, "cond[서비스ID::EQ]": service_id}
        res = self._get(url, params)
        data = res.json()
        rows = data.get("data", [])
        return rows[0] if rows else {}

    def fetch_support_conditions(self, service_id: str) -> dict:
        url = f"{self.BASE_URL}/supportConditions"
        params = {"serviceKey": self.service_key, "cond[서비스ID::EQ]": service_id}
        res = self._get(url, params)
        data = res.json()
        rows = data.get("data", [])
        return rows[0] if rows else {}

    def to_raw_text(self, item: dict) -> str:
        service_id = item.get("서비스ID")
        detail = self.fetch_detail(service_id) if service_id else {}
        parts = [
            f"제목: {detail.get('서비스명', item.get('서비스명', ''))}",
            f"소관기관: {detail.get('소관기관명', '')}",
            f"서비스목적: {detail.get('서비스목적', '')}",
            f"지원대상: {detail.get('지원대상', '')}",
            f"선정기준: {detail.get('선정기준', '')}",
            f"지원내용: {detail.get('지원내용', '')}",
            f"신청방법: {detail.get('신청방법', '')}",
            f"신청기한: {detail.get('신청기한', '')} ({detail.get('신청기한유형', '')})",
            f"접수기관: {detail.get('접수기관명', '')}",
            f"문의처: {detail.get('문의처', '')}",
        ]
        return "\n".join(p for p in parts if str(p).strip())
'''

FILES["app/fetchers/welfare_local.py"] = r'''
from app.fetchers.base import NoticeFetcher, as_list


def _format_period(bgng: str, end: str) -> str:
    if not bgng:
        return ""
    if end == "99991231":
        return f"{bgng} ~ 상시(종료일 미정)"
    return f"{bgng} ~ {end}"


class LocalWelfareFetcher(NoticeFetcher):
    """한국사회보장정보원_지자체복지서비스 (JSON)
    실제 확인된 구조:
      - detail 응답은 평평한(flat) dict. resultCode/resultMessage가 최상위에 함께 있음.
      - '구비서류' 전용 필드 없음.
      - basfrmList는 근거법령 원문 또는 실제 신청서 양식일 수 있음 (둘 다 확인됨) -> 직접 확인 필요로 안내.
    """

    ENV_KEY_NAME = "WELFARE_LOCAL_SERVICE_KEY"
    BASE_URL = "https://apis.data.go.kr/B554287/LocalGovernmentWelfareInformations"

    def fetch_list_raw(self, page_no: int = 1, num_of_rows: int = 20, keyword: str = "청년") -> list[dict]:
        url = f"{self.BASE_URL}/LcgvWelfarelist"
        params = {
            "serviceKey": self.service_key,
            "pageNo": page_no,
            "numOfRows": num_of_rows,
            "searchWrd": keyword,
            "type": "json",
        }
        res = self._get(url, params)
        data = res.json()

        if isinstance(data, list):
            return data
        for key in ("servList", "item", "wantedList"):
            if key in data:
                items = data[key]
                return items if isinstance(items, list) else [items]

        print(f"[WARN] 목록 응답 구조를 인식하지 못했습니다. 키 목록: {list(data.keys())}")
        return []

    def fetch_detail_raw(self, serv_id: str) -> dict:
        url = f"{self.BASE_URL}/LcgvWelfaredetailed"
        params = {
            "serviceKey": self.service_key,
            "servId": serv_id,
            "type": "json",
        }
        res = self._get(url, params)
        data = res.json()

        if data.get("resultCode") not in ("0", 0, None):
            print(f"[WARN] 상세조회 실패 servId={serv_id}: {data.get('resultMessage')}")
            return {}
        return data

    def fetch_list(self, page_no: int = 1, num_of_rows: int = 20, keyword: str = "청년") -> list[dict]:
        list_items = self.fetch_list_raw(page_no, num_of_rows, keyword)
        combined = []
        for list_item in list_items:
            serv_id = list_item.get("servId")
            detail = self.fetch_detail_raw(serv_id) if serv_id else {}
            combined.append({
                "source": "한국사회보장정보원_지자체복지서비스",
                "list_item": list_item,
                "detail": detail,
            })
        return combined

    def to_raw_text(self, item: dict) -> str:
        list_item = item.get("list_item", {})
        detail = item.get("detail", {})

        contacts = as_list(detail.get("inqplCtadrList"))
        contact_text = ", ".join(
            f"{c.get('wlfareInfoReldNm', '')}({c.get('wlfareInfoReldCn', '')})" for c in contacts
        )

        laws = as_list(detail.get("baslawList"))
        law_text = ", ".join(l.get("wlfareInfoReldNm", "") for l in laws)

        forms = as_list(detail.get("basfrmList"))
        form_text = ", ".join(f.get("wlfareInfoReldNm", "") for f in forms)

        period = _format_period(detail.get("enfcBgngYmd", ""), detail.get("enfcEndYmd", ""))

        parts = [
            f"제목: {detail.get('servNm', list_item.get('servNm', ''))}",
            f"소관부서: {detail.get('bizChrDeptNm', '')}",
            f"지역: {detail.get('ctpvNm', '')} {detail.get('sggNm', '')}",
            f"사업요약: {list_item.get('servDgst', '')}",
            f"지원대상: {detail.get('sprtTrgtCn', '')}",
            f"선정기준: {detail.get('slctCritCn', '')}",
            f"지원내용: {detail.get('alwServCn', '')}",
            f"신청방법: {detail.get('aplyMtdNm', '')} / {detail.get('aplyMtdCn', '')}",
            f"지원주기: {detail.get('sprtCycNm', '')}",
            f"지원형태: {detail.get('srvPvsnNm', '')}",
            f"사업기간: {period}",
            f"문의처: {contact_text}",
            f"관련법령: {law_text}" if law_text else "",
            f"첨부파일(근거법령 또는 신청서 양식일 수 있음, 직접 확인 필요): {form_text}" if form_text else "",
            "구비서류: 이 공고 데이터에는 명시되어 있지 않음 (위 첨부파일 또는 접수처 문의 필요)",
            f"원문링크: {list_item.get('servDtlLink', '')}",
        ]
        return "\n".join(p for p in parts if str(p).strip())
'''

FILES["app/fetchers/welfare_national.py"] = r'''
import xmltodict
from app.fetchers.base import NoticeFetcher, as_list


class NationalWelfareFetcher(NoticeFetcher):
    """한국사회보장정보원_중앙부처복지서비스 (XML)
    실제 확인된 구조:
      - 목록: wantedList.servList (1건 dict / 여러건 list)
      - 상세: wantedDtl (지원대상=tgtrDtlCn, 사업개요=wlfareInfoOutlCn)
      - 신청방법은 applmetList(구조화 리스트), 문의처는 inqplCtadrList
        -> 하위 필드명: servSeDetailNm/servSeDetailLink
      - '구비서류' 전용 필드 없음. basfrmList 파일명이 '제출서류 안내문'인 경우 있어 링크 안내로 활용
    """

    ENV_KEY_NAME = "WELFARE_NATIONAL_SERVICE_KEY"
    BASE_URL = "https://apis.data.go.kr/B554287/NationalWelfareInformationsV001"

    def fetch_list(self, page_no: int = 1, num_of_rows: int = 20, keyword: str = "청년") -> list[dict]:
        url = f"{self.BASE_URL}/NationalWelfarelistV001"
        params = {
            "serviceKey": self.service_key,
            "pageNo": page_no,
            "numOfRows": num_of_rows,
            "searchWrd": keyword,
        }
        res = self._get(url, params)
        data = xmltodict.parse(res.text)
        wanted_list = data.get("wantedList", {}) or {}

        if wanted_list.get("resultCode") not in ("0", None):
            print(f"[WARN] 목록조회 실패: {wanted_list.get('resultMessage')}")
            return []

        return as_list(wanted_list.get("servList"))

    def fetch_detail(self, serv_id: str) -> dict:
        url = f"{self.BASE_URL}/NationalWelfaredetailedV001"
        params = {
            "serviceKey": self.service_key,
            "servId": serv_id,
        }
        res = self._get(url, params)
        data = xmltodict.parse(res.text)
        wanted_dtl = data.get("wantedDtl", {}) or {}

        if wanted_dtl.get("resultCode") not in ("0", None):
            print(f"[WARN] 상세조회 실패 servId={serv_id}: {wanted_dtl.get('resultMessage')}")
            return {}
        return wanted_dtl

    @staticmethod
    def _join_name_link(entries: list, sep: str = ", ") -> str:
        """servSeDetailNm(servSeDetailLink) 형태로 이어 붙이기. 링크가 없으면 이름만."""
        parts = []
        for e in entries:
            if not isinstance(e, dict):
                continue
            name = (e.get("servSeDetailNm") or "").strip()
            link = (e.get("servSeDetailLink") or "").strip()
            if name and link:
                parts.append(f"{name}({link})")
            elif name or link:
                parts.append(name or link)
        return sep.join(parts)

    def to_raw_text(self, item: dict) -> str:
        serv_id = item.get("servId")
        detail = self.fetch_detail(serv_id) if serv_id else {}

        contacts = as_list(detail.get("inqplCtadrList"))
        contact_text = self._join_name_link(contacts)

        apply_methods = as_list(detail.get("applmetList"))
        apply_text = self._join_name_link(apply_methods, sep="; ")

        laws = as_list(detail.get("baslawList"))
        law_text = ", ".join(
            (l.get("servSeDetailNm") or "").strip() for l in laws if isinstance(l, dict) and l.get("servSeDetailNm")
        )

        forms = as_list(detail.get("basfrmList"))
        form_text = self._join_name_link(forms)

        homepages = as_list(detail.get("inqplHmpgReldList"))
        homepage_text = self._join_name_link(homepages)

        parts = [
            f"제목: {detail.get('servNm', item.get('servNm', ''))}",
            f"소관부처: {detail.get('jurMnofNm', item.get('jurMnofNm', ''))} {detail.get('jurOrgNm', item.get('jurOrgNm', ''))}",
            f"사업요약: {item.get('servDgst', '')}",
            f"사업개요: {detail.get('wlfareInfoOutlCn', '')}",
            f"지원대상: {detail.get('tgtrDtlCn', '')}",
            f"선정기준: {detail.get('slctCritCn', '')}",
            f"지원내용: {detail.get('alwServCn', '')}",
            f"지원주기: {detail.get('sprtCycNm', item.get('sprtCycNm', ''))}",
            f"지원형태: {detail.get('srvPvsnNm', item.get('srvPvsnNm', ''))}",
            f"신청방법: {apply_text}" if apply_text else "",
            f"문의처: {contact_text}" if contact_text else "",
            f"관련홈페이지: {homepage_text}" if homepage_text else "",
            f"관련법령: {law_text}" if law_text else "",
            f"첨부파일(근거법령 또는 신청서/제출서류 안내문일 수 있음, 직접 확인 필요): {form_text}" if form_text else "",
            "구비서류: 이 공고 데이터에는 명시되어 있지 않음 (위 첨부서식 또는 접수처 문의 필요)",
            f"원문링크: {item.get('servDtlLink', '')}",
        ]
        return "\n".join(p for p in parts if str(p).strip())
'''

FILES["app/fetchers/kstartup.py"] = r'''
from app.fetchers.base import NoticeFetcher


def _collect_apply_channels(item: dict) -> str:
    channel_map = {
        "aply_mthd_eml_rcpt_istc": "이메일",
        "aply_mthd_etc_istc": "기타",
        "aply_mthd_fax_rcpt_istc": "팩스",
        "aply_mthd_onli_rcpt_istc": "온라인",
        "aply_mthd_pssr_rcpt_istc": "우편",
        "aply_mthd_vst_rcpt_istc": "방문",
    }
    parts = []
    for field, label in channel_map.items():
        value = item.get(field)
        if value:
            parts.append(f"{label}({value})")
    return ", ".join(parts) if parts else "명시 없음"


def _format_date(raw: str | None) -> str:
    if not raw or len(raw) != 8:
        return raw or ""
    return f"{raw[:4]}.{raw[4:6]}.{raw[6:]}"


class KStartupFetcher(NoticeFetcher):
    """창업진흥원_K-Startup 조회서비스
    실제 확인된 구조: odcloud 스타일 응답. 구비서류 전용 필드 없음.
    """

    ENV_KEY_NAME = "KSTARTUP_SERVICE_KEY"
    BASE_URL = "https://apis.data.go.kr/B552735/kisedKstartupService02"

    def fetch_list(self, page: int = 1, per_page: int = 10, keyword: str = "청년") -> list[dict]:
        url = f"{self.BASE_URL}/getAnnouncementInformation02"
        params = {
            "serviceKey": self.service_key,
            "page": page,
            "perPage": per_page,
            "returnType": "JSON",
            "cond[biz_pbanc_nm::LIKE]": keyword,
        }
        res = self._get(url, params)
        data = res.json()
        return data.get("data", [])

    def fetch_business_list(self, page: int = 1, per_page: int = 10, keyword: str = "청년") -> list[dict]:
        url = f"{self.BASE_URL}/getBusinessInformation02"
        params = {
            "serviceKey": self.service_key,
            "page": page,
            "perPage": per_page,
            "returnType": "JSON",
            "cond[supt_biz_titl_nm::LIKE]": keyword,
        }
        res = self._get(url, params)
        data = res.json()
        return data.get("data", [])

    def to_raw_text(self, item: dict) -> str:
        apply_channels = _collect_apply_channels(item)
        period = f"{_format_date(item.get('pbanc_rcpt_bgng_dt'))} ~ {_format_date(item.get('pbanc_rcpt_end_dt'))}"

        parts = [
            f"제목: {item.get('biz_pbanc_nm', '')}",
            f"주관기관: {item.get('pbanc_ntrp_nm', '')} ({item.get('sprv_inst', '')})",
            f"담당부서: {item.get('biz_prch_dprt_nm', '')}",
            f"공고내용: {item.get('pbanc_ctnt', '')}",
            f"지원대상분류: {item.get('aply_trgt', '')}",
            f"지원대상상세: {item.get('aply_trgt_ctnt', '')}",
            f"지원제외대상: {item.get('aply_excl_trgt_ctnt', '')}" if item.get('aply_excl_trgt_ctnt') else "",
            f"연령조건: {item.get('biz_trgt_age', '')}",
            f"창업업력조건: {item.get('biz_enyy', '')}",
            f"지원내용: {item.get('support_ctnt', '')}",
            f"접수기간: {period}",
            f"신청방법: {apply_channels}",
            f"평가/심사방법: {item.get('eval_method', '')}",
            f"우대사항: {item.get('prfn_matr', '')}" if item.get('prfn_matr') else "",
            f"문의처: {item.get('prch_cnpl_no', '')}",
            f"사업안내(서류양식 등 첨부 가능성): {item.get('biz_gdnc_url', '')}",
            f"원문URL: {item.get('detl_pg_url', '')}",
            "구비서류: 이 공고 데이터에는 명시되어 있지 않음 (사업안내 URL 또는 접수처 문의 필요)",
        ]
        return "\n".join(p for p in parts if str(p).strip())
'''

FILES["app/fetchers/lh_housing.py"] = r'''
from datetime import datetime, timedelta
from app.fetchers.base import NoticeFetcher, format_date_dots


class LHHousingNoticeFetcher(NoticeFetcher):
    """한국토지주택공사_분양임대공고문 조회 서비스
    실제 확인된 구조: 응답 루트가 dict가 아니라 list!
    [{"dsSch":[...]}, {"dsList":[...], "resHeader":[...]}]
    메타데이터만 제공 (지원자격/구비서류 없음, 상세는 PDF 안에만 존재)
    """

    ENV_KEY_NAME = "LH_SERVICE_KEY"
    BASE_URL = "https://apis.data.go.kr/B552555/lhLeaseNoticeInfo1"

    def fetch_list(
        self,
        page_no: int = 1,
        num_of_rows: int = 20,
        pan_nm: str = "",
        notice_type_code: str = "06",
        region_code: str = "",
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[dict]:
        url = f"{self.BASE_URL}/lhLeaseNoticeInfo1"

        if start_date is None:
            start_date = (datetime.now() - timedelta(days=60)).strftime("%Y%m%d")
        if end_date is None:
            end_date = datetime.now().strftime("%Y%m%d")

        params = {
            "ServiceKey": self.service_key,
            "PG_SZ": num_of_rows,
            "PAGE": page_no,
            "PAN_ST_DT": start_date,
            "PAN_ED_DT": end_date,
            "UPP_AIS_TP_CD": notice_type_code,
        }
        if pan_nm:
            params["PAN_NM"] = pan_nm
        if region_code:
            params["CNP_CD"] = region_code

        res = self._get(url, params)
        data = res.json()

        if not isinstance(data, list):
            print(f"[WARN] 예상과 다른 응답 구조(list 아님): {type(data)}")
            return []

        for block in data:
            if isinstance(block, dict) and "dsList" in block:
                return block["dsList"]

        print("[WARN] dsList를 찾지 못했습니다.")
        return []

    def to_raw_text(self, item: dict) -> str:
        parts = [
            f"제목: {item.get('PAN_NM', '')}",
            f"공고유형: {item.get('UPP_AIS_TP_NM', '')} / {item.get('AIS_TP_CD_NM', '')}",
            f"지역: {item.get('CNP_CD_NM', '')}",
            f"공고게시일: {format_date_dots(item.get('PAN_NT_ST_DT', ''))}",
            f"접수마감일: {format_date_dots(item.get('CLSG_DT', ''))}",
            f"공고상태: {item.get('PAN_SS', '')}",
            f"상세공고URL: {item.get('DTL_URL', '')}",
            "구비서류 및 지원자격: 이 API에는 제공되지 않음. 상세공고 URL의 모집공고문 PDF를 직접 확인해야 함",
        ]
        return "\n".join(p for p in parts if str(p).strip())
'''

FILES["app/fetchers/registry.py"] = r'''
from app.fetchers.gov24 import Gov24ServiceFetcher
from app.fetchers.welfare_local import LocalWelfareFetcher
from app.fetchers.welfare_national import NationalWelfareFetcher
from app.fetchers.kstartup import KStartupFetcher
from app.fetchers.lh_housing import LHHousingNoticeFetcher

FETCHER_REGISTRY = {
    "gov24": Gov24ServiceFetcher,
    "welfare_local": LocalWelfareFetcher,
    "welfare_national": NationalWelfareFetcher,
    "kstartup": KStartupFetcher,
    "lh_housing": LHHousingNoticeFetcher,
}


def get_fetcher(source: str):
    cls = FETCHER_REGISTRY.get(source)
    if cls is None:
        raise ValueError(f"알 수 없는 소스: {source}")
    return cls()
'''

FILES["app/api.py"] = r'''
try:
    # .env 파일이 있으면 환경변수로 로드 (python-dotenv 미설치 시 무시)
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

import requests
from fastapi import FastAPI, UploadFile, Form, File, Body, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional

from app.preprocessor import preprocess_notice, preprocess_gov24_record
from app.normalizer import build_document_list
from app.document_service import process_document, check_application_ready
from app.models import DocMethod, DocumentResult
from app.gov24_documents import parse_gov24_documents

from app.fetchers.gov24 import Gov24ServiceFetcher
from app.fetchers.welfare_local import LocalWelfareFetcher
from app.fetchers.welfare_national import NationalWelfareFetcher
from app.fetchers.kstartup import KStartupFetcher
from app.fetchers.lh_housing import LHHousingNoticeFetcher
from app.fetchers.base import format_date_dots

app = FastAPI(title="청년 복지 신청 준비 서비스")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _upstream_error(source: str, e: Exception) -> HTTPException:
    """외부 공공 API 호출 실패 시 500 대신 502로 원인 전달"""
    return HTTPException(status_code=502, detail=f"[{source}] 공공 API 호출 실패: {e}")


@app.post("/notices/{policy_id}/prepare")
async def prepare_notice(policy_id: str, notice_text: str = Form(...), title: str = Form("")):
    """임의 텍스트 공고 -> 전처리 -> 정규화된 서류 목록 (수동 입력 테스트용)"""
    extracted = preprocess_notice(policy_id=policy_id, notice_text=notice_text, title=title)
    document_list = build_document_list(extracted.required_documents_raw)
    return {
        "notice": extracted.model_dump(),
        "document_list": [d.model_dump() for d in document_list],
    }


@app.get("/notices/gov24/collect")
def collect_gov24_notices(keyword: str = "청년", page: int = 1, per_page: int = 10):
    """1번 행안부 공공서비스 -> 구비서류 직접 파싱 (핵심 데모 소스)"""
    fetcher = Gov24ServiceFetcher()
    try:
        list_items = fetcher.fetch_list(page=page, per_page=per_page, keyword=keyword)
    except (requests.RequestException, ValueError) as e:
        raise _upstream_error("gov24", e)

    results = []
    for item in list_items:
        service_id = item.get("서비스ID")
        if not service_id:
            continue
        try:
            detail = fetcher.fetch_detail(service_id)
            support = fetcher.fetch_support_conditions(service_id)
        except (requests.RequestException, ValueError) as e:
            print(f"[WARN] gov24 상세 조회 실패 {service_id}: {e}")
            continue

        notice = preprocess_gov24_record(service_id, detail, support)
        document_list = parse_gov24_documents(detail)

        results.append({
            "notice": notice.model_dump(),
            "document_list": [d.model_dump() for d in document_list],
        })

    return {"source": "gov24", "count": len(results), "results": results}


@app.get("/notices/local/collect")
def collect_local_notices(keyword: str = "청년", page_no: int = 1, num_of_rows: int = 10):
    """2번 지자체복지서비스 -> 전처리 (구비서류 필드 없어 LLM/규칙 추출 + 접수처 안내 폴백)"""
    fetcher = LocalWelfareFetcher()
    try:
        items = fetcher.fetch_list(page_no=page_no, num_of_rows=num_of_rows, keyword=keyword)
    except (requests.RequestException, ValueError) as e:
        raise _upstream_error("welfare_local", e)

    results = []
    for item in items:
        serv_id = item.get("detail", {}).get("servId") or item.get("list_item", {}).get("servId")
        raw_text = fetcher.to_raw_text(item)

        extracted = preprocess_notice(policy_id=f"local_{serv_id}", notice_text=raw_text)
        extracted.apply_url = item.get("list_item", {}).get("servDtlLink") or extracted.apply_url
        document_list = build_document_list(
            extracted.required_documents_raw,
            fallback_name="제출서류 미명시 (첨부파일 또는 접수처 문의 필요)",
        )
        results.append({
            "notice": extracted.model_dump(),
            "document_list": [d.model_dump() for d in document_list],
        })

    return {"source": "welfare_local", "count": len(results), "results": results}


@app.get("/notices/national/collect")
def collect_national_notices(keyword: str = "청년", page_no: int = 1, num_of_rows: int = 10):
    """3번 중앙부처복지서비스(XML) -> 전처리"""
    fetcher = NationalWelfareFetcher()
    try:
        list_items = fetcher.fetch_list(page_no=page_no, num_of_rows=num_of_rows, keyword=keyword)
    except (requests.RequestException, ValueError) as e:
        raise _upstream_error("welfare_national", e)

    results = []
    for item in list_items:
        serv_id = item.get("servId")
        try:
            raw_text = fetcher.to_raw_text(item)
        except (requests.RequestException, ValueError) as e:
            print(f"[WARN] 중앙부처 상세 조회 실패 {serv_id}: {e}")
            continue

        extracted = preprocess_notice(policy_id=f"national_{serv_id}", notice_text=raw_text, title=item.get("servNm", ""))
        extracted.apply_url = item.get("servDtlLink") or extracted.apply_url

        document_list = build_document_list(
            extracted.required_documents_raw,
            fallback_name="제출서류 미명시 (첨부서식 또는 접수처 문의 필요)",
        )
        results.append({
            "notice": extracted.model_dump(),
            "document_list": [d.model_dump() for d in document_list],
        })

    return {"source": "welfare_national", "count": len(results), "results": results}


@app.get("/notices/kstartup/collect")
def collect_kstartup_notices(keyword: str = "청년", page: int = 1, per_page: int = 10):
    """4번 K-Startup 모집공고 -> 전처리"""
    fetcher = KStartupFetcher()
    try:
        list_items = fetcher.fetch_list(page=page, per_page=per_page, keyword=keyword)
    except (requests.RequestException, ValueError) as e:
        raise _upstream_error("kstartup", e)

    results = []
    for item in list_items:
        pbanc_sn = item.get("pbanc_sn")
        raw_text = fetcher.to_raw_text(item)

        extracted = preprocess_notice(
            policy_id=f"kstartup_{pbanc_sn}", notice_text=raw_text, title=item.get("biz_pbanc_nm", "")
        )
        extracted.apply_url = item.get("detl_pg_url") or extracted.apply_url
        end = item.get("pbanc_rcpt_end_dt", "")
        extracted.deadline = f"{format_date_dots(end)}까지" if end else extracted.deadline

        document_list = build_document_list(extracted.required_documents_raw)
        results.append({
            "notice": extracted.model_dump(),
            "document_list": [d.model_dump() for d in document_list],
            "guidance_url": item.get("biz_gdnc_url"),
        })

    return {"source": "kstartup_announcement", "count": len(results), "results": results}


@app.get("/notices/lh/collect")
def collect_lh_notices(keyword: str = "", notice_type_code: str = "06", page_no: int = 1, num_of_rows: int = 10):
    """5번 LH 분양임대공고 -> 전처리 (서류 정보 없음 -> 공고문 PDF 확인 안내)"""
    fetcher = LHHousingNoticeFetcher()
    try:
        list_items = fetcher.fetch_list(page_no=page_no, num_of_rows=num_of_rows, pan_nm=keyword, notice_type_code=notice_type_code)
    except (requests.RequestException, ValueError) as e:
        raise _upstream_error("lh_housing", e)

    results = []
    for item in list_items:
        raw_text = fetcher.to_raw_text(item)
        extracted = preprocess_notice(policy_id=f"lh_{item.get('PAN_ID')}", notice_text=raw_text, title=item.get("PAN_NM", ""))
        extracted.apply_url = item.get("DTL_URL") or extracted.apply_url
        extracted.deadline = format_date_dots(item.get("CLSG_DT", "")) or extracted.deadline

        document_list = build_document_list(
            extracted.required_documents_raw,
            fallback_name="제출서류 미명시 (모집공고문 PDF 확인 필요)",
        )
        results.append({
            "notice": extracted.model_dump(),
            "document_list": [d.model_dump() for d in document_list],
            "notice_status": item.get("PAN_SS", ""),
            "notice_pdf_url": item.get("DTL_URL", ""),
        })

    return {"source": "lh_housing", "count": len(results), "results": results}


@app.post("/documents/process")
async def process_single_document(
    user_id: str = Form(...),
    doc_key: str = Form(...),
    doc_name: str = Form(...),
    method: DocMethod = Form(...),
    consent: bool = Form(False),
    file: Optional[UploadFile] = File(None),
):
    """서류 1건 처리 (동의/발급/업로드)"""
    uploaded_bytes = await file.read() if file else None
    uploaded_filename = file.filename if file else None

    result = process_document(
        user_id=user_id, doc_key=doc_key, doc_name=doc_name, method=method,
        consent=consent, uploaded_bytes=uploaded_bytes, uploaded_filename=uploaded_filename,
    )
    return result.model_dump()


@app.post("/applications/check-ready")
async def check_ready(results: list[dict] = Body(...)):
    """전체 신청 준비 상태 확인"""
    parsed = [DocumentResult(**r) for r in results]
    return check_application_ready(parsed)


@app.get("/health")
async def health():
    return {"status": "ok"}
'''

FILES["main.py"] = r'''
import uvicorn

if __name__ == "__main__":
    uvicorn.run("app.api:app", host="0.0.0.0", port=8000, reload=True)
'''

FILES["requirements.txt"] = r'''fastapi
uvicorn[standard]
python-multipart
pydantic>=2
requests
xmltodict
openai
python-dotenv
'''

FILES[".env.example"] = r'''# 이 파일을 .env 로 복사한 뒤 값을 채우세요. (.env는 깃에 올리지 마세요)
# 공공데이터포털(data.go.kr) 인증키는 "Decoding" 키를 넣으세요 (requests가 자동 인코딩함)
GOV24_SERVICE_KEY=
WELFARE_LOCAL_SERVICE_KEY=
WELFARE_NATIONAL_SERVICE_KEY=
KSTARTUP_SERVICE_KEY=
LH_SERVICE_KEY=

# 선택: 없으면 규칙 기반 추출로 자동 폴백
OPENAI_API_KEY=
'''

FILES[".gitignore"] = r'''__pycache__/
*.pyc
.venv/
venv/
.env
storage/
'''

FILES["README.md"] = r'''# 청년 복지 신청 준비 서비스 (해커톤 백엔드)

공공 API 5종에서 청년 지원 공고를 수집하고, 공고별 **지원자격 / 구비서류**를 정리한 뒤
서류마다 "동의로 생략 / 모의 자동발급 / 직접 업로드" 중 어떤 방식으로 준비할지 안내하는 FastAPI 백엔드입니다.

## 실행 방법
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # Windows: copy .env.example .env
# .env 에 인증키 입력

python main.py
```
- 서버: http://localhost:8000
- Swagger 문서: http://localhost:8000/docs
- Python 3.10 이상 필요

## 환경변수
| 이름 | 용도 |
|---|---|
| `GOV24_SERVICE_KEY` | 행정안전부 대한민국 공공서비스(혜택) 정보 |
| `WELFARE_LOCAL_SERVICE_KEY` | 한국사회보장정보원 지자체복지서비스 |
| `WELFARE_NATIONAL_SERVICE_KEY` | 한국사회보장정보원 중앙부처복지서비스 |
| `KSTARTUP_SERVICE_KEY` | 창업진흥원 K-Startup 조회서비스 |
| `LH_SERVICE_KEY` | 한국토지주택공사 분양임대공고문 조회 |
| `OPENAI_API_KEY` | (선택) 공고문 전처리용 LLM. 없으면 정규식 규칙 추출로 폴백 |

## API 엔드포인트
| 메서드 | 경로 | 설명 |
|---|---|---|
| GET | `/health` | 헬스체크 |
| POST | `/notices/{policy_id}/prepare` | 임의 공고 텍스트 → 전처리 → 서류 목록 (form: `notice_text`, `title`) |
| GET | `/notices/gov24/collect` | 행안부 공공서비스 수집 (구비서류 필드 직접 파싱, 핵심 데모 소스) |
| GET | `/notices/local/collect` | 지자체복지서비스 수집 |
| GET | `/notices/national/collect` | 중앙부처복지서비스(XML) 수집 |
| GET | `/notices/kstartup/collect` | K-Startup 모집공고 수집 |
| GET | `/notices/lh/collect` | LH 분양·임대 공고 수집 (서류는 공고문 PDF 확인 안내) |
| POST | `/documents/process` | 서류 1건 처리 (동의 / 모의발급 / 업로드) |
| POST | `/applications/check-ready` | 서류 처리 결과 배열로 신청 준비 완료 여부 확인 |

### 예시
```bash
# 텍스트 공고 전처리 (API 키 없이도 동작)
curl -X POST http://localhost:8000/notices/test1/prepare \
  -F "title=청년 월세 지원" \
  -F "notice_text=만 19세 이상 34세 이하 서울 거주 청년, 중위소득 150% 이하. 구비서류: 주민등록등본, 임대차계약서, 통장사본. 2026.12.31까지 접수"

# 서류 처리: 동의로 생략
curl -X POST http://localhost:8000/documents/process \
  -F user_id=demo -F doc_key=resident_register -F doc_name=주민등록등본 \
  -F method=EXEMPT_BY_CONSENT -F consent=true

# 서류 처리: 파일 업로드
curl -X POST http://localhost:8000/documents/process \
  -F user_id=demo -F doc_key=lease_contract -F doc_name=임대차계약서 \
  -F method=MANUAL_UPLOAD -F file=@./계약서.pdf

# 공공 API 수집
curl "http://localhost:8000/notices/gov24/collect?keyword=청년&per_page=5"
```

## 서류 처리 방식
| method | 의미 | 완료 상태 |
|---|---|---|
| `EXEMPT_BY_CONSENT` | 행정정보 공동이용 동의 시 제출 생략 | `EXEMPTED` |
| `MOCK_AUTO_ISSUE` | 동의 후 모의 자동발급 (데모용 더미 txt 생성) | `ISSUED` |
| `MANUAL_UPLOAD` | 사용자가 직접 발급 후 업로드 | `UPLOADED` |

동의/파일이 없으면 각각 `NEED_CONSENT` / `NEED_UPLOAD` 상태가 반환됩니다.

## 프로젝트 구조
```
app/
  api.py                # FastAPI 라우터
  models.py             # Pydantic 모델 / Enum
  document_catalog.py   # 서류 카탈로그 (별칭, 처리 방식)
  normalizer.py         # 서류명 정규화 + 서류 목록 생성
  preprocessor.py       # 공고 전처리 (LLM -> 규칙 폴백)
  gov24_documents.py    # 행안부 구비서류 필드 직접 파싱
  document_service.py   # 동의/모의발급/업로드 처리
  storage.py            # 로컬 파일 저장소 (./storage)
  fetchers/             # 공공 API 수집기 5종 + registry
main.py
```

## 주의
- 모의 자동발급 문서는 **해커톤 데모용 더미 데이터**이며 실제 공적 효력이 없습니다.
- 업로드 파일은 `./storage/{user_id}/` 에 저장됩니다. 실서비스에선 인증·암호화·보관 정책이 필요합니다.
- 지자체/중앙부처/K-Startup/LH API는 구비서류 전용 필드가 없어, 서류가 명시되지 않으면
  "접수처 문의 / 첨부서식 확인" 안내 항목으로 대체됩니다.
'''


# =====================================================================
# 파일 생성 + zip 압축
# =====================================================================

def write_project(base_dir: str) -> None:
    for rel_path, content in FILES.items():
        path = os.path.join(base_dir, rel_path)
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        # r''' 바로 뒤의 첫 줄바꿈 제거, 파일 끝은 줄바꿈 1개로 통일
        text = content.lstrip("\n")
        if text and not text.endswith("\n"):
            text += "\n"
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    os.makedirs(os.path.join(base_dir, "storage"), exist_ok=True)


def make_zip(base_dir: str, zip_path: str) -> None:
    root_name = os.path.basename(os.path.normpath(base_dir))
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel_path in FILES:
            src = os.path.join(base_dir, rel_path)
            zf.write(src, arcname=os.path.join(root_name, rel_path))


def main() -> None:
    base_dir = sys.argv[1] if len(sys.argv) > 1 else "youth_welfare_backend"
    write_project(base_dir)
    zip_path = f"{os.path.normpath(base_dir)}.zip"
    make_zip(base_dir, zip_path)

    print(f"생성 완료: {len(FILES)}개 파일 -> {base_dir}/")
    for rel_path in sorted(FILES):
        print(f"  - {rel_path}")
    print(f"압축 파일: {zip_path}")
    print()
    print("다음 단계:")
    print(f"  cd {base_dir}")
    print("  pip install -r requirements.txt")
    print("  cp .env.example .env   # 인증키 입력")
    print("  python main.py         # http://localhost:8000/docs")


if __name__ == "__main__":
    main()

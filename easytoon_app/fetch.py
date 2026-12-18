"""
행정안전부 대한민국 공공서비스(혜택) 정보 API(gov24 v3)에서 청년 혜택을 수집한다.

공공데이터포털 인증키는 dondabazza_ref/.env의 DATA_GO_KR_KEY를 쓴다.
목록 조회(serviceList)만으로 지원대상·선정기준·지원내용·신청기한이 모두 들어 있어
상세 조회는 하지 않는다. 호출 수가 적어 일일 제한에 걸릴 일이 거의 없다.
"""
import os
import re
from dataclasses import dataclass, asdict, field

import httpx

import easytoon_app

LIST_URL = "https://api.odcloud.kr/api/gov24/v3/serviceList"
PAGE_SIZE = 100

# 돈다바짜 프로필의 region 표기("서울", "경기" ...)에 맞추기 위한 시도 접두어.
SIDO_PREFIXES = {
    "서울": "서울", "부산": "부산", "대구": "대구", "인천": "인천", "광주": "광주",
    "대전": "대전", "울산": "울산", "세종": "세종", "경기": "경기", "강원": "강원",
    "충청북도": "충북", "충북": "충북", "충청남도": "충남", "충남": "충남",
    "전라북도": "전북", "전북": "전북", "전라남도": "전남", "전남": "전남",
    "경상북도": "경북", "경북": "경북", "경상남도": "경남", "경남": "경남", "제주": "제주",
}


@dataclass
class BenefitRecord:
    id: str                 # 서비스ID
    name: str
    host_org: str           # 소관기관명
    org_type: str           # 소관기관유형 (중앙행정기관, 지자체 ...)
    super_region: str       # "전국" 또는 시도 약칭
    service_field: str      # 서비스분야
    summary: str            # 서비스목적요약
    target: str             # 지원대상
    criteria: str           # 선정기준
    benefit: str            # 지원내용
    support_type: str       # 지원유형 (현금, 현물, 서비스 ...)
    apply_method: str
    apply_deadline: str     # 신청기한 (상시신청, 2026-12-31 ...)
    contact: str
    source_url: str
    extra: dict = field(default_factory=dict)

    def to_text(self) -> str:
        """LLM 정형화에 넣는 본문. 돈다바짜 etl의 WelfareRecord.to_text와 같은 형식.

        입력 토큰을 아끼려고 공백을 줄이고, 앞 항목에 이미 나온 줄은 뒤 항목에서 뺀다
        (지원대상·선정기준·지원내용에 같은 문단이 반복되는 경우가 많다).
        """
        lines = [
            ("정책명", self.name),
            ("주관기관", self.host_org),
            ("대상지역", self.super_region),
            ("서비스분야", self.service_field),
            ("개요", self.summary),
            ("지원대상", self.target),
            ("선정기준", self.criteria),
            ("지원내용", self.benefit),
            ("지원유형", self.support_type),
            ("신청방법", self.apply_method),
            ("신청기한", self.apply_deadline),
        ]
        seen: set[str] = set()
        out = []
        for key, value in lines:
            kept = []
            for line in (value or "").split("\n"):
                line = re.sub(r"[ \t\u3000]+", " ", line).strip()
                if not line:
                    continue
                if len(line) > 8 and line in seen:   # 짧은 줄("ㅇ 대상" 등)은 중복이어도 둔다
                    continue
                seen.add(line)
                kept.append(line)
            # "상동", "-" 같은 의미 없는 값은 버린다
            if kept and kept != ["상동"] and kept != ["-"]:
                out.append(f"{key}: " + "\n".join(kept))
        return "\n".join(out)

    def to_dict(self) -> dict:
        return asdict(self)


def _region(org_name: str, org_type: str) -> str:
    """소관기관명에서 대상 지역을 짐작한다.

    중앙행정기관·공공기관은 전국. 지자체는 기관명이 시도로 시작하고, 지방 출자·출연기관은
    이름 어딘가에 시도명이 들어 있다. 어느 쪽도 못 찾으면 "미상"으로 두어 호출 전에 제외한다
    ("전국"으로 잘못 넣으면 다른 지역 정책이 알고리즘에 섞인다).
    """
    if "중앙" in org_type or "공공" in org_type:
        return "전국"
    for prefix, short in SIDO_PREFIXES.items():
        if org_name.startswith(prefix):
            return short
    if "지방" in org_type:
        for prefix, short in SIDO_PREFIXES.items():
            if prefix in org_name:
                return short
    return "미상"


def _clean(value) -> str:
    return str(value or "").replace("\r", "\n").strip()


def _to_record(row: dict) -> BenefitRecord:
    org = _clean(row.get("소관기관명"))
    org_type = _clean(row.get("소관기관유형"))
    return BenefitRecord(
        id=_clean(row.get("서비스ID")),
        name=_clean(row.get("서비스명")),
        host_org=org,
        org_type=org_type,
        super_region=_region(org, org_type),
        service_field=_clean(row.get("서비스분야")),
        summary=_clean(row.get("서비스목적요약")),
        target=_clean(row.get("지원대상")),
        criteria=_clean(row.get("선정기준")),
        benefit=_clean(row.get("지원내용")),
        support_type=_clean(row.get("지원유형")),
        apply_method=_clean(row.get("신청방법")),
        apply_deadline=_clean(row.get("신청기한")),
        contact=_clean(row.get("전화문의")),
        source_url=_clean(row.get("상세조회URL")),
        extra={"사용자구분": _clean(row.get("사용자구분")), "수정일시": _clean(row.get("수정일시"))},
    )


async def fetch_youth_benefits(
    keyword: str = "청년",
    only_seoul_or_national: bool = True,
    max_pages: int = 20,
) -> list[BenefitRecord]:
    """서비스명에 keyword가 들어간 혜택을 전부 받는다.

    only_seoul_or_national: 돈다바짜는 서울·전국 정책만 다루므로(프롬프트 규칙)
    다른 지역 정책은 LLM 호출 전에 걸러 크레딧을 아낀다.
    """
    if not easytoon_app.API_ENABLED:
        raise RuntimeError("API 호출이 꺼져 있습니다(easytoon_app/__init__.py의 API_ENABLED).")
    key = os.environ.get("DATA_GO_KR_KEY")
    if not key:
        raise RuntimeError("dondabazza_ref/.env에 DATA_GO_KR_KEY가 없습니다.")

    records: dict[str, BenefitRecord] = {}
    async with httpx.AsyncClient(timeout=30.0) as client:
        for page in range(1, max_pages + 1):
            resp = await client.get(LIST_URL, params={
                "serviceKey": key, "page": page, "perPage": PAGE_SIZE,
                "cond[서비스명::LIKE]": keyword,
            })
            if resp.status_code != 200:
                # 인증키가 URL에 들어 있으므로 예외 객체를 그대로 내보내지 않는다.
                raise RuntimeError(f"API 호출 실패: HTTP {resp.status_code}")
            body = resp.json()
            rows = body.get("data") or []
            for row in rows:
                rec = _to_record(row)
                if rec.id:
                    records[rec.id] = rec
            if not rows or len(rows) < PAGE_SIZE or page * PAGE_SIZE >= body.get("matchCount", 0):
                break

    result = list(records.values())
    if only_seoul_or_national:
        result = [r for r in result if r.super_region in ("전국", "서울")]
    return result

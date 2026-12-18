from easytoon.models import DocumentItem, DocMethod
from easytoon.document_catalog import DOC_CATALOG
from easytoon.normalizer import normalize_document_name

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

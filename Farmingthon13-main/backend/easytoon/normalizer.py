from easytoon.document_catalog import DOC_CATALOG
from easytoon.models import DocumentItem, DocMethod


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

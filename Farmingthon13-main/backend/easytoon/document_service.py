from datetime import datetime
import uuid

from easytoon.models import DocMethod, DocStatus, DocumentResult
from easytoon.storage import storage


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

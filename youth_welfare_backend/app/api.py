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

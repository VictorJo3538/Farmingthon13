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

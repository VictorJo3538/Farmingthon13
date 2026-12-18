from easytoon.models import DocMethod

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

from easytoon.fetchers.base import NoticeFetcher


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

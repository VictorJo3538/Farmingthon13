from easytoon.fetchers.base import NoticeFetcher, as_list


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

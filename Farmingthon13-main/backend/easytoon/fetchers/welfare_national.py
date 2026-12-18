import xmltodict
from easytoon.fetchers.base import NoticeFetcher, as_list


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

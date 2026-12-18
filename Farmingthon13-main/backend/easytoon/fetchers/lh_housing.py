from datetime import datetime, timedelta
from easytoon.fetchers.base import NoticeFetcher, format_date_dots


class LHHousingNoticeFetcher(NoticeFetcher):
    """한국토지주택공사_분양임대공고문 조회 서비스
    실제 확인된 구조: 응답 루트가 dict가 아니라 list!
    [{"dsSch":[...]}, {"dsList":[...], "resHeader":[...]}]
    메타데이터만 제공 (지원자격/구비서류 없음, 상세는 PDF 안에만 존재)
    """

    ENV_KEY_NAME = "LH_SERVICE_KEY"
    BASE_URL = "https://apis.data.go.kr/B552555/lhLeaseNoticeInfo1"

    def fetch_list(
        self,
        page_no: int = 1,
        num_of_rows: int = 20,
        pan_nm: str = "",
        notice_type_code: str = "06",
        region_code: str = "",
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[dict]:
        url = f"{self.BASE_URL}/lhLeaseNoticeInfo1"

        if start_date is None:
            start_date = (datetime.now() - timedelta(days=60)).strftime("%Y%m%d")
        if end_date is None:
            end_date = datetime.now().strftime("%Y%m%d")

        params = {
            "ServiceKey": self.service_key,
            "PG_SZ": num_of_rows,
            "PAGE": page_no,
            "PAN_ST_DT": start_date,
            "PAN_ED_DT": end_date,
            "UPP_AIS_TP_CD": notice_type_code,
        }
        if pan_nm:
            params["PAN_NM"] = pan_nm
        if region_code:
            params["CNP_CD"] = region_code

        res = self._get(url, params)
        data = res.json()

        if not isinstance(data, list):
            print(f"[WARN] 예상과 다른 응답 구조(list 아님): {type(data)}")
            return []

        for block in data:
            if isinstance(block, dict) and "dsList" in block:
                return block["dsList"]

        print("[WARN] dsList를 찾지 못했습니다.")
        return []

    def to_raw_text(self, item: dict) -> str:
        parts = [
            f"제목: {item.get('PAN_NM', '')}",
            f"공고유형: {item.get('UPP_AIS_TP_NM', '')} / {item.get('AIS_TP_CD_NM', '')}",
            f"지역: {item.get('CNP_CD_NM', '')}",
            f"공고게시일: {format_date_dots(item.get('PAN_NT_ST_DT', ''))}",
            f"접수마감일: {format_date_dots(item.get('CLSG_DT', ''))}",
            f"공고상태: {item.get('PAN_SS', '')}",
            f"상세공고URL: {item.get('DTL_URL', '')}",
            "구비서류 및 지원자격: 이 API에는 제공되지 않음. 상세공고 URL의 모집공고문 PDF를 직접 확인해야 함",
        ]
        return "\n".join(p for p in parts if str(p).strip())

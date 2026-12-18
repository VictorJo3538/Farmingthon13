from easytoon.fetchers.base import NoticeFetcher


class Gov24ServiceFetcher(NoticeFetcher):
    """행정안전부_대한민국 공공서비스(혜택) 정보
    실제 확인된 구조:
      - 모든 응답이 평평한(flat) dict: {currentCount, data: [...], matchCount, page, perPage, totalCount}
      - serviceDetail에 구비서류/공무원확인구비서류/본인확인필요구비서류 필드 존재 (직접 파싱 가능)
      - supportConditions의 JA0110/JA0111 = 연령 하한/상한 (확인됨)
    """

    ENV_KEY_NAME = "GOV24_SERVICE_KEY"
    BASE_URL = "https://api.odcloud.kr/api/gov24/v3"

    def fetch_list(self, page: int = 1, per_page: int = 20, keyword: str = "청년") -> list[dict]:
        url = f"{self.BASE_URL}/serviceList"
        params = {
            "serviceKey": self.service_key,
            "page": page,
            "perPage": per_page,
            "cond[서비스명::LIKE]": keyword,
        }
        res = self._get(url, params)
        data = res.json()
        return data.get("data", [])

    def fetch_detail(self, service_id: str) -> dict:
        url = f"{self.BASE_URL}/serviceDetail"
        params = {"serviceKey": self.service_key, "cond[서비스ID::EQ]": service_id}
        res = self._get(url, params)
        data = res.json()
        rows = data.get("data", [])
        return rows[0] if rows else {}

    def fetch_support_conditions(self, service_id: str) -> dict:
        url = f"{self.BASE_URL}/supportConditions"
        params = {"serviceKey": self.service_key, "cond[서비스ID::EQ]": service_id}
        res = self._get(url, params)
        data = res.json()
        rows = data.get("data", [])
        return rows[0] if rows else {}

    def to_raw_text(self, item: dict) -> str:
        service_id = item.get("서비스ID")
        detail = self.fetch_detail(service_id) if service_id else {}
        parts = [
            f"제목: {detail.get('서비스명', item.get('서비스명', ''))}",
            f"소관기관: {detail.get('소관기관명', '')}",
            f"서비스목적: {detail.get('서비스목적', '')}",
            f"지원대상: {detail.get('지원대상', '')}",
            f"선정기준: {detail.get('선정기준', '')}",
            f"지원내용: {detail.get('지원내용', '')}",
            f"신청방법: {detail.get('신청방법', '')}",
            f"신청기한: {detail.get('신청기한', '')} ({detail.get('신청기한유형', '')})",
            f"접수기관: {detail.get('접수기관명', '')}",
            f"문의처: {detail.get('문의처', '')}",
        ]
        return "\n".join(p for p in parts if str(p).strip())

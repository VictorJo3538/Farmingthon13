from abc import ABC, abstractmethod
import os
import requests


def as_list(value) -> list:
    """XML/JSON 응답에서 1건이면 dict, 여러 건이면 list로 오는 필드 공통 처리"""
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def format_date_dots(raw: str) -> str:
    """'20261218' -> '2026.12.18' / 이미 '2026.12.18'이면 그대로"""
    if not raw:
        return ""
    if "." in raw:
        return raw
    if len(raw) == 8:
        return f"{raw[:4]}.{raw[4:6]}.{raw[6:]}"
    return raw


class NoticeFetcher(ABC):
    """공고 수집 API 공통 인터페이스"""

    def __init__(self, service_key: str | None = None, timeout: int = 10):
        self.service_key = service_key or os.getenv(self.ENV_KEY_NAME, "")
        if not self.service_key:
            print(f"[WARN] 환경변수 {self.ENV_KEY_NAME} 가 비어 있습니다. API 호출이 실패할 수 있습니다.")
        self.timeout = timeout

    @property
    @abstractmethod
    def ENV_KEY_NAME(self) -> str:
        ...

    @abstractmethod
    def fetch_list(self, **kwargs) -> list[dict]:
        ...

    @abstractmethod
    def to_raw_text(self, item: dict) -> str:
        ...

    def _get(self, url: str, params: dict) -> requests.Response:
        res = requests.get(url, params=params, timeout=self.timeout)
        res.raise_for_status()
        return res

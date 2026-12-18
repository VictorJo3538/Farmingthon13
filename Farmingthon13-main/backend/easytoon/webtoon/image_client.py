import base64
import time

import httpx

from easytoon.webtoon import config


class ModelNotFoundError(ValueError):
    """게이트웨이에 없는 모델 (404)."""


class ModelDisabledError(PermissionError):
    """조직에서 비활성화된 모델 (403)."""


def sniff_mime(data: bytes) -> str:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return "image/png"


def bytes_to_data_url(data: bytes) -> str:
    return f"data:{sniff_mime(data)};base64," + base64.b64encode(data).decode()


class BazeImageClient:
    """BAZE AI Chat API Gateway 이미지 생성 클라이언트.
    대부분 즉시 data를 반환하고, Fal 계열 모델만 operation_id를 주면 폴링한다.
    """

    _USER_AGENT = "youth-webtoon-app/1.0"  # User-Agent가 없으면 403 (error code 1010)

    def __init__(self, api_key: str, timeout: float = 120.0, base_url: str = config.BAZE_BASE_URL):
        self.base_url = base_url.rstrip("/")
        self.client = httpx.Client(
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": self._USER_AGENT,
            },
            timeout=timeout,
        )
        # 결과 이미지 URL 다운로드용: 외부 호스트로 API 키가 새지 않도록 인증 헤더 없는 별도 클라이언트
        self.download_client = httpx.Client(
            headers={"User-Agent": self._USER_AGENT}, timeout=60.0, follow_redirects=True
        )

    def close(self) -> None:
        self.client.close()
        self.download_client.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def generate(
        self,
        model: str,
        prompt: str,
        input_images: list[str] | None = None,
        aspect_ratio: str | None = None,
        image_size: str | None = None,
        number_of_images: int = 1,
        poll_interval_sec: float = 3.0,
        poll_timeout_sec: float = 180.0,
    ) -> list[bytes]:
        """이미지 생성/편집. 성공하면 이미지 바이트 리스트를 반환한다."""
        payload: dict = {"model": model, "prompt": prompt, "number_of_images": number_of_images}
        if input_images:
            payload["input_images"] = input_images
        if aspect_ratio:
            payload["aspect_ratio"] = aspect_ratio
        if image_size:
            payload["image_size"] = image_size

        res = self.client.post(f"{self.base_url}/images/generate/", json=payload)
        if res.status_code == 404:
            raise ModelNotFoundError(f"모델을 찾을 수 없습니다({model}). 사용 가능 모델 목록을 확인하세요: {res.text[:500]}")
        if res.status_code == 403:
            raise ModelDisabledError(f"조직에서 비활성화된 모델이거나 접근이 거부되었습니다({model}): {res.text[:500]}")
        res.raise_for_status()
        data = res.json()

        if data.get("data"):
            return self._extract_images(data)
        if data.get("status") == "processing" and data.get("operation_id"):
            return self._poll(data["operation_id"], model, poll_interval_sec, poll_timeout_sec)
        raise RuntimeError(f"알 수 없는 응답 형식: {str(data)[:500]}")

    def _poll(self, operation_id: str, model: str, interval_sec: float, timeout_sec: float) -> list[bytes]:
        deadline = time.monotonic() + timeout_sec
        while time.monotonic() < deadline:
            res = self.client.get(
                f"{self.base_url}/images/generate/{operation_id}/", params={"model": model}
            )
            res.raise_for_status()
            data = res.json()
            if data.get("data"):
                return self._extract_images(data)
            if data.get("status") == "failed":
                raise RuntimeError(f"이미지 생성 실패: {str(data)[:500]}")
            time.sleep(interval_sec)
        raise TimeoutError(f"이미지 생성 폴링 시간 초과 (operation_id={operation_id})")

    def _extract_images(self, data: dict) -> list[bytes]:
        results = []
        for item in data["data"]:
            url = item.get("url") or ""
            b64 = item.get("b64_json")
            if b64:
                results.append(base64.b64decode(b64))
            elif url.startswith("data:"):
                results.append(base64.b64decode(url.split(",", 1)[1]))
            elif url:
                img = self.download_client.get(url)
                img.raise_for_status()
                results.append(img.content)
        if not results:
            raise RuntimeError("응답에 이미지가 없습니다.")
        return results

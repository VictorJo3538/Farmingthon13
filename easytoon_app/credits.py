"""LLM 게이트웨이 크레딧 조회. 실패하면 None(호출한 쪽은 계속 진행). 키는 어디에도 출력하지 않는다."""
import json
import os
import urllib.request


def get_credits():
    """(남은 크레딧, 전체 한도) 또는 None."""
    try:
        base = (os.environ.get("LLM_BASE_URL") or "").rstrip("/")
        key = os.environ.get("LLM_API_KEY") or ""
        if not base or not key:
            return None
        req = urllib.request.Request(base + "/credits/", headers={"Authorization": "Bearer " + key})
        with urllib.request.urlopen(req, timeout=10) as r:
            total = json.load(r)["total"]
        return float(total["remaining"]), float(total["quota"])
    except Exception:
        return None

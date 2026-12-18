"""새로고침 검증(가짜 함수, 외부 호출 없음). 실행: python easytoon_app/web/tests/check_refresh.py"""
import http.client
import json
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WEB))
sys.path.insert(0, str(WEB.parent.parent))
import build_data as bd  # noqa: E402
import easytoon_app  # noqa: E402
import server as sv  # noqa: E402
from easytoon_app.fetch import BenefitRecord  # noqa: E402

REAL_JS = (WEB / "data.js").read_bytes()
BASE = json.dumps({"category": "finance", "benefit_type": "subsidy", "income_type": "median_pct",
                   "income_threshold": 120, "target_unemployed_only": False, "is_open_ended": False,
                   "is_supplementary": False, "confidence": 0.9, "age_min": 19, "age_max": 34, "title": "x",
                   "tiers": [{"max_income_ratio": None, "monthly_benefit": 100000, "duration_months": 12}]})


def sandbox(extras=False):
    d = Path(tempfile.mkdtemp())
    shutil.copytree(bd.DATA, d / "data", ignore=shutil.ignore_patterns(*(["refresh"] + ([] if extras else ["extra_benefits.json", "images.json"]))))
    return d / "data", d / "data.js"


def fake_collect(n):
    def collect(refresh):
        refresh.mkdir(parents=True, exist_ok=True)
        rows = {f"G{i:02d}": BenefitRecord(f"G{i:02d}", f"청년혜택{i}", "충청북도", "지방", "충북", "", "개요", "", "", "", "현금",
                                           "", "", "", f"http://g/{i}", {}).to_dict() for i in range(n)}
        (refresh / "raw_gov24.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    return collect


class Caller:
    def __init__(self, fail=False):
        self.n, self.fail = 0, fail

    def __call__(self):
        def call(system, user):
            self.n += 1
            if self.fail:
                raise RuntimeError("boom")
            return BASE, "stop"
        return call


def post(port, path="/api/refresh", origin="auto"):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    h = {"Content-Type": "application/json"}
    if origin == "auto":
        origin = f"http://127.0.0.1:{port}"
    if origin:
        h["Origin"] = origin
    c.request("POST", path, "{}", h)
    r = c.getresponse()
    return r.status, json.loads(r.read())


def get(port, path):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request("GET", path)
    r = c.getresponse()
    return r.status, r.read()


def serve(fn):
    s = sv.make_server(0, fn)
    s.RequestHandlerClass.port = s.server_address[1]
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, s.server_address[1]


def test_off():
    assert easytoon_app.API_ENABLED is False
    calls = []
    s, port = serve(lambda: calls.append(1) or {})
    assert get(port, "/")[0] == 200 and get(port, "/index.html")[0] == 200
    assert json.loads(get(port, "/api/status")[1]) == {"enabled": False}
    st, body = post(port)
    assert st == 403 and not body["ok"] and calls == []
    assert get(port, "/server.py")[0] == 404
    s.shutdown()
    d, out = sandbox(extras=True)
    bd.build(d, out)  # 빌드도 외부 호출 없음(함수 자체가 네트워크 코드를 갖지 않음)
    assert out.read_bytes() == REAL_JS  # 기존 데이터 그대로


def test_origin_and_dup():
    easytoon_app.API_ENABLED = True
    try:
        gate, started = threading.Event(), threading.Event()

        def slow():
            started.set()
            gate.wait(5)
            return {"saved": 0}
        s, port = serve(slow)
        assert post(port, origin="http://evil.example")[0] == 403
        assert post(port, origin=None)[0] == 403
        res = []
        t = threading.Thread(target=lambda: res.append(post(port)))
        t.start()
        started.wait(5)
        assert post(port)[0] == 409
        gate.set()
        t.join()
        assert res[0][0] == 200
        s.shutdown()
    finally:
        easytoon_app.API_ENABLED = False


def test_on_limit_and_fail():
    d, out = sandbox()
    easytoon_app.API_ENABLED = True
    try:
        cal = Caller()
        r = sv.run_refresh(fake_collect(12), lambda: cal(), lambda: bd.build(d, out), data_dir=d)
        assert cal.n == 5 and r["saved"] == 5 and r["total"] == 24, (cal.n, r)
        items = json.loads(out.read_text(encoding="utf-8")[len("window.YI_DATA = "):-2])
        new = [i for i in items if i["id"].startswith("G")]
        assert len(new) == 5 and new[0]["ageMin"] == 19 and new[0]["incomeMax"] == 120
        assert new[0]["sido"] == "충청북도" and new[0]["category"] == "금융" and new[0]["residency"] == "required"
        # 한 번 더: 이미 처리한 5건은 빼고 다음 5건만
        cal2 = Caller()
        sv.run_refresh(fake_collect(12), lambda: cal2(), lambda: bd.build(d, out), data_dir=d)
        assert cal2.n == 5
        # 실패: data.js 불변
        before = out.read_bytes()
        bad = Caller(fail=True)
        try:
            sv.run_refresh(fake_collect(12), lambda: bad(), lambda: bd.build(d, out), data_dir=d)
            raise AssertionError
        except RuntimeError:
            pass
        assert bad.n == 1 and out.read_bytes() == before
        # build 도중 실패해도 불변
        def broken():
            raise ValueError("x")
        try:
            sv.run_refresh(fake_collect(12), lambda: Caller()(), broken, data_dir=d)
        except ValueError:
            pass
        assert out.read_bytes() == before
    finally:
        easytoon_app.API_ENABLED = False
    assert (WEB / "data.js").read_bytes() == REAL_JS


if __name__ == "__main__":
    for t in (test_off, test_origin_and_dup, test_on_limit_and_fail):
        t()
        print("통과:", t.__name__)

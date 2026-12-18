"""가짜 응답 테스트(HTTP 없음). 실행: python -m easytoon_app.pipeline.test_collect"""
import asyncio
import tempfile
from pathlib import Path
import xml.etree.ElementTree as ET

import easytoon_app
from easytoon_app.fetch import BenefitRecord
from easytoon_app.pipeline import collect as c
from easytoon_app.pipeline import preprocess as pp


def X(s):
    return ET.fromstring(s)


class FakeApi:
    def __init__(self, n_nat=1, n_loc=1, quota_at=None):
        self.calls, self.details, self.n_nat, self.n_loc, self.quota_at = 0, 0, n_nat, n_loc, quota_at

    def __call__(self, url, params):
        self.calls += 1
        if "list" in url.lower() or "Welfarelist" in url:
            if "National" in url:
                rows = [(f"WLF1{i:04d}", "N") for i in range(self.n_nat)]
            else:
                tag = "S" if params["ctpvNm"] == "서울특별시" else "C"
                rows = [(f"WLF2{tag}{i:03d}", tag) for i in range(self.n_loc)]
            body = "".join(f"<servList><servId>{i}</servId><servNm>이름{i}</servNm>"
                           f"<servDtlLink>http://l/{i}</servDtlLink></servList>" for i, _ in rows)
            return X(f"<r><resultCode>0</resultCode><totalCount>{len(rows)}</totalCount>{body}</r>")
        self.details += 1
        if self.quota_at and self.details >= self.quota_at:
            raise c.CollectAbort("HTTP 429")
        sid = params["servId"]
        if "National" in url:
            return X(f"<r><resultCode>0</resultCode><servId>{sid}</servId><servNm>국가{sid}</servNm>"
                     "<jurMnofNm>고용노동부</jurMnofNm><applmetList><servSeDetailNm>방문</servSeDetailNm></applmetList>"
                     "<applmetList><servSeDetailNm>온라인</servSeDetailNm></applmetList></r>")
        return X(f"<r><resultCode>0</resultCode><servId>{sid}</servId><servNm>지자체{sid}</servNm>"
                 "<ctpvNm>충청북도</ctpvNm><sggNm>음성군</sggNm><bizChrDeptNm>과</bizChrDeptNm></r>")


def tmp():
    return Path(tempfile.mkdtemp())


def test_formats():
    d, api = tmp(), FakeApi()
    rep = c.collect_welfare(api, d)
    assert rep["new_local"] == 2 and rep["new_national"] == 1 and rep["detail_calls"] == 3, rep
    nat = c.load_store("national", d)["WLF10000"]
    assert nat["servDtlLink"] == "http://l/WLF10000" and isinstance(nat["applmetList"], list)
    loc = c.load_store("local", d)["WLF2S000"]
    assert set(loc) == {"list_item", "detail"} and loc["list_item"]["servDtlLink"] == "http://l/WLF2S000"
    # gov24
    rec = BenefitRecord("G1", "청년수당", "서울특별시", "지방", "서울", "", "개요", "", "", "", "", "", "", "", "http://g", {})

    async def fake_fetch():
        return [rec]
    assert c.collect_gov24(fake_fetch, d)["new_gov24"] == 1
    items = c.items_for_preprocess(d)
    assert sorted({s for s, _ in items}) == ["bokjiro_local", "bokjiro_national", "gov24"]
    for s, raw in items:  # preprocess가 받는 형식
        f = pp.fixed_fields(s, raw)
        assert f["id"] and f["title"], (s, f)
        pp.build_prompt(s, raw)
    assert pp.fixed_fields("bokjiro_national", c.load_store("national", d)["WLF10000"])["source_url"] == "http://l/WLF10000"
    # 저장된 항목은 상세 재조회 안 함
    api2 = FakeApi()
    rep2 = c.collect_welfare(api2, d)
    assert api2.details == 0 and rep2["detail_calls"] == 0


def test_limits():
    d, api = tmp(), FakeApi(n_nat=10, n_loc=10)
    rep = c.collect_welfare(api, d)
    assert api.details == 20 and rep["pending"] == 10, (api.details, rep)
    rep = c.collect_welfare(FakeApi(n_nat=10, n_loc=10), d)  # 이어받기: 나머지 10건
    assert rep["detail_calls"] == 10 and rep["pending"] == 0
    d, api = tmp(), FakeApi(n_nat=5, quota_at=3)
    rep = c.collect_welfare(api, d)
    assert api.details == 3 and rep["aborted"] and len(c.load_store("national", d)) == 2
    for st in (429, 403):
        try:
            c.parse_response(st, b"")
            raise AssertionError
        except c.CollectAbort:
            pass


def test_disabled():
    assert easytoon_app.API_ENABLED is False
    try:
        c.get_xml("http://x", {})
        raise AssertionError
    except RuntimeError as e:
        assert "꺼져" in str(e)
    try:
        c.collect_gov24(refresh=tmp())
        raise AssertionError
    except RuntimeError as e:
        assert "꺼져" in str(e)


if __name__ == "__main__":
    for t in (test_formats, test_limits, test_disabled):
        t()
        print("통과:", t.__name__)

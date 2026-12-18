"""가짜 응답 테스트. 실제 API·LLM 호출 없음. 실행: python -m easytoon_app.pipeline.test_preprocess"""
import json
import tempfile
from pathlib import Path

import easytoon_app
from easytoon_app.optimize import optimize
from easytoon_app.pipeline import preprocess as pp

ROOT = Path(__file__).resolve().parent.parent
GOV = json.loads((ROOT / "output" / "benefit_raw.json").read_text(encoding="utf-8"))[0]
LOCAL = json.loads((ROOT / "data/bokjiro/seoul/WLF00002729.json").read_text(encoding="utf-8"))
NAT = {"servId": "WLF00000999", "servNm": "국가 청년 &amp; 취업", "jurMnofNm": "고용노동부",
       "servDtlLink": "https://example.com/n", "wlfareInfoOutlCn": "취업 지원 &lt;개요&gt;",
       "tgtrDtlCn": "만 18~34세", "slctCritCn": "지원대상 참고", "alwServCn": "월 50만원",
       "applmetList": [{"servSeDetailNm": "방문"}, {"servSeDetailNm": "온라인"}]}
CB = json.loads(json.dumps(LOCAL))
CB["detail"].update(servId="WLF00009001", servNm="음성 청년수당", ctpvNm="충청북도", sggNm="음성군")
CB["list_item"].update(ctpvNm="충청북도", sggNm="음성군", servDtlLink="https://example.com/cb")
GW = json.loads(json.dumps(LOCAL))
GW["detail"].update(servId="WLF00009002", ctpvNm="강원특별자치도", sggNm="")
JB = json.loads(json.dumps(LOCAL))
JB["detail"].update(servId="WLF00009003", ctpvNm="전북특별자치도")

BASE = {"category": "finance", "benefit_type": "subsidy", "income_type": "median_pct",
        "target_unemployed_only": False, "is_open_ended": False, "is_supplementary": False,
        "confidence": 0.9, "age_min": 18, "age_max": 34, "income_threshold": 150}


def resp(**kw):
    return json.dumps({**BASE, "title": "x", "super_region": "엉뚱", "tiers":
                       [{"max_income_ratio": None, "monthly_benefit": 100000, "duration_months": 12}], **kw},
                      ensure_ascii=False)


class Fake:
    def __init__(self, *replies):
        self.replies, self.calls = list(replies), 0

    def __call__(self, system, user):
        self.calls += 1
        r = self.replies[min(self.calls - 1, len(self.replies) - 1)]
        if isinstance(r, Exception):
            raise r
        return r if isinstance(r, tuple) else (r, "stop")


def tmp():
    return Path(tempfile.mkdtemp()) / "policies.json"


def test_main():
    # 프롬프트: 빈 줄 제거, 4000자 제한, unescape, 쉼표 연결
    s, u = pp.build_prompt("bokjiro_national", NAT)
    assert "방문, 온라인" in u and "&amp;" not in u and "<개요>" in u and "기준연도" not in u
    assert len(pp.build_prompt("gov24", {**GOV, "target": "가" * 9000})[1]) == 4000
    assert pp.fixed_fields("bokjiro_local", GW)["super_region"] == "강원"
    assert pp.fixed_fields("bokjiro_local", JB)["super_region"] == "전북"
    assert pp.fixed_fields("bokjiro_local", CB)["district"] == "음성군"
    out = tmp()
    nat_resp = resp(income_type="annual_salary", income_threshold=36000000, income_threshold_min=1000000,
                    tiers=[{"max_income_ratio": 50, "monthly_benefit": 300000, "duration_months": 6},
                           {"max_income_ratio": 100, "monthly_benefit": 100000, "duration_months": 6}])
    items = [("gov24", GOV), ("bokjiro_local", LOCAL), ("bokjiro_national", NAT), ("bokjiro_local", CB)]
    fake = Fake(resp(), resp(), nat_resp, resp())
    rep = pp.run(items, fake, out_path=out)
    assert rep["calls"] == 4 and len(rep["saved"]) == 4 and not rep["failed"], rep
    recs = json.loads(out.read_text(encoding="utf-8"))
    by = {r["id"]: r for r in recs}
    assert by["WLF00002729"]["super_region"] == "서울" and by["WLF00002729"]["district"] == "관악구"
    assert by["WLF00000999"]["super_region"] == "전국" and by["WLF00000999"]["title"].startswith("국가 청년 &")
    assert by["WLF00009001"]["super_region"] == "충북"
    assert len(by["WLF00000999"]["tiers"]) == 2  # 저장 원본 유지
    # 같은 입력은 다시 호출 안 함
    f2 = Fake(resp())
    assert pp.run(items, f2, out_path=out)["calls"] == 0
    # optimize: 지역 때문에 탈락 없음
    opt = [pp.to_optimize_input(r) for r in recs]
    nat = next(p for p in opt if p["id"] == "WLF00000999")
    assert len(nat["tiers"]) == 1 and nat["tiers"][0]["monthly_benefit"] == 100000
    assert nat["tiers"][0]["max_income_ratio"] is None and nat["income_threshold"] is None
    for region, dist in (("서울", "관악구"), ("충북", "음성군")):
        r = optimize(opt, age=25, income=100, region=region, district=dist)
        mine = {x["id"]: x for x in opt if x["super_region"] in ("전국", region)}
        for p in (q for q in r["policies"] if q["id"] in mine):
            assert "지역" not in (p["reject_reason"] or "") and "시군구" not in (p["reject_reason"] or ""), p
        assert r["candidate_count"] >= 3, r["candidate_count"]


def test_guards():
    o = tmp()
    # length: 재시도 없음
    f = Fake(("{", "length"))
    assert pp.run([("gov24", GOV)], f, out_path=o)["calls"] == 1
    # 깨진 JSON: 최대 2회
    f = Fake("깨짐")
    r = pp.run([("gov24", GOV)], f, out_path=tmp())
    assert f.calls == 2 and r["failed"]
    # API 오류: 즉시 중단
    f = Fake(RuntimeError("boom"))
    r = pp.run([("gov24", GOV), ("bokjiro_local", LOCAL)], f, out_path=tmp())
    assert f.calls == 1 and r["aborted"]
    # 연속 3건 실패 중단 (4번째는 시도 안 함)
    f = Fake("깨짐")
    many = [("gov24", {**GOV, "id": str(i), "name": f"n{i}"}) for i in range(5)]
    r = pp.run(many, f, out_path=tmp(), limit=5)
    assert f.calls == 6 and r["aborted"] == "연속 3건 실패"
    # 기본 상한 5건
    f = Fake(resp())
    many = [("gov24", {**GOV, "id": str(i), "name": f"n{i}"}) for i in range(9)]
    assert pp.run(many, f, out_path=tmp())["calls"] == 5
    # 선택 항목 오류는 그 항목만 버리고 재호출 없음
    f = Fake(resp(age_min=30, age_max=20, apply_start="not-a-date"))
    r = pp.run([("gov24", GOV)], f, out_path=tmp())
    assert f.calls == 1 and r["saved"]


def test_disabled():
    assert easytoon_app.API_ENABLED is False
    try:
        pp.make_caller()
        raise AssertionError("호출 함수가 만들어짐")
    except RuntimeError:
        pass


if __name__ == "__main__":
    for t in (test_main, test_guards, test_disabled):
        t()
        print("통과:", t.__name__)

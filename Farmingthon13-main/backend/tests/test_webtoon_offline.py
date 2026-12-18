"""네트워크 없이 전체 파이프라인을 점검하는 테스트 (AI 호출은 가짜 응답으로 대체).
실행: python -m pytest tests/test_webtoon_offline.py -q
"""
import json
import struct
import zlib
from pathlib import Path

import pytest

from easytoon.webtoon import compositor, image_pipeline, orchestrator
from easytoon.webtoon.image_client import BazeImageClient
from easytoon.webtoon.prompt_builder import JSON_OUTPUT_ADDENDUM, build_script_prompt, load_template

TEMPLATE = Path(__file__).resolve().parents[1] / "easytoon/webtoon/resources/instruction_template.txt"

POLICY = {
    "resultCode": "00",
    "서비스명": "청년 월세 한시 특별지원",
    "지원대상": "만 19~34세 무주택 청년, 원가구 중위소득 100% 이하 AND 청년가구 중위소득 60% 이하",
    "지원내용": "월 최대 20만원, 최대 12개월 실비 지원 (2024년 기준)",
    "신청기한": "",
    "온라인신청사이트URL": None,
    "메모": "{{VISUAL_TONE}} 이 문자열은 치환되면 안 됨",
}

SCRIPT = {
    "title": "월세 고지서가 온 날",
    "one_liner": "월세 고지서 앞에서 한숨 쉬던 민지가 자기 조건을 하나씩 확인해 본다.",
    "selected_policy_name": "청년 월세 한시 특별지원",
    "visual_tone": {"applied_tone": "차분한 도시", "palette_description": "blue-gray and slate palette, soft overcast window light"},
    "characters": [
        {"name": "민지", "role": "주인공", "appearance_prompt_en": "Korean woman in her mid 20s, shoulder-length black hair, navy hoodie"},
        {"name": "준호", "role": "친구", "appearance_prompt_en": "Korean man in his late 20s, short brown hair, round glasses, beige coat"},
    ],
    "panels": [
        {
            "panel_number": 2,
            "scene_and_composition": "카페 창가, 투샷",
            "action_and_expression": "준호가 휴대폰을 보여 준다",
            "characters_in_panel": ["민지", "준호"],
            "dialogues": [{"speaker": "준호", "text": "**청년 월세 한시 특별지원** 들어 봤어?"},
                          {"speaker": "민지", "text": "그게 <나>도 되는 거야?"}],
            "post_edit_text": None,
            "info_box": {"title": "얼마나 지원되나요?",
                         "body": "**월 최대 20만원**을 최대 12개월 동안 실제 낸 월세 범위에서 지원해요. 이 금액은 2024년 기준이에요.\n\n지금 적용되는 금액은 공식 공고 또는 담당 부서에서 확인하세요."},
            "is_submission_scene": False,
            "image_prompt_en": "Two friends at a cafe window table, medium shot",
        },
        {
            "panel_number": 1,
            "scene_and_composition": "원룸, 책상 위 고지서",
            "action_and_expression": "민지가 고지서를 들고 한숨",
            "characters_in_panel": ["민지"],
            "dialogues": [{"speaker": None, "text": "이번 달도 빠듯하네…"}],
            "post_edit_text": "월세 납부 안내",
            "info_box": None,
            "is_submission_scene": False,
            "image_prompt_en": "Young woman sighing at a desk holding a blank bill",
        },
        {
            "panel_number": 3,
            "scene_and_composition": "방, 노트북",
            "action_and_expression": "민지가 서류를 챙긴다",
            "characters_in_panel": ["민지"],
            "dialogues": [{"speaker": "민지", "text": "공고부터 확인하고 서류를 준비해 보자. **짝 안 맞는 강조"}],
            "post_edit_text": None,
            "info_box": {"title": "언제, 어디서 신청하나요?",
                         "body": "입력 자료에 신청 기간과 신청 사이트 정보가 없어요. 공식 공고 또는 담당 부서에서 확인하세요."},
            "is_submission_scene": True,
            "image_prompt_en": "Young woman organizing documents next to a laptop with a blank screen",
        },
    ],
    "bottom_notice_required": True,
    "official_links": {"apply_url": None, "department": None, "contact": None,
                       "fallback_message": "입력 자료에 공식 링크가 없습니다. 공식 공고 또는 담당 부서에서 확인하세요."},
    "data_gaps_to_disclose": ["신청 기간", "신청 사이트"],
    "internal_review_passed": True,
}


def _png(w: int, h: int, rgb=(90, 110, 130)) -> bytes:
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def test_template_untouched_and_placeholders():
    t = load_template()
    assert t == TEMPLATE.read_text(encoding="utf-8")
    assert t.startswith("Cinematic semi-realistic Korean webtoon")
    assert t.count("{{VISUAL_TONE}}") == 1 and t.count("{{POLICY_DATA}}") == 1


def test_build_prompt():
    prompt = build_script_prompt(POLICY, "  ")
    assert "시각 톤 설정: 자동" in prompt
    assert "resultCode" not in prompt
    assert '"신청기한": ""' in prompt and '"온라인신청사이트URL": null' in prompt  # 빈 값 보존
    assert "{{VISUAL_TONE}} 이 문자열은 치환되면 안 됨" in prompt              # 데이터 재치환 금지
    assert prompt.endswith(JSON_OUTPUT_ADDENDUM)


def test_extract_json_variants():
    body = json.dumps({"a": 1})
    assert orchestrator.extract_json(f"설명\n```json\n{body}\n```") == {"a": 1}
    assert orchestrator.extract_json(f"앞말 {body} 뒷말") == {"a": 1}


def test_full_pipeline_offline(monkeypatch, tmp_path):
    replies = iter(["JSON이 아님", "```json\n" + json.dumps(SCRIPT, ensure_ascii=False) + "\n```"])
    monkeypatch.setattr(orchestrator, "get_baze_text_client", lambda key: object())
    monkeypatch.setattr(orchestrator, "chat", lambda client, messages, model: next(replies))

    calls = []

    def fake_generate(self, model, prompt, input_images=None, aspect_ratio=None, **kw):
        calls.append({"model": model, "prompt": prompt, "refs": len(input_images or []), "ar": aspect_ratio})
        return [_png(300, 300) if aspect_ratio == "1:1" else _png(600, 800)]

    monkeypatch.setattr(BazeImageClient, "generate", fake_generate)

    out = tmp_path / "out.png"
    result = orchestrator.run_webtoon_pipeline(POLICY, api_key="test", output_path=str(out))

    assert [p["panel_number"] for p in result["script"]["panels"]] == [1, 2, 3]  # 정렬
    panel_calls = [c for c in calls if c["ar"] == "3:4"]
    assert len(panel_calls) == 3
    assert sorted(c["refs"] for c in panel_calls) == [1, 1, 2]
    for c in panel_calls:
        assert "Do not draw any text" in c["prompt"] and "blue-gray" in c["prompt"]

    w, h = compositor._png_size(str(out))
    assert w == 358 and h > 1000

    page = compositor.build_html(result["script"], [_png(60, 80)] * 3)
    assert compositor.APPLY_DISCLAIMER in page and page.count(compositor.APPLY_DISCLAIMER) == 1
    assert compositor.BOTTOM_NOTICE in page
    assert "&lt;나&gt;" in page                       # 대사 HTML 이스케이프
    assert "color:#8DD6FF" in page and "color:#174A8B" in page
    assert "**" not in page


def test_fallback_when_panel_model_disabled(monkeypatch):
    from easytoon.webtoon import config
    from easytoon.webtoon.image_client import ModelDisabledError

    script = json.loads(json.dumps(SCRIPT))
    script["panels"].sort(key=lambda p: p["panel_number"])
    used = []

    def fake_generate(self, model, prompt, input_images=None, aspect_ratio=None, **kw):
        if model == config.PANEL_MODEL:
            raise ModelDisabledError("disabled")
        used.append((model, input_images))
        return [_png(10, 10)]

    monkeypatch.setattr(BazeImageClient, "generate", fake_generate)
    client = BazeImageClient("k")
    imgs = image_pipeline.generate_panel_images(script, {"민지": _png(5, 5)}, client)
    client.close()
    assert len(imgs) == 3
    assert all(m == config.PANEL_MODEL_FALLBACK and refs is None for m, refs in used)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

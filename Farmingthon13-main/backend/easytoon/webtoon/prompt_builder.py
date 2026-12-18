import json
import re
from functools import lru_cache
from pathlib import Path

_TEMPLATE_PATH = Path(__file__).parent / "resources" / "instruction_template.txt"

# 지시문 원문(instruction_template.txt)은 한 글자도 바꾸지 않는다.
# 원문의 '출력 형식'은 사람이 읽는 산문이라 코드가 쓸 수 없으므로, 출력 형식만 JSON으로 덧붙여 보강한다.
JSON_OUTPUT_ADDENDUM = """

[프로그램 연동을 위한 출력 형식 보강 — 위 모든 규칙은 변경 없이 그대로 적용]

PNG는 생성하지 말고, 위 규칙에 따라 정한 콘티·캐릭터·정보 박스·링크 내용을 아래 JSON 스키마로만 출력하라.
```json ... ``` 코드블록 하나 안에 JSON만 출력하고, 코드블록 밖에는 아무것도 쓰지 마라.
그림 생성, 한글 합성, 358px PNG 렌더링, 하단 안내 문구 삽입은 프로그램이 이 JSON으로 수행한다.

필드 작성 규칙:
- 강조: 디자인 규칙의 파란 계열 강조(정책명, 전화번호, 주요 강조 문구)는 dialogues의 text와 info_box의 body 안에서 **강조할 부분** 형태로 감싸 표시한다. 배경별 hex 색상은 프로그램이 적용한다.
- dialogues의 text에는 화자 이름을 넣지 않는다. 화자 표기가 필요하면 speaker에 쓰고, 아니면 null로 둔다.
- info_box의 body는 문단 사이를 빈 줄(\\n\\n)로 구분한다. 글머리표, 번호, 표, '대상:' 같은 라벨은 쓰지 않는다.
- 정보 박스가 없는 컷은 info_box를 null로 둔다.
- characters_in_panel에는 그 컷 화면에 등장하는 인물의 name을 characters에 적은 이름 그대로 모두 넣는다(말하지 않는 인물 포함).
- is_submission_scene은 실제 신청 접수 장면일 때만 true로 한다. true이면 프로그램이 "신청 접수는 최종 선정이나 지급을 의미하지 않습니다." 안내를 그 장면 아래에 넣는다.
- image_prompt_en은 영어로 쓰고 장면, 구도, 행동, 표정, 조명을 묘사한다. 한글, 글자, 숫자, 말풍선, 로고를 그리라는 내용은 넣지 않는다. 인물 외형과 팔레트는 프로그램이 characters와 visual_tone에서 가져와 자동으로 붙인다.
- 정책 데이터에 없는 URL, 부서, 연락처는 null로 둔다.

{
  "title": "작품 제목",
  "one_liner": "한 줄 소개",
  "selected_policy_name": "선택한 정책명 (정책 데이터 원문 그대로)",
  "visual_tone": {
    "applied_tone": "적용한 시각 톤 이름",
    "palette_description": "기준 팔레트와 조명 설명 (영어, 모든 컷 이미지 프롬프트에 재사용)"
  },
  "characters": [
    {
      "name": "이름",
      "role": "역할",
      "appearance_prompt_en": "얼굴형, 눈매, 헤어스타일, 체형, 키, 의상 색상, 신발, 가방과 소품을 고정 묘사한 영어 문장"
    }
  ],
  "panels": [
    {
      "panel_number": 1,
      "scene_and_composition": "장면과 구도 (한글)",
      "action_and_expression": "인물의 행동과 표정 (한글)",
      "characters_in_panel": ["이 컷에 등장하는 인물 이름"],
      "dialogues": [{"speaker": "이름 또는 null", "text": "대사 (강조할 부분은 **이렇게**)"}],
      "post_edit_text": "간판, 휴대폰, 서류 등에 후편집으로 넣을 화면 문구 또는 null",
      "info_box": {"title": "카드 제목", "body": "카드 본문 (강조할 부분은 **이렇게**)"},
      "is_submission_scene": false,
      "image_prompt_en": "글자 없는 원화 생성용 영어 프롬프트"
    }
  ],
  "bottom_notice_required": true,
  "official_links": {
    "apply_url": "정책 데이터 원문의 URL 또는 null",
    "department": "담당 부서 원문 또는 null",
    "contact": "연락처 원문 또는 null",
    "fallback_message": "공식 링크가 없을 때만 '입력 자료에 공식 링크가 없습니다. 공식 공고 또는 담당 부서에서 확인하세요.', 있으면 null"
  },
  "data_gaps_to_disclose": ["자료에 없어 확인이 필요하다고 안내한 항목"],
  "internal_review_passed": true
}
"""

# 순수 메타데이터만 제거한다. null과 빈 문자열은 지시문이 '정보 없음' 판단에 쓰므로 지우지 않는다.
# 수정·등록 일시는 지시문상 기준 연도로 추정하면 안 되는 값이므로 혼동을 막기 위해 함께 제거한다.
NOISE_KEYS = frozenset({
    "resultCode", "resultMessage", "조회수", "inqNum", "lastModYmd", "수정일시", "등록일시",
})

_PLACEHOLDER_RE = re.compile(r"\{\{(VISUAL_TONE|POLICY_DATA)\}\}")


@lru_cache(maxsize=1)
def load_template() -> str:
    return _TEMPLATE_PATH.read_text(encoding="utf-8")


def style_base_en() -> str:
    """지시문 첫 문단(영문 그림체 지시)을 이미지 프롬프트 공통 접두어로 재사용."""
    return load_template().split("\n", 1)[0].strip()


def clean_policy_json(raw):
    if isinstance(raw, dict):
        return {k: clean_policy_json(v) for k, v in raw.items() if k not in NOISE_KEYS}
    if isinstance(raw, list):
        return [clean_policy_json(v) for v in raw]
    return raw


def build_script_prompt(policy_raw_json: dict, visual_tone: str = "") -> str:
    """텍스트 모델에 보낼 프롬프트 = 지시문 원문(자리표시자 치환) + JSON 출력 형식 보강."""
    tone = (visual_tone or "").strip() or "자동"
    policy_str = json.dumps(clean_policy_json(policy_raw_json), ensure_ascii=False, indent=2)
    values = {
        "VISUAL_TONE": tone,
        # 정책 데이터를 코드블록으로 감싸 지시문과 데이터의 경계를 분명히 한다.
        "POLICY_DATA": f"```json\n{policy_str}\n```",
    }
    # 한 번에 치환: 정책 데이터나 톤 문자열 안의 '{{...}}'가 다시 치환되지 않는다.
    filled = _PLACEHOLDER_RE.sub(lambda m: values[m.group(1)], load_template())
    return filled + JSON_OUTPUT_ADDENDUM

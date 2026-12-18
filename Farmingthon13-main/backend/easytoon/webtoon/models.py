from typing import Optional

from pydantic import BaseModel, Field, model_validator


class Dialogue(BaseModel):
    speaker: Optional[str] = None
    text: str


class InfoBox(BaseModel):
    title: Optional[str] = None
    body: Optional[str] = None


class Character(BaseModel):
    name: str
    role: str
    appearance_prompt_en: str  # 모든 컷 프롬프트에 그대로 재사용하는 고정 외형 묘사(영어)


class Panel(BaseModel):
    panel_number: int
    scene_and_composition: str
    action_and_expression: str
    characters_in_panel: list[str] = Field(default_factory=list)  # 말하지 않아도 화면에 나오는 인물 포함
    dialogues: list[Dialogue] = Field(default_factory=list)
    post_edit_text: Optional[str] = None
    info_box: Optional[InfoBox] = None
    is_submission_scene: bool = False  # 실제 신청 '접수' 장면이면 true → 신청≠선정 고지 자동 삽입
    image_prompt_en: str


class OfficialLinks(BaseModel):
    apply_url: Optional[str] = None
    department: Optional[str] = None
    contact: Optional[str] = None
    fallback_message: Optional[str] = None


class VisualTone(BaseModel):
    applied_tone: str
    palette_description: str


class WebtoonScript(BaseModel):
    title: str
    one_liner: str
    selected_policy_name: str
    visual_tone: VisualTone
    characters: list[Character] = Field(min_length=1)
    panels: list[Panel] = Field(min_length=1)
    bottom_notice_required: bool = True
    official_links: OfficialLinks
    data_gaps_to_disclose: list[str] = Field(default_factory=list)
    internal_review_passed: bool = True

    @model_validator(mode="after")
    def _check_consistency(self):
        names = {c.name for c in self.characters}
        if len(names) != len(self.characters):
            raise ValueError("characters의 name이 중복되었습니다.")

        self.panels.sort(key=lambda p: p.panel_number)
        numbers = [p.panel_number for p in self.panels]
        if len(set(numbers)) != len(numbers):
            raise ValueError(f"panel_number가 중복되었습니다: {numbers}")

        for p in self.panels:
            unknown = [n for n in p.characters_in_panel if n not in names]
            if unknown:
                raise ValueError(f"{p.panel_number}컷 characters_in_panel에 정의되지 않은 인물: {unknown}")
        return self


class WebtoonGenerationResult(BaseModel):
    png_path: str
    title: str
    one_liner: str
    script: WebtoonScript

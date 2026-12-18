import logging
from concurrent.futures import ThreadPoolExecutor

from easytoon.webtoon import config
from easytoon.webtoon.image_client import BazeImageClient, ModelDisabledError, bytes_to_data_url
from easytoon.webtoon.prompt_builder import style_base_en

log = logging.getLogger(__name__)

REFERENCE_SHEET_SUFFIX = (
    " Character reference turnaround sheet of this single character: front view, 3/4 view and side profile, "
    "full body, consistent outfit and colors, plain neutral studio background, even lighting. "
    "No text, no numbers, no labels, no logos, no speech bubbles, no watermark."
)

NO_TEXT_SUFFIX = (
    " Do not draw any text, letters, numbers, speech bubbles, captions, signage text, UI text, logos or watermarks. "
    "Screens, signs and documents must be blank. Single panel illustration, not a comic page, no panel borders."
)


def _panel_characters(panel: dict, character_names: set[str]) -> list[str]:
    """그 컷에 등장하는 인물: characters_in_panel + (정의된 인물인) 화자. 순서 유지, 중복 제거."""
    names = list(panel.get("characters_in_panel") or [])
    names += [d.get("speaker") for d in panel.get("dialogues") or [] if d.get("speaker")]
    seen, ordered = set(), []
    for n in names:
        if n in character_names and n not in seen:
            seen.add(n)
            ordered.append(n)
    return ordered


def build_panel_prompt(script: dict, panel: dict, names_in_panel: list[str], with_references: bool) -> str:
    """지시문 그림체 + 톤/팔레트 + 인물 고정 외형 + 컷 묘사 + 글자 금지를 코드로 강제 조립."""
    tone = script["visual_tone"]
    by_name = {c["name"]: c for c in script["characters"]}

    parts = [
        style_base_en(),
        f"Visual tone: {tone['applied_tone']}. Base palette and lighting for the whole episode: "
        f"{tone['palette_description']}. Keep skin tones and the characters' own outfit colors unchanged by the lighting.",
    ]
    if names_in_panel:
        lines = []
        for i, name in enumerate(names_in_panel, start=1):
            ref = f" (must match reference image {i})" if with_references else ""
            lines.append(f"Character {i}{ref}: {by_name[name]['appearance_prompt_en']}")
        parts.append("Characters in this panel, keep faces, hairstyles, body types and outfits exactly consistent: "
                     + " ".join(lines))
    else:
        parts.append("No main characters appear in this panel unless described below.")
    parts.append(f"Panel: {panel['image_prompt_en']}")
    parts.append(NO_TEXT_SUFFIX)
    return "\n".join(parts)


def generate_character_references(characters: list[dict], client: BazeImageClient) -> dict[str, bytes]:
    """인물별 레퍼런스 시트를 1장씩 생성. 고품질 모델이 막혀 있으면 컷 모델로 대체한다."""

    def _one(char: dict) -> tuple[str, bytes]:
        prompt = style_base_en() + "\n" + char["appearance_prompt_en"] + REFERENCE_SHEET_SUFFIX
        try:
            imgs = client.generate(model=config.REFERENCE_MODEL, prompt=prompt, aspect_ratio="1:1")
        except ModelDisabledError:
            log.warning("레퍼런스 모델 비활성화 → %s로 대체", config.PANEL_MODEL)
            imgs = client.generate(model=config.PANEL_MODEL, prompt=prompt, aspect_ratio="1:1")
        return char["name"], imgs[0]

    with ThreadPoolExecutor(max_workers=config.IMAGE_MAX_WORKERS) as pool:
        return dict(pool.map(_one, characters))


def generate_panel_images(
    script: dict,
    reference_sheets: dict[str, bytes],
    client: BazeImageClient,
) -> list[bytes]:
    """컷별 원화 생성. 등장 인물의 레퍼런스 시트를 input_images로 넣어 일관성을 유지한다.
    반환 순서는 script['panels'] 순서와 같다."""
    character_names = {c["name"] for c in script["characters"]}
    ref_urls = {name: bytes_to_data_url(b) for name, b in reference_sheets.items()}
    panels = script["panels"]

    def _generate(panel: dict, use_fallback: bool) -> bytes:
        names = _panel_characters(panel, character_names)
        if use_fallback:
            prompt = build_panel_prompt(script, panel, names, with_references=False)
            return client.generate(model=config.PANEL_MODEL_FALLBACK, prompt=prompt,
                                   aspect_ratio=config.PANEL_ASPECT_RATIO)[0]
        names = names[: config.PANEL_MODEL_MAX_INPUT_IMAGES]
        refs = [ref_urls[n] for n in names if n in ref_urls]
        prompt = build_panel_prompt(script, panel, names, with_references=bool(refs))
        return client.generate(model=config.PANEL_MODEL, prompt=prompt, input_images=refs or None,
                               aspect_ratio=config.PANEL_ASPECT_RATIO)[0]

    # 첫 컷으로 기본 모델 사용 가능 여부를 확인하고, 막혀 있으면 이후 전부 대체 모델로 고정한다.
    use_fallback = False
    try:
        first = _generate(panels[0], use_fallback=False)
    except ModelDisabledError:
        log.warning("컷 모델 비활성화 → %s(레퍼런스 미지원)로 대체", config.PANEL_MODEL_FALLBACK)
        use_fallback = True
        first = _generate(panels[0], use_fallback=True)

    with ThreadPoolExecutor(max_workers=config.IMAGE_MAX_WORKERS) as pool:
        rest = list(pool.map(lambda p: _generate(p, use_fallback), panels[1:]))
    return [first, *rest]

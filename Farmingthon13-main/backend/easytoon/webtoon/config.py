"""환경변수로 바꿀 수 있는 설정값을 한곳에 모은다."""
import os

BAZE_BASE_URL = os.getenv("BAZE_BASE_URL", "https://factchat-cloud.mindlogic.ai/v1/gateway")

# 텍스트(대본) 모델
TEXT_MODEL = os.getenv("WEBTOON_TEXT_MODEL", "claude-sonnet-5")
TEXT_TEMPERATURE = float(os.getenv("WEBTOON_TEXT_TEMPERATURE", "0.7"))
TEXT_MAX_TOKENS = int(os.getenv("WEBTOON_TEXT_MAX_TOKENS", "16000"))

# 이미지 모델
REFERENCE_MODEL = os.getenv("WEBTOON_REFERENCE_MODEL", "gemini-3-pro-image-preview")   # 캐릭터 시트 1회용
PANEL_MODEL = os.getenv("WEBTOON_PANEL_MODEL", "gemini-3.1-flash-lite-image")          # 컷 반복 생성 (input_images 지원)
PANEL_MODEL_FALLBACK = os.getenv("WEBTOON_PANEL_MODEL_FALLBACK", "gemini-2.5-flash-image")  # input_images 미지원
PANEL_MODEL_MAX_INPUT_IMAGES = 14
PANEL_ASPECT_RATIO = "3:4"

# 동시에 생성할 이미지 수 (게이트웨이 rate limit에 맞춰 조정)
IMAGE_MAX_WORKERS = int(os.getenv("WEBTOON_IMAGE_MAX_WORKERS", "4"))

# 최종 이미지
CANVAS_WIDTH_PX = 358

# 한글 글꼴 파일 경로(선택). 없으면 resources/fonts/ → 시스템 글꼴 순으로 찾는다.
FONT_PATH = os.getenv("WEBTOON_FONT_PATH", "")

OUTPUT_DIR = os.getenv("WEBTOON_OUTPUT_DIR", "./webtoon_outputs")


def get_api_key() -> str:
    key = os.getenv("BAZE_API_KEY", "").strip()
    if not key:
        raise RuntimeError("BAZE_API_KEY 환경변수가 설정되지 않았습니다.")
    return key

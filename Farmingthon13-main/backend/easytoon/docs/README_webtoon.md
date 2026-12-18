> 합치기 전 독립 프로젝트용으로 작성된 설명입니다. 지금은 `backend/easytoon/` 패키지로 들어가 있고, 서버는 `backend/`에서 `uvicorn main:app`으로 띄웁니다. 아래의 `app/` 경로는 `backend/easytoon/`으로, `app.` import는 `easytoon.`으로 읽으세요.

# 청년 복지 웹툰 생성 모듈

기존 공고 수집 백엔드에 붙는 모듈입니다. 정책 JSON 하나로 358px 고정폭 세로 웹툰 PNG를 만듭니다.

```
정책 JSON ─▶ 메타 노이즈 제거 ─▶ 지시문 원문 + JSON 출력 보강 ─▶ 대본 JSON (스키마 검증, 실패 시 재요청)
        ─▶ 캐릭터 레퍼런스 시트 ─▶ 컷별 글자 없는 원화 ─▶ 한글 대사·정보 박스·안내 합성 ─▶ PNG (358px, sRGB)
```

## 설치

```bash
pip install -r requirements_webtoon.txt
playwright install --with-deps chromium
# 한글 글꼴 (리눅스 서버). 없으면 렌더링 단계에서 오류로 멈춥니다.
sudo apt install fonts-noto-cjk
```

시스템 글꼴 대신 쓰고 싶은 한글 글꼴(woff2/ttf/otf, 사용 권한 확보)이 있으면
`app/webtoon/resources/fonts/`에 넣거나 `WEBTOON_FONT_PATH`로 지정하면 PNG에 그대로 임베드됩니다.

## 환경변수

| 변수 | 기본값 | 설명 |
|---|---|---|
| `BAZE_API_KEY` | (필수) | BAZE 게이트웨이 키 |
| `WEBTOON_TEXT_MODEL` | `claude-sonnet-5` | 대본 생성 모델 (게이트웨이 모델 이름) |
| `WEBTOON_TEXT_MAX_TOKENS` | `16000` | 대본 응답 최대 토큰. 잘리면 늘리세요 |
| `WEBTOON_REFERENCE_MODEL` | `gemini-3-pro-image-preview` | 캐릭터 레퍼런스 시트 모델 |
| `WEBTOON_PANEL_MODEL` | `gemini-3.1-flash-lite-image` | 컷 생성 모델 (input_images 지원) |
| `WEBTOON_PANEL_MODEL_FALLBACK` | `gemini-2.5-flash-image` | 위 모델이 403일 때 대체 |
| `WEBTOON_IMAGE_MAX_WORKERS` | `4` | 동시 이미지 생성 수 |
| `WEBTOON_OUTPUT_DIR` | `./webtoon_outputs` | PNG 저장 위치 |
| `WEBTOON_FONT_PATH` | (없음) | 임베드할 한글 글꼴 파일 |

## FastAPI 연결

```python
from easytoon.api_webtoon import router as webtoon_router
app.include_router(webtoon_router)
```

| 메서드 | 경로 | 본문 |
|---|---|---|
| POST | `/webtoon/generate/from-source` | `{"source": "gov24", "policy_id": "...", "visual_tone": "차분한 도시"}` |
| POST | `/webtoon/generate/from-raw` | `{"policy_raw_json": {...}, "visual_tone": ""}` |
| GET | `/webtoon/file/{filename}` | 생성된 PNG |

응답: `title`, `one_liner`, `png_url`, `official_links`, `script`(콘티 전체).
생성에 수 분이 걸리므로 프론트엔드 요청 타임아웃을 넉넉히 잡으세요.
`source`가 `kstartup`, `lh_housing`이면 상세 API가 없으므로 `from-raw`로 보냅니다.
수집기 클래스·메서드 이름이 다르면 `app/webtoon/policy_loader.py`만 고치면 됩니다.

## 파이썬에서 직접 호출

```python
from easytoon.webtoon.orchestrator import run_webtoon_pipeline
result = run_webtoon_pipeline(policy_json, api_key="...", visual_tone="청량한 낮", output_path="out.png")
```

## 오프라인 테스트 (AI 호출 없음)

```bash
python -m pytest tests/test_webtoon_offline.py -q
```

## 파일 구성

```
app/api_webtoon.py                       FastAPI 라우터
app/webtoon/config.py                    모델·경로 설정 (환경변수)
app/webtoon/resources/instruction_template.txt   지시문 원문 (수정 금지)
app/webtoon/prompt_builder.py            지시문 + JSON 출력 보강 + 정책 데이터 조립
app/webtoon/models.py                    대본 JSON 스키마 (pydantic v2)
app/webtoon/text_client.py               대본 생성 (OpenAI 호환 게이트웨이)
app/webtoon/image_client.py              이미지 생성 API 클라이언트 (폴링 포함)
app/webtoon/image_pipeline.py            레퍼런스 시트 → 컷 원화
app/webtoon/compositor.py                한글 합성 → 358px PNG
app/webtoon/orchestrator.py              전체 파이프라인
app/webtoon/policy_loader.py             기존 수집기 어댑터
tests/test_webtoon_offline.py            오프라인 테스트
```

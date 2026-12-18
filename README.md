# 청년이지툰 (파밍톤 13조)

청년 지원 공고를 모아 전처리하고, 화면과 웹툰으로 안내합니다.
이 브랜치에는 팀에서 만든 코드만 있습니다. 참고용 코드(돈다바짜 원본)는 `main` 브랜치에 있습니다.

## 폴더
| 경로 | 내용 |
|---|---|
| `easytoon_app/web/` | 데이터 기반 화면 (시연용) |
| `easytoon_app/pages/` | 피그마 화면 HTML과 `app.html` |
| `easytoon_app/pipeline/`, `prompt_assets.py` | 수집·전처리 |
| `easytoon_app/mwis/`, `optimize.py` | 중복 수급을 고려한 최적 조합 계산 |
| `easytoon_app/frontend/` | 중복 관계 그래프(Vite + React), 웹툰 원본 이미지 |
| `generate_project.py` | `youth_welfare_backend/`를 만들어 내는 생성 스크립트 |
| `youth_welfare_backend/` | 생성 결과물 (FastAPI, 공공 API 5종) |

## 실행
- 화면: `화면실행.bat` 또는 `python easytoon_app/web/server.py 8765` → http://127.0.0.1:8765
- 그래프: `cd easytoon_app/frontend` 후 `npm install`, 그다음 `easytoon_app/run_exclusion_frontend.bat`
- 백엔드: `youth_welfare_backend/README.md` 참고
- 생성 스크립트: `python generate_project.py` (Python 3.10 이상). **같은 이름의 폴더를 덮어씁니다.** 백엔드를 고쳤다면 생성 스크립트에도 반영하거나, 다시 실행하지 마세요.

## 키 설정
`.env.example`을 `.env`로 복사해 채웁니다. `easytoon_app/`와 `youth_welfare_backend/`는 변수 이름이 다릅니다.
키는 저장소에 올리지 말고 팀원끼리 따로 전달합니다.

`easytoon_app`의 외부 API 호출은 꺼져 있습니다(`easytoon_app/__init__.py`의 `API_ENABLED = False`). 켜면 호출 비용이 생길 수 있습니다.

## 이어서 할 일: 이미지 생성 AI 연동
- 이 브랜치에는 이미지를 생성하는 코드가 아직 없습니다. `web/`의 웹툰은 미리 만든 그림 파일입니다.
- 대회 제공 키로 이미지 생성이 되는지는 확인되지 않았습니다.
- 컷마다 인물이 달라지지 않게 하는 것, 그림에 글자를 넣지 않고 대사를 화면에서 겹치는 것을 권합니다.
- 입력으로 쓸 데이터: `easytoon_app/data/bokjiro/`, `easytoon_app/output/policies.json`

## 알려진 상태
- `youth_welfare_backend`는 실제 키로 실행해 확인하지 않았습니다.
- K-Startup·LH API는 `easytoon_app`에서 확인했을 때 활용신청 전이라 403이었습니다.

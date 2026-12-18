> 합치기 전 독립 프로젝트용으로 작성된 설명입니다. 지금은 `backend/easytoon/` 패키지로 들어가 있고, 서버는 `backend/`에서 `uvicorn main:app`으로 띄웁니다. 아래의 `app/` 경로는 `backend/easytoon/`으로, `app.` import는 `easytoon.`으로 읽으세요.

# 청년 복지 신청 준비 서비스 (해커톤 백엔드)

공공 API 5종에서 청년 지원 공고를 수집하고, 공고별 **지원자격 / 구비서류**를 정리한 뒤
서류마다 "동의로 생략 / 모의 자동발급 / 직접 업로드" 중 어떤 방식으로 준비할지 안내하는 FastAPI 백엔드입니다.

## 실행 방법
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # Windows: copy .env.example .env
# .env 에 인증키 입력

python main.py
```
- 서버: http://localhost:8000
- Swagger 문서: http://localhost:8000/docs
- Python 3.10 이상 필요

## 환경변수
| 이름 | 용도 |
|---|---|
| `GOV24_SERVICE_KEY` | 행정안전부 대한민국 공공서비스(혜택) 정보 |
| `WELFARE_LOCAL_SERVICE_KEY` | 한국사회보장정보원 지자체복지서비스 |
| `WELFARE_NATIONAL_SERVICE_KEY` | 한국사회보장정보원 중앙부처복지서비스 |
| `KSTARTUP_SERVICE_KEY` | 창업진흥원 K-Startup 조회서비스 |
| `LH_SERVICE_KEY` | 한국토지주택공사 분양임대공고문 조회 |
| `OPENAI_API_KEY` | (선택) 공고문 전처리용 LLM. 없으면 정규식 규칙 추출로 폴백 |

## API 엔드포인트
| 메서드 | 경로 | 설명 |
|---|---|---|
| GET | `/health` | 헬스체크 |
| POST | `/notices/{policy_id}/prepare` | 임의 공고 텍스트 → 전처리 → 서류 목록 (form: `notice_text`, `title`) |
| GET | `/notices/gov24/collect` | 행안부 공공서비스 수집 (구비서류 필드 직접 파싱, 핵심 데모 소스) |
| GET | `/notices/local/collect` | 지자체복지서비스 수집 |
| GET | `/notices/national/collect` | 중앙부처복지서비스(XML) 수집 |
| GET | `/notices/kstartup/collect` | K-Startup 모집공고 수집 |
| GET | `/notices/lh/collect` | LH 분양·임대 공고 수집 (서류는 공고문 PDF 확인 안내) |
| POST | `/documents/process` | 서류 1건 처리 (동의 / 모의발급 / 업로드) |
| POST | `/applications/check-ready` | 서류 처리 결과 배열로 신청 준비 완료 여부 확인 |

### 예시
```bash
# 텍스트 공고 전처리 (API 키 없이도 동작)
curl -X POST http://localhost:8000/notices/test1/prepare \
  -F "title=청년 월세 지원" \
  -F "notice_text=만 19세 이상 34세 이하 서울 거주 청년, 중위소득 150% 이하. 구비서류: 주민등록등본, 임대차계약서, 통장사본. 2026.12.31까지 접수"

# 서류 처리: 동의로 생략
curl -X POST http://localhost:8000/documents/process \
  -F user_id=demo -F doc_key=resident_register -F doc_name=주민등록등본 \
  -F method=EXEMPT_BY_CONSENT -F consent=true

# 서류 처리: 파일 업로드
curl -X POST http://localhost:8000/documents/process \
  -F user_id=demo -F doc_key=lease_contract -F doc_name=임대차계약서 \
  -F method=MANUAL_UPLOAD -F file=@./계약서.pdf

# 공공 API 수집
curl "http://localhost:8000/notices/gov24/collect?keyword=청년&per_page=5"
```

## 서류 처리 방식
| method | 의미 | 완료 상태 |
|---|---|---|
| `EXEMPT_BY_CONSENT` | 행정정보 공동이용 동의 시 제출 생략 | `EXEMPTED` |
| `MOCK_AUTO_ISSUE` | 동의 후 모의 자동발급 (데모용 더미 txt 생성) | `ISSUED` |
| `MANUAL_UPLOAD` | 사용자가 직접 발급 후 업로드 | `UPLOADED` |

동의/파일이 없으면 각각 `NEED_CONSENT` / `NEED_UPLOAD` 상태가 반환됩니다.

## 프로젝트 구조
```
app/
  api.py                # FastAPI 라우터
  models.py             # Pydantic 모델 / Enum
  document_catalog.py   # 서류 카탈로그 (별칭, 처리 방식)
  normalizer.py         # 서류명 정규화 + 서류 목록 생성
  preprocessor.py       # 공고 전처리 (LLM -> 규칙 폴백)
  gov24_documents.py    # 행안부 구비서류 필드 직접 파싱
  document_service.py   # 동의/모의발급/업로드 처리
  storage.py            # 로컬 파일 저장소 (./storage)
  fetchers/             # 공공 API 수집기 5종 + registry
main.py
```

## 주의
- 모의 자동발급 문서는 **해커톤 데모용 더미 데이터**이며 실제 공적 효력이 없습니다.
- 업로드 파일은 `./storage/{user_id}/` 에 저장됩니다. 실서비스에선 인증·암호화·보관 정책이 필요합니다.
- 지자체/중앙부처/K-Startup/LH API는 구비서류 전용 필드가 없어, 서류가 명시되지 않으면
  "접수처 문의 / 첨부서식 확인" 안내 항목으로 대체됩니다.

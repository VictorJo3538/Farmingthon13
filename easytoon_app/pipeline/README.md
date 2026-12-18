# pipeline/preprocess.py (1단계 전처리, 기본 호출 0회)
- `build_prompt(source, raw)` -> (시스템, 사용자). source: gov24|bokjiro_local|bokjiro_national, 사용자 4,000자 제한
- `fixed_fields(source, raw)` -> id/title/host_org/super_region/district/source_url (LLM보다 우선)
- `validate(data, fixed, overview)` -> PolicySchema 검증 dict. 선택 항목 오류는 그 항목만 버림
- `to_optimize_input(rec)` -> optimize() 입력. annual_salary면 소득 기준 null, tiers 최소 1개, "소득 확인 필요"
- `make_caller()` -> LLM 호출 함수. API_ENABLED=False면 RuntimeError (키는 LLM_API_KEY 환경변수)
- `run(items, caller, limit=5, out_path)` -> 보고 dict(calls/saved/skipped/failed/aborted). items=[(source, raw)]
- 저장: data/refresh/policies.json(id로 갱신), call_cache.json(같은 입력 재호출 방지)
- 보호: max_tokens 3000, max_retries 0, 항목당 2회, length 재시도 없음, API 오류 즉시 중단, 연속 3건 실패 중단
- 테스트: `python -m easytoon_app.pipeline.test_preprocess` (가짜 응답)

# pipeline/collect.py (2단계 수집, 기본 호출 0회)
- `collect_welfare(getter=get_xml, refresh, max_detail=20)` -> 보고 dict. 중앙부처+서울·충북 지자체(lifeArray=004) 목록 후 새 항목만 상세. 인증·제한 오류는 aborted로 즉시 중단
- `collect_gov24(fetcher=None)` -> fetch_youth_benefits 재사용, 새 항목만 저장
- `items_for_preprocess()` -> [(source, raw)]. preprocess.run()에 그대로 입력
- `load_store/save_store(name)`: data/refresh/raw_{gov24,local,national}.json (id로 저장)
- `get_xml(url, params)`: 호출 직전 API_ENABLED 확인. 테스트: `python -m easytoon_app.pipeline.test_collect`

# web/server.py (3단계 새로고침, 127.0.0.1 전용)
- `run_refresh(collect, caller, build)`: API_ENABLED가 True일 때만. collect -> preprocess(합계 최대 5건) -> build_data.build(). 실패하면 data.js 불변
- `make_server(port, refresh_fn)`, 실행: `python easytoon_app/web/server.py [포트]` (시작·열기·빌드는 호출 0회)
- 테스트: `python easytoon_app/web/tests/check_refresh.py`, `node easytoon_app/web/tests/check_refresh_js.js`

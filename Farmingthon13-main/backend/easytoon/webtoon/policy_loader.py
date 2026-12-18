"""기존 수집기(app/fetchers/*)를 재사용해 소스별 원본 정책 JSON을 가져오는 어댑터.
웹툰 파이프라인은 이 함수가 반환하는 dict 하나만 안다.
수집기 클래스·메서드 이름은 기존 백엔드에 맞춰 이곳만 고치면 된다."""

SUPPORTED_SOURCES = ("gov24", "welfare_local", "welfare_national")


class UnsupportedSourceError(ValueError):
    pass


def load_policy_detail(source: str, policy_id: str) -> dict:
    if source == "gov24":
        from easytoon.fetchers.gov24 import Gov24ServiceFetcher
        return Gov24ServiceFetcher().fetch_detail(policy_id)

    if source == "welfare_local":
        from easytoon.fetchers.welfare_local import LocalWelfareFetcher
        return LocalWelfareFetcher().fetch_detail_raw(policy_id)

    if source == "welfare_national":
        from easytoon.fetchers.welfare_national import NationalWelfareFetcher
        return NationalWelfareFetcher().fetch_detail(policy_id)

    if source == "kstartup":
        raise UnsupportedSourceError(
            "kstartup은 상세조회 API가 없습니다. 목록 item을 /webtoon/generate/from-raw로 보내세요."
        )
    if source == "lh_housing":
        raise UnsupportedSourceError(
            "lh_housing은 상세 API가 없습니다. 공고 JSON을 /webtoon/generate/from-raw로 보내세요."
        )
    raise UnsupportedSourceError(f"알 수 없는 소스: {source} (지원: {', '.join(SUPPORTED_SOURCES)})")

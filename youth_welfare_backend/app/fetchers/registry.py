from app.fetchers.gov24 import Gov24ServiceFetcher
from app.fetchers.welfare_local import LocalWelfareFetcher
from app.fetchers.welfare_national import NationalWelfareFetcher
from app.fetchers.kstartup import KStartupFetcher
from app.fetchers.lh_housing import LHHousingNoticeFetcher

FETCHER_REGISTRY = {
    "gov24": Gov24ServiceFetcher,
    "welfare_local": LocalWelfareFetcher,
    "welfare_national": NationalWelfareFetcher,
    "kstartup": KStartupFetcher,
    "lh_housing": LHHousingNoticeFetcher,
}


def get_fetcher(source: str):
    cls = FETCHER_REGISTRY.get(source)
    if cls is None:
        raise ValueError(f"알 수 없는 소스: {source}")
    return cls()

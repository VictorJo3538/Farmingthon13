from abc import ABC, abstractmethod
from pathlib import Path
import shutil


class Storage(ABC):
    @abstractmethod
    def save_bytes(self, user_id: str, doc_key: str, filename: str, data: bytes) -> str:
        ...

    @abstractmethod
    def save_file(self, user_id: str, doc_key: str, src_path: str) -> str:
        ...

    @abstractmethod
    def exists(self, user_id: str, doc_key: str) -> bool:
        ...


class LocalStorage(Storage):
    def __init__(self, base_dir: str = "./storage"):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _user_dir(self, user_id: str) -> Path:
        # 경로 조작(../) 방지: 파일명으로 쓸 수 없는 문자 제거
        safe_id = "".join(c for c in user_id if c.isalnum() or c in "-_") or "anonymous"
        d = self.base_dir / safe_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    def save_bytes(self, user_id: str, doc_key: str, filename: str, data: bytes) -> str:
        safe_name = Path(filename).name  # 디렉터리 부분 제거
        path = self._user_dir(user_id) / safe_name
        path.write_bytes(data)
        return str(path)

    def save_file(self, user_id: str, doc_key: str, src_path: str) -> str:
        src = Path(src_path)
        dst = self._user_dir(user_id) / f"{doc_key}_{src.name}"
        shutil.copy(src, dst)
        return str(dst)

    def exists(self, user_id: str, doc_key: str) -> bool:
        user_dir = self._user_dir(user_id)
        return any(p.stem.startswith(doc_key) for p in user_dir.glob("*"))


storage: Storage = LocalStorage()

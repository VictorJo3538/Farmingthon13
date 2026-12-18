"""로컬 서버: 정적 파일(GET)과 POST /api/refresh, /api/live 등만 처리한다. 127.0.0.1 전용, 표준 라이브러리만.

시작·페이지 열기·상태 조회·빌드는 외부를 호출하지 않는다. 외부 호출은 API_ENABLED가 True일 때
POST /api/refresh가 올 때, 그리고 POST /api/live(gov24 5건 수집 + LLM 전처리 + data/live.db 저장)가 올 때만 일어난다.
GET /api/live는 live.db에 있는 값만 돌려준다. 실행: python easytoon_app/web/server.py [포트]
"""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WEB = Path(__file__).resolve().parent
APP = WEB.parent
sys.path.insert(0, str(APP.parent))
sys.path.insert(0, str(WEB))

import build_data  # noqa: E402
import easytoon_app  # noqa: E402

MAX_NEW = 5
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css",
         ".svg": "image/svg+xml", ".webp": "image/webp", ".png": "image/png", ".ttf": "font/ttf",
         ".json": "application/json"}
_lock = threading.Lock()


def load_env():
    """키를 환경변수로: easytoon_app/.env 먼저, 없으면 dondabazza_ref/.env. 호출 직전에만 부른다."""
    for p in (APP / ".env", APP.parent / "dondabazza_ref" / ".env"):
        try:
            lines = p.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for ln in lines:
            if "=" in ln and not ln.lstrip().startswith("#"):
                k, v = ln.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


def real_collect(refresh_dir):
    from easytoon_app.pipeline import collect as c
    c.collect_gov24(refresh=refresh_dir)
    rep = c.collect_welfare(refresh=refresh_dir)
    if rep["aborted"]:
        raise RuntimeError("수집 중단: " + rep["aborted"])


def run_refresh(collect, caller, build, data_dir=build_data.DATA, enabled=None):
    """collect -> preprocess(합계 최대 5건) -> build. 실패하면 예외, data.js는 build가 끝나야만 바뀐다."""
    if enabled is None:
        enabled = easytoon_app.API_ENABLED
    if not enabled:
        raise PermissionError("API_ENABLED=False")
    from easytoon_app.pipeline import collect as c, preprocess as pp
    refresh = Path(data_dir) / "refresh"
    collect(refresh)
    out = refresh / "policies.json"
    try:
        done = {r["id"] for r in json.loads(out.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        done = set()
    new = [(s, r) for s, r in c.items_for_preprocess(refresh) if pp.fixed_fields(s, r)["id"] not in done]
    rep = pp.run(new, caller(), limit=MAX_NEW, out_path=out)
    if rep["aborted"] or (rep["failed"] and not rep["saved"]):
        raise RuntimeError("전처리 실패: " + str(rep["aborted"] or rep["failed"][0]))
    return {"saved": len(rep["saved"]), "calls": rep["calls"], "total": len(build())}


class Handler(BaseHTTPRequestHandler):
    refresh_fn = None  # () -> dict, make_server가 채운다
    port = 0

    def log_message(self, *a):
        pass

    def _send(self, code, body: bytes, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode())

    def _host_ok(self):
        return self.headers.get("Host", "") in (f"127.0.0.1:{self.port}", f"localhost:{self.port}")

    def do_GET(self):
        if not self._host_ok():
            return self._json(403, {"ok": False, "error": "허용되지 않은 주소"})
        path = self.path.split("?")[0]
        if path == "/api/status":
            return self._json(200, {"enabled": bool(easytoon_app.API_ENABLED)})
        if path == "/api/live":
            import live
            return self._json(200, {"failed": [], **live.read(livedb)})
        if path == "/api/exclusive":
            cfg = json.loads((WEB.parent / "data" / "combo.json").read_text(encoding="utf-8"))
            return self._json(200, cfg.get("exclusive", []))
        rel = "index.html" if path == "/" else path.lstrip("/")
        f = (WEB / rel).resolve()
        if WEB not in f.parents or not f.is_file() or f.name in ("server.py", "build_data.py", "combo.py", "live.py") or f.suffix not in TYPES:
            return self._json(404, {"ok": False})
        self._send(200, f.read_bytes(), TYPES[f.suffix])

    def do_POST(self):
        if self.path not in ("/api/refresh", "/api/combo", "/api/roadmap", "/api/live"):
            return self._json(404, {"ok": False})
        origin = self.headers.get("Origin", "")
        if not self._host_ok() or origin not in (f"http://127.0.0.1:{self.port}", f"http://localhost:{self.port}"):
            return self._json(403, {"ok": False, "error": "허용되지 않은 출처"})
        if self.path == "/api/combo":
            return self._combo()
        if self.path == "/api/roadmap":
            return self._combo("roadmap")
        if self.path == "/api/live":
            return self._live()
        if not easytoon_app.API_ENABLED:
            return self._json(403, {"ok": False, "error": "저장된 데이터를 사용 중입니다."})
        if not _lock.acquire(blocking=False):
            return self._json(409, {"ok": False, "error": "이미 새로고침 중입니다."})
        try:
            self._json(200, {"ok": True, **type(self).refresh_fn()})
        except Exception as e:  # 기존 data.js 유지. 인증키가 섞일 수 있어 종류와 짧은 메시지만 낸다.
            self._json(500, {"ok": False, "error": f"{type(e).__name__}: {str(e)[:80]}"})
        finally:
            _lock.release()

    def _live(self):
        if not easytoon_app.API_ENABLED:
            return self._json(403, {"ok": False, "error": "저장된 데이터를 사용 중입니다."})
        if not _lock.acquire(blocking=False):
            return self._json(409, {"ok": False, "error": "이미 새로고침 중입니다."})
        try:
            import live
            from easytoon_app.pipeline import preprocess as pp
            load_env()
            failed, _ = live.refresh(livedb, pp.make_caller(), log=lambda m: print(m, flush=True))
            res = live.read(livedb)
            if not res["items"]:
                return self._json(502, {"ok": False, "error": "5건 모두 받지 못했습니다."})
            self._json(200, {"ok": True, "failed": failed, **res})
        except Exception as e:  # 키가 섞일 수 있어 종류만 낸다
            self._json(502, {"ok": False, "error": f"{type(e).__name__}: 받아오지 못했습니다."})
        finally:
            _lock.release()

    def _combo(self, kind="combo"):
        try:
            n = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(min(n, 10000)) or b"{}")
            age = int(body["age"])
            inc = body.get("income")
            inc = None if inc in (None, "") else float(inc)
        except (ValueError, KeyError, TypeError):
            return self._json(400, {"ok": False, "error": "나이는 숫자여야 합니다."})
        import combo
        prof = {"age": age, "income": inc, "sido": body.get("sido"), "sigungu": body.get("sigungu")}
        if kind == "roadmap":
            return self._json(200, {"ok": True, "roadmap": combo.roadmap(prof)})
        self._json(200, {"ok": True, "groups": combo.compute(prof)})

    do_PUT = do_DELETE = do_PATCH = lambda self: self._json(405, {"ok": False})


def make_server(port, refresh_fn):
    h = type("H", (Handler,), {"refresh_fn": staticmethod(refresh_fn), "port": port})
    return ThreadingHTTPServer(("127.0.0.1", port), h)


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765

    def refresh():
        load_env()
        from easytoon_app.pipeline import preprocess as pp
        return run_refresh(real_collect, pp.make_caller, build_data.build)

    import livedb
    livedb.reset()  # 서버를 켤 때마다 비운다
    print(f"http://127.0.0.1:{port}  (API_ENABLED={easytoon_app.API_ENABLED})")
    make_server(port, refresh).serve_forever()


if __name__ == "__main__":
    main()

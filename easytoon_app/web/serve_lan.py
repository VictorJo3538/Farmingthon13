"""같은 네트워크(핫스팟)의 기기에서 web/ 화면을 볼 때만 쓰는 실행기. server.py는 그대로 둔다.

실행: python easytoon_app/web/serve_lan.py <이 컴퓨터 IP> [포트]
지정한 IP에만 열고, 새로고침(외부 API 호출)은 막는다.
"""
import sys
from http.server import ThreadingHTTPServer

import server


class Handler(server.Handler):
    host = ""

    def _host_ok(self):
        return self.headers.get("Host", "") == self.host

    def do_POST(self):
        if self.path not in ("/api/combo", "/api/roadmap"):
            return self._json(403, {"ok": False, "error": "저장된 데이터를 사용 중입니다."})
        if not self._host_ok() or self.headers.get("Origin", "") != "http://" + self.host:
            return self._json(403, {"ok": False, "error": "허용되지 않은 출처"})
        return self._combo("roadmap" if self.path == "/api/roadmap" else "combo")


def main():
    ip = sys.argv[1]
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8765
    Handler.host = f"{ip}:{port}"
    print(f"http://{Handler.host}")
    ThreadingHTTPServer((ip, port), Handler).serve_forever()


if __name__ == "__main__":
    main()

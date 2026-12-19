"""배포 사이트 외부 점검(vibecheck.web) 테스트. 로컬 HTTP 서버만 사용한다."""

import functools
import http.server
import tempfile
import threading
import unittest
from pathlib import Path

from vibecheck.web import check_site

from sample_apps import _w


class _Quiet(http.server.SimpleHTTPRequestHandler):
    extra_headers: dict = {}

    def end_headers(self):
        for k, v in self.extra_headers.items():
            self.send_header(k, v)
        super().end_headers()

    def log_message(self, *a):
        pass


def _serve(root: Path, headers: dict | None = None):
    handler = type("H", (_Quiet,), {"extra_headers": headers or {}})
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(handler, directory=str(root)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/"


class WebCheckTest(unittest.TestCase):
    def test_leaky_site(self):
        key = "sk-" + "proj-" + "Q9w8E7r6T5y4U3i2O1p0A9s8D7f6G5h4J3k2"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _w(root, "index.html", '<html><script src="/assets/app.js"></script></html>')
            _w(root, "assets/app.js", 'var a=1;const c={apiKey:"' + key + '"};fetch("/x")\n//# sourceMappingURL=app.js.map\n')
            _w(root, "assets/app.js.map", '{"version":3,"sources":["src/App.tsx"],"mappings":""}')
            _w(root, ".env", "OPENAI_API_KEY=" + key + "\nDATABASE_URL=postgres://x\n")
            _w(root, ".git/config", "[core]\n\trepositoryformatversion = 0\n")
            srv, url = _serve(root)
            try:
                findings, status = check_site(url)
            finally:
                srv.shutdown()
        ids = {f.rule_id for f in findings}
        self.assertIn("점검함", status)
        self.assertTrue({"web.no_https", "web.missing_security_headers", "web.env_exposed",
                         "web.git_exposed", "web.sourcemap_exposed", "secret.openai"} <= ids, ids)
        for f in findings:
            self.assertNotIn("Q9w8E7r6T5y4U3i2O1p0", f.snippet)
        env = next(f for f in findings if f.rule_id == "web.env_exposed")
        self.assertIn("OPENAI_API_KEY", env.snippet)

    def test_spa_fallback_and_good_headers_not_flagged(self):
        # 모든 경로에 index.html을 돌려주는 SPA 서버 흉내: .env 경로도 200이지만 HTML이다
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            html = '<html><script src="/assets/app.js"></script></html>'
            _w(root, "index.html", html)
            _w(root, ".env", html)
            _w(root, ".git/config", html)
            _w(root, "assets/app.js", "console.log('hi');\n")
            headers = {
                "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "strict-origin-when-cross-origin",
            }
            srv, url = _serve(root, headers)
            try:
                findings, _ = check_site(url)
            finally:
                srv.shutdown()
        # 로컬 서버라 http 경고만 남아야 한다
        self.assertEqual([f.rule_id for f in findings], ["web.no_https"])

    def test_unreachable(self):
        findings, status = check_site("http://127.0.0.1:9/")
        self.assertEqual(findings, [])
        self.assertIn("접속 실패", status)


if __name__ == "__main__":
    unittest.main()

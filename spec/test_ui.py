"""Private local protocol checks. Use loopback only and only the bundled fixtures."""

import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
TARGET = Path(os.environ.get("RECHECK_TARGET", ROOT))
SAMPLE = ROOT / "examples" / "store"


class UI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = tempfile.TemporaryDirectory(prefix="patchretake-check-")
        cls.proc = subprocess.Popen(
            [
                sys.executable,
                "-I",
                "-B",
                str(TARGET),
                "ui",
                "--no-open",
                "--reports",
                cls.out.name,
                "--workspace",
                str(SAMPLE),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        msg = cls.proc.stdout.readline()
        assert "http://127.0.0.1:" in msg, msg
        cls.url = urlsplit(msg.split()[-1])
        cls.origin = "http://" + cls.url.netloc

    @classmethod
    def tearDownClass(cls):
        try:
            assert cls.exchange("stop", {})[0] == 200
            assert cls.proc.wait(timeout=5) == 0
        finally:
            if cls.proc.poll() is None:
                cls.proc.kill()
                cls.proc.wait()
            cls.proc.stdout.close()
            cls.out.cleanup()

    @classmethod
    def exchange(cls, target, data=None, headers=None, root=False):
        c = http.client.HTTPConnection("127.0.0.1", cls.url.port, timeout=45)
        body = json.dumps(data).encode() if data is not None else None
        base = {"Origin": cls.origin, "Content-Type": "application/json"}
        base.update(headers or {})
        c.request(
            "POST" if data is not None else "GET",
            ("/" if root else cls.url.path) + target,
            body,
            base,
        )
        r = c.getresponse()
        try:
            return r.status, r.read().decode(), r.headers
        finally:
            c.close()

    def project(self, **overrides):
        d = dict(
            mode="check",
            before=str(SAMPLE / "before"),
            after=str(SAMPLE / "fixed"),
            trust=True,
            lang="en",
            module="checkout",
        )
        d.update(overrides)
        return self.exchange("run", d)

    def test_private_start(self):
        code, html, headers = self.exchange("")
        self.assertEqual(code, 200)
        self.assertIn("Run the example", html)
        self.assertIn("运行包邮示例", html)
        self.assertNotIn(str(ROOT), html)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(headers["X-Frame-Options"], "DENY")
        self.assertIn("connect-src 'self'", headers["Content-Security-Policy"])
        self.assertIsNone(headers["Access-Control-Allow-Origin"])

    def test_workspace_explicit(self):
        data = json.loads(self.exchange("settings")[1])
        self.assertEqual(
            set(data["folders"]),
            {str(p) for p in SAMPLE.iterdir() if p.is_dir() and not p.name.startswith(".")},
        )

    def test_no_token(self):
        self.assertEqual(self.exchange("settings", root=True)[0], 404)
        self.assertEqual(self.exchange("run", {"mode": "demo"}, root=True)[0], 403)

    def test_wrong_host(self):
        self.assertEqual(self.exchange("", headers={"Host": "unrelated.invalid"})[0], 404)

    def test_wrong_origin(self):
        for headers in [
            {"Origin": "https://unrelated.invalid"},
            {"Content-Type": "text/plain"},
            {"Origin": "null"},
            {"Sec-Fetch-Site": "cross-site"},
        ]:
            self.assertEqual(self.exchange("run", {"mode": "demo"}, headers)[0], 403)

    def test_oversize(self):
        self.assertEqual(self.exchange("run", {"x": "a" * 33000})[0], 413)

    def test_no_arbitrary_read(self):
        for route in [
            "report.json",
            "../README.md",
            "%2e%2e/guide.md",
            "run",
            "settings?path=/",
        ]:
            self.assertEqual(self.exchange(route)[0], 404)

    def test_untrusted(self):
        for trust in [False, 1, "on", None]:
            code, s, _ = self.project(trust=trust)
            self.assertEqual(code, 400)
            self.assertIn("trust", s)

    def test_invalid_paths(self):
        for opts in [
            {"before": str(SAMPLE / "fixed")},
            {"before": ".."},
            {"before": ""},
            {"runner": "other"},
            {"python": "/bin/zsh"},
            {"tests": "../tests"},
            {"tests": "unknown"},
            {"before": str(SAMPLE)},
            {"name": "x\ny"},
        ]:
            code, s, _ = self.project(**opts)
            self.assertEqual(code, 400)
            self.assertNotIn(str(ROOT), s)

    def test_invalid_demo(self):
        for payload in [
            {"mode": "demo", "case": "other"},
            {"lang": "de"},
            {"mode": "other"},
            ["run"],
        ]:
            self.assertEqual(self.exchange("run", payload)[0], 400)

    def test_demo_reports(self):
        code, res, _ = self.exchange("run", {"mode": "demo", "lang": "en"})
        self.assertEqual(code, 200)
        name = json.loads(res)["view"]
        self.assertRegex(name, r"^\d{8}-\d{6}-[a-f0-9]{8}\.html$")
        html = self.exchange(name)[1]
        self.assertIn("All green, but the original test still fails", html)
        self.assertIn("报告全绿，原题仍然失败", html)
        self.assertNotIn(str(ROOT), html)
        self.assertIn("New check", html)
        data = json.loads(self.exchange(name.replace(".html", ".json"))[1])
        self.assertFalse(re.search(r"[\u4e00-\u9fff]", json.dumps(data, ensure_ascii=False)))
        self.assertEqual(data["result"]["code"], "ORIGINAL_FAILS")
        self.assertEqual([v["counts"]["pass"] for v in data["cells"]], [4, 4, 5, 5])
        self.assertEqual(data["result"]["probes"][0]["after"]["actual"], 8)
        path = Path(json.loads(res)["folder"])
        self.assertNotIn('a class="back"', (path / "report.html").read_text())
        self.assertEqual(set(p.name for p in path.iterdir()), {"report.html", "report.json"})

    def test_real_form(self):
        code, res, _ = self.project(probe=str(SAMPLE / "order.json"), lang="zh")
        self.assertEqual(code, 200)
        data = json.loads(res)
        self.assertEqual(data["code"], "VERIFIED")
        self.assertIn('lang="zh"', self.exchange(data["view"])[1])
        self.assertEqual(
            json.loads((Path(data["folder"]) / "report.json").read_text())["result"]["probes"][
                0
            ]["after"]["actual"],
            0,
        )

    def test_filter_empty(self):
        self.assertEqual(
            json.loads(self.project(match="nothing-selected")[1])["code"], "INCONCLUSIVE"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

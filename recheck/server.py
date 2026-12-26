"""A loopback-only, single-job UI. Never expose this service to a network."""

import json
import secrets
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .cli import parser, run, save, verify
from .language import issue
from .session import MISSING, SavedVersion
from .view import asset

INVALID = "参数有误，请检查填写内容"


def choose(lang, side):
    if side not in ("before", "after", "project"):
        raise ValueError(INVALID)
    try:
        if sys.platform == "darwin":
            with tempfile.TemporaryDirectory(prefix="patchretake-picker-") as d:
                p = Path(d) / "picker.swift"
                p.write_text(asset("picker.swift"), encoding="utf8")
                result = subprocess.run(
                    ["/usr/bin/swift", str(p), lang, side],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    timeout=240,
                    check=True,
                )
        else:
            result = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    "-c",
                    "from tkinter import Tk,filedialog; import sys; w=Tk(); w.withdraw(); sys.stdout.buffer.write(filedialog.askdirectory(mustexist=True).encode('utf8')); w.destroy()",
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=240,
                check=True,
            )
        return result.stdout.decode("utf8")
    except (OSError, UnicodeError, subprocess.SubprocessError) as ex:
        raise ValueError("无法打开系统选择框，请粘贴完整路径") from ex


def request_options(data, dest, lang):
    mode = data.get("mode")
    if mode not in ("check", "demo"):
        raise ValueError(INVALID)

    def field(key, default=""):
        val = data.get(key, default)
        if not isinstance(val, str) or len(val) > 4096 or not all(c.isprintable() for c in val):
            raise ValueError(INVALID)
        if key in ("before", "after", "probe", "python") and val.strip():
            return val
        return val.strip()

    if mode == "demo":
        case = field("case", "moved")
        if case not in ("moved", "fixed", "weaker", "rule"):
            raise ValueError(INVALID)
        return parser().parse_args(["demo", "--case", case, "--out", str(dest), "--lang", lang])
    if data.get("trust") is not True:
        raise ValueError("请先确认你信任这两个项目")
    before, after = field("before"), field("after")
    if not before or not after:
        raise ValueError("请先选择两个项目文件夹")
    runner = field("runner", "unittest")
    if runner not in ("unittest", "pytest"):
        raise ValueError(INVALID)
    a = parser().parse_args(
        ["check", "a", "b", "--out", str(dest), "--lang", lang, "--runner", runner]
    )
    a.before, a.after = before, after
    a.name = field("name") or None
    a.require_import = field("module") or None
    a.match = field("match")
    a.tests = field("tests") or "tests"
    a.probe = field("probe") or None
    a.support = [x.strip() for x in field("support").split(",") if x.strip()]
    a.python = field("python") or sys.executable
    for p in (before, after, a.python, a.probe):
        if p and not Path(p).expanduser().is_absolute():
            raise ValueError("请选择绝对路径")
    if field("module") and not a.require_import.replace(".", "").isidentifier():
        raise ValueError(INVALID)
    if not Path(a.python).name.lower().startswith(("python", "pypy")):
        raise ValueError("请用项目外的 Python 解释器")
    return a


class Local(ThreadingHTTPServer):
    allow_reuse_address = False
    daemon_threads = False

    def __init__(self, opts):
        self.options = opts
        self.reports = Path(opts.reports).expanduser().resolve()
        self.folders = []
        if opts.workspace:
            root = Path(opts.workspace).expanduser()
            if root.is_symlink() or not root.is_dir():
                raise ValueError("请提供两个项目根目录，不使用符号链接")
            self.folders = sorted(
                str(p)
                for p in root.resolve().iterdir()
                if not p.name.startswith(".") and not p.is_symlink() and p.is_dir()
            )[:200]
        self.busy = threading.Lock()
        self.saved = None
        self.issued = {}
        self.access = time.monotonic()
        self.key = "/" + secrets.token_urlsafe(24) + "/"
        super().__init__(("127.0.0.1", 0), Handler)
        self.host = "127.0.0.1:" + str(self.server_port)
        self.origin = "http://" + self.host
        self.url = self.origin + self.key
        self.timeout = 0.5
        self.done = False

    def discard(self):
        if self.saved is not None:
            self.saved.close()
            self.saved = None

    def expire(self):
        if self.saved is not None and (
            self.saved.used or time.monotonic() >= self.saved.deadline
        ):
            self.discard()

    def server_close(self):
        super().server_close()
        self.discard()

    def serve_local(self):
        while not self.done:
            self.handle_request()
            if self.busy.acquire(blocking=False):
                try:
                    self.expire()
                finally:
                    self.busy.release()
            if self.busy.locked():
                self.access = time.monotonic()
            elif time.monotonic() - self.access > 1800:
                break

    def get_request(self):
        conn, addr = super().get_request()
        conn.settimeout(10)
        return conn, addr


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, value, status=200, mime="application/json"):
        body = (
            json.dumps(value, ensure_ascii=True).encode()
            if mime == "application/json"
            else value
        )
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'",
        )
        self.end_headers()
        try:
            self.wfile.write(body)
        except (ConnectionError, OSError):
            pass

    def safe(self):
        return self.headers.get_all("Host") == [self.server.host] and self.path.startswith(
            self.server.key
        )

    def do_GET(self):
        s = self.server
        if not self.safe():
            return self.send({}, 404)
        addr = self.path[len(s.key) :]
        s.access = time.monotonic()
        if not addr:
            return self.send(
                asset("start.html").replace("%%LANG%%", s.options.lang).encode(),
                mime="text/html",
            )
        if addr == "settings":
            return self.send(
                {
                    "folders": s.folders,
                    "reports": str(s.reports),
                    "python": sys.executable,
                    "version": sys.version.split()[0],
                }
            )
        if addr in s.issued:
            path = s.issued[addr]
            try:
                if path.is_symlink() or path.parent.is_symlink():
                    return self.send({}, 404)
                body = path.read_bytes()
            except OSError:
                return self.send({}, 404)
            if addr.endswith(".html"):
                back = '<a href="./" class="back"><b class="zh">← 再验一次</b><b class="en">← New check</b></a>'
                body = body.replace(
                    b'<div class="actions">', b'<div class="actions">' + back.encode(), 1
                )
                return self.send(body, mime="text/html")
            return self.send(body, mime="text/plain")
        self.send({}, 404)

    def do_POST(self):
        s = self.server
        if not (
            self.safe()
            and self.headers.get_all("Origin") == [s.origin]
            and self.headers.get_content_type() == "application/json"
            and self.headers.get("Sec-Fetch-Site", "same-origin") == "same-origin"
            and len(self.headers.get_all("Content-Length") or []) == 1
            and "Transfer-Encoding" not in self.headers
        ):
            return self.send({}, 403)
        cmd = self.path[len(s.key) :]
        if cmd not in ("run", "pick", "stop", "capture", "discard", "review"):
            return self.send({}, 404)
        lang = s.options.lang
        acquired = False
        try:
            n = int(self.headers["Content-Length"])
            if n < 2 or n > 32768:
                return self.send({}, 413)
            data = json.loads(self.rfile.read(n).decode("utf8"))
            if not isinstance(data, dict) or data.get("lang", lang) not in ("zh", "en"):
                raise ValueError(INVALID)
            lang = data.get("lang", lang)
            acquired = s.busy.acquire(blocking=False)
            if not acquired:
                return self.send({"error": issue("请等待本次复测结束", lang)}, 409)
            s.access = time.monotonic()
            s.expire()
            if s.done:
                return self.send({}, 410)
            if cmd == "stop":
                s.discard()
                self.send({"done": True})
                s.done = True
                return
            if cmd == "pick":
                return self.send({"path": choose(lang, data.get("side"))})
            identifier = time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(4)
            folder = s.reports / identifier
            if cmd == "capture":
                if s.saved is not None:
                    raise ValueError("已有起点，请在原页面验收或取消")
                sample = data.get("sample", False)
                if not isinstance(sample, bool):
                    raise ValueError(INVALID)
                if sample:
                    src = str(folder)
                    if set(data) - {"sample", "lang"}:
                        raise ValueError(INVALID)
                    inputs = {}
                else:
                    src = data.get("project")
                    if not src:
                        raise ValueError("请先选择一个项目文件夹")
                    inputs = data
                # Parsing the same test settings must never launch a worker.
                options = request_options(
                    dict(inputs, mode="check", before=src, after=src, trust=True), folder, lang
                )
                s.saved = SavedVersion(options, sample)
                return self.send(s.saved.info())
            if cmd in ("discard", "review"):
                if s.saved is None:
                    raise ValueError(MISSING)
                s.saved.valid(data.get("ticket"))
                if cmd == "discard":
                    s.discard()
                    return self.send({"discarded": True})
                result = s.saved.review(data, folder, lang, verify, save)
                if result is None:
                    return self.send({"unchanged": True})
                s.discard()
            else:
                a = request_options(data, folder, lang)
                result = run(a)
            for ext in (".html", ".json"):
                s.issued[identifier + ext] = folder / ("report" + ext)
            return self.send(
                {
                    "view": identifier + ".html",
                    "code": result["result"]["code"],
                    "folder": str(folder),
                }
            )
        except (OSError, RuntimeError, OverflowError, TypeError, ValueError) as ex:
            keep = False
            if acquired:
                s.expire()
                keep = bool(
                    s.saved and isinstance(data, dict) and data.get("ticket") == s.saved.ticket
                )
            return self.send({"error": issue(ex, lang), "keep": keep}, 400)
        finally:
            if acquired:
                s.access = time.monotonic()
                s.busy.release()


def launch(opts):
    with Local(opts) as s:
        print("PatchRetake  ·  " + s.url, flush=True)
        print(
            (
                "关闭服务请按 Ctrl+C。空闲 30 分钟自动停止。"
                if opts.lang == "zh"
                else "Ctrl+C to quit. Stops after 30 idle minutes."
            ),
            flush=True,
        )
        if not opts.no_open:
            webbrowser.open_new_tab(s.url)
        try:
            s.serve_local()
        except KeyboardInterrupt:
            pass
    return 0

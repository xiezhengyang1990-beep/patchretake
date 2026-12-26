"""One saved starting point per loopback server. The caller serializes all actions."""

import datetime as dt
import os
import secrets
import tempfile
import time
from pathlib import Path

from .engine import child, read_probes, relative, snapshot
from .example import LABELS, build

LIFETIME = 30 * 60
MISSING = "未找到本轮起点，请重新保存或选择两个文件夹"
INVALID = "参数有误，请检查填写内容"
UNSTABLE = "复制期间文件有变化，请等写入结束后重试"
REPLACED = "所选目录已被替换，请重新保存起点"
BAD_BASE = "起点副本发生变化，本轮已停止"
MISSING_TESTS = "项目缺少测试目录，请检查测试设置"
UNTRUSTED = "请先确认信任本轮代码与测试环境"


def identity(path):
    if path.is_symlink() or not path.is_dir() or path.resolve() != path:
        raise ValueError(REPLACED)
    info = path.stat()
    return info.st_dev, info.st_ino


def stable(source, dest):
    initial = identity(source)
    first = snapshot(source, dest)
    with tempfile.TemporaryDirectory(prefix="check-", dir=dest.parent) as other:
        second = snapshot(source, Path(other) / "repeat")
    if initial != identity(source) or first["digest"] != second["digest"]:
        raise ValueError(UNSTABLE)
    return first


class SavedVersion:
    """Temporary local data. Never take a project path from a review request."""

    def __init__(self, options, sample=False):
        self.args = options
        self.sample = sample
        self.ticket = secrets.token_urlsafe(24)
        self.temp = None
        self.used = False
        src = Path(options.before).expanduser()
        if not sample:
            if not src.is_absolute() or src.is_symlink() or not src.is_dir():
                raise ValueError("请提供两个项目根目录，不使用符号链接")
            src = src.resolve()
            if src in (Path.home().resolve(), Path(src.anchor)) or child(
                Path(tempfile.gettempdir()).resolve(), src
            ):
                raise ValueError("请只选择项目文件夹，不要选择主目录、磁盘或临时目录根路径")
            if child(Path(options.out).expanduser().resolve(), src):
                raise ValueError("报告目录需放在两个项目之外")
        self.temp = tempfile.TemporaryDirectory(prefix="patchretake-turn-")
        try:
            work = Path(self.temp.name).resolve()
            self.work = work
            if sample:
                build(work)
                src = work / "before"
                options.require_import = "checkout"
                options.probe = str(work / "order.json")
            self.source = src
            self.source_id = identity(src)
            self.testdir = relative(options.tests)
            if not (src / self.testdir).is_dir():
                raise ValueError(MISSING_TESTS)
            for path in options.support:
                relative(path)
            python = Path(options.python).expanduser().absolute()
            if not python.is_file() or not os.access(python, os.X_OK):
                raise ValueError("Python 解释器不可执行")
            if child(python, src) or child(python.resolve(), src):
                raise ValueError("请选择项目目录外的独立解释器或虚拟环境")
            self.python_id = self.interpreter_stamp(python)
            self.interpreter = python
            self.probe = None
            if options.probe:
                original = Path(options.probe).expanduser()
                read_probes(original)
                self.probe = original.read_bytes()
                frozen = work / "independent.json"
                frozen.write_bytes(self.probe)
                read_probes(frozen)
                options.probe = str(frozen)
            self.base = work / "snapshot"
            self.meta = stable(src, self.base)
            if not (self.base / self.testdir).is_dir():
                raise ValueError(MISSING_TESTS)
            self.start = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
            self.deadline = time.monotonic() + LIFETIME
        except BaseException:
            self.close()
            raise

    @staticmethod
    def interpreter_stamp(p):
        info = p.stat()
        return p.resolve(), info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns

    def close(self):
        self.used = True
        if self.temp is not None:
            self.temp.cleanup()
            self.temp = None

    def valid(self, ticket):
        if self.used or time.monotonic() >= self.deadline:
            self.close()
            raise ValueError(MISSING)
        if (
            not isinstance(ticket, str)
            or not ticket.isascii()
            or not secrets.compare_digest(ticket, self.ticket)
        ):
            raise ValueError(MISSING)

    def info(self):
        return dict(
            ticket=self.ticket,
            saved=self.start,
            seconds=LIFETIME,
            files=len(self.meta["files"]),
            ignored=self.meta["ignored"],
            digest=self.meta["digest"][:12],
            runner=self.args.runner,
            tests=self.testdir,
            sample=self.sample,
            project=self.source.name if not self.sample else "checkout",
        )

    def check_inputs(self):
        if identity(self.source) != self.source_id:
            raise ValueError(REPLACED)
        if self.interpreter_stamp(self.interpreter) != self.python_id:
            raise ValueError("Python 环境已变化，请重新保存起点")
        if self.probe is not None:
            p = Path(self.args.probe)
            if p.is_symlink() or p.read_bytes() != self.probe:
                raise ValueError(BAD_BASE)

    def apply_sample(self, variant):
        """Only the temporary, generated exercise can receive a simulated edit."""
        if (
            not self.sample
            or variant not in tuple(LABELS)
            or self.source != self.work / "before"
        ):
            raise ValueError(INVALID)
        if variant == "rule":
            self.probe = (self.work / "rule.json").read_bytes()
            Path(self.args.probe).write_bytes(self.probe)
        for item in ("checkout.py", "tests/test_shipping.py"):
            path = self.source / item
            if path.resolve() != path or not path.is_file():
                raise ValueError(BAD_BASE)
            data = (self.work / variant / item).read_bytes()
            fresh = self.work / "sample.next"
            with fresh.open("xb") as f:
                f.write(data)
            os.replace(fresh, path)

    def review(self, data, dest, lang, verify, save):
        self.valid(data.get("ticket"))
        if data.get("trust") is not True:
            raise ValueError(UNTRUSTED)
        if set(data) - {"ticket", "lang", "trust", "variant", "background"}:
            raise ValueError(INVALID)
        if data.get("background", False) is not False:
            raise ValueError(UNSTABLE)
        if bool(self.sample) != ("variant" in data):
            raise ValueError(INVALID)
        if self.sample and data.get("variant") not in tuple(LABELS):
            raise ValueError(INVALID)
        consume = True
        try:
            self.check_inputs()
            if self.sample:
                self.apply_sample(data["variant"])
            if not (self.source / self.testdir).is_dir():
                raise ValueError(MISSING_TESTS)
            with tempfile.TemporaryDirectory(prefix="compare-", dir=self.work) as tmp:
                tmp = Path(tmp)
                base_copy = tmp / "base"
                current = tmp / "current"
                if snapshot(self.base, base_copy)["digest"] != self.meta["digest"]:
                    raise ValueError(BAD_BASE)
                updated = stable(self.source, current)
                if (
                    not (base_copy / self.testdir).is_dir()
                    or not (current / self.testdir).is_dir()
                ):
                    raise ValueError(MISSING_TESTS)
                if updated["digest"] == self.meta["digest"]:
                    consume = False
                    return None
                if time.monotonic() >= self.deadline:
                    raise ValueError(MISSING)
                if child(Path(dest).resolve(), self.source):
                    raise ValueError("报告目录需放在两个项目之外")
                a = self.args
                a.before, a.after, a.out, a.lang = base_copy, current, dest, lang
                a.expected = (self.meta["digest"], updated["digest"])
                self.check_inputs()
                result = verify(a)
                if self.sample:
                    result["demo"] = data["variant"]
                    result["name"] = LABELS[data["variant"]]
                self.check_inputs()
                last = snapshot(self.source, tmp / "post")
                if last["digest"] != updated["digest"]:
                    raise ValueError("复测时项目又有改动，未签发报告，请重新保存起点")
                result["single_folder"] = dict(
                    saved=self.start,
                    origin="exercise" if self.sample else "local",
                    files_before=len(self.meta["files"]),
                    files_after=len(updated["files"]),
                )
                for cell, meta in zip(result["sources"], [self.meta, updated]):
                    cell["ignored"] = meta["ignored"]
                save(result, dest, lang)
                return result
        finally:
            if consume:
                self.close()

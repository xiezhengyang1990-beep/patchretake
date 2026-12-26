"""Construct disjoint snapshots; launch a new interpreter per experiment."""

import configparser
import hashlib
import json
import os
import pkgutil
import shutil
import signal
import stat
import subprocess
import tempfile
from pathlib import Path

OMIT = {
    ".git",
    ".hg",
    ".svn",
    ".tox",
    ".nox",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "__pycache__",
    "build",
    "dist",
    ".mypy_cache",
    ".ruff_cache",
    ".pytest_cache",
    ".idea",
    ".vscode",
    "htmlcov",
    ".cache",
    ".eggs",
    "site-packages",
    ".aws",
    ".ssh",
    ".gnupg",
    ".direnv",
    "__pypackages__",
}
MASKS = (
    ".env",
    ".coverage",
    ".netrc",
    ".npmrc",
    ".pypirc",
    "id_rsa",
    "id_ed25519",
    "credentials.",
    "secrets.",
)
MAX_TOTAL = 150 * 1024 * 1024
MAX_SIZE = 20 * 1024 * 1024
MAX_N = 16000


def compact(v):
    return json.dumps(
        v, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    )


def relative(raw):
    p = Path(raw)
    if (
        p.is_absolute()
        or p.drive
        or not p.parts
        or ".." in p.parts
        or p.parts[0].startswith("-")
    ):
        raise ValueError("测试路径必须是项目内的相对路径")
    return p.as_posix()


def child(path, root):
    return root == path or root in path.parents


def snapshot(root, dest):
    total = 0
    fingerprint = hashlib.sha256()
    files = {}
    ignored = 0

    def error(exc):
        raise ValueError("项目中有不可读取的目录") from exc

    dest.mkdir()
    for base, dirs, names in os.walk(root, topdown=True, followlinks=False, onerror=error):
        for d in sorted(dirs):
            p = Path(base, d)
            if (
                d in OMIT
                or d.lower().startswith(MASKS)
                or d.endswith(".egg-info")
                or (not p.is_symlink() and (p / "pyvenv.cfg").is_file())
            ):
                dirs.remove(d)
                ignored += 1
                continue
            if p.is_symlink():
                raise ValueError("项目含符号链接目录，请提供普通文件副本")
            (dest / p.relative_to(root)).mkdir()
        dirs.sort()
        for name in sorted(names):
            p = Path(base, name)
            if (
                name in OMIT
                or name.lower().startswith(MASKS)
                or name.lower().endswith(
                    (
                        ".key",
                        ".pem",
                        ".pfx",
                        ".p12",
                        ".pyc",
                        ".pyo",
                        ".so",
                        ".dylib",
                        ".pyd",
                        ".dll",
                    )
                )
            ):
                ignored += 1
                continue
            if p.is_symlink() or not stat.S_ISREG(p.lstat().st_mode):
                raise ValueError("项目含链接或特殊文件，请改用普通文件副本")
            rel = p.relative_to(root).as_posix()
            if len(files) >= MAX_N or p.stat().st_size > MAX_SIZE:
                raise ValueError("超过快照限制，最多 16,000 个文件，单个 20 MiB")
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
            with os.fdopen(os.open(p, flags), "rb") as stream:
                st = os.fstat(stream.fileno())
                if not stat.S_ISREG(st.st_mode):
                    raise ValueError("项目含特殊文件")
                b = stream.read(MAX_SIZE + 1)
            total += len(b)
            if len(b) > MAX_SIZE or total > MAX_TOTAL:
                raise ValueError("快照太大，请缩小项目副本")
            key = hashlib.sha256(b).hexdigest()
            target = dest / rel
            with target.open("xb") as f:
                f.write(b)
            if st.st_mode & 0o111:
                target.chmod(0o700)
            files[rel] = key
            fingerprint.update(compact([rel, key]).encode())
    if not any(n.endswith(".py") for n in files):
        raise ValueError("项目副本中未找到 Python 文件")
    return {
        "digest": fingerprint.hexdigest(),
        "files": files,
        "ignored": ignored,
        "bytes": total,
    }


def overlay(code, tests, paths, dst):
    shutil.copytree(code, dst)
    if code == tests:
        return
    for p in paths:
        old, new = dst / p, tests / p
        if old.is_dir():
            shutil.rmtree(old)
        elif old.exists():
            old.unlink()
        if new.is_dir():
            shutil.copytree(new, old)
        elif new.is_file():
            old.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(new, old)


def stop(proc):
    if os.name == "posix":
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    elif proc.poll() is None:
        proc.kill()
    proc.wait()


def execute(work, interpreter, src, tests, spec, limit):
    with tempfile.TemporaryDirectory(prefix="cell-", dir=work) as run:
        cell = Path(run)
        project = cell / "project"
        overlay(src, tests, spec["suite"], project)
        home = cell / "home"
        home.mkdir()
        result = cell / "result.json"
        env = {
            "HOME": str(home),
            "USERPROFILE": str(home),
            "TMPDIR": str(home),
            "TEMP": str(home),
            "TMP": str(home),
            "PATH": str(Path(interpreter).absolute().parent) + os.pathsep + os.defpath,
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
            "PYTEST_ADDOPTS": "",
            "TZ": "UTC",
            "NO_COLOR": "1",
            "LANG": "en_US.UTF-8",
            "XDG_CACHE_HOME": str(home / "cache"),
        }
        for k in ("SYSTEMROOT", "WINDIR", "COMSPEC"):
            if k in os.environ:
                env[k] = os.environ[k]
        cmd = [
            interpreter,
            "-I",
            "-B",
            "-X",
            "utf8",
            str(work / "worker.py"),
            str(result),
        ]
        proc = subprocess.Popen(
            cmd,
            cwd=project,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=os.name == "posix",
            shell=False,
        )
        try:
            proc.communicate((compact(spec) + "\n").encode(), timeout=limit)
        except subprocess.TimeoutExpired:
            return {"problem": "timeout", "rows": {}}
        finally:
            stop(proc)
        if (
            proc.returncode != 0
            or not result.is_file()
            or result.is_symlink()
            or result.stat().st_size > 12 * 1024 * 1024
        ):
            return {"problem": "no_report", "rows": {}}
        try:
            data = json.loads(result.read_text(encoding="utf8"))
        except (ValueError, UnicodeError):
            return {"problem": "no_report", "rows": {}}
        if not isinstance(data, dict):
            return {"problem": "no_report", "rows": {}}
        if data.get("problem"):
            return data
        if "probe" in spec:
            if not isinstance(data.get("probes"), list) or len(data["probes"]) != len(
                spec["probe"]
            ):
                return {"problem": "no_report", "rows": {}}
        else:
            rows = data.get("rows")
            if (
                not rows
                or not isinstance(rows, dict)
                or data.get("selected") != len(rows)
                or any(
                    not isinstance(v, list)
                    or len(v) != 2
                    or v[0] not in ("pass", "fail", "error", "skip")
                    for v in rows.values()
                )
            ):
                return {"problem": "no_report", "rows": {}}
        return data


def run_repeated(count, func, *params):
    first = func(*params)
    done = 1
    if not first.get("problem"):
        for _ in range(count - 1):
            other = func(*params)
            done += 1
            if other != first:
                first["problem"] = "unstable"
                break
    first["runs"] = done
    return first


def read_probes(path):
    if path is None:
        return []
    p = Path(path)
    if not p.is_file() or p.is_symlink() or p.stat().st_size > 65536:
        raise ValueError("复现样例文件需为 64 KiB 以内的普通 JSON")
    data = json.loads(p.read_text(encoding="utf8"))
    if not isinstance(data, list) or not (1 <= len(data) <= 12):
        raise ValueError("请提供含 1 至 12 条复现样例的数组")
    for c in data:
        if (
            not isinstance(c, dict)
            or set(c) - {"label", "module", "function", "args", "kwargs", "expected", "view"}
            or not isinstance(c.get("label"), str)
            or not c["label"].strip()
            or not isinstance(c.get("module"), str)
            or not all(s.isidentifier() for s in c["module"].split("."))
            or not isinstance(c.get("function"), str)
            or not c["function"].isidentifier()
            or not isinstance(c.get("args", []), list)
            or not isinstance(c.get("kwargs", {}), dict)
            or "expected" not in c
            or c.get("view", "value") not in ("value", "list", "len", "reverse_list")
        ):
            raise ValueError("复现样例格式错误，请参照 examples")
        compact(c)
    return data


def test_settings_changed(name, states):
    """Only compare pytest settings in mixed-purpose configuration files."""

    def settings(p):
        if not p.exists():
            return None
        if name in ("setup.cfg", "tox.ini"):
            cfg = configparser.RawConfigParser(interpolation=None)
            cfg.read_string(p.read_text(encoding="utf8"))
            return {
                k: dict(cfg[k]) for k in ["tool:pytest", "pytest"] if cfg.has_section(k)
            } or None
        if name == "pyproject.toml":
            import tomllib

            return tomllib.loads(p.read_text(encoding="utf8")).get("tool", {}).get("pytest")
        return p.read_bytes()

    try:
        return settings(states[0] / name) != settings(states[1] / name)
    except (ImportError, AttributeError, ValueError, OSError, configparser.Error):
        return True


def experiment(a):
    paths = [relative(a.tests)] + [relative(p) for p in a.support]
    for i, x in enumerate(paths):
        for y in paths[i + 1 :]:
            if child(Path(x), Path(y)) or child(Path(y), Path(x)):
                raise ValueError("测试与辅助路径不能重复或重叠")
    orig = [Path(a.before).expanduser(), Path(a.after).expanduser()]
    if any(p.is_symlink() or not p.is_dir() for p in orig):
        raise ValueError("请提供两个项目根目录，不使用符号链接")
    src = [p.resolve() for p in orig]
    if child(src[0], src[1]) or child(src[1], src[0]):
        raise ValueError("新旧项目不可相同或相互嵌套")
    dest = Path(a.out).expanduser().resolve()
    if any(child(dest, p) for p in src):
        raise ValueError("报告目录需放在两个项目之外")
    if dest.exists() or Path(a.out).expanduser().is_symlink():
        raise ValueError("输出目录必须是新路径，请保留历史报告")
    cases = read_probes(a.probe)
    interp = str(Path(a.python).expanduser().absolute())
    if not os.path.isfile(interp) or not os.access(interp, os.X_OK):
        raise ValueError("Python 解释器不可执行")
    if any(child(Path(interp), p) for p in src):
        raise ValueError("请选择项目目录外的独立解释器或虚拟环境")
    if any(child(Path(tempfile.gettempdir()).resolve(), p) for p in src):
        raise ValueError("临时目录不可位于项目内")
    with tempfile.TemporaryDirectory(prefix="recheck-") as tmp:
        work = Path(tmp)
        (work / "worker.py").write_bytes(pkgutil.get_data("recheck", "worker.py"))
        states = [work / "old", work / "new"]
        meta = [snapshot(p, d) for p, d in zip(src, states)]
        expected = getattr(a, "expected", None)
        if expected and tuple(v["digest"] for v in meta) != expected:
            raise ValueError("起点副本发生变化，本轮已停止")
        for s in states:
            if not (s / paths[0]).is_dir():
                raise ValueError("两个项目均须包含指定测试目录")
        if not all(any((s / p).exists() for s in states) for p in paths):
            raise ValueError("指定的辅助路径不存在")
        cfg = {
            "runner": a.runner,
            "testdir": paths[0],
            "match": a.match,
            "pattern": a.pattern,
            "require": a.require_import,
            "suite": paths,
        }
        files1, files2 = [i.pop("files") for i in meta]
        changed = sorted(
            p for p in files1.keys() | files2.keys() if files1.get(p) != files2.get(p)
        )
        guards = (
            [
                "conftest.py",
                "pytest.ini",
                ".pytest.ini",
                "pyproject.toml",
                "tox.ini",
                "setup.cfg",
                "pytest.toml",
                ".pytest.toml",
            ]
            if a.runner == "pytest"
            else []
        )
        drift = [
            p
            for p in guards
            if p in changed and p not in paths and test_settings_changed(p, states)
        ]
        cells = []
        for code, test in [(0, 0), (1, 0), (0, 1), (1, 1)]:
            part = run_repeated(
                a.repeat,
                execute,
                work,
                interp,
                states[code],
                states[test],
                cfg,
                a.timeout,
            )
            cells.append(part)
        extra = []
        if cases:
            extra = [
                run_repeated(
                    a.repeat,
                    execute,
                    work,
                    interp,
                    s,
                    s,
                    dict(cfg, probe=cases),
                    a.timeout,
                )
                for s in states
            ]
        return {
            "sources": meta,
            "runner": a.runner,
            "match": a.match,
            "pattern": a.pattern,
            "tests": paths,
            "repeat": a.repeat,
            "timeout_seconds": a.timeout,
            "require_import": a.require_import,
            "changed_files": len(changed),
            "changed_test_files": sum(
                any(child(Path(p), Path(t)) for t in paths) for p in changed
            ),
            "config_drift": drift,
            "cells": cells,
            "cases": cases,
            "probes": extra,
        }

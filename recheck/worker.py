"""Isolated interpreter entry point. Only receives disposable copies."""

import importlib
import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path.cwd()
spec = json.loads(sys.stdin.readline())
# Libraries used by the tool are loaded before the target is on the module path.
TARGET = [str(ROOT / "src"), str(ROOT)]


def activate():
    sys.path[:0] = [p for p in TARGET if os.path.isdir(p)]


def local(path):
    try:
        p = Path(path).resolve().relative_to(ROOT)
        return bool(
            p.parts
            and p.parts[0] not in {".pytest_cache", "__pycache__"}
            and not any(p == Path(r) or Path(r) in p.parents for r in spec["suite"])
        )
    except (OSError, ValueError, TypeError):
        return False


def origin_check():
    mod = spec.get("require")
    if mod and not local(getattr(sys.modules.get(mod), "__file__", None)):
        return "module_origin"
    return None


def one_probe(case):
    mod = importlib.import_module(case["module"])
    if not local(getattr(mod, "__file__", None)):
        raise ValueError("origin")
    f = getattr(mod, case["function"])
    if not callable(f):
        raise TypeError("callable")
    try:
        v = f(*case.get("args", []), **case.get("kwargs", {}))
        op = case.get("view", "value")
        if op == "list":
            v = list(v)
        elif op == "reverse_list":
            v = list(reversed(v))
        elif op == "len":
            v = len(v)
    except Exception as ex:
        return {"status": "exception", "error": type(ex).__name__}
    raw = json.dumps(v, ensure_ascii=True, sort_keys=True, allow_nan=False)
    if len(raw) > 4096:
        raise ValueError("large")
    target = json.dumps(case["expected"], ensure_ascii=True, sort_keys=True, allow_nan=False)
    return {"status": "ok" if raw == target else "mismatch", "actual": json.loads(raw)}


class Results:
    def __init__(self):
        self.items = {}
        self.problem = None
        self.selected = []

    def set(self, key, state, why=""):
        if key in self.items:
            self.problem = "duplicate"
        self.items[key] = [state, why]

    def result(self):
        if not self.items:
            self.problem = self.problem or "empty"
        if sorted(self.selected) != sorted(self.items):
            self.problem = self.problem or "partial"
        return {
            "rows": self.items,
            "problem": self.problem or origin_check(),
            "selected": len(self.selected),
        }


def error_kind(err, assertion=False):
    exc, _, tb = err
    why = exc.__name__
    if issubclass(
        exc,
        (
            ImportError,
            SyntaxError,
            AttributeError,
            NameError,
            FileNotFoundError,
            PermissionError,
            TimeoutError,
            MemoryError,
        ),
    ):
        return "error", why
    if assertion or issubclass(exc, AssertionError):
        return "fail", why
    while tb and tb.tb_next:
        tb = tb.tb_next
    if tb and local(tb.tb_frame.f_code.co_filename):
        return "fail", why
    return "error", why


def walk(s):
    for t in s:
        if isinstance(t, unittest.TestSuite):
            yield from walk(t)
        else:
            yield t


def choose(key):
    return not spec["match"] or spec["match"] in key


def via_unittest():
    activate()
    record = Results()

    class Recorder(unittest.TestResult):
        def addSuccess(self, t):
            record.set(t.id(), "pass")

        def addError(self, t, err):
            record.set(t.id(), *error_kind(err))
            super().addError(t, err)

        def addFailure(self, t, err):
            record.set(t.id(), *error_kind(err, True))
            super().addFailure(t, err)

        def addSkip(self, t, reason):
            record.set(t.id(), "skip", "skip")
            super().addSkip(t, reason)

        def addUnexpectedSuccess(self, t):
            record.set(t.id(), "error", "unexpectedSuccess")
            super().addUnexpectedSuccess(t)

        def addExpectedFailure(self, t, err):
            record.set(t.id(), "skip", "expectedFailure")
            super().addExpectedFailure(t, err)

        def addSubTest(self, t, subtest, err):
            if err:
                if t.id() not in record.items:
                    record.set(t.id(), *error_kind(err))
                super().addSubTest(t, subtest, err)

    loader = unittest.TestLoader()
    start = ROOT / spec["testdir"]
    top = (
        ROOT
        if (start / "__init__.py").is_file() and len(start.relative_to(ROOT).parts) == 1
        else start
    )
    suite = loader.discover(str(start), pattern=spec["pattern"], top_level_dir=str(top))
    if loader.errors:
        return {"problem": "discovery", "rows": {}}
    cases = [t for t in walk(suite) if choose(t.id())]
    record.selected = [t.id() for t in cases]
    result = Recorder()
    unittest.TestSuite(cases).run(result)
    if result.testsRun != len(cases):
        record.problem = "partial"
    return record.result()


def via_pytest():
    try:
        import pytest
    except ImportError:
        return {"problem": "no_pytest", "rows": {}}
    activate()
    record = Results()
    causes = {}

    class Reporter:
        @pytest.hookimpl(trylast=True)
        def pytest_collection_modifyitems(self, session, config, items):
            removed = [i for i in items if not choose(i.nodeid)]
            if removed:
                config.hook.pytest_deselected(items=removed)
                items[:] = [i for i in items if choose(i.nodeid)]

        def pytest_collection_finish(self, session):
            record.selected = [i.nodeid for i in session.items]

        def pytest_collectreport(self, report):
            if report.failed:
                record.problem = "discovery"
            if report.skipped:
                record.problem = "collection_skip"

        @pytest.hookimpl(hookwrapper=True)
        def pytest_runtest_makereport(self, item, call):
            result = yield
            rep = result.get_result()
            if rep.failed and call.excinfo is not None and rep.when == "call":
                e = call.excinfo
                causes[item.nodeid] = error_kind(
                    (e.type, e.value, e.value.__traceback__),
                    isinstance(e.value, (AssertionError, pytest.fail.Exception)),
                )

        def pytest_runtest_logreport(self, report):
            name = report.nodeid
            if report.when == "teardown":
                if not report.passed:
                    record.problem = "teardown"
            elif report.when == "setup" and not report.passed:
                record.set(name, "skip" if report.skipped else "error", "setup")
            elif report.when == "call":
                if report.skipped or hasattr(report, "wasxfail"):
                    record.set(name, "skip", "xfail/skip")
                elif report.passed:
                    record.set(name, "pass")
                elif report.failed:
                    record.set(name, *causes.get(name, ("error", "pytest")))
                else:
                    record.problem = "partial"

    rc = pytest.main(
        [
            "-q",
            "--color=no",
            "--tb=no",
            "-p",
            "no:cacheprovider",
            "-o",
            "addopts=",
            "--",
            spec["testdir"],
        ],
        plugins=[Reporter()],
    )
    if int(rc) not in (0, 1):
        record.problem = record.problem or ("empty" if int(rc) == 5 else "pytest_run")
    if int(rc) == 1 and not any(v[0] in ("fail", "error") for v in record.items.values()):
        record.problem = record.problem or "pytest_run"
    return record.result()


def main():
    if spec.get("probe"):
        activate()
        return {"probes": [one_probe(c) for c in spec["probe"]]}
    return via_pytest() if spec["runner"] == "pytest" else via_unittest()


if __name__ == "__main__":
    dest = Path(sys.argv[1])
    sys.argv = sys.argv[:1]
    try:
        data = main()
    except BaseException as exc:
        data = {"problem": "worker:" + type(exc).__name__, "rows": {}}
    data["python"] = sys.version.split()[0]
    if spec["runner"] == "pytest" and "pytest" in sys.modules:
        data["pytest"] = getattr(sys.modules["pytest"], "__version__", "unknown")
    with dest.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=True, sort_keys=True, allow_nan=False)

"""Private CLI, compatible with the standard library and optional pytest."""

import argparse
import datetime as dt
import json
import os
import sys
import tempfile
from pathlib import Path

from . import __version__
from .engine import experiment
from .example import LABELS, build
from .language import issue, translated
from .verdict import judge
from .view import page


def parser():
    ap = argparse.ArgumentParser(
        prog="PatchRetake",
        description="Cross-check two trusted Python projects. Use a clean test environment.",
    )
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="mode", required=True)
    ui = sub.add_parser("ui", help="Open the local folder picker and live demo")
    ui.add_argument("--no-open", action="store_true", help="Only print the local URL")
    ui.add_argument(
        "--reports",
        default=str(Path.home() / "PatchRetake Reports"),
        help="Directory for new reports",
    )
    ui.add_argument("--lang", choices=["en", "zh"], default="en")
    ui.add_argument(
        "--workspace", help="Offer direct subfolders of this directory in the picker"
    )
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--lang", choices=["en", "zh"], default="zh", help="Initial report language"
    )
    common.add_argument(
        "--out", required=True, help="New report directory outside both projects"
    )
    common.add_argument(
        "--repeat",
        type=int,
        choices=range(1, 6),
        default=2,
        help="Repetitions per cell (default 2)",
    )
    common.add_argument(
        "--timeout", type=int, default=90, help="Seconds per worker (default 90)"
    )
    common.add_argument("--runner", choices=["unittest", "pytest"], default="unittest")
    common.add_argument(
        "--python",
        default=sys.executable,
        help="Python interpreter with your test dependencies",
    )
    common.add_argument("--name", help="Report title")
    demo = sub.add_parser("demo", parents=[common], help="Run the included shipping example")
    demo.add_argument("--case", choices=list(LABELS), default="moved")
    check = sub.add_parser("check", parents=[common], help="Check two trusted project folders")
    check.add_argument("before", help="Original project root")
    check.add_argument("after", help="Revised project root")
    check.add_argument(
        "--tests", default="tests", help="Relative test directory (default tests)"
    )
    check.add_argument(
        "--support",
        action="append",
        default=[],
        help="Extra paths to swap with tests (repeatable)",
    )
    check.add_argument("--match", default="", help="Select test IDs containing this exact text")
    check.add_argument("--pattern", default="test*.py", help="unittest filename pattern")
    check.add_argument("--probe", help="Trusted independent input and expectation JSON")
    check.add_argument(
        "--require-import", help="Check that this module loads from the project copy"
    )
    return ap


def verify(a):
    if not 1 <= a.timeout <= 3600:
        raise ValueError("单次限时请选 1 至 3600 秒")
    if a.name and (len(a.name) > 150 or any(ord(x) < 32 for x in a.name)):
        raise ValueError("请使用简短的单行标题")
    if a.runner == "pytest" and a.pattern != "test*.py":
        raise ValueError("pytest 用 --match，不能指定 --pattern")
    if not a.pattern or any(c in a.pattern for c in ("/", "\\")):
        raise ValueError("pattern 只能指向测试文件名")
    data = experiment(a)
    data.update(
        version=__version__,
        name=a.name or "Python 项目复测",
        created=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        demo=a.case if a.mode == "demo" else None,
    )
    data["result"] = judge(data)
    return data


def save(data, dest, lang="zh"):
    view = page([data], lang=lang)
    data = dict(data, result=translated(data, lang), language=lang)
    if lang == "en":
        from .language import BUILTINS

        if data["demo"]:
            data["name"] = BUILTINS.get(data["name"], data["name"])

            def local_case(c):
                return dict(c, label="Shipping fee on a ¥" + str(c["args"][0]) + " order")

            data["cases"] = [local_case(c) for c in data["cases"]]
            data["result"] = dict(
                data["result"],
                probes=[dict(p, case=local_case(p["case"])) for p in data["result"]["probes"]],
            )
        elif data["name"] == "Python 项目复测":
            data["name"] = "Python project review"
    serialized = (
        json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2, sort_keys=True) + "\n"
    )
    # Pre-encode before creating a directory. Never replace an old report.
    outputs = {
        "report.html": view.encode("utf8"),
        "report.json": serialized.encode("utf8"),
    }
    dest = Path(dest).expanduser()
    dest.mkdir(mode=0o700, parents=True, exist_ok=False)
    for filename, body in outputs.items():
        fd = os.open(dest / filename, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(body)


def run(a):
    if a.mode == "demo":
        with tempfile.TemporaryDirectory(prefix="recheck-demo-") as path:
            base = Path(path)
            build(base)
            a.tests = "tests"
            a.before = base / "before"
            a.after = base / a.case
            a.match = ""
            a.pattern = "test*.py"
            a.support = []
            a.probe = base / ("rule.json" if a.case == "rule" else "order.json")
            a.require_import = "checkout"
            a.name = a.name or LABELS[a.case]
            data = verify(a)
    else:
        data = verify(a)
    save(data, a.out, a.lang)
    return data


def main(argv=None):
    a = parser().parse_args(argv)
    try:
        if a.mode == "ui":
            from .server import launch

            return launch(a)
        data = run(a)
    except (ValueError, OSError, RuntimeError, OverflowError) as ex:
        print(
            ("Report unavailable · " + issue(ex, "en"))
            if a.lang == "en"
            else ("无法生成新报告 · " + str(ex)),
            file=sys.stderr,
        )
        return 2
    verdict = translated(data, a.lang)
    print(verdict["code"], "·", verdict["title"])
    print(verdict["why"])
    print("Report" if a.lang == "en" else "报告", Path(a.out) / "report.html")
    return verdict["exit_code"]

"""Opt-in review around a single Codex CLI or Claude Code process.

Use only in a trusted, disposable project. A real client may transmit data
and incur costs. No hooks are installed. Client output never grants consent.
"""

import argparse
import importlib
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "PatchRetake.pyz"))
cli = importlib.import_module("recheck.cli")
engine = importlib.import_module("recheck.engine")
session = importlib.import_module("recheck.session")

COMMANDS = {"codex": ("exec", "-"), "claude": ("--print",)}


def options(argv):
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("client", choices=COMMANDS)
    p.add_argument("folder", type=Path, help="Trusted disposable project with tests")
    p.add_argument("--out", type=Path, required=True, help="New external report directory")
    p.add_argument("--lang", choices=["zh", "en"], default="en")
    p.add_argument("--runner", choices=["unittest", "pytest"], default="unittest")
    p.add_argument("--python", default=sys.executable)
    p.add_argument("--tests", default="tests")
    p.add_argument("--match", default="")
    p.add_argument("--require-import")
    p.add_argument("--probe", type=Path)
    return p.parse_args(argv)


def message(args, en, zh):
    return zh if args.lang == "zh" else en


def confirm(args, verb, note):
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        return False
    key = verb + " " + secrets.token_hex(2)
    print(note)
    print(
        message(args, "Press Enter to cancel. To continue, type", "直接回车取消。继续请输入"),
        key,
    )
    return input("> ").strip() == key


def command(args, project):
    client = shutil.which(args.client)
    if not client:
        raise ValueError(message(args, "Client missing from PATH", "找不到指定客户端"))
    path = Path(client)
    if (
        not path.is_absolute()
        or engine.child(path, project)
        or engine.child(path.resolve(), project)
        or engine.child(path.resolve(), ROOT)
    ):
        raise ValueError(message(args, "Use an external client", "请使用独立安装的客户端"))
    return [str(path), *COMMANDS[args.client]]


def prepare(args):
    project = args.folder.expanduser().absolute()
    if project.is_symlink() or not project.is_dir() or project.resolve() != project:
        raise ValueError(message(args, "Choose a real project path", "请使用项目的真实路径"))
    if engine.child(ROOT, project) or engine.child(project, ROOT):
        raise ValueError(
            message(args, "Keep the tool outside your project", "请把工具和项目分开")
        )
    out = args.out.expanduser().resolve()
    if (
        args.out.expanduser().is_symlink()
        or out.exists()
        or engine.child(out, ROOT)
        or engine.child(out, project)
    ):
        raise ValueError(
            message(args, "Use a new external report folder", "请指定外部新报告目录")
        )
    flags = [
        "check",
        str(project),
        str(project),
        "--out",
        str(out),
        "--lang",
        args.lang,
        "--tests",
        args.tests,
        "--runner",
        args.runner,
        "--match",
        args.match,
        "--python",
        str(Path(args.python).expanduser().absolute()),
    ]
    if args.probe:
        flags.extend(["--probe", str(args.probe.expanduser().resolve())])
    if args.require_import:
        flags.extend(["--require-import", args.require_import])
    return cli.parser().parse_args(flags), project, out


def run_client(argv, project, prompt):
    # Do not reuse a terminal, shell command, or the client's response for approval.
    finished = subprocess.run(
        argv,
        cwd=project,
        input=(prompt + "\n").encode(),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return finished.returncode


def review(args):
    def say(en, zh):
        return message(args, en, zh)

    config, project, out = prepare(args)
    argv = command(args, project)
    print(say("Project", "项目"), repr(str(project)))
    print(say("Client", "客户端"), repr(argv))
    print(say("Report", "报告"), repr(str(out)))
    print(
        say(
            "Use a disposable copy. The client may change files, run commands, send data or incur charges.",
            "只用临时项目。客户端可能修改文件、运行命令、发送数据或产生费用。",
        )
    )
    print(
        say(
            "Client output stays hidden. Use the one-folder UI for interactive approvals.",
            "此入口不显示客户端对话。需要边改边确认时，请用单文件夹页面。",
        )
    )
    if args.client == "codex":
        print(
            say(
                "Codex exec defaults to read-only. Check project permissions first.",
                "Codex exec 默认只读，请先确认项目是否允许改动。",
            )
        )
    else:
        print(
            say(
                "Claude Code may decline edits that require interactive permission.",
                "Claude Code 可能拒绝需要交互授权的改动。",
            )
        )
    task = input(say("One-line task (empty cancels) > ", "一行任务，留空取消 > ")).strip()
    if not task or not confirm(
        args,
        "START",
        say("Start this client once under its own permissions?", "按客户端自身权限启动一次？"),
    ):
        print("CANCELLED")
        return 2
    saved = session.SavedVersion(config)
    try:
        print(
            say("Saved. Waiting for the client to exit.", "已记住起点，等待客户端退出。"),
            flush=True,
        )
        if command(args, project) != argv:
            raise ValueError(say("Client path changed", "客户端路径有变化"))
        status = run_client(argv, project, task)
        if status:
            print(
                "CLIENT_EXIT",
                status,
                say("Inspect any partial edits.", "请核对可能留下的修改。"),
            )
            return 2
        saved.valid(saved.ticket)
        saved.check_inputs()
        with tempfile.TemporaryDirectory(dir=saved.work) as tmp:
            current = session.stable(project, Path(tmp) / "changed")
        if current["digest"] == saved.meta["digest"]:
            print(
                "NO_CHANGE",
                say("No eligible changes. Tests skipped.", "没看到可比较的变化，未运行测试。"),
            )
            return 2
        old, new = saved.meta["files"], current["files"]
        changed = sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
        print(say("Changed files", "变化文件"), len(changed))
        for path in changed[:20]:
            print("  ", ascii(path))
        if len(changed) > 20:
            print("…")
        print(
            say(
                "Inspect the diff and stop any background writes before approving.",
                "请先检查实际改动，等所有后台写入结束。",
            )
        )
        if not confirm(
            args,
            "REVIEW",
            say(
                "Run both versions and tests? They can access files and the network.",
                "确认信任两个版本、测试和环境并运行？运行时可读写文件和联网。",
            ),
        ):
            print("CANCELLED")
            return 2

        def checked_verify(opts):
            if (
                opts.expected[1] != current["digest"]
                or out.resolve() != out
                or os.path.lexists(out)
            ):
                raise ValueError(
                    say("Changes detected. Review stopped.", "项目或输出目录有变化，已停止。")
                )
            return cli.verify(opts)

        result = saved.review(
            {"ticket": saved.ticket, "trust": True}, out, args.lang, checked_verify, cli.save
        )
        if result is None:
            print("NO_CHANGE")
            return 2
        verdict = cli.translated(result, args.lang)
        print(verdict["code"], "·", verdict["title"])
        print(verdict["why"])
        print(say("Report", "报告"), repr(str(out / "report.html")))
        return verdict["exit_code"]
    finally:
        saved.close()


def main(argv=None):
    args = options(argv)
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print("Interactive terminal required · 请在交互式终端中运行", file=sys.stderr)
        return 2
    try:
        return review(args)
    except (KeyboardInterrupt, EOFError):
        print("\nCANCELLED")
        return 2
    except (OSError, RuntimeError, ValueError, OverflowError) as exc:
        note = str(exc)
        if args.lang == "en" and any("\u4e00" <= c <= "\u9fff" for c in note):
            note = cli.issue(exc, "en")
        print("STOP", repr(note), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

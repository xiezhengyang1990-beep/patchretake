"""Translate controlled strings only. Test IDs and user-provided content stay intact."""

from .example import LABELS
from .verdict import EXPLAIN, NAMES

TITLES = {
    "INCONCLUSIVE": ("Not enough evidence to sign off", ""),
    "VERIFIED": (
        "Both suites pass. The new tests still catch the bug.",
        "The original failure is gone. The same test IDs still fail on the old code. This result covers only the checks shown.",
    ),
    "NEW_TEST_PROVES": (
        "New tests catch a difference. Both suites pass on the new code.",
        "The original tests passed on both versions. The revised tests fail on the old code. Check the intended behavior before accepting the change.",
    ),
    "ORIGINAL_FAILS": (
        "All green, but the original test still fails",
        "The new suite passes on the new code. The original failure is reproducible. If the rule still holds, the fix needs more work.",
    ),
    "CONTRACT_CHANGED": (
        "The new code breaks an earlier expectation",
        "The old tests uncover a different failure. Check for an intentional change in requirements or a regression.",
    ),
    "TEST_CHANGED": (
        "The original tests pass. Review the new coverage.",
        "An old test disappeared, changed its name or stopped detecting the original failure. Check whether that coverage should stay.",
    ),
    "PROBE_FAILS": (
        "The tests pass. An independent example fails.",
        "Check the input, return value or exception against the supplied expectation.",
    ),
    "NO_REPRO": (
        "Neither suite reproduces a failure",
        "Both suites pass on the old code. Add a test that fails there before drawing a conclusion.",
    ),
    "FAILING": (
        "The new code still fails its own tests",
        "The new tests fail on the new code. Inspect the failing cases first.",
    ),
}
WARNINGS = {
    "timeout": "Timed out. Check runtime and external dependencies.",
    "unstable": "Repeated runs gave different results.",
    "empty": "No tests selected. Check the test directory, framework and filter.",
    "duplicate": "Duplicate test IDs prevent reliable matching.",
    "partial": "The reported tests differ from the collected tests.",
    "module_origin": "The requested module did not load from the local project copy.",
    "discovery": "Test collection failed. Check dependencies and import paths.",
    "collection_skip": "At least one test module was skipped during collection.",
    "teardown": "Test cleanup failed.",
    "pytest_run": "pytest could not finish. Check the environment, plugins and configuration.",
    "no_pytest": "The selected interpreter cannot import pytest.",
    "no_report": "A worker did not return a valid report.",
    "runtime": "A runtime error needs review. Check setup, APIs and dependencies.",
    "skips": "Skipped or expected failures need review.",
    "changed_ids": "One test suite collected different IDs across code versions.",
    "config": "Test configuration changed. Review it before including it with --support.",
    "probe": "The example could not run. Check the module, function and return type.",
}
MESSAGES = {
    **{EXPLAIN[k]: v for k, v in WARNINGS.items()},
    **dict(
        zip(
            NAMES,
            [
                "Original tests × old code",
                "Original tests × new code",
                "New tests × old code",
                "New tests × new code",
            ],
        )
    ),
    "独立样例": "Independent example",
    "运行不完整。": "Incomplete run.",
    "执行中断，错误类型为 ": "Stopped with ",
    "。请检查依赖和测试入口。": ". Check dependencies and the test entry point.",
    "同名测试在旧程序上触发了不同类型的错误，请核对是否为同一问题。": "The same test raised different error types on the old code. Confirm that they describe the same issue.",
}
DEMOS = {
    "moved": "Shipping · changed test",
    "fixed": "Shipping · fixed",
    "weaker": "Shipping · weaker coverage",
    "rule": "Shipping · revised policy",
}
BUILTINS = {LABELS[k]: v for k, v in DEMOS.items()}
ERRORS = dict(
    line.split("|", 1)
    for line in """测试路径必须是项目内的相对路径|Use a relative test path inside the project.
项目中有不可读取的目录|A project directory could not be read.
项目含符号链接目录，请提供普通文件副本|Use a copy without linked directories.
项目含链接或特殊文件，请改用普通文件副本|Use regular files without links or devices.
超过快照限制，最多 16,000 个文件，单个 20 MiB|Use at most 16,000 files per project and 20 MiB per file.
项目含特殊文件|Special files cannot be copied.
快照太大，请缩小项目副本|The snapshot is too large. Reduce the project copy.
项目副本中未找到 Python 文件|No Python files found in this project.
复现样例文件需为 64 KiB 以内的普通 JSON|Supply a regular JSON file up to 64 KiB.
请提供含 1 至 12 条复现样例的数组|Supply an array of 1 to 12 independent examples.
复现样例格式错误，请参照 examples|Invalid example format. See examples/store/order.json.
测试与辅助路径不能重复或重叠|Test and support paths must be disjoint.
请提供两个项目根目录，不使用符号链接|Choose two existing project folders. Avoid symbolic links.
新旧项目不可相同或相互嵌套|Choose two different folders. Neither may contain the other.
报告目录需放在两个项目之外|Store reports outside the two projects.
输出目录必须是新路径，请保留历史报告|Choose a new report folder to keep earlier reports intact.
Python 解释器不可执行|Select an executable Python interpreter.
请选择项目目录外的独立解释器或虚拟环境|Use a Python environment outside the projects.
临时目录不可位于项目内|The temporary folder must be outside the project.
两个项目均须包含指定测试目录|Both folders must include the test directory. Check the Tests field.
指定的辅助路径不存在|The support path does not exist.
单次限时请选 1 至 3600 秒|Set a timeout of 1 to 3600 seconds.
请使用简短的单行标题|Enter a short, single-line title.
pytest 用 --match，不能指定 --pattern|Use --match with pytest. Remove --pattern.
pattern 只能指向测试文件名|The pattern must be a file name.
请先确认你信任这两个项目|Confirm that you trust both projects first.
请先选择两个项目文件夹|Choose both project folders first.
请选择绝对路径|Use full, absolute paths.
请用项目外的 Python 解释器|Select the path of an external Python interpreter.
无法打开系统选择框，请粘贴完整路径|The system picker is unavailable. Paste the full path.
未找到本轮起点，请重新保存或选择两个文件夹|No matching starting point. Save again or choose two folders.
复制期间文件有变化，请等写入结束后重试|Files may still be changing. Wait until writes finish and try again.
所选目录已被替换，请重新保存起点|The project directory was replaced. Save a new starting point.
起点副本发生变化，本轮已停止|The saved inputs changed. Check stopped.
项目缺少测试目录，请检查测试设置|Test directory missing. Check your settings.
请先确认信任本轮代码与测试环境|Confirm trust in the project and its environment before running tests.
请只选择项目文件夹，不要选择主目录、磁盘或临时目录根路径|Choose a project, not a home, disk or temporary root.
Python 环境已变化，请重新保存起点|The Python interpreter changed. Save a new starting point.
复测时项目又有改动，未签发报告，请重新保存起点|The project changed again during testing. No report was issued. Save a new starting point.
已有起点，请在原页面验收或取消|A starting point already exists. Review or discard it in the original tab.
请先选择一个项目文件夹|Choose a project folder first.
参数有误，请检查填写内容|Check your inputs and try again.
无法创建报告，请检查文件和权限|Could not create the report. Check the files and permissions.
请等待本次复测结束|Wait for the current check to finish.""".splitlines()
)


def translated(data, lang):
    r = data["result"]
    if lang == "zh":
        return r

    def explain(line):
        for cn, en in MESSAGES.items():
            line = line.replace(cn, en)
        return line

    title, why = TITLES[r["code"]]
    return dict(
        r,
        title=title,
        why=why or explain(r["why"]),
        warnings=[explain(t) for t in r["warnings"]],
    )


def issue(error, lang):
    key = str(error)
    if key not in ERRORS:
        key = "无法创建报告，请检查文件和权限"
    return ERRORS[key] if lang == "en" else key

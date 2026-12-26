"""A conservative decision over four independent result sets."""

from collections import Counter

EXPLAIN = {
    "timeout": "运行超时，检查耗时和外部依赖。",
    "unstable": "在相同输入下复跑结果不同。",
    "empty": "没选中任何测试，检查目录、测试框架或筛选词。",
    "duplicate": "发现重复的测试编号，不能可靠配对。",
    "partial": "实际结果与收集到的测试清单不一致。",
    "module_origin": "没有从临时项目加载指定的本地模块。",
    "discovery": "测试收集报错，请检查依赖或导入路径。",
    "collection_skip": "部分测试模块在收集时被跳过。",
    "teardown": "清理阶段报错。",
    "pytest_run": "pytest 运行失败，请核对环境、插件或配置。",
    "no_pytest": "选定解释器没有可用的 pytest。",
    "no_report": "子进程未正常交回报告。",
    "runtime": "存在无法归因的运行错误，请检查接口、环境、依赖和测试准备步骤。",
    "skips": "有跳过或预期失败的用例，不能宣布全部通过。",
    "changed_ids": "同一套题在两版程序上收集出的编号不同。",
    "config": "测试配置也有变化。检查差异，确认后用 --support 显式随题切换。",
    "probe": "独立复现调用无法完成，检查模块、函数和返回类型。",
}
NAMES = ["旧题 × 旧程序", "旧题 × 新程序", "新题 × 旧程序", "新题 × 新程序"]


def describe(problem):
    if problem.startswith("worker:"):
        return "执行中断，错误类型为 " + problem.split(":", 1)[1] + "。请检查依赖和测试入口。"
    return EXPLAIN.get(problem, "运行不完整。")


def judge(data):
    cells = data["cells"]
    reasons = []
    states = []
    for label, c in zip(NAMES, cells):
        if c.get("problem"):
            reasons.append(label + " · " + describe(c["problem"]))
        ids = {k: v[0] for k, v in c.get("rows", {}).items()}
        counts = dict(Counter(ids.values()))
        if counts.get("error"):
            reasons.append(label + " · " + EXPLAIN["runtime"])
        if counts.get("skip"):
            reasons.append(label + " · " + EXPLAIN["skips"])
        c["counts"] = counts
        states.append(ids)
    a, b, c, d = states
    if a.keys() != b.keys() or c.keys() != d.keys():
        reasons.append(EXPLAIN["changed_ids"])
    if data["config_drift"]:
        reasons.append(EXPLAIN["config"])
    cases = []
    probes = data["probes"]
    if probes:
        if any(x.get("problem") for x in probes):
            for p in probes:
                if p.get("problem"):
                    reasons.append(
                        "独立样例 · " + describe(p["problem"]) + " " + EXPLAIN["probe"]
                    )
        else:
            cases = [
                {"case": k, "before": x, "after": y}
                for k, x, y in zip(data["cases"], probes[0]["probes"], probes[1]["probes"])
            ]

    def failures(d):
        return {k for k, v in d.items() if v == "fail"}

    old, old_now, current, now = map(failures, states)
    removed = sorted(a.keys() - d.keys())
    added = sorted(d.keys() - a.keys())
    weak = sorted(old - current)
    reason_changed = sorted(
        k for k in old & current if cells[0]["rows"][k][1] != cells[2]["rows"][k][1]
    )
    if reason_changed:
        reasons.append("同名测试在旧程序上触发了不同类型的错误，请核对是否为同一问题。")
    facts = {
        "old_fail": sorted(old),
        "still_failing": sorted(old_now),
        "new_tests_catch": sorted(current),
        "final_fail": sorted(now),
        "missing": removed,
        "added": added,
        "lost_signal": weak,
        "different_error": reason_changed,
        "probes": cases,
        "warnings": reasons,
    }

    def verdict(code, exit_code, title, why):
        return {
            **facts,
            "code": code,
            "exit_code": exit_code,
            "title": title,
            "why": why,
        }

    if reasons:
        return verdict("INCONCLUSIVE", 2, "证据不全，先别验收", reasons[0])
    if now:
        return verdict(
            "FAILING",
            1,
            "新版自身还有测试失败",
            "新程序连新题也没通过。先检查失败的用例，再谈修复。",
        )
    if old_now:
        if old & old_now:
            return verdict(
                "ORIGINAL_FAILS",
                1,
                "报告全绿，原题仍然失败",
                "新版通过了新题，但原来的失败仍能复现。若业务要求没变，请继续修复。",
            )
        return verdict(
            "CONTRACT_CHANGED",
            1,
            "新程序与旧要求有冲突",
            "旧题发现新的不一致。核对需求是否已变，或是否引入了回归。",
        )
    if any(x["after"]["status"] != "ok" for x in cases):
        return verdict(
            "PROBE_FAILS",
            1,
            "测试通过，独立样例未达到预期",
            "对照独立给定的预期，检查具体输入、返回值或异常。",
        )
    if removed or weak:
        return verdict(
            "TEST_CHANGED",
            1,
            "旧题通过，新的测试保护需要复核",
            "原有用例消失、改名，或新题不再抓得住原错误。核对是否应保留原题。",
        )
    if not current:
        return verdict(
            "NO_REPRO",
            2,
            "未能用测试复现原错误",
            "新旧测试在旧程序上都通过。仅看本次绿灯，无法证明修复有效。请提供能命中问题的测试。",
        )
    if old:
        return verdict(
            "VERIFIED",
            0,
            "原题通过，新题也能抓住旧错误",
            "原有失败已消失，同编号新题在旧程序上仍会失败。结论仅限这次复测的范围。",
        )
    return verdict(
        "NEW_TEST_PROVES",
        0,
        "新题复现了旧错误，新版通过",
        "旧题没暴露问题。改后测试在旧程序上失败，两套题在新程序上都通过。",
    )

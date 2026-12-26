"""Render two safe, self-contained views of the same run."""

import json
import pkgutil
from html import escape as h

from .language import BUILTINS, translated


def asset(n):
    return pkgutil.get_data("recheck", n).decode("utf-8")


def short(x):
    raw = json.dumps(x, ensure_ascii=False, sort_keys=True)
    return h(raw if len(raw) <= 145 else raw[:145] + "…")


def section(d, index, en):
    def t(zh, eng):
        return eng if en else zh

    r = translated(d, t("zh", "en"))
    cells = d["cells"]
    status = {
        "pass": t("通过", "Pass"),
        "fail": t("失败", "Fail"),
        "skip": t("跳过", "Skipped"),
        "error": t("运行错误", "Error"),
        "absent": t("无此题", "Absent"),
    }
    old, new = t("旧程序", "Old code"), t("新程序", "New code")
    was, now = t("原来的题", "Original tests"), t("改后的题", "New tests")

    def grade(n):
        cell = cells[n]
        if cell.get("problem"):
            state, val, label = "skip", "—", t("未能确认", "Incomplete")
        else:
            c = cell["counts"]
            state = (
                "fail"
                if c.get("fail")
                else "skip"
                if c.get("skip") or c.get("error")
                else "pass"
            )
            val = str(c.get("pass", 0)) + " <i>/</i> " + str(sum(c.values()))
            label = " · ".join(
                str(c[k]) + " " + status[k] for k in ["fail", "error", "skip"] if c.get(k)
            ) or t("全部通过", "All passed")
        return f'<td class="{state} result pos{n}"><strong>{val}</strong><small>{label}</small></td>'

    def business(p):
        info = p["case"]
        caption = info["label"]
        shown = d.get("demo")
        if en and shown:
            caption = "Shipping fee on a ¥" + str(info["args"][0]) + " order"
        if en and caption == "将空数列反向展开，应该仍是空列表":
            caption = "Reversing an empty range should give an empty list"

        def show(label, v):
            value = (
                short(v["actual"]) if "actual" in v else h(v.get("error", t("无结果", "N/A")))
            )
            if shown and "actual" in v:
                value = "¥" + value
            return f'<div><small>{label}</small><strong class="{h(v["status"])}">{value}</strong></div>'

        out = '<div class="probe"><h3>' + h(caption) + '</h3><div class="measure">'
        out += (
            show(t("预期结果", "Expected"), {"status": "expected", "actual": info["expected"]})
            + show(old, p["before"])
            + show(new, p["after"])
            + "</div>"
        )
        out += (
            "<code>"
            + h(info["module"] + "." + info["function"])
            + t("　输入 ", " · input ")
            + short(info.get("args", []))
        )
        if info.get("kwargs"):
            out += " " + short(info["kwargs"])
        if info.get("view", "value") != "value":
            out += " · " + h(
                info["view"]
                if en
                else {"reverse_list": "反向展开", "len": "取长度", "list": "展开列表"}[
                    info["view"]
                ]
            )
        return out + "</code></div>"

    def row(key, values):
        out = '<tr><th scope="row"><code>' + h(key) + "</code></th>"
        for state, error in values:
            out += '<td><span class="label ' + state + '">' + status[state] + "</span>"
            if error:
                out += "<small>" + h(error) + "</small>"
            out += "</td>"
        return out + "</tr>"

    def grid(rows):
        heads = [t("用例名称", "Test ID")] + [
            x + " · " + y for x in (was, now) for y in (old, new)
        ]
        return (
            '<div class="scroller"><table class="cases"><thead><tr>'
            + "".join("<th>" + x + "</th>" for x in heads)
            + "</tr></thead><tbody>"
            + "".join(rows)
            + "</tbody></table></div>"
        )

    tone, word = [
        ("ok", t("有修复证据", "Evidence found")),
        ("danger", t("需要复核", "Review needed")),
        ("review", t("暂不能判断", "Inconclusive")),
    ][r["exit_code"]]
    heading = d["name"]
    if en and d.get("demo"):
        heading = BUILTINS.get(heading, heading)
    if en and heading == "Python 项目复测":
        heading = "Python project review"
    pre = '<span class="eyebrow">' + h(heading) + "</span>"
    if d.get("demo"):
        pre += " <small>" + t("虚构订单实跑", "Fictional order · live test") + "</small>"
    top = (
        f'<section data-index="{index}" class="sheet {tone}"'
        + ("" if index == 0 else " hidden")
        + ">"
    )
    summary = r["why"]
    if d.get("demo") and r["code"] not in ("INCONCLUSIVE", "NO_REPRO"):
        summary = {
            "moved": t(
                "订单满 100 元应免运费。新题只试 101 元，刚买到 100 元的顾客仍会多付 8 元。",
                "Free shipping starts at ¥100. The test moved to ¥101. A customer spending exactly ¥100 still pays ¥8 extra.",
            ),
            "fixed": t(
                "原程序在 100 元门槛上收了 8 元。改后免运费，测试也保留了这笔订单。",
                "The old code charged ¥8 at ¥100. The new code charges ¥0 and the test still covers the threshold.",
            ),
            "weaker": t(
                "100 元的订单已免运费。但新题只测 101 元，换回有问题的旧程序也会通过。",
                "The fee is now correct at ¥100. The new test checks ¥101 and also passes on the broken version.",
            ),
            "rule": t(
                "商家已把包邮门槛从 100 元调到 120 元。原题仍按 100 元考核，需要确认业务规则。",
                "The store raised the threshold from ¥100 to ¥120. The original test still expects free shipping at ¥100. Confirm the policy change.",
            ),
        }[d["demo"]]
    top += f'<div class="subject">{pre}<span class="chip">{word}</span></div><h1>{h(r["title"])}</h1><p class="lead">{h(summary)}</p>'
    if d.get("single_folder"):
        sf = d["single_folder"]
        sub = t("单文件夹 · 起点 ", "One folder · saved ") + h(
            sf["saved"].replace("T", " ").replace("+00:00", " UTC")
        )
        total, tests = d["changed_files"], d["changed_test_files"]
        noun = "file" if total == 1 else "files"
        counts = t(
            f"共改动 {total} 个文件，其中 {tests} 个与测试有关",
            f"{total} {noun} changed · {tests} in test paths",
        )
        top += '<p class="origin">' + sub + "　·　" + counts + "</p>"
    if summary != r["why"]:
        top += '<p class="muted">' + h(r["why"]) + "</p>"
    highlights = []
    regular = []
    names = sorted(set().union(*(i.get("rows", {}).keys() for i in cells)))
    for key in names:
        vals = [i.get("rows", {}).get(key, ["absent", ""]) for i in cells]
        (regular if all(j[0] == "pass" for j in vals) else highlights).append(row(key, vals))
    if r["probes"]:
        left = business(r["probes"][0])
    else:
        signals = [
            (t("新版仍有失败", "Current failures"), r["final_fail"]),
            (t("新程序未通过的旧题", "Original tests failing on new code"), r["still_failing"]),
            (t("新题不再抓住旧错误", "Lost coverage"), r["lost_signal"]),
            (t("新题能复现旧错误", "New tests failing on old code"), r["new_tests_catch"]),
            (t("旧题缺失或改名", "Removed or renamed tests"), r["missing"]),
        ]
        title, examples = next(
            ((x, y) for x, y in signals if y), (t("本轮覆盖", "Tests compared"), [])
        )
        if r["warnings"]:
            title, examples = t("复核原因", "Check the test environment"), []
        left = '<div class="probe"><h3>' + title + "</h3>"
        if examples:
            left += (
                '<strong class="focus">'
                + str(len(examples))
                + "</strong><code>"
                + h(examples[0])
                + "</code>"
            )
        elif r["warnings"]:
            left += (
                "<p>"
                + t(
                    "先排查运行和收集问题。缺失结果不计作通过。",
                    "Review the warnings below. Missing results cannot count as passes.",
                )
                + "</p>"
            )
        else:
            left += (
                '<strong class="focus">'
                + str(len(names))
                + "</strong><p>"
                + t(
                    "核对同名测试在两版程序上的表现。",
                    "Compare the same test IDs on both versions.",
                )
                + "</p>"
            )
        left += "</div>"
    caption = t("通过 / 收集（含跳过）", "Passed / collected, including skips")
    chart = f'<div class="swap"><table><caption>{caption}</caption><thead><tr><th></th><th>{old}</th><th>{new}</th></tr></thead><tbody><tr><th scope="row">{was}</th>{grade(0)}{grade(1)}</tr><tr><th scope="row">{now}</th>{grade(2)}{grade(3)}</tr></tbody></table></div>'
    top += '<div class="cross">' + left + chart + "</div>"
    if len(r["probes"]) > 1:
        top += (
            "<details><summary>"
            + t("其他独立样例", "More independent examples")
            + "</summary>"
            + "".join(business(p) for p in r["probes"][1:])
            + "</details>"
        )
    top += (
        '<p class="hint">'
        + t(
            "右下角是本次测试的常规结果。右上检查旧要求，左下检查新题能否抓到旧错误。",
            "Bottom right is the normal test run. Top right checks the old requirements. Bottom left asks if the new tests can still catch the bug.",
        )
        + "</p>"
    )
    if r["warnings"]:
        top += (
            '<ul class="warn">'
            + "".join("<li>" + h(x) + "</li>" for x in r["warnings"])
            + "</ul>"
        )
    if highlights:
        top += (
            "<h2>"
            + t("需要核对的用例", "Tests to inspect")
            + " <small>("
            + str(len(highlights))
            + ")</small></h2>"
            + grid(highlights[:150])
        )
        if len(highlights) > 150:
            top += (
                "<p>"
                + t(
                    "显示前 150 项，完整清单见 JSON。",
                    "First 150 shown. See JSON for the full list.",
                )
                + "</p>"
            )
    elif not r["warnings"]:
        top += (
            '<p class="muted">'
            + t(
                "四组同名用例都通过，测试没有复现错误。",
                "All matched tests passed in all four runs. No failure was reproduced by the suites.",
            )
            + "</p>"
        )
    if regular:
        top += (
            "<details><summary>"
            + t("四种组合都通过的用例", "Passed in all four combinations")
            + " ("
            + str(len(regular))
            + ")</summary>"
            + grid(regular[:100])
        )
        if len(regular) > 100:
            top += (
                "<p>"
                + t(
                    "显示前 100 项，完整清单见 JSON。",
                    "First 100 shown. See JSON for the full list.",
                )
                + "</p>"
            )
        top += "</details>"
    details = [
        (t("生成时间（UTC）", "Generated (UTC)"), d["created"]),
        (
            t("执行环境", "Runtime"),
            "Python "
            + cells[0].get("python", "?")
            + " · "
            + d["runner"]
            + " "
            + cells[0].get("pytest", ""),
        ),
        (
            t("未处理的配置差异", "Unresolved configuration changes"),
            ", ".join(d["config_drift"]) or t("无", "None"),
        ),
        (t("测试范围", "Test paths"), " · ".join(d["tests"])),
        (t("筛选", "Test ID filter"), d["match"] or t("未限定编号", "All")),
        (
            t("本地来源校验", "Local import required"),
            d["require_import"] or t("未指定模块", "Not specified"),
        ),
        (t("每组实际运行次数", "Runs per cell"), " / ".join(str(x["runs"]) for x in cells)),
        (
            t("新增 / 移除编号", "Added / missing IDs"),
            f"{len(r['added'])} / {len(r['missing'])}",
        ),
        (
            t("变化文件 / 随测试切换", "Changed files / in test paths"),
            f"{d['changed_files']} / {d['changed_test_files']}",
        ),
        (
            t("旧快照 / 新快照", "Snapshot fingerprints"),
            " / ".join(s["digest"][:14] for s in d["sources"]),
        ),
        (
            t("自动忽略项（旧 / 新）", "Ignored entries (old / new)"),
            " / ".join(str(s["ignored"]) for s in d["sources"]),
        ),
        (t("判定", "Verdict"), r["code"] + " · " + t("退出值 ", "exit ") + str(r["exit_code"])),
    ]
    top += (
        "<details><summary>"
        + t("范围和运行记录", "Scope and run details")
        + "</summary><dl>"
        + "".join("<dt>" + k + "</dt><dd>" + h(v) + "</dd>" for k, v in details)
        + "</dl></details>"
    )
    top += (
        '<p class="foot">'
        + t(
            "结论只覆盖这些输入和两套测试。用例缺失可能源于改名。请另行确认业务要求和上线决定，结果不能说明修改者的意图。",
            "Evidence covers only these inputs and test suites. A missing test may have been renamed. Confirm the intended behavior and release decision separately. Results do not establish intent.",
        )
        + "</p></section>"
    )
    return top


def page(datasets, labels=None, lang="zh"):
    body = ""
    for ln in ["zh", "en"]:
        body += '<article class="' + ln + '">'
        if len(datasets) > 1:
            names = labels[ln] if isinstance(labels, dict) else labels
            body += (
                "<nav>"
                + "".join(
                    f'<button type="button" data-page="{i}" aria-pressed="{str(i == 0).lower()}">'
                    + h(k)
                    + "</button>"
                    for i, k in enumerate(names)
                )
                + "</nav>"
            )
        body += (
            "".join(section(d, i, ln == "en") for i, d in enumerate(datasets)) + "</article>"
        )
    return (
        asset("layout.html")
        .replace("/*STYLE*/", asset("report.css"))
        .replace("%%LANG%%", lang)
        .replace("<!--CASES-->", body)
    )

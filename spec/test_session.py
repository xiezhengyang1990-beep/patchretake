"""Check snapshot and HTTP lifecycles using only generated, disposable projects."""

import datetime as dt
import importlib
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = Path(os.environ.get("RECHECK_TARGET", ROOT)).resolve()
sys.path.insert(0, str(APP))
cli = importlib.import_module("recheck.cli")
parser, save, verify = cli.parser, cli.save, cli.verify
build = importlib.import_module("recheck.example").build
Local = importlib.import_module("recheck.server").Local
SavedVersion = importlib.import_module("recheck.session").SavedVersion
sys.path.insert(0, str(ROOT / "spec"))
test_ui = importlib.import_module("test_ui")


def review(d, **extra):
    return d.review(
        {"ticket": d.ticket, "trust": True, **extra}, d.args.out, "en", verify, save
    )


def idle(*args):
    raise AssertionError("must never launch a worker")


class Saved(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="one-review-")
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name).resolve()
        build(self.path)
        self.work = self.path / "before"
        self.out = self.path / "out"

    def opts(self):
        return parser().parse_args(
            [
                "check",
                str(self.work),
                str(self.work),
                "--out",
                str(self.out),
                "--probe",
                str(self.path / "order.json"),
                "--require-import",
                "checkout",
            ]
        )

    def capture(self, options=None):
        handle = SavedVersion(options or self.opts())
        self.addCleanup(handle.close)
        return handle

    def edit(self, case):
        shutil.copytree(self.path / case, self.work, dirs_exist_ok=True)

    def test_save_does_not_execute(self):
        (self.work / "checkout.py").write_text('raise SystemExit("NEVER")\n')
        item = self.capture()
        self.assertTrue(item.base.is_dir())
        self.assertFalse(self.out.exists())
        self.assertIsNotNone(dt.datetime.fromisoformat(item.start).tzinfo)

    def test_includes_preexisting_uncommitted_content(self):
        (self.work / "local.txt").write_text("not committed")
        (self.work / ".env.fake").write_text("public fixture")
        (self.work / ".git").mkdir()
        d = self.capture()
        self.assertTrue((d.base / "local.txt").is_file())
        self.assertFalse((d.base / ".env.fake").exists())
        self.assertFalse((d.base / ".git").exists())
        self.assertEqual(d.meta["ignored"], 2)

    def test_expire(self):
        item = self.capture()
        item.deadline = time.monotonic() - 1
        with self.assertRaises(ValueError):
            review(item)
        self.assertFalse(item.work.exists())
        self.assertFalse(self.out.exists())

    def test_wrong_ticket(self):
        item = self.capture()
        for token in [None, "", False, 123, "other", "中文"]:
            with self.assertRaises(ValueError):
                item.review({"ticket": token, "trust": True}, self.out, "zh", idle, idle)
        self.assertFalse(item.used)

    def test_no_consent(self):
        item = self.capture()
        self.edit("fixed")
        for flag in (None, 0, 1, "on", False, "true"):
            with self.assertRaises(ValueError):
                review(item, trust=flag)
        self.assertFalse(self.out.exists())
        self.assertFalse(item.used)

    def test_background(self):
        item = self.capture()
        self.edit("fixed")
        with self.assertRaises(ValueError):
            review(item, background=True)
        self.assertFalse(item.used)

    def test_unmodified_retains_start(self):
        item = self.capture()
        self.assertIsNone(review(item))
        self.assertFalse(self.out.exists())
        self.assertTrue(item.base.is_dir())
        self.edit("fixed")
        self.assertEqual(review(item)["result"]["code"], "VERIFIED")
        self.assertFalse(item.work.exists())
        with self.assertRaises(ValueError):
            review(item)

    def test_illegal_settings_override(self):
        item = self.capture()
        for k in [
            "before",
            "after",
            "python",
            "project",
            "variant",
            "tests",
            "module",
            "support",
        ]:
            with self.assertRaises(ValueError):
                review(item, **{k: "x"})
        self.assertFalse(item.used)

    def test_independent_example_frozen(self):
        item = self.capture()
        (self.path / "order.json").write_text("[]")
        self.edit("moved")
        result = review(item)
        self.assertEqual(result["result"]["probes"][0]["case"]["expected"], 0)
        self.assertEqual(result["result"]["probes"][0]["after"]["actual"], 8)
        self.assertTrue((self.out / "report.html").exists())
        self.assertFalse(item.work.exists())
        for p in self.out.iterdir():
            self.assertNotIn(item.ticket, p.read_text())
            self.assertNotIn(str(self.path), p.read_text())

    def test_probe_tamper(self):
        item = self.capture()
        Path(item.args.probe).write_text("[]")
        self.edit("fixed")
        with self.assertRaises(ValueError):
            review(item)
        self.assertFalse(item.work.exists())

    def test_snapshot_tamper(self):
        item = self.capture()
        (item.base / "checkout.py").write_text("bad")
        self.edit("fixed")
        with self.assertRaises(ValueError):
            review(item)
        self.assertFalse(self.out.exists())
        self.assertFalse(item.work.exists())

    def test_replaced_folder(self):
        item = self.capture()
        self.work.rename(self.path / "original")
        self.work.mkdir()
        with self.assertRaises(ValueError):
            review(item)
        self.assertFalse(item.work.exists())

    def test_missing_testdir(self):
        item = self.capture()
        (self.work / "tests").rename(self.path / "missing")
        with self.assertRaises(ValueError):
            review(item)
        self.assertFalse(item.work.exists())
        with self.assertRaises(ValueError):
            self.capture()

    def test_overlapping_output(self):
        opts = self.opts()
        opts.out = str(self.work / "report")
        with self.assertRaises(ValueError):
            self.capture(opts)
        self.assertFalse((self.work / "report").exists())

    def test_link_blocked(self):
        (self.work / "a").symlink_to(self.path / "order.json")
        with self.assertRaises(ValueError):
            self.capture()

    def test_empty_new_suite(self):
        item = self.capture()
        (self.work / "tests/test_shipping.py").write_text("# test removed\n")
        self.assertEqual(review(item)["result"]["code"], "INCONCLUSIVE")

    def test_two_turns(self):
        first = self.capture()
        self.edit("moved")
        r1 = review(first)
        self.out = self.path / "second-out"
        second = self.capture()
        self.edit("fixed")
        r2 = review(second)
        self.assertEqual(r1["sources"][1]["digest"], r2["sources"][0]["digest"])
        self.assertEqual(
            [r["result"]["code"] for r in [r1, r2]], ["ORIGINAL_FAILS", "NEW_TEST_PROVES"]
        )

    def test_file_changed_during_run(self):
        item = self.capture()
        self.edit("fixed")

        def mutate(opts):
            (self.work / "late.txt").write_text("edited elsewhere")
            return {"ignored": True}

        with self.assertRaises(ValueError):
            item.review(dict(ticket=item.ticket, trust=True), self.out, "en", mutate, idle)
        self.assertFalse(item.work.exists())
        self.assertFalse(self.out.exists())

    def test_server_close(self):
        with Local(parser().parse_args(["ui", "--no-open", "--reports", str(self.out)])) as s:
            s.saved = item = self.capture()
        self.assertFalse(item.work.exists())


class Web(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_ui.UI.setUpClass()

    @classmethod
    def tearDownClass(cls):
        test_ui.UI.tearDownClass()

    def post(self, action, payload, status=200):
        rc, body, _ = test_ui.UI.exchange(action, payload)
        self.assertEqual(rc, status, body)
        return json.loads(body)

    def begin(self):
        d = self.post("capture", {"sample": True})
        self.assertTrue(d["sample"])
        return d["ticket"]

    def test_wrong_ticket_and_discard(self):
        self.post("review", dict(ticket="x", trust=True), 400)
        ticket = self.begin()
        self.post("discard", dict(ticket="wrong"), 400)
        self.post("capture", dict(sample=True), 400)
        self.assertTrue(self.post("discard", dict(ticket=ticket))["discarded"])
        self.post("review", dict(ticket=ticket, trust=True), 400)

    def test_exercise(self):
        for sample, code in [
            ("moved", "ORIGINAL_FAILS"),
            ("fixed", "VERIFIED"),
            ("weaker", "TEST_CHANGED"),
            ("rule", "ORIGINAL_FAILS"),
        ]:
            ticket = self.begin()
            request = dict(ticket=ticket, variant=sample, trust=True, lang="zh")
            res = self.post("review", request)
            self.assertEqual(res["code"], code)
            self.post("review", request, 400)
            html = test_ui.UI.exchange(res["view"])[1]
            self.assertIn("单文件夹", html)
            self.assertIn("One folder", html)
            self.assertIn(
                "2 files changed" if sample in ("weaker", "rule") else "1 file changed", html
            )
            self.assertNotIn(ticket, html)

    def test_host_and_size(self):
        for route in ("capture", "review", "discard"):
            for spoof in [
                {"Origin": "null"},
                {"Host": "invalid.local"},
                {"Sec-Fetch-Site": "cross-site"},
            ]:
                self.assertEqual(test_ui.UI.exchange(route, {}, spoof)[0], 403)
            self.assertEqual(test_ui.UI.exchange(route, {"value": "z" * 36000})[0], 413)

    def test_no_execution_until_permission(self):
        with tempfile.TemporaryDirectory() as t:
            src = Path(t)
            build(src)
            saved = self.post(
                "capture",
                dict(
                    project=str(src / "before"),
                    module="checkout",
                    probe=str(src / "order.json"),
                ),
            )
            token = saved["ticket"]
            self.assertTrue(self.post("review", dict(trust=True, ticket=token))["unchanged"])
            shutil.copytree(src / "fixed", src / "before", dirs_exist_ok=True)
            self.assertTrue(self.post("review", dict(ticket=token), 400)["keep"])
            self.assertEqual(
                self.post("review", dict(ticket=token, trust=True))["code"], "VERIFIED"
            )

    def test_bad_inputs(self):
        for data in [
            {},
            {"project": "../outside"},
            {"project": str(ROOT), "tests": "../outside"},
            {"sample": True, "project": str(ROOT)},
            {"sample": "yes"},
        ]:
            self.post("capture", data, 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)

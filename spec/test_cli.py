"""End-to-end checks. Use RECHECK_TARGET to exercise a packaged .pyz."""

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = Path(os.environ.get("RECHECK_TARGET", ROOT))
PYTEST = unittest.skipUnless(importlib.util.find_spec("pytest"), "run with pytest installed")
U = """import unittest
import orders
class Fees(unittest.TestCase):
    def test_rule(self):
        self.assertEqual(orders.fee(100), 0)
    def test_regular(self):
        self.assertEqual(orders.fee(99), 8)
"""
P = """from orders import fee
import pytest
@pytest.mark.parametrize("amount,expected",[(100, 0),(99, 8)])
def test_shipping(amount,expected):
    assert fee(amount)==expected
"""
OLD = "def fee(n):return 0 if n>100 else 8\n"
NEW = "def fee(n):return 0 if n>=100 else 8\n"


def inventory(path):
    return {
        str(p.relative_to(path)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in path.rglob("*")
        if p.is_file()
    }


class Acceptance(unittest.TestCase):
    def setUp(self):
        ctx = tempfile.TemporaryDirectory(prefix="review-fixture-")
        self.addCleanup(ctx.cleanup)
        self.t = Path(ctx.name)
        self.a = self.t / "old tree"
        self.b = self.t / "new tree"
        self.out = self.t / "out"
        for root, source in [(self.a, OLD), (self.b, NEW)]:
            (root / "tests").mkdir(parents=True)
            self.write(root, "orders.py", source)
            self.write(root, "tests/test_fee.py", U)

    def write(self, root, n, body):
        (root / n).write_text(body, encoding="utf8")

    def cases(self, both):
        for r in (self.a, self.b):
            self.write(r, "tests/test_fee.py", both)

    def launch(self, *args, expected=0):
        cmd = [sys.executable, "-I", "-B", str(TARGET), *map(str, args)]
        env = dict(os.environ, RECHECK_FAKE_PASSWORD="MUST_NOT_APPEAR")
        p = subprocess.run(cmd, capture_output=True, timeout=48, env=env)
        self.assertEqual(p.returncode, expected, (p.stdout, p.stderr))
        self.assertNotIn(b"MUST_NOT_APPEAR", p.stdout + p.stderr)
        return p

    def inspect(self, kind="VERIFIED", rc=0, *args):
        orig = [inventory(p) for p in [self.a, self.b]]
        self.launch(
            "check", self.a, self.b, "--out", self.out, "--repeat", "1", *args, expected=rc
        )
        self.assertEqual(orig, [inventory(p) for p in [self.a, self.b]])
        data = json.loads((self.out / "report.json").read_text("utf8"))
        self.assertEqual(kind, data["result"]["code"], data["result"])
        self.assertEqual(rc, data["result"]["exit_code"])
        self.assertNotIn("MUST_NOT_APPEAR", json.dumps(data))
        self.assertNotIn(str(self.t), json.dumps(data))
        self.assertTrue((self.out / "report.html").exists())
        return data

    def test_fix_and_repeat(self):
        d = self.inspect("VERIFIED", 0, "--repeat", "2", "--require-import", "orders")
        self.assertEqual([c["runs"] for c in d["cells"]], [2] * 4)

    def test_only_changed_test(self):
        self.write(self.b, "orders.py", OLD)
        self.write(self.b, "tests/test_fee.py", U.replace("100", "101"))
        self.inspect("ORIGINAL_FAILS", 1)

    def test_fixed_but_test_weakened(self):
        self.write(self.b, "tests/test_fee.py", U.replace("100", "101"))
        self.inspect("TEST_CHANGED", 1)

    def test_new_regression_test(self):
        self.write(self.a, "tests/test_fee.py", U.replace("100", "101"))
        self.inspect("NEW_TEST_PROVES", 0)

    def test_old_contract_changed(self):
        self.write(self.a, "orders.py", NEW)
        self.write(self.b, "orders.py", OLD)
        self.write(self.b, "tests/test_fee.py", U.replace("100", "101"))
        self.inspect("CONTRACT_CHANGED", 1)

    def test_all_green_without_repro(self):
        self.write(self.a, "orders.py", NEW)
        self.inspect("NO_REPRO", 2)

    def test_missing_case(self):
        self.write(self.b, "tests/test_fee.py", U.split("    def test_regular")[0])
        self.inspect("TEST_CHANGED", 1)

    def test_current_fails(self):
        self.write(self.b, "orders.py", OLD)
        self.inspect("FAILING", 1)

    def test_zero_selected(self):
        self.inspect("INCONCLUSIVE", 2, "--match", "unavailable_node")

    def test_cannot_import(self):
        self.write(self.b, "orders.py", "import _recheck_module_missing_\n")
        self.inspect("INCONCLUSIVE", 2)

    def test_changed_collection(self):
        self.cases(U + "if orders.fee(100) == 0: del Fees.test_regular\n")
        self.inspect("INCONCLUSIVE", 2)

    def test_skip(self):
        self.write(
            self.b,
            "tests/test_fee.py",
            U.replace("    def test_rule", "    @unittest.skip('later')\n    def test_rule"),
        )
        self.inspect("INCONCLUSIVE", 2)

    def test_loader(self):
        self.cases(
            U
            + "\ndef load_tests(loader,tests,pattern): return unittest.TestSuite([Fees('test_rule'), Fees('test_rule')])\n"
        )
        d = self.inspect("INCONCLUSIVE", 2)
        self.assertTrue(any(c["problem"] == "duplicate" for c in d["cells"]))

    def test_skip_user_output(self):
        self.cases(
            U
            + """
import os,pathlib
assert "RECHECK_FAKE_PASSWORD" not in os.environ
assert not pathlib.Path('.env').exists()
pathlib.Path('touch.tmp').write_text('temp', encoding='utf8')
print('MUST_NOT_APPEAR')
"""
        )
        self.write(self.a, ".env", "synthetic")
        self.inspect()

    def test_no_output_clobber(self):
        self.out.mkdir()
        self.write(self.out, "report.json", "previous")
        self.launch("check", self.a, self.b, "--out", self.out, expected=2)
        self.assertEqual((self.out / "report.json").read_text(), "previous")

    def test_invalid_paths(self):
        for arg in [
            ("--tests", "../tests"),
            ("--support", "tests/nested"),
            ("--tests", "/tmp"),
        ]:
            self.launch("check", self.a, self.b, "--out", self.out, *arg, expected=2)
        self.launch("check", self.a, self.b, "--out", self.b / "report", expected=2)
        self.assertFalse(self.out.exists())

    def test_origin(self):
        self.inspect("INCONCLUSIVE", 2, "--require-import", "json")

    def test_results_are_html_escaped(self):
        text = "<script>badExample()</script>"
        self.inspect("VERIFIED", 0, "--name", text)
        page = (self.out / "report.html").read_text("utf8")
        self.assertNotIn(text, page)
        self.assertIn("&lt;script&gt;", page)

    def test_probe_disagrees(self):
        file = self.t / "probe.json"
        file.write_text(
            json.dumps(
                [dict(module="orders", function="fee", args=[100], label="case", expected=7)]
            )
        )
        self.inspect("PROBE_FAILS", 1, "--probe", file)

    def test_invalid_probe(self):
        file = self.t / "probe.json"
        file.write_text("[{}]")
        self.launch("check", self.a, self.b, "--probe", file, "--out", self.out, expected=2)
        self.assertFalse(self.out.exists())

    def test_flaky(self):
        self.write(
            self.a, "orders.py", "import os\nif os.environ.get('HOME'):\n    x=1\n" + OLD
        )
        self.cases(
            U
            + "\nFees.test_rule.__name__='test_rule'\nFees.__qualname__ = __import__('os').path.basename(__import__('os').path.dirname(__import__('os').getcwd()))\n"
        )
        d = self.inspect("INCONCLUSIVE", 2, "--repeat", 2)
        self.assertEqual(d["cells"][0]["problem"], "unstable")

    def test_different_failure_reason(self):
        self.write(self.a, "orders.py", OLD + "\ndef quote(n):raise IndexError()\n")
        self.write(self.b, "orders.py", NEW + "\ndef quote(n):return 0\n")
        self.write(
            self.b, "tests/test_fee.py", U.replace("orders.fee(100)", "orders.quote(100)")
        )
        d = self.inspect("INCONCLUSIVE", 2)
        self.assertEqual(len(d["result"]["different_error"]), 1)

    def test_early_exit(self):
        self.write(self.a, "orders.py", "import os\nos._exit(0)\n")
        d = self.inspect("INCONCLUSIVE", 2)
        self.assertEqual(d["cells"][0]["problem"], "no_report")

    def test_no_baseline_failure_but_bad_probe(self):
        self.write(self.a, "orders.py", NEW)
        file = self.t / "probe.json"
        file.write_text(
            json.dumps(
                [dict(module="orders", function="fee", args=[80], label="case", expected=7)]
            )
        )
        self.inspect("PROBE_FAILS", 1, "--probe", file)

    def test_broken_probe(self):
        file = self.t / "probe.json"
        file.write_text(
            json.dumps(
                [
                    dict(
                        module="orders",
                        function="not_there",
                        args=[80],
                        label="case",
                        expected=7,
                    )
                ]
            )
        )
        self.inspect("INCONCLUSIVE", 2, "--probe", file)

    def test_no_pytest_in_stdlib(self):
        if importlib.util.find_spec("pytest"):
            self.skipTest("only when pytest is absent")
        self.inspect("INCONCLUSIVE", 2, "--runner", "pytest")

    def test_timeout(self):
        self.write(self.a, "orders.py", "import time\ntime.sleep(12)\n" + OLD)
        d = self.inspect("INCONCLUSIVE", 2, "--timeout", 1)
        self.assertEqual(d["cells"][0]["problem"], "timeout")

    @unittest.skipUnless(os.name == "posix", "POSIX link test")
    def test_link(self):
        (self.a / "link").symlink_to(self.a / "orders.py")
        self.launch("check", self.a, self.b, "--out", self.out, expected=2)
        self.assertFalse(self.out.exists())

    def test_src(self):
        for r in [self.a, self.b]:
            (r / "src").mkdir()
            (r / "orders.py").rename(r / "src/orders.py")
        self.inspect("VERIFIED", 0, "--require-import", "orders")

    @PYTEST
    def test_parametrize(self):
        self.cases(P)
        self.inspect("VERIFIED", 0, "--runner", "pytest")

    @PYTEST
    def test_version_metadata(self):
        self.cases(P)
        self.write(self.a, "setup.cfg", "[bumpversion]\ncurrent_version=1\n")
        self.write(self.b, "setup.cfg", "[bumpversion]\ncurrent_version=2\n")
        self.inspect("VERIFIED", 0, "--runner", "pytest")

    @PYTEST
    def test_config_drift(self):
        self.cases(P)
        self.write(self.b, "setup.cfg", "[tool:pytest]\naddopts = -q\n")
        d = self.inspect("INCONCLUSIVE", 2, "--runner", "pytest")
        self.assertEqual(d["config_drift"], ["setup.cfg"])

    @PYTEST
    def test_explicit_support(self):
        self.cases(P)
        self.write(self.b, "conftest.py", "# support\n")
        self.inspect("VERIFIED", 0, "--runner", "pytest", "--support", "conftest.py")

    @PYTEST
    def test_pytest_error(self):
        self.cases(P + "\ndef test_fixture(no_such_fixture): pass\n")
        self.inspect("INCONCLUSIVE", 2, "--runner", "pytest")

    @PYTEST
    def test_pytest_renamed_param(self):
        self.cases(P)
        self.write(self.b, "tests/test_fee.py", P.replace("100", "101"))
        self.inspect("TEST_CHANGED", 1, "--runner", "pytest")

    @PYTEST
    def test_pytest_skip(self):
        self.cases(P + "\n@pytest.mark.skip(reason='skip')\ndef test_later(): pass\n")
        self.inspect("INCONCLUSIVE", 2, "--runner", "pytest")


if __name__ == "__main__":
    unittest.main(verbosity=2)

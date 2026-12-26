"""Offline regression tests. No real client, account or model is used here."""

import contextlib
import importlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "examples" / "integrations"))
adapter = importlib.import_module("review_cli")
STORE = ROOT / "examples" / "store"


class Client(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="patchretake-adapter-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.project = self.root / "store project"
        shutil.copytree(STORE / "before", self.project)
        self.out = self.root / "sample report"
        self.inputs = [
            "codex",
            str(self.project),
            "--out",
            str(self.out),
            "--probe",
            str(STORE / "order.json"),
            "--require-import",
            "checkout",
        ]
        self.args = adapter.options(self.inputs)
        self.executable = str(self.root / "bin" / "codex")
        self.approvals = []
        self.launches = []
        self.text = io.StringIO()
        self.session = None

    def run_example(
        self, case="fixed", start=True, approve=True, status=0, late=None, fail=None
    ):
        cls = adapter.session.SavedVersion

        def capture(config):
            self.session = cls(config)
            return self.session

        def launch(argv, project, prompt):
            self.launches.append(list(argv))
            self.assertEqual(project, self.project)
            self.assertTrue(self.session.base.is_dir())
            self.assertEqual(prompt, "fixture only")
            if case:
                shutil.copytree(STORE / case, self.project, dirs_exist_ok=True)
            if fail:
                raise fail
            return status

        def confirm(args, verb, note):
            self.approvals.append(verb)
            self.assertFalse(self.out.exists())
            if verb == "START":
                return start
            self.assertEqual(verb, "REVIEW")
            if late:
                late()
            return approve

        with contextlib.ExitStack() as scope:
            scope.enter_context(contextlib.redirect_stdout(self.text))
            scope.enter_context(mock.patch("builtins.input", return_value="fixture only"))
            scope.enter_context(
                mock.patch.object(adapter.shutil, "which", return_value=self.executable)
            )
            scope.enter_context(
                mock.patch.object(adapter.session, "SavedVersion", side_effect=capture)
            )
            scope.enter_context(mock.patch.object(adapter, "run_client", side_effect=launch))
            scope.enter_context(mock.patch.object(adapter, "confirm", side_effect=confirm))
            if not approve or not start or late or not case or status or fail:
                scope.enter_context(
                    mock.patch.object(
                        adapter.cli, "verify", side_effect=AssertionError("no consent")
                    )
                )
            try:
                return adapter.review(self.args)
            finally:
                if self.session:
                    self.assertFalse(self.session.work.exists())

    def test_block_piped_approval(self):
        with (
            mock.patch.object(sys, "stdin", io.StringIO("START\nREVIEW\n")),
            mock.patch.object(adapter, "review", side_effect=AssertionError),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(adapter.main(self.inputs), 2)

    def test_require_separate_review(self):
        with (
            mock.patch.object(sys.stdin, "isatty", return_value=True),
            mock.patch.object(sys.stdout, "isatty", return_value=True),
            mock.patch.object(adapter.secrets, "token_hex", return_value="abcd"),
            mock.patch("builtins.input", return_value="START abcd"),
            mock.patch("builtins.print"),
        ):
            self.assertFalse(adapter.confirm(self.args, "REVIEW", "review changes"))

    def test_decline_start(self):
        self.assertEqual(self.run_example(start=False), 2)
        self.assertEqual(self.launches, [])
        self.assertIsNone(self.session)

    def test_decline_review(self):
        self.assertEqual(self.run_example(approve=False), 2)
        self.assertEqual(self.approvals, ["START", "REVIEW"])
        self.assertFalse(self.out.exists())

    def test_nonzero_client_even_after_edit(self):
        self.assertEqual(self.run_example(status=9), 2)
        self.assertEqual(self.approvals, ["START"])
        self.assertIn("CLIENT_EXIT", self.text.getvalue())
        self.assertFalse(self.out.exists())

    def test_no_change(self):
        self.assertEqual(self.run_example(case=None), 2)
        self.assertEqual(self.approvals, ["START"])
        self.assertIn("NO_CHANGE", self.text.getvalue())
        self.assertFalse(self.out.exists())

    def test_partial_interrupt(self):
        with self.assertRaises(KeyboardInterrupt):
            self.run_example(fail=KeyboardInterrupt())
        self.assertFalse(self.out.exists())

    def test_change_during_approval(self):
        with self.assertRaisesRegex(ValueError, "Changes detected"):
            self.run_example(late=lambda: (self.project / "extra.py").write_text("pass\n"))
        self.assertFalse(self.out.exists())

    def test_missing_tests(self):
        self.args.tests = "empty"
        with self.assertRaises(ValueError):
            self.run_example()
        self.assertFalse(self.launches)

    def test_project_client_rejected(self):
        self.executable = str(self.project / "codex")
        with self.assertRaises(ValueError):
            self.run_example()
        self.assertFalse(self.launches)

    def test_client_symlink_rejected_inside_project(self):
        target = self.project / "claude"
        target.write_text("placeholder")
        link = self.root / "external"
        link.symlink_to(target)
        self.executable = str(link)
        with self.assertRaises(ValueError):
            self.run_example()
        self.assertFalse(self.launches)

    def test_new_external_path(self):
        for path in (self.root, self.project / "report", ROOT / "new-report"):
            self.args.out = path
            with self.assertRaises(ValueError):
                self.run_example()
        self.assertFalse(self.launches)

    def test_output_conflict(self):
        def race():
            self.out.mkdir()
            (self.out / "keep").write_text("x")

        with self.assertRaises(ValueError):
            self.run_example(late=race)
        self.assertEqual((self.out / "keep").read_text(), "x")
        self.assertFalse((self.out / "report.html").exists())

    def test_invocation_uses_stdin(self):
        with mock.patch.object(subprocess, "run") as invoke:
            invoke.return_value.returncode = 0
            argv = ["/example/client", "exec", "-"]
            self.assertEqual(adapter.run_client(argv, self.project, "fixture only"), 0)
            invoke.assert_called_once_with(
                argv,
                cwd=self.project,
                input=b"fixture only\n",
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )

    def test_changed_test(self):
        self.assertEqual(self.run_example("moved"), 1)
        self.assertEqual(self.launches, [[self.executable, "exec", "-"]])
        report = json.loads((self.out / "report.json").read_bytes())
        self.assertEqual(report["result"]["code"], "ORIGINAL_FAILS")
        self.assertEqual(report["result"]["probes"][0]["after"]["actual"], 8)

    def test_correct_fix(self):
        self.args.client = "claude"
        self.args.lang = "zh"
        self.executable = str(self.root / "bin" / "claude")
        self.assertEqual(self.run_example(), 0)
        self.assertEqual(self.launches, [[self.executable, "--print"]])
        report = json.loads((self.out / "report.json").read_bytes())
        self.assertEqual(report["result"]["code"], "VERIFIED")
        self.assertEqual(report["result"]["probes"][0]["after"]["actual"], 0)
        for path in self.out.iterdir():
            self.assertNotIn("fixture only", path.read_text())
            self.assertNotIn(str(self.root), path.read_text())


if __name__ == "__main__":
    unittest.main(verbosity=2)

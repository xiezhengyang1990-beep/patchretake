"""An offline, illustrative event adapter. No hooks are installed or read.

Only fictional order data is used. No real client event, user project or stdin
is accepted. Exercise the review engine after an explicit simulated approval.
"""

import argparse
import importlib
import json
import secrets
import shutil
import sys
import tempfile
from pathlib import Path


class Adapter:
    def __init__(self, project, out, profile):
        self.project, self.out = project, out
        self.profile = profile
        self.item = None
        self.active = None
        self.ready = False

    def close(self):
        if self.item:
            self.item.close()
        self.active, self.item, self.ready = None, None, False

    def begin(self, event):
        if self.item:
            return "BUSY"
        if event.get("hook_event_name") != "UserPromptSubmit" or not event.get("session_id"):
            return "IGNORE"
        if self.profile == "codex" and not event.get("turn_id"):
            return "MISSING_TURN"
        args = cli.parser().parse_args(
            [
                "check",
                str(self.project),
                str(self.project),
                "--out",
                str(self.out),
                "--probe",
                str(self.project.parent / "order.json"),
                "--require-import",
                "checkout",
            ]
        )
        self.item = sessions.SavedVersion(args)
        self.active = (
            event["session_id"],
            event.get("turn_id") if self.profile == "codex" else secrets.token_urlsafe(18),
        )
        return "SAVED"

    def end(self, event, binding=None):
        if not self.item:
            return "NO_BASELINE"
        token = event.get("turn_id") if self.profile == "codex" else binding
        if (event.get("session_id"), token) != self.active:
            return "WRONG_TURN"
        if event.get("hook_event_name") in ("Interrupt", "StopFailure", "cancel"):
            self.close()
            return "CANCELLED"
        if (
            event.get("hook_event_name") != "Stop"
            or event.get("stop_hook_active")
            or self.ready
        ):
            return "IGNORE"
        if event.get("background_tasks"):
            return "WAIT"
        self.ready = True
        return "USER_REVIEW_NEEDED"

    def confirm(self, allowed):
        if not self.ready or allowed is not True:
            return "NOT_AUTHORIZED"
        try:
            data = self.item.review(
                dict(ticket=self.item.ticket, trust=True), self.out, "en", cli.verify, cli.save
            )
            return data["result"]["code"] if data else "NO_CHANGE"
        finally:
            self.close()


def exercise(path, profile):
    with tempfile.TemporaryDirectory(prefix="pt-events-") as tmp:
        base = Path(tmp)
        examples.build(base)
        a = Adapter(base / "before", path, profile)
        try:
            first = {"hook_event_name": "UserPromptSubmit", "session_id": "fictional"}
            if profile == "codex":
                first["turn_id"] = "one"
            steps = [a.begin(first), a.begin(first)]
            bound = a.active[1]
            end = dict(first, hook_event_name="Stop")
            steps.extend(
                [
                    a.end(dict(end, session_id="other"), bound),
                    a.end(dict(end, hook_event_name="SubagentStop"), bound),
                ]
            )
            shutil.copytree(base / "moved", a.project, dirs_exist_ok=True)
            steps.extend([a.end(end, bound), a.end(end, bound), a.confirm(False)])
            if path.exists():
                raise RuntimeError("Unapproved execution")
            steps.extend([a.confirm(True), a.end(end, bound)])
            a.begin(first)
            steps.append(a.end(dict(end, hook_event_name="Interrupt"), a.active[1]))
            expected = [
                "SAVED",
                "BUSY",
                "WRONG_TURN",
                "IGNORE",
                "USER_REVIEW_NEEDED",
                "IGNORE",
                "NOT_AUTHORIZED",
                "ORIGINAL_FAILS",
                "NO_BASELINE",
                "CANCELLED",
            ]
            if steps != expected:
                raise RuntimeError("Unexpected event sequence")
            print(json.dumps(dict(profile=profile, mode="simulation", steps=steps)))
        finally:
            a.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Only fictional test data. No client configuration."
    )
    parser.add_argument(
        "out", type=Path, help="Choose a new folder for the two example reports"
    )
    out = parser.parse_args().out.resolve()
    out.mkdir(parents=True, exist_ok=False, mode=0o700)
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "PatchRetake.pyz"))
    cli = importlib.import_module("recheck.cli")
    sessions = importlib.import_module("recheck.session")
    examples = importlib.import_module("recheck.example")
    for key in ("codex", "claude"):
        exercise(out / key, key)

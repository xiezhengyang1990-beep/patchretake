# PatchRetake

**Did the AI fix your Python code, or just change the test?**

PatchRetake saves your original tests and runs them again after the edit. In this example, all five revised tests pass. A customer still pays ¥8 for shipping on a ¥100 order because the test now checks ¥101.

[简体中文](README.zh-CN.md) · **0.3.0 preview** · Python 3.9+ · unittest and pytest

**[Try the shipping example in your browser](https://xiezhengyang1990-beep.github.io/patchretake/#en)** · [Read the two Python case studies](https://xiezhengyang1990-beep.github.io/patchretake/case-study.html) · [Inspect the recorded results](docs/replay-results.json)

No install or account needed for the interactive example. The Python app below checks your own project.

![In 16 seconds, compare a changed test with a real fix. The shipping fee on the same order is ¥8 or ¥0.](docs/demo.gif)

## Try it with a fictional order

Download the folder from **Code → Download ZIP** and unpack it. On a Mac with Python 3.9+, open `Start.command`. Or run this command in the extracted folder.

```sh
python3 -I -B PatchRetake.pyz ui
```

1. Choose **Try the one-folder walkthrough**. No project, API key or model needed.
2. Leave **Move the test input** selected and click **Review this change**. The revised tests pass 5/5. The original tests pass 4/5 and the customer still pays ¥8.
3. Choose **New check** and repeat with **Fix the shipping rule**. Both sets pass 5/5 on the new code. Shipping is ¥0.

[Compare all four outcomes](docs/example.html) by opening the downloaded HTML file in a browser, even without Python. The interface simulates the edits on a temporary store. It runs real tests.

The launchers are unsigned. Review the source before running it. The source command is `python3 -I -B . ui`. Each review writes HTML and JSON reports to a new folder under `~/PatchRetake Reports/`. Stop the local server with the button or Ctrl+C. It also stops after 30 idle minutes.

## Review a real fix in one folder

1. Choose **One folder** and select a trusted project. The Mac launcher lists sample folders first. Choose **Other folder…** or paste an absolute path.
2. Set the runner, interpreter and test directory under **Test settings**. An optional independent JSON expectation is frozen at this point. Choose **Save this version**. This copies files locally without executing the project.
3. Keep the page open. Edit the project in place. Wait for all writes to finish. Review and trust the changes before selecting **Trust and review this change**. Tests can use files and the network. Use an isolated environment with no credentials, production access or private data.
4. Read the report, then save a new starting point for the next turn. A no-change result keeps your starting point and runs no tests.

One saved version per local server, with a 30-minute lifetime. The copy includes eligible uncommitted changes. Other edits made in the same interval count too. The app cannot determine authorship. Discarding, finishing a review or stopping the server clears the temporary copy. Closing or refreshing the page attempts cleanup. Abrupt termination can leave temporary data behind. Stop and restart the service if the original tab is lost. There is no automatic project restore or commit.

[See the one-folder screen](docs/one-folder-en.jpg). This is the recommended workflow for an existing editor or AI chat. The app never installs hooks or starts an AI client.

**Optional CLI experiment** · [Review a single Codex CLI or Claude Code task](examples/integrations/README.md). The separate script asks before starting a client and again before running the tests. A real client uses its own account, permissions and billing. The integration was exercised against a local reply fixture with scripted edits. Live model editing and automatic hooks are unverified.

## What an ordinary test run misses

| Selected tests | Revised tests on old code | Same tests on new code |
| --- | ---: | ---: |
| Click 8.2.0 → 8.2.1 · `test_options.py` | 139/144 | 144/144 |
| more-itertools 11.0.2 → 11.1.0 · `NumericRangeTests` | 18/19 | 19/19 |

These are local checks of selected tests on published Python sources. The original tests passed on both versions. The revised tests reproduced failures on the older code. One-folder and two-folder runs agreed. The projects have no stated connection to PatchRetake.

## Two folders

Choose **Two versions** if the edit has already happened.

1. Prepare two trusted folders, each with the code and the tests from its own revision. Both should contain a separate `tests/` directory. Use a clean environment with no credentials, production access or customer data. **Running tests executes project code. It can read files and use the network. Temporary copies are not an OS sandbox.**
2. Choose **Browse** twice. The launchers also list the sample folders. For a quick positive check, choose `before` and `fixed`. Choose **Other folder…** or paste absolute paths for your own project. On macOS the native picker needs Swift and AppKit. Pasting works without the picker.
3. Open **Test settings** to select unittest or pytest. Supply a Python executable outside the two projects with both sets of dependencies installed. Use **Require local module** for an import such as `checkout` to confirm that it loaded from the copy. Review test settings before swapping any support files.
4. Confirm you trust the code and select **Check both versions**.

| Suite | Old code | New code |
| --- | --- | --- |
| Original | Could the failure be reproduced? | Does the original requirement still hold? |
| Revised | Would the revised suite catch the old behavior? | What would an ordinary test run show? |

Each cell runs twice by default unless the first run cannot complete. The report compares test IDs, results and exception types. Counts are per run. Missing tests can reflect a rename. A legitimate requirement change can also break an old test. Only a human can confirm intent and decide whether to ship.

## Command line

```sh
python3 -I -B PatchRetake.pyz demo --lang en --case moved --out review-one
python3 -I -B PatchRetake.pyz check examples/store/before examples/store/fixed \
  --require-import checkout --probe examples/store/order.json --lang en --out review-two
```

Use a fresh output path outside both snapshots each time. The first command deliberately exits 1. The second exits 0. Other samples are `weaker` (correct code, weaker test) and `rule` (changed policy).

```sh
python3 -I -B PatchRetake.pyz check /work/old /work/new \
  --runner pytest --python /work/review-env/bin/python --tests tests \
  --match test_checkout.py --require-import shop.checkout --lang en --out review-three
```

- `--match` selects test IDs by case-sensitive substring **after collection**. A module outside the filter can still break collection. `--pattern` controls unittest file discovery. pytest disables plugin autoload and clears addopts. Project conftest files can still execute.
- `--support` moves an additional project-relative fixture or configuration path with the tests. Repeat as needed. Only move reviewed files, never the code under evaluation. Different pytest settings trigger a warning until reviewed. Both revisions share the same interpreter and dependencies.
- `--probe` accepts an independent JSON array of 1–12 inputs up to 64 KiB. See [order.json](examples/store/order.json). Supply a local module, a synchronous top-level function, optional args and kwargs, a label, and an expected JSON value. Optional views are `len`, `list` and `reverse_list`. Only use deterministic, side-effect-free examples. The caller supplies the expectation.
- `--repeat` accepts 1–5. `--timeout` sets the per-worker limit in seconds from 1 to 3600, default 90. A timeout, unstable result, missing test suite, skipped test, setup error or unresolved configuration change prevents a positive verdict.
- `ui --no-open` prints a local link. Keep the link private. `--workspace DIR` lists at most 200 direct, non-hidden, non-symlink child directories. `--reports DIR` specifies the output root. The UI starts in English. Use `--lang zh` for Chinese. CLI check and demo default to Chinese, with `--lang en` for English.

| Exit | Read it as |
| --- | --- |
| 0 | Evidence in the selected scope. One or more new tests fail on the old code and both suites pass on the new code. |
| 1 | Inspect a failure, a conflicting expectation, a missing test, weaker coverage or an independent example. |
| 2 | Insufficient evidence or invalid input. Invalid inputs can stop before a report exists. |

Use plain Python projects with separate tests, in a flat or src layout. Limits per snapshot are 16,000 files, 150 MiB total, 20 MiB per file. The copier skips common credentials, environments and build artifacts, and rejects remaining links and special files. It cannot identify all sensitive material. Inspect the report for test IDs and example data before sharing. The UI sends paths to the process on this Mac. PatchRetake itself has no cloud service, telemetry or dependency installer.

Tested on macOS arm64 with Python 3.9 and 3.13. Other platforms have not been verified. A report applies to the selected tests only. It cannot determine who wrote the patch or certify a release.

## Rebuild and check

```sh
python3 -I -B build.py local-copy.pyz
RECHECK_TARGET="$PWD/local-copy.pyz" python3 -I -B spec/test_cli.py
RECHECK_TARGET="$PWD/local-copy.pyz" python3 -I -B spec/test_ui.py
RECHECK_TARGET="$PWD/local-copy.pyz" python3 -I -B spec/test_session.py
python3 -I -B spec/test_client.py
```

Run these checks in both a standard-library environment and a pytest environment for full conditional coverage. The UI tests bind only to loopback. The packaged Python archive can be inspected as a ZIP. The client tests run offline using the included `PatchRetake.pyz` and simulated processes.

## A useful reply

Which test, if any, changed your decision about a fix? A short account with fictional inputs helps. Keep private source, reports, credentials and customer data on your own machine.

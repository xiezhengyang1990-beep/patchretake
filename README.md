# PatchRetake

[简体中文](README.zh-CN.md) · Python 3.9+ · local preview 0.2.0

**All five tests pass. A customer still pays ¥8 too much.**

In this fictional example, a coding assistant moves a shipping test from ¥100 to ¥101. The order at the free-shipping threshold now slips through. Run the original test against the edited code. Would you accept the fix?

![A 16-second replay shows 5 of 5 revised tests passing, 4 of 5 original tests passing and an unexpected ¥8 delivery fee.](docs/demo.gif)

[Open the example report](docs/example.html) in a browser after downloading the folder. The order is fictional. The figures come from executing both versions.

## Try the example

**Mac** · Unpack the folder. Open `Start.command` and choose **Run the example**. The Chinese launcher is `启动验收.command`. The Mac needs a working Python 3.9 or later. The scripts are unsigned. If local policy blocks a launcher, review the source and use the command below in a trusted environment.

**Terminal** · From this folder, run one command. No package installation, model or account is required for the sample.

```sh
python3 -I -B PatchRetake.pyz ui
```

**Prefer source?** Run `python3 -I -B . ui`. The sample runs Python code locally. The HTML and JSON reports go into a new folder under `~/PatchRetake Reports/`. Stop the local server with the button or Ctrl+C. It also stops after 30 idle minutes. The saved HTML works offline and has a language switch.

## Check your own patch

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
```

Run these checks in both a standard-library environment and a pytest environment for full conditional coverage. The UI tests bind only to loopback. The packaged Python archive can be inspected as a ZIP. The internal module is still named `recheck`.

## A useful reply

Which test, if any, changed your decision about a fix? A short account with fictional inputs helps. Keep private source, reports, credentials and customer data on your own machine.

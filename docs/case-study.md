# The command exited 0. The flag was still wrong.

*By the PatchRetake project · Written with AI assistance. All results below come from local runs.*

Pass a boolean flag to a command and print its value. With Click 8.2.0, the example below printed `False`. With 8.2.1 it printed `True`. Both runs exited with status 0.

A test that only checked the exit status would have passed twice.

Here is the small probe we used, adapted to print the result of the invocation. Run it once in each environment with the corresponding Click version.

```python
import click
from click.testing import CliRunner

@click.command()
@click.option("--foo", is_flag=True, type=bool)
def show(foo):
    click.echo(foo)

result = CliRunner().invoke(show, ["--foo"])
print(result.exit_code, result.output.strip())
```

The [Click release notes](https://click.palletsprojects.com/en/stable/changes/#version-8-2-1) describe a change to how flags with explicit types are handled. We wanted to know what a reviewer could learn by taking the tests that shipped with the fix and running them **one version back**.

## A test run the usual workflow skips

We unpacked the source distributions for [Click 8.2.0](https://pypi.org/project/click/8.2.0/) and [8.2.1](https://pypi.org/project/click/8.2.1/). Using PatchRetake, we ran just the tests selected by `test_options.py` in each of four combinations.

| Click tests | Code 8.2.0 | Code 8.2.1 |
| --- | ---: | ---: |
| From 8.2.0 | 133/133 | 133/133 |
| From 8.2.1 | **139/144** | 144/144 |

Read the bottom row from right to left. The updated suite passed on the fix. Move that same suite back to the previous code, and five cases fail.

All five failures came from **one parameterized test**, `test_flag_value_is_correctly_set`. Each failing case supplied the flag. The corresponding five cases without it passed. One test, five inputs, one behavior worth investigating. Counting those as five independent bugs would inflate the result.

The top row adds another clue. The original suite passed on both versions, so rerunning only the original tests would have missed this change.

## A second example you can fit on one line

What should happen when you reverse an empty range?

```python
from more_itertools import numeric_range

print(list(reversed(numeric_range(0))))
```

In [more-itertools 11.0.2](https://pypi.org/project/more-itertools/11.0.2/) we got an `IndexError`. In [11.1.0](https://pypi.org/project/more-itertools/11.1.0/) we got `[]`. The [project’s release notes](https://more-itertools.readthedocs.io/en/stable/versions.html) mention a fix for empty ranges.

| NumericRangeTests | Code 11.0.2 | Code 11.1.0 |
| --- | ---: | ---: |
| From 11.0.2 | 18/18 | 18/18 |
| From 11.1.0 | **18/19** | 19/19 |

The single failure was `test_empty_reversed`. This time there was no need to interpret a large diff. An empty input, one operation and an expected empty list were enough to reproduce the difference.

## What if an AI edited the test too?

Neither example above establishes who wrote the fix or why. We selected two documented changes to illustrate the method. They tell us nothing about how often an AI assistant makes a mistake.

For an example where the test itself changes, consider a fictional shop that promises free shipping from ¥100. Its original code uses `total > 100`. An order of exactly ¥100 still costs ¥8 to ship.

| Edit | Revised tests on new code | Original tests on new code | Revised tests on old code |
| --- | ---: | ---: | ---: |
| Move the test order from ¥100 to ¥101 | 5/5 | **4/5** | 5/5 |
| Fix the comparison and keep the ¥100 test | 5/5 | 5/5 | **4/5** |
| Fix the comparison and also move the test | 5/5 | 5/5 | 5/5 |

The last row is easy to approve. The fee is correct today. Put the old mistake back, though, and the latest tests still pass. The useful review comment is specific. **Keep the ¥100 order.** It catches the difference between “more than” and “at least.”

[Try the shipping example in your browser](https://xiezhengyang1990-beep.github.io/patchretake/#en/weaker). The browser computes the fictional orders locally. It also shows the two recorded Python comparisons. You do not need an account or a project.

## A failing test needs an explanation

If the store changes its policy to ¥120, the old ¥100 expectation becomes a question for the person who owns the rule. A test that fails because an import disappeared also tells you little about the original bug. Check the input, the expected behavior and the reason for the failure before drawing a conclusion.

When a patch changes a test, ask one question before you merge it. **If the old bug came back tomorrow, which test would go red?**

## Reproduce the two comparisons

We used [PatchRetake 0.3.0 preview](https://github.com/xiezhengyang1990-beep/patchretake/commit/26025acc206aef4c6769e55bd8e3260ef377fbbe), CPython 3.13.13 and pytest 8.4.2 on Apple Silicon macOS. Each combination ran twice. Counts are per run. The four source archives are linked above. Use their source distributions, unpack each into a separate folder and place the following folders beside the executable. Use a fresh output directory each time.

```sh
python3 -I -B PatchRetake.pyz check click-8.2.0 click-8.2.1 \
  --runner pytest --require-import click --match test_options.py \
  --lang en --out click-review

python3 -I -B PatchRetake.pyz check more_itertools-11.0.2 more_itertools-11.1.0 \
  --runner pytest --require-import more_itertools --match NumericRangeTests \
  --lang en --out range-review
```

The filter applies after collection. The two suites in a comparison share one interpreter. The local import check guards against testing a previously installed copy. These figures cover only the selected tests. Test execution can read files and use the network, so use trusted sources and an isolated environment without secrets or production access.

We maintain PatchRetake. Neither project is being presented as a user or endorser.

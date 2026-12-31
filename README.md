# manyan-kernel

A Jupyter kernel that model checks TLA+ specifications, written in notebook cells, with [Manyan](https://github.com/soasme/manyan).

[![PyPI](https://img.shields.io/pypi/v/manyan-kernel)](https://pypi.org/project/manyan-kernel/)
[![ci](https://github.com/soasme/manyan-kernel/actions/workflows/ci.yml/badge.svg)](https://github.com/soasme/manyan-kernel/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](https://github.com/soasme/manyan-kernel/blob/main/LICENSE)

## A session

You have a 3 gallon jug and a 5 gallon jug, and you must measure exactly 4 gallons. A module cell states the puzzle, and `%check` asks whether the big jug can ever hold 4.

```
In [1]:  ---- MODULE DieHard ----
         EXTENDS Integers
         VARIABLES small, big
         Init == small = 0 /\ big = 0
         FillBig == big' = 5 /\ small' = small
         EmptySmall == small' = 0 /\ big' = big
         BigToSmall == LET poured == IF big + small > 3 THEN 3 - small ELSE big
                       IN big' = big - poured /\ small' = small + poured
         Next == FillBig \/ EmptySmall \/ BigToSmall
         NotSolved == big # 4
         ====

         defined small, big, Init, FillBig, EmptySmall, BigToSmall, Next, NotSolved

In [2]:  %check
         INIT Init
         NEXT Next
         INVARIANT NotSolved

         manyan version 0.39.0
         Finished computing initial states: 1 distinct state generated.
         Error: Invariant NotSolved is violated.
         Error: The behavior up to this point is:
         (the trace is shown below)
         22 states generated, 8 distinct states found, 0 states left on queue.
         The depth of the complete state graph search is 7.
```

The invariant `NotSolved` fails, so the counterexample is the solution. The kernel shows it as a table, with each variable that a step changed in bold:

| # | action | small | big |
|---|---|---|---|
| 1 | Init | 0 | 0 |
| 2 | FillBig | 0 | **5** |
| 3 | BigToSmall | **3** | **2** |
| 4 | EmptySmall | **0** | 2 |
| 5 | BigToSmall | **2** | **0** |
| 6 | FillBig | 2 | **5** |
| 7 | BigToSmall | **3** | **4** |

## Install

You need Python 3.10 or later and a Jupyter front end such as JupyterLab.

```sh
pip install jupyterlab manyan-kernel
python -m manyan_kernel install --user
jupyter lab
```

The second command registers the kernel with Jupyter as "TLA+ (Manyan)". Use `--sys-prefix` instead of `--user` to register it in the current virtual environment only.

The model checker comes with the install. `manyan-kernel` depends on the [`manyan`](https://pypi.org/project/manyan/) package from PyPI, which ships the `manyan` executable for Linux, macOS and Windows. The kernel runs that executable, so you do not install Manyan by hand.

## Quick start

1. Run `jupyter lab` and choose **TLA+ (Manyan)** in the launcher.
2. Run this cell. It defines a counter that never stops.

   ```tla
   VARIABLE n
   Init == n = 0
   Next == n' = n + 1
   Small == n < 3
   ```

   The kernel answers `defined n, Init, Next, Small`.
3. Run this cell. The lines after `%check` tell Manyan what to check.

   ```
   %check
   INIT Init
   NEXT Next
   INVARIANT Small
   ```

   Manyan reports `Error: Invariant Small is violated.` and the kernel shows the four states that lead there:

   | # | action | n |
   |---|---|---|
   | 1 | Init | 0 |
   | 2 | Next | **1** |
   | 3 | Next | **2** |
   | 4 | Next | **3** |

4. Change the invariant. Run `Small == n < 10` and then `%check` again with the same lines. The kernel replaces `Small` and checks the new one.

## Magics

A magic is a cell whose first line starts with `%`. Each one below has an example.

| Magic | What it does | Example |
|---|---|---|
| `%check [options]` | Model checks the module. The lines after it are the config of this check. | `%check -workers 2` |
| `%%cfg` | Sets the config for later `%check` cells and the `CONSTANT` lines for `%eval`. | `%%cfg`<br>`INIT Init`<br>`NEXT Next` |
| `%simulate [num=N] [options]` | Checks `N` random behaviors, 10 by default, instead of all of them. | `%simulate num=5 -depth 20 -seed 1` |
| `%eval EXPR` | Shows the value of an expression. A cell with only an expression does the same. | `%eval Len(<<1, 2>>)` |
| `%trace [text]` | Shows the last counterexample again, as plain text if asked. | `%trace text` |
| `%version` | Shows the versions of the kernel and of Manyan. | `%version` |
| `%reset` | Empties the module, the config and the last counterexample. | `%reset` |

The [guide](https://github.com/soasme/manyan-kernel/blob/main/docs/guide.md) gives every option and real output for each magic.

## How cells build a module

The kernel keeps one TLA+ module for the whole notebook. It is named `Notebook` and extends `Integers`, `Sequences`, `FiniteSets` and `TLC`.

* A cell of definitions, such as `Inc(n) == n + 1`, `VARIABLE x` or `CONSTANT N`, adds them to the end of the module.
* A cell that defines a name again replaces the old definition where it stood. Definitions below it keep working and need no new run.
* A cell that fails changes nothing. The kernel checks the whole module with Manyan before it keeps a cell, and the error names the line and column in the cell:

  ```
  In [7], line 1, col 17:
      Twice(n) == n + Missing
                      ^
  Unknown operator: `Missing'.
  ```

* A cell that holds `---- MODULE Name ----` through `====` replaces the module. Later definitions go into it.

## Config and Manyan options

`%check` needs a config that says which formulas to check. Give it in one of three ways, listed from the strongest.

1. The lines after `%check` are the config of that check alone.
2. A `%%cfg` cell sets the config for every `%check` that has no lines of its own.
3. With neither, the kernel uses `SPECIFICATION Spec` if the module defines `Spec`, else `INIT Init` and `NEXT Next`.

```
%%cfg
CONSTANT N = 3
INIT Init
NEXT Next
INVARIANT Safe
```

Options on the `%check` line go to Manyan as written, for example `%check -deadlock -timeout 60`. Without `-workers`, the kernel adds `-workers auto`. The [Manyan manual](https://github.com/soasme/manyan/blob/main/docs/manual.md) lists all options.

## Limits

* The project is pre-1.0. Magics, messages and Python names can change between versions.
* CI tests Linux and macOS with Python 3.10 to 3.13. Windows is not supported, because the interrupt uses POSIX signals.
* A notebook has one module. A definition has to start at column 0, and a line that starts no definition continues the one above it. A cell of definitions followed by an expression is an error, so put the expression in its own cell.
* The kernel does not parse TLA+. Manyan judges each cell, so an error message is Manyan's.
* Completion knows the names in the module, the TLA+ keywords, some standard operators and the magics. There is no syntax highlighting.
* `%check` options go to Manyan unchanged. With `-allow-io`, a specification can run programs and read and write files, so open a notebook you did not write with the care you give a Python notebook.
* The kernel runs model checks and simulations. It does not run proofs.

## Documentation

* The [guide](https://github.com/soasme/manyan-kernel/blob/main/docs/guide.md) covers cells, the module, every magic with its options and output, traces, errors, interrupt and restart.
* The [design notes](https://github.com/soasme/manyan-kernel/blob/main/docs/design.md) say how the code follows the design spec in TLA+.
* The [testing page](https://github.com/soasme/manyan-kernel/blob/main/docs/testing.md) lists the test layers, how to run each, and what is not tested.
* The [docs index](https://github.com/soasme/manyan-kernel/blob/main/docs/index.md) is a map of the docs.
* The [demo notebook](https://github.com/soasme/manyan-kernel/blob/main/examples/demo.ipynb) solves the Die Hard puzzle and keeps its outputs.
* The [changelog](https://github.com/soasme/manyan-kernel/blob/main/CHANGELOG.md) and the [security policy](https://github.com/soasme/manyan-kernel/blob/main/SECURITY.md).

## Contributing

Open an issue before a big change. A change to what the kernel does starts in the design spec `specs/kernel/Kernel.tla`, then the code follows. `make test` runs everything and needs [uv](https://docs.astral.sh/uv/), `make` and Java 11 or later. [CONTRIBUTING.md](https://github.com/soasme/manyan-kernel/blob/main/CONTRIBUTING.md) has the steps.

## License

[MIT](https://github.com/soasme/manyan-kernel/blob/main/LICENSE).

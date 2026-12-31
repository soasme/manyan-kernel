# manyan-kernel

A Jupyter kernel for TLA+. A cell is TLA+ or a magic; the kernel checks it with
[Manyan](https://github.com/soasme/manyan), the TLC-compatible model checker.

```
In [9]:  %check
         INIT Init
         NEXT Next
         INVARIANT NotSolved
Out:     Error: Invariant NotSolved is violated.
         # | action     | small | big
         1 | Init       |   0   |   0
         2 | FillBig    |   0   | * 5
         3 | BigToSmall | * 3   | * 2
         4 | EmptySmall | * 0   |   2
         5 | BigToSmall | * 2   | * 0
         6 | FillBig    |   2   | * 5
         7 | BigToSmall | * 3   | * 4
         (* marks a variable the step changed)
```

(In a notebook it is a table, with the changed cells in bold.)

The [demo notebook](examples/demo.ipynb) solves the *Die Hard* jug puzzle, with its outputs.

**Status.** This is a pre-1.0 project: magics, messages and Python names can change
between versions. It is not on PyPI yet. It is developed and tested on Linux; the CI for
Linux and macOS in [ci/github-workflows/ci.yml](ci/github-workflows/ci.yml) has not run yet,
so macOS and Windows are unchecked.

## Install

You need Python 3.10 or later. [`manyan`](https://pypi.org/project/manyan/) comes as a
dependency, with its own executable.

```sh
git clone https://github.com/soasme/manyan-kernel
cd manyan-kernel
pip install .
python -m manyan_kernel install --user      # or --sys-prefix, for a virtualenv
jupyter lab                                  # choose "TLA+ (Manyan)"
```

`python -m manyan_kernel install [--user | --sys-prefix | --prefix DIR]` writes the
kernelspec `manyan`. The kernel runs the Python it was installed with.

## The cells

The kernel keeps one module for the notebook, `Notebook`, which extends `Integers`,
`Sequences`, `FiniteSets` and `TLC`. Each cell is one of these:

| Cell | What it does |
|---|---|
| Definitions: `Inc(n) == n + 1`, `VARIABLE x`, `CONSTANT N`, `RECURSIVE F(_)`, `ASSUME ...`, `INSTANCE M`, `EXTENDS Bags` | Adds them to the module. A name defined again **replaces** the old definition where it stood, so what comes after it keeps working. |
| A module: `---- MODULE Name ---- ... ====` | Becomes the notebook's module. Later definitions are added to it. |
| An expression: `Inc(41)` | Shows its value. |
| A magic, below | |

A cell that fails (a syntax error, an unknown operator, a cycle) **leaves the module as
it was**. The error says where, in terms of the cell:

```
In [4], line 2, col 15:
    Inc(n) == n + Missing
                  ^
Unknown operator: `Missing'.
```

A module file beside the notebook can be extended: `EXTENDS MyLib` finds `MyLib.tla` in
the directory the kernel was started in.

## Magics

| Magic | What it does |
|---|---|
| `%check [options]` | Model checks the module with Manyan. The lines after `%check` are the config of this check. With none, the config set by `%%cfg`; with none of that, `SPECIFICATION Spec` if the module has a `Spec`, else `INIT Init` and `NEXT Next`. Manyan's own output streams into the cell as it is written. A counterexample is shown as a table of states, the variables each step changed marked (HTML, Markdown, and plain text). `options` are [Manyan's](https://github.com/soasme/manyan/blob/main/docs/manual.md), as `-workers 2`, `-timeout 60`, `-deadlock`; the default is `-workers auto`. |
| `%%cfg` | A cell whose lines are the config for the `%check` cells that follow, and the `CONSTANT` lines for `%eval`. |
| `%simulate [num=N] [options]` | Checks `N` random behaviors (10 by default), as `%check` does, with the `-depth D` and `-seed S` of Manyan. |
| `%eval EXPR` | The value of an expression, as a cell that is only an expression does. It may span lines. The module's variables are 0 in it. |
| `%trace [text]` | Shows the last counterexample again, as plain text if asked. |
| `%version` | The versions of the kernel and of Manyan. |
| `%reset` | Empties the module, the config and the last counterexample. |

A comment before a magic is allowed. A check that finds a violation is a cell that
worked, not an error: the cell is an error when Manyan refuses the module or the config.

## Interrupt, restart, completion

* **Interrupt** (the stop button) ends the running check, and only that: the cell ends with a
  `KeyboardInterrupt` error, the output so far is kept, and the kernel stays usable. An
  interrupt sent to an idle kernel does nothing.
* **Restart** ends the kernel and its Manyan process, and starts again with an empty module and
  `In [1]`.
* **Tab** completes the names of the module, TLA+ keywords, standard operators and magics.
  **Shift-Tab** shows the definition of an operator, and where it was made.

`MANYAN_KERNEL_DIR=/some/dir` keeps the files the kernel gives Manyan, in `/some/dir/kernel-PID`,
to look at them.

## How it is made

The kernel follows a [design spec in TLA+](specs/kernel/README.md), which Manyan and TLC check:
exactly one reply per request, execution counts that increase, a failing cell that leaves the
module as it was, a check that is a process that an interrupt stops and a restart ends, and
output that is never lost. The [design notes](docs/design.md) say how the code follows it, and
[testing](docs/testing.md) how it is tested: unit, protocol (a real kernel driven with
`jupyter_client`), golden notebooks checked against TLC, and a mutation run.

## Develop

```sh
make test          # lint, types, unit, protocol and golden tests, the design spec (needs Java for TLC)
make check-specs   # the design spec in Manyan alone
make bless         # write tests/cells/*.out from a kernel, each %check checked against TLC
make mutants       # mutation testing of the cell-module logic
```

See [CONTRIBUTING.md](CONTRIBUTING.md). MIT license.

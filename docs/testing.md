# Testing

`make test` runs everything: `ruff`, `ty`, the unit tests, the protocol tests, the golden tests with TLC as the reference checker, and the design spec in Manyan and in TLC. It needs [uv](https://docs.astral.sh/uv/), `make`, `curl` and Java 11 or later. On first use it downloads `tla2tools.jar` into `.tools/` and checks it against a pinned checksum.

| Layer | Where | Count | Command |
|---|---|---|---|
| Unit | `tests/test_module.py`, `test_cells.py`, `test_errors.py`, `test_render.py`, `test_complete.py`, `test_checker.py` | 83 tests | `make test-unit` |
| Protocol | `tests/test_protocol.py` | 17 tests | `make test-protocol` |
| Golden | `tests/cells/*.cells`, `*.ipynb` and their `.out` files | 10 notebooks | `make test-golden` |
| Design spec | `specs/kernel/*.cfg` | 12 configs | `make check-specs` and `make check-specs-tlc` |
| Mutation | `src/manyan_kernel/module.py` | 331 mutants | `make mutants` |

`make lint` runs `ruff check` and `ruff format --check`. `make types` runs `ty check src`.

## Unit tests

They test the parts that do no input or output and need no kernel: the module that cells build, what a cell is, error places, tables and completion. `test_checker.py` tests the batching of Manyan's output with a fake process that writes without pause.

```sh
make test-unit
uv run pytest tests/test_module.py
```

## Protocol tests

Each test starts a real kernel as Jupyter does, drives it with `jupyter_client`, and checks a property of the design spec on its messages.

* A failing cell leaves the module as it was.
* A redefinition replaces the operator where it stood, and a redefinition that would make a cycle is refused.
* A module cell replaces the module, and a failing one does not.
* An interrupt ends a running check within seconds, keeps the lines written, leaves no Manyan process, and the next cell runs.
* An interrupt of an idle kernel is dropped.
* A restart ends the check, and the count begins at 1.
* A check killed from outside is an error and the kernel stays.
* 3000 lines of output arrive once, in order, before `idle`.

After each test, `harness.check_protocol` checks the execution counts and the message order of every cell the test ran.

```sh
make test-protocol
uv run pytest tests/test_protocol.py -k interrupt
```

A timing bug may show only on a loaded machine. To repeat one test on a single core on Linux, pin it with `taskset`:

```sh
taskset -c 0 uv run pytest tests/test_protocol.py -k keeps_the_lines
```

## Golden tests

A golden test runs `tests/cells/NAME.cells` or `NAME.ipynb` in a real kernel. In a `.cells` file, a line `#%%` separates cells. The messages of each cell, which are the output, the result, the table, the error and the reply, become `NAME.out`. The test blanks versions, times, seeds and directories, and requires the same text.

With TLC, each `%check` that worked is also run on TLC, on the files the kernel gave Manyan. TLC is the reference. Its verdict must be Manyan's: the invariant violated, a deadlock, a property violated, or no error with the same state counts. `make test-golden` does this. `%simulate` is random, so it has no TLC check.

```sh
make test-golden
uv run pytest tests/test_golden.py -k diehard        # without TLC
make bless                                           # write all .out files
make bless NAME=diehard                              # write one
```

After a change on purpose, run `make bless` and read the diff of the `.out` files before you commit. `bless` also runs TLC, so it fails if TLC disagrees. `tests/cells/demo.ipynb` is a copy of the notebook in `examples/`.

## Design spec

`specs/kernel/Kernel.tla` has 3 configs of properties that must hold and 9 hunts. A hunt seeds one defect and has a line `\* expect: NAME violated`. The check must find that violation. [Design](design.md) lists the properties.

```sh
make check-specs          # in Manyan
make check-specs-tlc      # in Manyan, and in TLC, which must say the same
```

## Mutation tests

`make mutants` changes `src/manyan_kernel/module.py` in small ways, one at a time, and runs `tests/test_module.py` on each change. A test must fail on each mutant. The module is the logic that builds the notebook's module from cells.

```sh
make mutants
uv run mutmut results     # the mutants that survived
```

At the time of writing, 320 of 331 mutants are caught. The 11 that survive do what the original does, so no test can tell them apart:

| Mutant | Why nothing changes |
|---|---|
| `rstrip("S")` as `rstrip("XXSXX")` in `_keys` | `VARIABLES` loses its `S` either way, because the keyword has no `X`. |
| `t if len(pairs) > 1` as `... or True` or `>= 1` in `_keys` | For one name, the text of `RECURSIVE F(_)` is the text of the line. |
| `strip(" =")` as `strip("XX =XX")` in `_keys` | The key of `ASSUME Name ==` is the same unless the name begins or ends with `X`. |
| `start = 0` as `1` in `_split_commas` | The text after a keyword starts with a space, which is dropped anyway. |
| `depth +=` as `-=`, `"(["` as `"XX(["` and `")]"` as `"XX)]XX"` in `_split_commas` | A comma splits only at depth 0. Counting every bracket down returns to 0 as counting up does, and `XX` adds no character the text has. |
| `m[0]` as `m[1]` in `take_extends` | Only the line breaks of the match are kept, and the group has the same ones. |
| `count("\n", 0, ...)` as `count("\n", None, ...)` in `parse_module` | `None` means the start. |
| `Module(name, extends, ())` as `Module(name, extends, )` in `parse_module` | The default is `()`. |

## What is not tested

* Windows. CI runs Linux and macOS.
* Python versions other than 3.10 to 3.13, and Manyan versions other than the one in `uv.lock`. `pyproject.toml` allows later Manyan versions.
* Notebook front ends. JupyterLab and VS Code are not driven. The tests send the same messages with `jupyter_client`.
* A kernel killed with SIGKILL. Jupyter ends the process group, and the restart test covers the usual way.
* The installed package from PyPI. The release workflow builds the wheel, installs it into a clean virtual environment and checks that Jupyter lists the kernel.
* The spec's model is small. It checks 3 requests, 2 lines of output, 1 interrupt and 1 restart.

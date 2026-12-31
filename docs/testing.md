# Testing

`make test` runs it all: `ruff`, `ty`, the unit tests, the protocol tests, the golden tests
with TLC as the oracle, and the design spec in Manyan and in TLC.

| What | Where | How many |
|---|---|---|
| Unit | `tests/test_module.py`, `test_cells.py`, `test_errors.py`, `test_render.py`, `test_complete.py` | 80 |
| Protocol | `tests/test_protocol.py`: a real kernel and `jupyter_client` | 17 |
| Golden | `tests/cells/*.cells`, `*.ipynb` and their `.out` | 10 |
| Design spec | `specs/kernel/*.cfg`: 3 safe configs and 9 hunts | 12 |
| Mutation | `make mutants`: `mutmut` on `module.py` | 331 mutants |

## Protocol tests

Each starts a kernel as Jupyter does and checks a property of the design spec on its messages:
a failing cell leaves the module as it was; a redefinition replaces; interrupt ends a running
check within seconds, keeps the lines written, leaves no Manyan process, and the kernel runs
the next cell; an interrupt of an idle kernel is dropped; a restart ends the check and the
count begins at 1; a check killed from outside is an error and the kernel stays; 3000 lines
arrive once, in order, before `idle`. After each test, the execution counts and the message
order of every cell it ran are checked (`harness.check_protocol`).

## Golden tests

`tests/cells/NAME.cells` (cells apart by a line `#%%`) or `NAME.ipynb` is run in a kernel; each
cell's messages (output, result, display, error, reply) become `NAME.out`, with versions, times
and seeds blanked. `make bless` rewrites them. With TLC (`make test` has it), each `%check` of
a cell that worked is also run on TLC, on the files the kernel gave Manyan, and TLC's verdict
(the invariant violated, deadlock, a property, or no error with its counts) must be Manyan's.
`%simulate` is random and has no oracle. `demo.ipynb` is the notebook of `examples/`.

## Mutation

`make mutants` mutates `src/manyan_kernel/module.py`, the logic that builds the notebook's
module from cells, and runs `tests/test_module.py` on each mutant. At the commit that added this
page, 320 of 331 mutants are caught. The 11 that are not are equivalent: the program does what it
did.

| Mutant | Why it changes nothing |
|---|---|
| `rstrip("S")` as `rstrip("XXSXX")` (`_keys`) | `VARIABLES` loses its `S` either way: the keyword has no `X`. |
| `t if len(pairs) > 1` as `... or True` or `>= 1` (`_keys`, `RECURSIVE`) | For one name, the text of `RECURSIVE F(_)` is the text of the line. |
| `strip(" =")` as `strip("XX =XX")` (`_keys`) | The key of `ASSUME Name ==` is the same unless the name begins or ends with `X`. |
| `start = 0` as `1` (`_split_commas`) | The text after a keyword starts with a space, which is dropped anyway. |
| `depth +=` as `-=`; `"(["` as `"XX(["`; `")]"` as `"XX)]XX"` (`_split_commas`) | A comma splits only at depth 0, and counting every bracket down returns to 0 as counting up does; `XX` adds no character the text has. |
| `m[0]` as `m[1]` (`take_extends`) | Only the line breaks of the match are kept, and the group has the same ones. |
| `count("\n", 0, ...)` as `count("\n", None, ...)` (`parse_module`) | `None` is the start. |
| `Module(name, extends, ())` as `Module(name, extends, )` | The default is `()`. |

## What is not tested

macOS and Windows; Python versions other than the ones run by hand (3.10 to 3.13, on Linux);
the notebook front ends (JupyterLab, VS Code), which are not driven; a kernel killed with
SIGKILL (Jupyter ends the group; the restart test covers the usual way).

# Contributing

Thank you for helping. This project is pre-1.0, so open an issue before a big change.

## Spec first

A change to what the kernel does (its messages, its module, interrupt, restart, output)
starts in [`specs/kernel/Kernel.tla`](specs/kernel/README.md): change the spec, make
`make check-specs` pass, and add a hunt (a config with `\* expect: NAME violated` that seeds the
defect the change must exclude). Then change the code, and link the spec change in the pull request.

## Setup

You need [uv](https://docs.astral.sh/uv/), Python 3.10 or later, `make`, `curl`, and Java 11 or
later for TLC (the oracle of the specs and goldens).

```sh
make test          # everything; downloads tla2tools.jar to .tools/ on first use, pinned by checksum
make test-unit     # a few seconds, no kernel
```

## Tests

* **Unit** (`tests/test_*.py`): the pure parts: the module, cells, errors, rendering.
* **Protocol** (`tests/test_protocol.py`): a real kernel driven with `jupyter_client`:
  interrupt in a check, restart, a failing cell, a killed check, 3000 lines of output.
* **Golden** (`tests/cells/NAME.cells` or `NAME.ipynb`, with `NAME.out`): the messages of a
  kernel that runs the cells (separate `.cells` cells with a line `#%%`). After a change on
  purpose, `make bless` writes the `.out` files, and each `%check` is also run on TLC, which
  must give the same verdict. Read the diff of the `.out` files before you commit them.
* **Mutation** (`make mutants`): `mutmut` on `module.py`. A mutant that survives is a test to
  write, or an equivalent mutant to list in [docs/testing.md](docs/testing.md).

A green run is not verification: run the thing in a notebook too, and break it once on purpose
to see a test fail.

## Style

The code is small on purpose: delete what is not needed, name things as their neighbours are
named, no option or abstraction without a user. `ruff` and `ty` must pass (`make lint types`).
Commit subjects state what the commit does and become the changelog; end the message with a
`Checked:` line that names what you ran.

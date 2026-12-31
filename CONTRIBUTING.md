# Contributing

Thank you for helping. The project is pre-1.0, so open an issue before a big change.

## Spec first

A change to what the kernel does, such as its messages, its module, interrupt, restart or output, starts in [`specs/kernel/Kernel.tla`](specs/kernel/README.md). Change the spec and make `make check-specs` pass. Add a hunt, which is a config with a line `\* expect: NAME violated` that seeds the defect the change must exclude. Then change the code, and link the spec change in the pull request. [docs/design.md](docs/design.md) says how the code follows the spec.

## Setup

You need [uv](https://docs.astral.sh/uv/), Python 3.10 or later, `make`, `curl`, and Java 11 or later for TLC, the reference checker of the specs and the golden tests.

```sh
make test          # everything; downloads tla2tools.jar to .tools/ on first use
make test-unit     # a few seconds, no kernel
```

[docs/testing.md](docs/testing.md) describes each test layer and how to run it alone.

## Tests

* Add a unit test for a change in the pure parts: the module, cells, errors, rendering and batching.
* Add a protocol test for a change in what a client sees. It should state the spec property it checks.
* After a change in output on purpose, run `make bless` and read the diff of the `.out` files before you commit them.
* Run `make mutants` after a change to `module.py`. A mutant that survives is a test to write, or an equivalent mutant to list in [docs/testing.md](docs/testing.md).

A green run is not verification. Run the change in a notebook too, and break it once on purpose to see a test fail.

## Style

The code is small on purpose. Delete what is not needed, name things as their neighbours are named, and add no option or abstraction without a user. `ruff` and `ty` must pass (`make lint types`). Write docs for a newcomer, and run every command and example you put in them.

Commit subjects say what the commit does, and they become the changelog. End the message with a `Checked:` line that names what you ran. Add a line to [CHANGELOG.md](CHANGELOG.md) for a change a user can see.

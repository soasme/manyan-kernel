# Design notes

The behavior of the kernel is [`specs/kernel/Kernel.tla`](../specs/kernel/README.md), written
before the code and checked in Manyan and in TLC. This page says how the code follows it, and
where it is looser.

## Layout

| File (`src/manyan_kernel/`) | Is |
|---|---|
| `kernel.py` | The Jupyter kernel: one `do_execute` for all cells, completion, inspection, shutdown. |
| `module.py` | The notebook's module as data: units in order, `define`, `render` with a map from module lines back to cells. No I/O. |
| `cells.py` | What a cell is: a module, definitions, a magic, an expression. |
| `checker.py` | Manyan as a process: output line by line, interrupt, the `-result` file. |
| `errors.py` | Manyan's error text to `(module, line, column)`, and to the cell. |
| `render.py` | TLA+ values and counterexample tables. |
| `complete.py`, `install.py`, `__main__.py` | Completion, the kernelspec, `python -m manyan_kernel`. |

## Spec to code

| Spec | Code |
|---|---|
| `Start`, `Reply`, `Idle` and `ReplyOnce`, `Ordered` | ipykernel's `execute_request` sends `busy`, our `do_execute` runs, one reply, `idle`. Counts come from ipykernel's `execution_count`. Every defect of ours is caught in `do_execute` and becomes the one error reply. |
| `Run`, `ModuleOk`, `FailedKeeps`, `RedefReplaces` | `Module.define` builds a *candidate* (a replaced unit stays where it stood, a new one goes last); `Manyan -lint` must accept the whole candidate; only then is `self.module` assigned, in one statement. The spec's `Before` (a name may use only names above it) is not coded: SANY says it, with its own message. |
| `Write`, `Stream`, `NoLoss` | `Runner.run` reads the process's output to the end, line by line, and sends what came within 50 ms on as one `stream` message (a client that gets a message for each of a million lines drops some); the cell ends only after the end of file. |
| `Exit`, `Collect` | The exit status and `-result` file after the end of file. Statuses 0, 11, 12, 13 (no error, deadlock, invariant, property) are an answer, so the cell is `ok`; others are an error of the cell. A killed or dead process is an error and the kernel goes on. |
| `Interrupt`, `OnlyInterrupted`, `InterruptEnds` | While a cell runs, SIGINT is caught: `Runner.interrupt` sets a flag and ends the process, and the cell ends in a `KeyboardInterrupt` error after the process's remaining output. The flag is cleared as each cell begins (`Runner.begin`), and the handler is only there while a cell runs, so an interrupt of an idle kernel is dropped. Ipykernel's own handler, which would raise inside the cell, is switched off (`pre_handler_hook`). |
| `Restart`, `NoOrphan` | Jupyter starts the kernel as the leader of a session and signals its whole group, so Manyan and its workers are in it: its kill ends them, and its interrupt reaches them too (as the kernel's own stop does: they agree). A shutdown request also kills the running process (`do_shutdown`). The next kernel starts with an empty module and a count of 1. |

## Choices

* **One module, `Notebook`.** Everything is in one module so that Manyan checks what the
  user sees. A module cell replaces it, and its name is the new module's.
* **`-lint` as the judge of a cell.** The kernel does not parse TLA+ beyond finding where each
  definition starts (a line at column 0 that is `Name ==`, a declaration, a fact, `INSTANCE`).
  What the cell means is for the tools; a mistake in finding units can only make a cell fail, or
  a redefinition not replace, never accept a module the tools reject.
* **A counterexample is not an error.** `%check` that finds a violation is a cell that worked.
* **Manyan's CLI, not its Python library.** `manyan.check` runs the checker inside the
  kernel's own process, where an interrupt can only ask it to stop and a crash would end the
  kernel. The process and its `-result` file are stable and public, and what the spec needs.
  The kernel uses the package for the path of the executable and for TLA+ values.
* **`%eval` is a one-state check.** The expression is the initial value of a variable of a
  generated module that extends the notebook's; the module's variables are 0. The generated
  module keeps the cell's lines and columns, so an error points into the cell.
* **The counterexample's text is hidden, its table shown.** The lines of Manyan's trace are held
  back from the stream; `%trace text` shows the same states as text.

## Not yet

Completion and inspection know only the module's names and a short list of standard operators.
There is no syntax highlighting for TLA+ in the kernelspec. Windows is not supported (it has no
SIGINT for a process).

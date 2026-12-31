# Design

The kernel follows a specification written in TLA+ before the code. The spec is [`specs/kernel/Kernel.tla`](../specs/kernel/Kernel.tla). Its [README](../specs/kernel/README.md) lists every property and every config. Manyan and TLC both check it, and `make check-specs-tlc` runs both and requires the same verdicts.

The spec models what a Jupyter client and a notebook user can see. That is the messages the kernel sends and the module that cells build. It leaves out the TLA+ text of a cell, the content of the output, completion and Jupyter's other channels.

## The properties

These are the guarantees the spec states. The invariants hold in every state of the model. `Answered` and `InterruptEnds` are about whole behaviors. A config with a seeded defect, called a hunt in the spec's README, must make the check fail on the property it names. That shows the property is not empty.

| Property | Meaning for the notebook |
|---|---|
| `ReplyOnce`, `Ordered` | A request gets one reply. Its output arrives between `busy` and `idle`, with at most one outcome, and execution counts are 1, 2, 3. |
| `FailedKeeps`, `ModuleOk` | A cell that fails leaves the module as it was, and the module is always well formed. |
| `RedefReplaces`, `OnlyDefsChange` | A redefinition replaces the old operator where it stood. Only definitions, module cells and `%reset` change the module. |
| `NoLoss` | `idle` comes only after every line Manyan wrote has been sent, even after an interrupt. |
| `OnlyInterrupted` | An interrupt stops the cell that runs. An interrupt of an idle kernel is dropped. |
| `NoOrphan` | No Manyan process outlives its cell or a restart. |
| `InterruptEnds` | An interrupt of a check that never ends makes the kernel idle again. |
| `Answered` | Every request gets its reply. |

## Layout

The code is under `src/manyan_kernel/`.

| File | Role |
|---|---|
| `kernel.py` | The Jupyter kernel. One `do_execute` handles every cell. It also does completion, inspection and shutdown. |
| `module.py` | The notebook's module as data. It holds the definitions in order, adds a cell's definitions, and renders the text with a map from module lines back to cells. It does no input or output. |
| `cells.py` | Decides what a cell is, a module, definitions, a magic or an expression. |
| `checker.py` | Runs Manyan as a process. It streams the output, stops the process on interrupt and reads the result file. |
| `errors.py` | Turns Manyan's error text into a module, a line and a column, and then into a cell. |
| `render.py` | Prints TLA+ values and builds the counterexample tables. |
| `complete.py`, `install.py`, `__main__.py` | Completion, the kernelspec installer, and the entry point of `python -m manyan_kernel`. |

## From the spec to the code

| Spec | Code |
|---|---|
| `Start`, `Reply`, `Idle`, with `ReplyOnce` and `Ordered` | ipykernel sends `busy`, calls `do_execute`, sends the reply and then `idle`, and counts the cells. `do_execute` catches every defect of the kernel itself and turns it into the one error reply. |
| `Run`, `ModuleOk`, `FailedKeeps`, `RedefReplaces` | `Module.define` builds a candidate module. A replaced definition stays where it stood, and a new one goes last. `manyan -lint` must accept the whole candidate, and only then does the kernel assign `self.module`, in one statement. The spec's rule that a definition uses only names above it is not coded. Manyan checks it and gives its own message. |
| `Write`, `Stream`, `NoLoss` | `Runner.run` reads Manyan's output until the end of the stream. `_batches` collects it: a thread appends each line to a list, and the kernel takes the list every 50 ms and sends it as one `stream` message. A client that gets one message per line of a million lines drops some. The cell ends only after the last line. |
| `Exit`, `Collect` | After the output ends, `Runner.run` reads the exit status and the `-result` file. The statuses 0, 11, 12 and 13 mean no error, a deadlock, an invariant violated and a property violated. They are answers, so the cell is `ok`. A limit set with `-timeout` or `-memory` is an answer too. Other statuses are errors of the cell. A killed process is an error and the kernel goes on. |
| `Interrupt`, `OnlyInterrupted`, `InterruptEnds` | While a cell runs, the kernel handles SIGINT. `Runner.interrupt` sets a flag and ends the process, and the cell ends with a `KeyboardInterrupt` error after the output Manyan had written. `Runner.begin` clears the flag when a cell begins. The handler exists only while a cell runs, so an interrupt of an idle kernel is dropped. The kernel switches off ipykernel's own handler, which would raise inside the cell. |
| `Restart`, `NoOrphan` | Jupyter starts the kernel as the leader of a process group and signals the whole group on restart, so Manyan and its workers end with it. A shutdown request also kills the running process. The next kernel starts with an empty module and a count of 1. |

## Choices

* **One module, `Notebook`.** Manyan checks exactly what the user sees. A module cell replaces it, and the cell's name becomes the module's name.
* **`manyan -lint` judges each cell.** The kernel does not parse TLA+ beyond finding where each definition starts. A definition starts at a line at column 0 that has `Name ==`, or at a declaration, a fact or `INSTANCE`. What a cell means is for Manyan. A mistake in finding the start of a definition can make a cell fail, or make a redefinition add a new definition. It cannot make the kernel accept a module that Manyan rejects.
* **A counterexample is not an error.** A `%check` that finds a violation is a cell that worked.
* **Manyan runs as a process.** The kernel does not call Manyan's Python library. A library call would run the checker inside the kernel, where an interrupt could only ask it to stop and a crash would end the kernel. The command line and the `-result` file are public and give the spec what it needs. The kernel uses the Python package only to find the executable and to read TLA+ values.
* **`%eval` is a check of one state.** The expression is the initial value of a variable in a generated module that extends the notebook's module. The module's variables are 0. The generated module keeps the cell's lines and columns, so an error points into the cell.
* **The counterexample is a table, not text.** The kernel holds back Manyan's lines of the trace and shows the table. `%trace text` shows the same states as text.
* **The output reader only appends.** The thread that reads Manyan's output appends to a list and takes no other part in the timing. An earlier version passed each line through a queue, and the 50 ms wait ended only when the queue was empty. On Python 3.10 and 3.11, Manyan wrote fast enough to keep the queue non-empty, so a batch could take tens of seconds to arrive. [`tests/test_checker.py`](../tests/test_checker.py) guards this.

## Not yet

* Completion and inspection know only the module's names and a short list of standard operators.
* The kernelspec has no syntax highlighting for TLA+.
* Windows is not supported. A check cannot be interrupted there, because the interrupt uses POSIX signals.
* A cell of definitions followed by an expression is an error, because the expression is read as part of the last definition. Put the expression in its own cell.

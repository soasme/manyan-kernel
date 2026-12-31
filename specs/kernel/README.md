# Kernel design spec

[`Kernel.tla`](Kernel.tla) is the design of manyan-kernel, written before the
kernel. It models what a Jupyter client and a notebook user can see: the
messages the kernel sends, and the notebook's module a cell builds.

```
make check-specs                          # every config, in Manyan
make check-specs TLC="java ... tlc2.TLC"  # and TLC must say the same
```

## What it models

* A client sends **requests** (a definition, a whole module, `%check`,
  an expression, `%reset`, a cell of only comments), **interrupts** and **restarts**. A cell may be
  refused by the TLA+ tools (`ok = FALSE`) or by the module (`invalid`).
* The kernel runs one request at a time: `busy`, the output, one outcome
  (`result` or `error`), one `reply`, `idle`. `log` is that order.
* The notebook **module** is a sequence of definitions. A definition uses
  only names above it. Defining a name again replaces it where it stood.
* `%check` runs Manyan as a **process** of its own. It writes lines; the kernel
  streams them on as they come. It ends by itself, or an interrupt kills it.
* A restart ends the kernel and its process, and starts a new kernel with an
  empty module and a count of 0.

## Invariants

| Name | Means |
|---|---|
| `TypeOK` | The kernel is `idle` exactly when no request is being run; the process never wrote less than the kernel streamed. |
| `ModuleOk` | The module is always well formed: each definition uses only those above it, and a name is defined once. |
| `FailedKeeps` | A cell that fails (syntax, invalid, failed, interrupted) leaves the module as it was. |
| `OnlyDefsChange` | Only a definition, a module cell or `%reset` changes the module; `%check` and `%eval` do not. |
| `CommentDoesNothing` | A cell of only comments succeeds, with no output, and leaves the module as it was. |
| `RedefReplaces` | A definition that works replaces its operator where it stood, or is added at the end; no other definition moves. |
| `TraceShown` | A check whose process wrote a counterexample shows it, also when the check then fails: the error comes after the trace, not instead of it. |
| `Ordered` | Per request: `busy` with the next execution count, the output in order (1, 2, 3, ...), one outcome, one `reply` with the same count, then `idle`; one request at a time within a kernel. |
| `ReplyOnce` | A request gets at most one `execute_reply`, and none unless it was started. |
| `NoLoss` | `idle` comes only after every line the process wrote was streamed, an interrupt or a crash included. |
| `OnlyInterrupted` | A request fails with `interrupt` only if an interrupt arrived while it was running: an interrupt sent to an idle kernel is dropped, not kept for the next cell. |
| `NoOrphan` | A Manyan process lives only while its request runs. After `idle` or a restart there is none. |

## Properties (liveness)

| Name | Means |
|---|---|
| `Answered` | With no restart, every request sent gets its reply. It needs `FairFinish`: a check that ends by itself. |
| `InterruptEnds` | An interrupt that reaches a running check makes the kernel idle again, though the check would never have ended. |

## Configs

| Config | What it checks |
|---|---|
| `Kernel.cfg` | All the invariants: 3 requests, 2 lines, 1 interrupt, 1 restart. |
| `Kernel_live.cfg` | `Answered`. |
| `Kernel_interrupt.cfg` | `InterruptEnds`, a check that never ends by itself. |

The other configs are **hunts**. Each seeds a defect with `Bugs` and has a line
`\* expect: NAME violated`: Manyan must find that violation, so the invariant
is not vacuous.

| Config | The defect | Caught by |
|---|---|---|
| `Kernel_commit_first.cfg` | the module is changed before the cell is validated | `FailedKeeps` |
| `Kernel_forward_ref.cfg` | a redefinition may use a name defined below it | `ModuleOk` |
| `Kernel_comment_fails.cfg` | a cell of only comments is an error | `CommentDoesNothing` |
| `Kernel_hide_trace.cfg` | a failed check shows no trace | `TraceShown` |
| `Kernel_sticky.cfg` | an interrupt at an idle kernel aborts the next cell | `OnlyInterrupted` |
| `Kernel_no_kill.cfg` | a restart leaves the check's process running | `NoOrphan` |
| `Kernel_count_kept.cfg` | a restart does not reset the execution count | `Ordered` |
| `Kernel_drop.cfg` | an interrupt discards the lines not yet streamed | `NoLoss` |
| `Kernel_twice.cfg` | the interrupt path and the main path both reply | `ReplyOnce` |
| `Kernel_ignore.cfg` | an interrupt does not stop the process | `InterruptEnds` |
| `Kernel_forever.cfg` | no interrupt, and a check that never ends: the request is never answered | `Answered` |

## What it leaves out

The TLA+ text of a cell (it is a definition with the names it uses), the
contents of the output, completion and inspection, and Jupyter's other
channels.

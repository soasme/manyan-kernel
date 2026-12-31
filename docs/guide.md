# Guide

This guide covers what a cell can be, how cells build one module, every magic with its options, how a counterexample is shown, how errors point into cells, and what interrupt and restart do. Install the kernel first, as the [README](../README.md#install) says.

All output below comes from a real kernel, manyan-kernel 0.1.0 with Manyan 0.39.0. State counts, seeds and timings change from run to run, and newer versions of Manyan may word some lines differently.

Each example shows the cell, then what the kernel sent back. A line `In [n]` is the execution count of the cell.

## Cells

A cell is one of four things, and the kernel picks by looking at it.

| The cell is | The kernel |
|---|---|
| A module, from `---- MODULE Name ----` to `====` | Makes it the notebook's module. |
| Definitions, such as `Inc(n) == n + 1`, `VARIABLE x`, `CONSTANT N`, `RECURSIVE F(_)`, `ASSUME ...`, `INSTANCE M` or `EXTENDS Bags` | Adds them to the module. |
| An expression, such as `Inc(41)` | Shows its value. |
| A magic, whose first line starts with `%` | Runs it. |

Comment lines that start with `\*` may come before a magic. An empty cell does nothing.

## The module

The kernel keeps one TLA+ module for the notebook. Until a module cell replaces it, the module is named `Notebook` and extends `Integers`, `Sequences`, `FiniteSets` and `TLC`.

### Definitions

A definition goes to the end of the module. A definition has to start at column 0, and a line that starts no definition belongs to the one above it, so an operator may span lines.

```
Inc(n) == n + 1
```
```
defined Inc
```
```
Twice(n) == Inc(Inc(n))
```
```
defined Twice
```
```
Twice(40)
```
```
42
```

### Redefinition

A cell that defines a name again replaces the old definition where it stood. What comes after it keeps working, and nothing needs a new run.

```
Inc(n) == n + 10
```
```
replaced Inc
```
```
Twice(40)
```
```
60
```

TLA+ lets a definition use only names above it. Because a redefinition stays where the old one stood, it cannot use a name defined below it. The kernel refuses it:

```
Inc(n) == Twice(n)
```
```
In [6], line 1, col 11:
    Inc(n) == Twice(n)
              ^
Unknown operator: `Twice'.
```

A name that is an operator cannot become a variable, or the other way round. The kernel gives an error and leaves the module as it was. Run `%reset` to start the module again.

### A failing cell changes nothing

Before the kernel keeps a cell, Manyan checks the whole module with the cell added. If Manyan refuses it, the module stays as it was. The cells above and below ran in one notebook, in this order, so their counts are 1 to 8.

```
Twice(n) == n + Missing
```
```
In [7], line 1, col 17:
    Twice(n) == n + Missing
                    ^
Unknown operator: `Missing'.
```
```
Twice(40)
```
```
60
```

A cell of several definitions is accepted whole or refused whole.

### A module cell

A module cell replaces the module. The new module has the name and the `EXTENDS` of the cell, and later definitions go into it.

```
---- MODULE Toggle ----
VARIABLE b
Init == b = FALSE
Next == b' = ~b
Spec == Init /\ [][Next]_b
Goes == <>[](b = TRUE)
====
```
```
defined b, Init, Next, Spec, Goes
```

A cell with `---- MODULE Foo` and no closing dashes is a `ModuleError`: ``no `---- MODULE Name ----` line``.

### Modules in files

`EXTENDS MyLib` finds `MyLib.tla` in the directory where the kernel started, which is the notebook's directory in JupyterLab. With `Mine.tla` beside the notebook:

```
---- MODULE Mine ----
EXTENDS Integers
Twice(n) == 2 * n
====
```

```
EXTENDS Mine
```
```
module Notebook
```
```
Twice(4)
```
```
8
```

### The variables in an expression

Evaluating an expression needs a value for each variable. In an expression cell and in `%eval`, every variable is 0.

## Magics

The examples in this section use the Die Hard puzzle. It has two jugs of 3 and 5 gallons, and the goal is 4 gallons in the big one. In a new notebook, this module cell defines it:

```
---- MODULE DieHard ----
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
```
```
defined small, big, Init, FillBig, EmptySmall, BigToSmall, Next, NotSolved
```

### %check

`%check [options]` model checks the module with Manyan. The lines after `%check` are the config of this check.

```
%check
INIT Init
NEXT Next
INVARIANT NotSolved
```

```
manyan version 0.39.0
Finished computing initial states: 1 distinct state generated.
Error: Invariant NotSolved is violated.
Error: The behavior up to this point is:
(the trace is shown below)
22 states generated, 8 distinct states found, 0 states left on queue.
The depth of the complete state graph search is 7.
```
```
| # | action | small | big |
|---|---|---|---|
| 1 | Init | 0 | 0 |
| 2 | FillBig | 0 | **5** |
| 3 | BigToSmall | **3** | **2** |
| 4 | EmptySmall | **0** | 2 |
| 5 | BigToSmall | **2** | **0** |
| 6 | FillBig | 2 | **5** |
| 7 | BigToSmall | **3** | **4** |
```

Manyan's output streams into the cell as Manyan writes it. A counterexample is shown as a table, and the lines of Manyan's own trace are left out of the stream. [Traces](#traces) shows the table in all its forms. A check that finds a violation is a cell that worked. A cell is an error only when Manyan refuses the module or the config.

The config comes from the first of these that exists.

1. The lines after `%check`.
2. The last `%%cfg` cell.
3. `SPECIFICATION Spec` if the module defines `Spec`, else `INIT Init` and `NEXT Next`.

With none of them the cell is a `ConfigError`.

The words after `%check` are Manyan's options, split like a shell line. Those used most are in this table. The [Manyan manual](https://github.com/soasme/manyan/blob/main/docs/manual.md) has the rest.

| Option | Effect |
|---|---|
| `-workers N` or `-workers auto` | Expands states with `N` processes, or one per core. The kernel adds `-workers auto` when you give neither `-workers` nor `-simulate`. |
| `-deadlock` | Does not report a deadlock. The config line `CHECK_DEADLOCK FALSE` does the same. |
| `-timeout SECONDS` | Stops the check after that time. |
| `-memory SIZE` | Stops the check when it holds that much memory, as `-memory 50M`. |
| `-nowarning` | Leaves out Manyan's warnings. |
| `-allow-io` | Lets the specification run programs and touch files. Read [SECURITY.md](../SECURITY.md) first. |

A check that Manyan stops at a limit is a cell that worked, and the output says why. This counter has 100 million states, so the time limit ends it. The counts vary:

```
---- MODULE Counter ----
EXTENDS Naturals
VARIABLE n
Init == n = 0
Next == n < 100000000 /\ n' = n + 1
====
```
```
defined n, Init, Next
```
```
%check -timeout 2
INIT Init
NEXT Next
CHECK_DEADLOCK FALSE
```
```
manyan version 0.39.0
Finished computing initial states: 1 distinct state generated.
Error: The check ran out of time: -timeout gave it 2 seconds.
4194304 states generated, 4194303 distinct states found, 0 states left on queue.
The depth of the complete state graph search is 4194303.
```

### %simulate

`%simulate [num=N] [options]` checks `N` random behaviors instead of every state. `N` is 10 when you give none. It takes the same config as `%check` and these options of Manyan.

| Option | Effect |
|---|---|
| `-depth D` | The length of each behavior in steps. The default is 100. |
| `-seed S` | The seed of the random choices, to repeat a run. |

```
%simulate num=20 -depth 10 -seed 1
INIT Init
NEXT Next
INVARIANT NotSolved
```
```
manyan version 0.39.0
Computed 1 initial states...
Finished computing initial states: 1 distinct state generated.
Progress: 201 states checked, 20 traces generated (trace length: mean=10, var(x)=0, sd=0)
The number of states generated: 201
Simulation using seed 1 and aril 0
```

Here 20 random behaviors of 10 steps did not reach 4 gallons, though `%check` shows that a behavior can. A simulation can miss what `%check` finds. Without `-seed`, Manyan picks a seed and prints it.

### %trace

`%trace` shows the last counterexample again, as a table. `%trace text` shows it as plain text only. After the `%check` above:

```
%trace text
```
```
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

The kernel keeps the last counterexample until `%reset`, and a check that finds none does not remove it. Before any counterexample, the cell is a `TraceError`: `no counterexample yet: %check found none`.

### %reset

`%reset` empties the module, the config and the last counterexample, and the execution count goes on. The sections below start from an empty module.

```
%reset
```
```
the module is empty
```

### %eval

`%eval EXPR` shows the value of an expression. A cell that is only an expression does the same. The expression may span lines.

```
VARIABLE x
```
```
%eval x + 1
```
```
1
```
```
%eval
  LET s == {1, 2, 3}
  IN { n * n : n \in s }
```
```
{1, 4, 9}
```
```
[i \in 1..3 |-> i * i]
```
```
<<1, 4, 9>>
```

Values print as TLC prints them. The kernel evaluates the expression by checking a one-state module that extends the notebook's, so an error in it points into the cell.

### %%cfg

Run `%reset` first, so that the names below are new. A `%%cfg` cell holds config lines for the `%check` cells that follow and have no lines of their own. It also holds the `CONSTANT` lines that `%eval` and expression cells use.

```
CONSTANT N
VARIABLE x
Init == x = 0
Next == x < N /\ x' = x + 1
Safe == x <= N
```
```
defined N, x, Init, Next, Safe
```
```
%%cfg
CONSTANT N = 3
INIT Init
NEXT Next
INVARIANT Safe
```
```
config of 4 lines for %check
```
```
N * 2
```
```
6
```

A deadlock is an answer too. The config has no `CHECK_DEADLOCK FALSE`, and `Next` has no step from `x = 3`. The check stops there, and `-deadlock` makes the same check pass:

```
%check
```
```
manyan version 0.39.0
Finished computing initial states: 1 distinct state generated.
Error: Deadlock reached.
Error: The behavior up to this point is:
(the trace is shown below)
4 states generated, 4 distinct states found, 0 states left on queue.
The depth of the complete state graph search is 4.
```
```
%check -deadlock
```
```
manyan version 0.39.0
Finished computing initial states: 1 distinct state generated.
Model checking completed. No error has been found.
  Estimates of the probability that TLC did not check all reachable states
  because two distinct states had the same fingerprint:
  calculated (optimistic):  val = 0.0
4 states generated, 4 distinct states found, 0 states left on queue.
The depth of the complete state graph search is 4.
```

Lines after `%check` win over `%%cfg` for that check alone. This check uses `N = 5` and leaves `%%cfg` as it was:

```
%check -workers 1
CONSTANT N = 5
INIT Init
NEXT Next
INVARIANT Safe
CHECK_DEADLOCK FALSE
```
```
manyan version 0.39.0
Finished computing initial states: 1 distinct state generated.
Model checking completed. No error has been found.
  Estimates of the probability that TLC did not check all reachable states
  because two distinct states had the same fingerprint:
  calculated (optimistic):  val = 0.0
6 states generated, 6 distinct states found, 0 states left on queue.
The depth of the complete state graph search is 6.
```

A config that names something the module lacks is an error of the cell. The kernel passes on Manyan's words:

```
%check
SPECIFICATION Nope
```
```
manyan version 0.39.0
Error: The name Nope specified in the configuration file
is not defined in the specification.
```

The cell then ends with the error `TLAError`.

### %version

```
%version
```
```
manyan-kernel 0.1.0
manyan 0.39.0
```

### Unknown magics

```
%nosuchmagic
```
```
unknown magic %nosuchmagic; the magics are %check, %simulate, %eval, %trace, %version, %reset, %%cfg
```

The cell ends with a `MagicError`.

## Traces

A counterexample is a list of states, and the kernel shows it as a table with one row per state. The columns are the step number, the action that led to the state, and each variable. A variable that the step changed is marked. The kernel sends the table in three forms in one message, and the client shows the best it can.

Here are the three forms of one trace. The module is a counter that stops at 3, and the check finds the deadlock.

Markdown, which JupyterLab shows as a table with the changed values in bold:

```
| # | action | x |
|---|---|---|
| 1 | Init | 0 |
| 2 | Next | **1** |
| 3 | Next | **2** |
| 4 | Next | **3** |
```

HTML, for clients that show it. A changed value has a yellow background and bold text.

```html
<table class='manyan-trace' style='border-collapse:collapse'><thead><tr><th style='text-align:left'>#</th><th style='text-align:left'>action</th><th style='text-align:left'>x</th></tr></thead><tbody><tr><td>1</td><td>Init</td><td>0</td></tr><tr><td>2</td><td>Next</td><td style='background:rgba(255,193,7,.25);font-weight:bold'>1</td></tr><tr><td>3</td><td>Next</td><td style='background:rgba(255,193,7,.25);font-weight:bold'>2</td></tr><tr><td>4</td><td>Next</td><td style='background:rgba(255,193,7,.25);font-weight:bold'>3</td></tr></tbody></table>
```

Plain text, for a terminal client. A star marks a changed value.

```
# | action | x
1 | Init   |   0
2 | Next   | * 1
3 | Next   | * 2
4 | Next   | * 3
(* marks a variable the step changed)
```

The first state has no marks, because no step led to it.

### A behavior that loops

A temporal property fails on a whole behavior, which can end by returning to an earlier state. The last row of the table is then `↩ N`, with the action that goes back to state `N`. With the module `Toggle` from above:

```
%check
SPECIFICATION Spec
PROPERTY Goes
```
```
manyan version 0.39.0
Finished computing initial states: 1 distinct state generated.
Error: Temporal property Goes was violated.

Error: The following behavior constitutes a counter-example:
(the trace is shown below)
Warning: The stuttering counterexample above may be caused by the absence of a fairness constraint in the behavior specification Spec defined at line 5, col 1 to line 5, col 26 of module Toggle. To rule out such counterexamples, conjoin a suitable fairness constraint to Spec (compare Chapter 8, page 87ff of Specifying Systems at https://lamport.azurewebsites.net/tla/book.html).
(Use the -nowarning option to disable this warning.)
3 states generated, 2 distinct states found, 0 states left on queue.
The depth of the complete state graph search is 2.
```
```
| # | action | b |
|---|---|---|
| 1 | Init | FALSE |
| ↩ 1 | UnnamedAction |  |
```

The behavior stays in state 1 forever. Add `WF_b(Next)` to `Spec` to rule it out.

## Errors point into cells

Manyan reports a line and column in the module text it checked. The kernel maps that place back to the cell and the line of the cell where you wrote it. The error shows the line and a caret.

In a new notebook, a definition that spans lines and has a misspelled name:

```
Square(n) == n * n
```
```
defined Square
```
```
Cube(n) ==
  n * Squar(n)
```
```
In [2], line 2, col 7:
      n * Squar(n)
          ^
Unknown operator: `Squar'.
```

The line is the line of the cell, not of the module the kernel built. A syntax error is placed the same way:

```
Bad(n) == n + )
```
```
In [3], line 1, col 15:
    Bad(n) == n + )
                  ^
Encountered ")": unexpected token
```

The error name says what failed.

| Name | Cause |
|---|---|
| `TLAError` | Manyan refused the module, an expression or the config. |
| `MagicError` | An unknown magic, or `%eval` with no expression. |
| `ConfigError` | `%check` with no config and no `Spec`, nor `Init` and `Next`, in the module. |
| `TraceError` | `%trace` before any counterexample. |
| `ModuleError` | A module cell with no `---- MODULE Name ----` line. |
| `KeyboardInterrupt` | The check was interrupted. |

A failing cell leaves the module as it was and the kernel running.

## Interrupt and restart

### Interrupt

The stop button of the notebook ends the running check and only that. The cell ends with a `KeyboardInterrupt` error, keeps the output it had, and the module is unchanged. The kernel runs the next cell as usual. Here a module prints every millionth number, and the check runs until the interrupt:

```
---- MODULE Counter ----
EXTENDS Naturals, TLC
VARIABLE n
Init == n = 0
Next == n < 100000000 /\ n' = n + 1 /\ (n' % 1000000 = 0 => PrintT(n'))
====
```
```
defined n, Init, Next
```
```
%check -workers 1
INIT Init
NEXT Next
CHECK_DEADLOCK FALSE
```
```
manyan version 0.39.0
Finished computing initial states: 1 distinct state generated.
1000000
```
```
KeyboardInterrupt: interrupted
```

The output shows what Manyan wrote before the interrupt. The module and the kernel are as they were:

```
n
```
```
0
```
```
1 + 1
```
```
2
```

An interrupt sent while no cell runs does nothing. It does not stop the next cell. No Manyan process stays after an interrupt.

### Restart

A restart ends the kernel and its Manyan process, and starts again with an empty module, no config and the count at 1.

```
Increment(1)
```
```
In [1], line 1, col 1:
    Increment(1)
    ^
Unknown operator: `Increment'.
```

Here `Increment` was defined before the restart. A restart does not keep it.

If something kills the Manyan process of a running check, the cell ends in an error and the kernel goes on.

## Completion and inspection

Press Tab to complete the names of the module, the TLA+ keywords, some standard operators and the magics. After `%`, Tab lists `%%cfg`, `%check`, `%eval`, `%reset`, `%simulate`, `%trace` and `%version`.

Press Shift-Tab on a name to see its definition and the cell that wrote it. After `Increment(k) == k + 1` in cell 1, inspecting `Increment` gives:

```
Increment(k) == k + 1

(In [1])
```

Inspecting a magic, such as `%check`, gives its usage line.

## Files the kernel makes

For each kernel, a temporary directory holds the module, the config and Manyan's result file. The kernel removes it when it ends. To keep the files and look at them, set `MANYAN_KERNEL_DIR` before you start Jupyter:

```sh
MANYAN_KERNEL_DIR=/tmp/manyan-kernel jupyter lab
```

The files of a kernel are then in `/tmp/manyan-kernel/kernel-PID`, where `PID` is the kernel's process id. After a `%check` on a module named `Counter` they are `Counter.tla`, `Counter.cfg` and `result.json`.

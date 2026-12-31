# Changelog

## 0.1.0 (2027-01-01)

* Add the kernel: TLA+ cells, a module that definitions are added to, and `%check`, `%simulate`, `%eval`, `%trace`, `%version`, `%reset` and `%%cfg`.
* Replace an operator where it stood when a cell defines it again; keep the module as it was when a cell fails.
* Show a counterexample as a table of states with the changed variables marked (HTML, Markdown, plain text).
* Map the line and column of an error back to the cell.
* Stream the output of a check as Manyan writes it, at least every 50 ms even when Manyan writes fast; stop the check on interrupt and end it on restart.
* Complete and inspect the names of the module.
* Add `python -m manyan_kernel install [--user|--sys-prefix|--prefix DIR]`.
* Add the design spec `specs/kernel`, checked in Manyan and TLC.

# Changelog

## 0.1.0 (2027-01-01)

* Add the kernel: TLA+ cells, a module that definitions are added to, and `%check`, `%simulate`, `%eval`, `%trace`, `%version`, `%reset` and `%%cfg`.
* Replace an operator where it stood when a cell defines it again; keep the module as it was when a cell fails.
* Show a counterexample as a table of states with the changed variables marked (HTML, Markdown, plain text).
* Map the line and column of an error back to the cell.
* Stream the output of a check as Manyan writes it; stop the check on interrupt and end it on restart.
* Send the output of a check at least every 50 ms, also when Manyan writes faster than the kernel reads. Before, a fast check could send nothing for tens of seconds on Python 3.10 and 3.11.
* Complete and inspect the names of the module.
* Add `python -m manyan_kernel install [--user|--sys-prefix|--prefix DIR]`.
* Keep the definition after a `\* (*` comment or a string with `(*`; a redefinition no longer deletes it.
* Show the trace when a check fails in evaluation, and keep it for `%trace`.
* Recognise an operator with operator parameters, such as `F(_)`, or with nested brackets as a definition.
* Do nothing for a cell of only comments, not raise `IndexError`.
* Leave `tla2tools.jar` and other caches out of the sdist.
* Add the design spec `specs/kernel`, checked in Manyan and TLC.

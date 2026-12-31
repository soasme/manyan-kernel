"""Where Manyan says a problem is, and where in the notebook that is."""

import re
from dataclasses import dataclass

from .module import Source


@dataclass(frozen=True)
class Problem:
    message: str
    module: str
    line: int
    col: int


_SANY = re.compile(
    r"^line (\d+), col (\d+) to line \d+, col \d+ of module (\w+)\n\n((?:.+\n)+)", re.M
)
_PARSE = re.compile(r"^(Encountered .*?) at line (\d+), column (\d+) in (\w+)\.tla", re.M)
_LEXICAL = re.compile(r"Lexical error at line (\d+), column (\d+)\.\s+(.*)")
_EVAL = re.compile(r"^\d+\. Line (\d+), column (\d+) to line \d+, column \d+ in (\w+)$", re.M)
_AT = re.compile(r"^line (\d+), col (\d+) to line \d+, col \d+ of module (\w+)$", re.M)
_ERROR = re.compile(r"^Error: (.*(?:\n(?!Error:|line \d|\d+\. |\s*$).*)*)", re.M)


def problems(output: str, module: str) -> list[Problem]:
    """The problems in what Manyan printed, with places where it gave them. `module` is the
    module of a place that names none."""
    found = [Problem(m[4].strip(), m[3], int(m[1]), int(m[2])) for m in _SANY.finditer(output)]
    if found:
        return list(dict.fromkeys(found))  # SANY says a problem once for each module that has it
    if m := _PARSE.search(output):
        return [Problem(m[1], m[4], int(m[2]), int(m[3]))]
    if m := _LEXICAL.search(output):
        return [Problem(m[3], module, int(m[1]), int(m[2]))]
    first = _ERROR.search(output)
    message = first[1].strip() if first else output.strip().split("\n")[-1]
    if where := [*_EVAL.finditer(output)]:  # the innermost expression
        m = where[-1]
        return [Problem(message, m[3], int(m[1]), int(m[2]))]
    if m := _AT.search(output):
        return [Problem(message, m[3], int(m[1]), int(m[2]))]
    return [Problem(message, "", 0, 0)]


def explain(problem: Problem, sources: dict[str, Source], lines: dict[int, list[str]]) -> str:
    """A problem as the notebook sees it: `In [3], line 2, col 5:`, the line and a caret.
    `lines` holds the lines of each cell by its execution count."""
    source = sources.get(problem.module)
    where = source.locate(problem.line) if source else None
    if where is None:
        in_module = f" (line {problem.line} of {problem.module})" if problem.module else ""
        return f"{problem.message}{in_module}"
    cell, line = where
    shown = lines.get(cell, [])
    text = shown[line - 1] if 0 < line <= len(shown) else ""
    caret = " " * (problem.col - 1) + "^"
    return (
        f"In [{cell}], line {line}, col {problem.col}:\n    {text}\n    {caret}\n{problem.message}"
    )

"""What a cell is: a module, definitions, a magic, or an expression."""

import re
from dataclasses import dataclass

from .module import starts_unit

MAGICS = ("check", "simulate", "eval", "trace", "version", "reset", "cfg")
_MAGIC = re.compile(r"%(%?)(\w+)[ \t]*(.*)")


@dataclass(frozen=True)
class Cell:
    kind: str  # "empty", "module", "defs", "expr" or "magic"
    magic: str = ""
    args: str = ""  # a magic's first line, past its name
    args_col: int = 0  # where it starts in that line
    body: str = ""  # the lines after the first, of a magic


def classify(code: str) -> Cell:
    lines = code.split("\n")
    first = lines[0].strip()
    if not code.strip():
        return Cell("empty")
    if m := _MAGIC.match(first):
        name = m[2]
        if name not in MAGICS or (m[1] == "%") != (name == "cfg"):
            raise ValueError(
                f"unknown magic {m[0].split()[0]}; the magics are "
                + ", ".join(("%%" if n == "cfg" else "%") + n for n in MAGICS)
            )
        col = len(lines[0]) - len(lines[0].lstrip()) + m.start(3)
        return Cell("magic", name, m[3], col, "\n".join(lines[1:]))
    if re.search(r"^-{4,}\s*MODULE\b", code, re.M):
        return Cell("module")
    return Cell("defs" if starts_unit(code) else "expr")


_SECTIONS = [
    "INIT",
    "NEXT",
    "SPECIFICATION",
    "INVARIANT",
    "INVARIANTS",
    "PROPERTY",
    "PROPERTIES",
    "CONSTRAINT",
    "CONSTRAINTS",
    "ACTION_CONSTRAINT",
    "ACTION_CONSTRAINTS",
    "SYMMETRY",
    "VIEW",
    "ALIAS",
    "POSTCONDITION",
    "CHECK_DEADLOCK",
    "CONSTANT",
    "CONSTANTS",
]


def constants(cfg: str) -> str:
    """The CONSTANT sections of a config: all that evaluating an expression needs of it."""
    keep, lines = False, []
    for line in cfg.split("\n"):
        word = line.split(None, 1)[:1]
        if word and word[0] in _SECTIONS:
            keep = word[0] in ("CONSTANT", "CONSTANTS")
        if keep:
            lines.append(line)
    return "\n".join(lines)

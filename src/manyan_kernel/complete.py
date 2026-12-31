"""Completion and inspection of the names in a cell."""

import re

from .cells import MAGICS

KEYWORDS = [
    "ASSUME",
    "CASE",
    "CHOOSE",
    "CONSTANT",
    "CONSTANTS",
    "DOMAIN",
    "ELSE",
    "ENABLED",
    "EXCEPT",
    "EXTENDS",
    "IF",
    "IN",
    "INSTANCE",
    "LET",
    "LOCAL",
    "MODULE",
    "OTHER",
    "RECURSIVE",
    "SF_",
    "SUBSET",
    "THEN",
    "THEOREM",
    "UNCHANGED",
    "UNION",
    "VARIABLE",
    "VARIABLES",
    "WF_",
    "WITH",
]
STANDARD = [
    "Append",
    "Assert",
    "BOOLEAN",
    "Cardinality",
    "FoldSet",
    "Head",
    "IsFiniteSet",
    "Len",
    "Nat",
    "Int",
    "PrintT",
    "Print",
    "Permutations",
    "SelectSeq",
    "Seq",
    "SortSeq",
    "STRING",
    "SubSeq",
    "TLCGet",
    "TLCSet",
    "Tail",
    "ToString",
]
_WORD = re.compile(r"(?:%%?|\\)?\w*$")


def complete(code: str, pos: int, names: list[str]) -> tuple[int, list[str]]:
    """Where the word before `pos` starts, and what completes it."""
    word = _WORD.search(code[:pos])
    start = word.start() if word else pos
    prefix = code[start:pos]
    line_start = code.rfind("\n", 0, start) + 1
    if prefix.startswith("%"):
        pool = [("%%" if m == "cfg" else "%") + m for m in MAGICS] if start == line_start else []
    else:
        pool = [*dict.fromkeys([*names, *STANDARD, *KEYWORDS])]
    return start, sorted(n for n in pool if n.startswith(prefix) and n != prefix)


def word_at(code: str, pos: int) -> str:
    """The name the cursor is in or just after."""
    before = re.search(r"\w*$", code[:pos])
    after = re.match(r"\w*", code[pos:])
    return (before[0] if before else "") + (after[0] if after else "")

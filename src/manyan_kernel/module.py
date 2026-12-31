"""The notebook's module: definitions in the order they were made, each from the cell that wrote it.

A definition made again replaces its operator where it stood, so what comes after it keeps
working; a new one goes at the end. Nothing here runs a checker: the kernel builds a candidate,
has the tools accept it, and only then keeps it (specs/kernel: ModuleOk, FailedKeeps).
"""

import re
from dataclasses import dataclass, replace

NAME = "Notebook"
EXTENDS = ("Integers", "Sequences", "FiniteSets", "TLC")

_NAMED = re.compile(r"(?:LOCAL\s+)?([A-Za-z_]\w*)\s*")
_DEFINES = re.compile(r"\s*==")
_OPENS = re.compile(r'"(?:[^"\\]|\\.)*"?|\\\*|\(\*')  # outside a comment: a string, `\*`, `(*`
_NESTS = re.compile(r"\(\*|\*\)")  # in a comment
_INFIX = re.compile(r"(?:LOCAL\s+)?\w+\s+([^\w\s]\S*)\s+\w+\s*==")
_DECL = re.compile(r"(VARIABLES?|CONSTANTS?)\b(.*)", re.S)
_RECURSIVE = re.compile(r"RECURSIVE\b(.*)", re.S)
_FACT = re.compile(
    r"(?:ASSUME|ASSUMPTION|AXIOM|THEOREM|LEMMA|PROPOSITION|COROLLARY)\b\s*(\w+\s*==)?"
)
_INSTANCE = re.compile(r"(?:LOCAL\s+)?INSTANCE\b")
_HEADER = re.compile(r"^-{4,}\s*MODULE\s+(\w+)\s*-{4,}", re.M)
_END = re.compile(r"^={4,}", re.M)
_EXTENDS = re.compile(r"^EXTENDS\b((?:[^\n]*,[ \t]*\n)*[^\n]*)", re.M)


def _name(key: str) -> str | None:
    """The name a unit's key gives, if it gives one."""
    if key.startswith(("RECURSIVE ", "ASSUME ", "INSTANCE ")):
        return None
    return key.removeprefix("VARIABLE ").removeprefix("CONSTANT ")


@dataclass(frozen=True)
class Unit:
    """A definition, a declaration or a fact: what one later definition of its key replaces."""

    key: str
    text: str
    cell: int  # the cell that wrote it
    line: int  # the line of that cell it starts at, from 1

    @property
    def name(self) -> str | None:
        """What it defines or declares, if it does."""
        return _name(self.key)


@dataclass(frozen=True)
class Source:
    """Module text, and which cell and line each of its lines came from."""

    text: str
    spans: tuple[tuple[int, int, int, int], ...]  # first line, last line, cell, cell's first line

    def locate(self, line: int) -> tuple[int, int] | None:
        """The cell and the line of that cell a line of the text came from; None for the header."""
        for first, last, cell, cell_line in self.spans:
            if first <= line <= last:
                return cell, cell_line + line - first
        return None


def _depth(line: str, depth: int) -> int:
    """How deep in (* comments *) a line ends. A string, and what follows `\\*`, hold no comment
    mark; a comment holds no string."""
    pos = 0
    while m := (_NESTS if depth else _OPENS).search(line, pos):
        pos = m.end()
        if m[0] == "\\*":
            break
        if m[0] == "(*":
            depth += 1
        elif m[0] == "*)":
            depth -= 1
    return depth


def _closes(text: str, start: int) -> int:
    """Where the bracket at `start` is closed, or -1."""
    depth = 0
    for i in range(start, len(text)):
        depth += (text[i] in "([") - (text[i] in ")]")
        if depth == 0:
            return i
    return -1


def _named(line: str) -> str | None:
    """The name a definition `Name == `, `Name(params) == ` or `Name[bounds] == ` gives."""
    if not (m := _NAMED.match(line)):
        return None
    end = m.end()
    if line[end : end + 1] in ("(", "["):
        if (end := _closes(line, end)) < 0:
            return None
        end += 1
    return m[1] if _DEFINES.match(line, end) else None


def _declared(word: str, rest: str) -> list[tuple[str, str]]:
    """Each name a declaration declares: its key, and the declaration of that name alone."""
    items = [i.strip() for i in _split_commas(rest) if i.strip()]
    return [(word + " " + re.sub(r"[(\s].*", "", i), f"{word} {i}") for i in items]


def _keys(line: str) -> list[tuple[str, str]] | None:
    """The units a line starts, each a key and its text for a declaration of one of several names
    (else ""), or None if it starts none."""
    if m := _DECL.match(line):
        pairs = _declared(m[1].rstrip("S"), m[2])
        return [(k, t if len(pairs) > 1 else "") for k, t in pairs] or None
    if m := _RECURSIVE.match(line):
        pairs = _declared("RECURSIVE", m[1])
        return [(k, t if len(pairs) > 1 else "") for k, t in pairs] or None
    if m := _FACT.match(line):
        return [(m[1].strip(" =") if m[1] else "ASSUME " + " ".join(line.split()), "")]
    if _INSTANCE.match(line):
        return [("INSTANCE " + " ".join(line.split()), "")]
    if name := _named(line):
        return [(name, "")]
    if m := _INFIX.match(line):
        return [(m[1], "")]
    return None


def _split_commas(text: str) -> list[str]:
    """Split at the commas outside brackets."""
    parts, depth, start = [], 0, 0
    for i, c in enumerate(text):
        depth += (c in "([") - (c in ")]")
        if c == "," and depth == 0:
            parts.append(text[start:i])
            start = i + 1
    return [*parts, text[start:]]


def _is_comment(line: str, was: int) -> bool:
    """Whether a line is blank or comment, `was` being the depth the line before it ended at."""
    return bool(was) or not line.strip() or line.lstrip().startswith(("\\*", "(*"))


def is_comment(text: str) -> bool:
    """Whether nothing is left of a text but blanks, when its comments are taken out."""
    depth = 0
    for line in text.split("\n"):
        pos = 0
        while True:
            m = (_NESTS if depth else _OPENS).search(line, pos)
            if not depth and line[pos : m.start() if m else len(line)].strip():
                return False
            if not m or m[0] == "\\*":
                break
            if m[0] != "(*" and m[0] != "*)":  # a string
                return False
            depth += 1 if m[0] == "(*" else -1
            pos = m.end()
    return True


def starts_unit(text: str) -> bool:
    """Whether a cell begins with a definition (or is only EXTENDS), not an expression."""
    names, text = take_extends(text)
    if names and not text.strip():
        return True
    depth = 0
    for line in text.split("\n"):
        was, depth = depth, _depth(line, depth)
        if _is_comment(line, was):
            continue
        return _keys(line) is not None
    return False


def split_units(text: str, cell: int, first_line: int = 1) -> list[Unit]:
    """The units of a cell's text. A comment above a unit goes with it."""
    units: list[tuple[list[tuple[str, str]], list[str], int]] = []  # keys, lines, line
    pending: list[str] = []
    depth = 0
    for no, line in enumerate(text.split("\n"), first_line):
        was, depth = depth, _depth(line, depth)
        keys = None if was else _keys(line)
        if keys:
            while pending and not pending[0].strip():  # blank lines before the first comment
                pending.pop(0)
            units.append((keys, [*pending, line], no - len(pending)))
            pending = []
        elif _is_comment(line, was):
            pending.append(line)
        elif units:
            units[-1][1].extend([*pending, line])
            pending = []
        else:
            raise ValueError(f"line {no}: not a definition")
    if units:
        units[-1][1].extend(pending)
    result = []
    for keys, lines, line in units:
        body = "\n".join(lines).rstrip()
        # a declaration of several names is a unit for each
        result += [Unit(key, text or body, cell, line) for key, text in keys]
    return result


@dataclass(frozen=True)
class Module:
    name: str = NAME
    extends: tuple[str, ...] = EXTENDS
    units: tuple[Unit, ...] = ()

    def define(self, units: list[Unit], extends: tuple[str, ...] = ()) -> "Module":
        """The module with units added: each replaces the unit of its key, if one was there before
        this call, where it stood; the others go at the end."""
        before = {u.key: i for i, u in enumerate(self.units)}
        result = list(self.units)
        for unit in units:
            if (i := before.pop(unit.key, None)) is not None:
                result[i] = unit
            else:
                result.append(unit)
        added = tuple(e for e in dict.fromkeys(extends) if e not in self.extends)
        return replace(self, extends=self.extends + added, units=tuple(result))

    def names(self) -> list[str]:
        """What the notebook defines or declares, in order."""
        return [u.name for u in self.units if u.name]

    def variables(self) -> list[str]:
        return [
            u.key.removeprefix("VARIABLE ") for u in self.units if u.key.startswith("VARIABLE ")
        ]

    def find(self, name: str) -> Unit | None:
        """The unit that defines or declares a name."""
        return next((u for u in self.units if u.name == name), None)

    def render(self) -> Source:
        lines = [f"---- MODULE {self.name} ----"]
        if self.extends:
            lines.append(f"EXTENDS {', '.join(self.extends)}")
        spans = []
        for u in self.units:
            body = u.text.split("\n")
            spans.append((len(lines) + 1, len(lines) + len(body), u.cell, u.line))
            lines += body
        return Source("\n".join([*lines, "===="]) + "\n", tuple(spans))


def take_extends(text: str) -> tuple[tuple[str, ...], str]:
    """The modules an EXTENDS line names, and the text without it, its lines kept blank."""
    m = _EXTENDS.search(text)
    if not m:
        return (), text
    names = tuple(n.strip() for n in m[1].split(",") if n.strip())
    return names, text[: m.start()] + re.sub(r"[^\n]", "", m[0]) + text[m.end() :]


def parse_module(text: str, cell: int) -> Module:
    """The module a cell holds: `---- MODULE Name ----` to `====`. Raises ValueError."""
    header = _HEADER.search(text)
    if not header:
        raise ValueError("no `---- MODULE Name ----` line")
    start = text.count("\n", 0, header.end()) + 2  # the line after the header
    body = text[header.end() + 1 :]
    if end := _END.search(body):
        body = body[: end.start()]
    extends, body = take_extends(body)
    return Module(header[1], extends, ()).define(split_units(body, cell, start))

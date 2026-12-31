"""Values and counterexamples, for the notebook."""

import re
from html import escape
from typing import Any

import manyan

_IDENT = re.compile(r"[A-Za-z_]\w*$")


def _order(v: Any) -> tuple:
    """TLC's order of values, where it has one: numbers, strings, tuples, sets."""
    if isinstance(v, bool):
        return (0, v)
    if isinstance(v, int):
        return (1, v)
    if isinstance(v, str):
        return (2, v)
    if isinstance(v, tuple):
        return (3, len(v), [_order(e) for e in v])
    if isinstance(v, frozenset):
        return (4, sorted(_order(e) for e in v))
    return (5, repr(v))


def tla(v: Any) -> str:
    """A value as TLC prints it."""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, manyan.Printed):
        return str(v)
    if isinstance(v, str):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    if isinstance(v, tuple):
        return "<<" + ", ".join(map(tla, v)) + ">>"
    if isinstance(v, frozenset):
        return "{" + ", ".join(map(tla, sorted(v, key=_order))) + "}"
    if isinstance(v, dict):
        keys = sorted(v, key=_order)
        if not keys:
            return "<<>>"
        if keys == list(range(1, len(keys) + 1)):
            return tla(tuple(v[k] for k in keys))
        if all(
            isinstance(k, str) and not isinstance(k, manyan.Printed) and _IDENT.match(k)
            for k in keys
        ):
            return "[" + ", ".join(f"{k} |-> {tla(v[k])}" for k in keys) + "]"
        return "(" + " @@ ".join(f"{tla(k)} :> {tla(v[k])}" for k in keys) + ")"
    return str(v)


def _rows(
    states: list[dict], actions: list[str], loop: int
) -> list[tuple[str, str, list[tuple[str, bool]]]]:
    """For each state: its number, the action into it and each variable's text, changed or not.
    A trace that loops ends with the step back."""
    rows, last = [], {}
    for i, state in enumerate(states):
        cells = [(tla(v), i > 0 and last.get(k) != v) for k, v in state.items()]
        rows.append((str(i + 1), actions[i] if i < len(actions) else "", cells))
        last = state
    if loop and len(actions) > len(states):
        rows.append((f"↩ {loop}", actions[len(states)], [("", False)] * len(last)))
    return rows


def trace(states: list[dict], actions: list[str], loop: int = 0) -> dict[str, str]:
    """A counterexample as a table of states, the variables that changed marked: HTML, Markdown,
    and plain text for a client that shows neither."""
    names = list(states[0]) if states else []
    rows = _rows(states, actions, loop)
    head = ["#", "action", *names]

    plain = [head] + [[n, a, *[("* " if ch else "  ") + t for t, ch in cs]] for n, a, cs in rows]
    widths = [max(len(r[i]) if i < len(r) else 0 for r in plain) for i in range(len(head))]
    text = (
        "\n".join(
            " | ".join(c.ljust(w) for c, w in zip(r, widths, strict=False)).rstrip() for r in plain
        )
        + "\n(* marks a variable the step changed)"
    )
    md = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for n, a, cs in rows:
        cells = [f"**{t}**" if ch else t for t, ch in cs]
        md.append("| " + " | ".join([n, a, *[c.replace("|", "\\|") for c in cells]]) + " |")
    th = "".join(f"<th style='text-align:left'>{escape(h)}</th>" for h in head)
    body = ""
    for n, a, cs in rows:
        tds = "".join(
            "<td style='background:rgba(255,193,7,.25);font-weight:bold'>" + escape(t) + "</td>"
            if ch
            else f"<td>{escape(t)}</td>"
            for t, ch in cs
        )
        body += f"<tr><td>{escape(n)}</td><td>{escape(a)}</td>{tds}</tr>"
    html = (
        f"<table class='manyan-trace' style='border-collapse:collapse'><thead><tr>{th}</tr>"
        f"</thead><tbody>{body}</tbody></table>"
    )
    return {"text/html": html, "text/markdown": "\n".join(md), "text/plain": text}

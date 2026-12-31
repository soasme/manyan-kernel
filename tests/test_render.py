import manyan
import pytest

from manyan_kernel import render
from manyan_kernel.checker import TraceHider


@pytest.mark.parametrize(
    "value, text",
    [
        (True, "TRUE"),
        (-3, "-3"),
        ('a"b', '"a\\"b"'),
        ((1, "x"), '<<1, "x">>'),
        (frozenset({3, 1, 2}), "{1, 2, 3}"),
        (frozenset(), "{}"),
        (manyan.Function(), "<<>>"),
        (manyan.Function({1: "a", 2: "b"}), '<<"a", "b">>'),
        (manyan.Function({"b": 1, "a": frozenset({2})}), "[a |-> {2}, b |-> 1]"),
        (manyan.Function({"x y": 1}), '("x y" :> 1)'),
        (manyan.Function({1: 1, 3: 2}), "(1 :> 1 @@ 3 :> 2)"),
        (manyan.Printed("m1"), "m1"),
    ],
)
def test_tla_prints_values_as_tlc_does(value, text):
    assert render.tla(value) == text


STATES = [{"x": 0, "y": "a"}, {"x": 1, "y": "a"}, {"x": 1, "y": "b|c"}]
ACTIONS = ["Init", "Inc", "Flip"]


def test_trace_marks_the_variables_a_step_changed():
    bundle = render.trace(STATES, ACTIONS)
    assert set(bundle) == {"text/html", "text/markdown", "text/plain"}
    assert bundle["text/markdown"].splitlines() == [
        "| # | action | x | y |",
        "|---|---|---|---|",
        '| 1 | Init | 0 | "a" |',
        '| 2 | Inc | **1** | "a" |',
        '| 3 | Flip | 1 | **"b\\|c"** |',
    ]
    assert bundle["text/plain"].splitlines() == [
        "# | action | x   | y",
        '1 | Init   |   0 |   "a"',
        '2 | Inc    | * 1 |   "a"',
        '3 | Flip   |   1 | * "b|c"',
        "(* marks a variable the step changed)",
    ]
    assert bundle["text/html"].count("font-weight:bold") == 2
    assert (
        "<td style='background:rgba(255,193,7,.25);font-weight:bold'>&quot;b|c&quot;</td>"
        in (bundle["text/html"])
    )


def test_a_trace_that_loops_ends_with_the_step_back():
    bundle = render.trace(STATES[:2], ["Init", "Inc", "Inc"], loop=1)
    assert bundle["text/markdown"].splitlines()[-1] == "| ↩ 1 | Inc |  |  |"


def test_html_is_escaped():
    bundle = render.trace([{"s": manyan.Printed("<b>")}], ["Init"])
    assert "<b>" not in bundle["text/html"]
    assert "&lt;b&gt;" in bundle["text/html"]


def test_the_hider_swallows_a_counterexample_and_gives_it_back():
    hide = TraceHider()
    lines = [
        "Finished computing initial states",
        "Error: Invariant Inv is violated.",
        "Error: The behavior up to this point is:",
        "State 1: <Initial predicate>",
        "x = 0",
        "",
        "2 states generated, 2 distinct states found, 0 states left on queue.",
    ]
    shown = [hide(line) for line in lines]
    assert shown == [
        lines[0],
        lines[1],
        lines[2] + "\n(the trace is shown below)",
        None,
        None,
        None,
        lines[6],
    ]
    assert hide.hidden == lines[3:6]

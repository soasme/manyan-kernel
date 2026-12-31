from manyan_kernel.errors import Problem, explain, problems
from manyan_kernel.module import Source

SANY = """manyan version 0.38.3
Semantic errors:

*** Errors: 2

line 6, col 23 to line 6, col 24 of module Notebook

Could not find declaration or definition of symbol '\\o'.

line 6, col 15 to line 6, col 30 of module Notebook

Couldn't resolve infix operator symbol `\\o'.

Error: Parsing or semantic analysis failed.
"""

PARSE = """manyan version 0.38.3
***Parse Error***
Encountered ")": unexpected token at line 4, column 18 in Eval.tla

Error: Parsing or semantic analysis failed.
"""

EVAL = """Error: Attempted to apply Head to the empty sequence.
Error: The error occurred when TLC was evaluating the nested
expressions at the following positions:
0. Line 4, column 10 to line 4, column 35 in Eval
1. Line 4, column 10 to line 4, column 26 in Eval
2. Line 4, column 16 to line 4, column 25 in Eval
0 states generated, 0 distinct states found, 0 states left on queue.
"""

CHOOSE = """Error: Attempted to compute the value of an expression of
form CHOOSE x \\in S: P, but S was not enumerable.
line 4, col 16 to line 4, col 38 of module Eval
Error: The error occurred when TLC was evaluating the nested
"""


def test_semantic_errors_come_with_their_places():
    assert problems(SANY, "Notebook") == [
        Problem("Could not find declaration or definition of symbol '\\o'.", "Notebook", 6, 23),
        Problem("Couldn't resolve infix operator symbol `\\o'.", "Notebook", 6, 15),
    ]


def test_a_parse_error_has_the_module_of_its_file():
    assert problems(PARSE, "Notebook") == [
        Problem('Encountered ")": unexpected token', "Eval", 4, 18)
    ]


def test_an_evaluation_error_is_placed_at_the_innermost_expression():
    [p] = problems(EVAL, "Eval")
    assert (p.module, p.line, p.col) == ("Eval", 4, 16)
    assert p.message == "Attempted to apply Head to the empty sequence."


def test_an_error_with_a_place_after_its_message():
    [p] = problems(CHOOSE, "Eval")
    assert (p.line, p.col) == (4, 16)
    assert p.message.startswith("Attempted to compute the value of an expression of\nform CHOOSE")


def test_an_error_with_no_place_is_the_message_alone():
    assert problems("Error: The configuration file did not specify the initial state.\n", "M") == [
        Problem("The configuration file did not specify the initial state.", "", 0, 0)
    ]


def test_a_lexical_error_is_in_the_module_given():
    out = "Lexical error at line 3, column 5.  Encountered: '#' (35)\n"
    assert problems(out, "Notebook") == [Problem("Encountered: '#' (35)", "Notebook", 3, 5)]


def test_explain_maps_a_place_to_its_cell():
    source = Source("h\ne\nA == 1\nB == Cx\n====\n", ((3, 3, 2, 1), (4, 4, 5, 3)))
    lines = {5: ["", "", "B == Cx"]}
    problem = Problem("Unknown operator: `Cx'.", "Notebook", 4, 6)
    assert explain(problem, {"Notebook": source}, lines) == (
        "In [5], line 3, col 6:\n    B == Cx\n         ^\nUnknown operator: `Cx'."
    )


def test_explain_says_where_in_the_module_when_no_cell_has_it():
    source = Source("h\nEXTENDS Nope\n====\n", ())
    problem = Problem("Could not find module Nope.", "Notebook", 2, 9)
    assert explain(problem, {"Notebook": source}, {}) == (
        "Could not find module Nope. (line 2 of Notebook)"
    )


def test_a_problem_said_twice_is_one():
    twice = SANY.replace("Notebook", "Mine") + SANY.replace("Notebook", "Mine")
    assert len(problems(twice, "Mine")) == 2

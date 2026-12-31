import pytest

from manyan_kernel.module import Module, parse_module, split_units, starts_unit, take_extends


def keys(text, cell=1):
    return [u.key for u in split_units(text, cell)]


def test_a_definition_is_a_unit_keyed_by_its_name():
    assert keys("Inc(n) == n + 1\nInit == x = 0") == ["Inc", "Init"]


def test_a_function_definition_and_an_infix_one():
    assert keys("f[x \\in S] == x\na (+) b == a + b") == ["f", "(+)"]


def test_continuation_lines_stay_with_their_unit():
    [unit] = split_units("Init == /\\ x = 0\n        /\\ y = 0", 1)
    assert unit.text == "Init == /\\ x = 0\n        /\\ y = 0"


def test_a_comment_above_a_definition_goes_with_it():
    units = split_units("A == 1\n\\* about B\nB == 2", 4)
    assert [(u.key, u.text, u.line) for u in units] == [
        ("A", "A == 1", 1),
        ("B", "\\* about B\nB == 2", 2),
    ]


def test_a_block_comment_hides_what_looks_like_a_definition():
    units = split_units("A == 1\n(* old\nB == 2\n*)\nC == 3", 1)
    assert [u.key for u in units] == ["A", "C"]
    assert units[1].text.startswith("(* old")


def test_a_declaration_of_several_names_is_a_unit_each():
    units = split_units("VARIABLES x, y\nCONSTANT F(_, _), N", 1)
    assert [(u.key, u.text) for u in units] == [
        ("VARIABLE x", "VARIABLE x"),
        ("VARIABLE y", "VARIABLE y"),
        ("CONSTANT F", "CONSTANT F(_, _)"),
        ("CONSTANT N", "CONSTANT N"),
    ]


def test_a_declaration_of_one_name_keeps_its_text():
    [unit] = split_units("VARIABLES x", 1)
    assert (unit.key, unit.text) == ("VARIABLE x", "VARIABLES x")


def test_recursive_and_its_definition_are_two_units():
    assert keys("RECURSIVE F(_)\nF(n) == n") == ["RECURSIVE F", "F"]


def test_facts_and_instances_have_keys():
    assert keys("ASSUME N > 0\nTHEOREM Foo == TRUE\nINSTANCE Bar") == [
        "ASSUME ASSUME N > 0",
        "Foo",
        "INSTANCE INSTANCE Bar",
    ]


def test_text_that_starts_no_unit_is_an_error():
    with pytest.raises(ValueError, match="line 1"):
        split_units("1 + 2", 1)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Foo == 1", True),
        ("\\* comment\n\n(* block *)\nFoo(x) == x", True),
        ("EXTENDS Bags", True),
        ("1 + 2", False),
        ("Foo(1)", False),
        ("x = y", False),
        ("", False),
    ],
)
def test_starts_unit(text, expected):
    assert starts_unit(text) is expected


def test_take_extends_keeps_the_lines():
    names, rest = take_extends("EXTENDS Bags,\n  Naturals\nA == 1")
    assert names == ("Bags", "Naturals")
    assert rest == "\n\nA == 1"


def module(*cells):
    m = Module()
    for n, text in enumerate(cells, 1):
        m = m.define(split_units(text, n))
    return m


def test_a_new_definition_goes_at_the_end():
    assert module("A == 1", "B == 2").names() == ["A", "B"]


def test_a_redefinition_replaces_the_operator_where_it_stood():
    m = module("A == 1\nB == A", "A == 5")
    assert m.names() == ["A", "B"]
    assert m.find("A").text == "A == 5"
    assert m.find("A").cell == 2
    assert m.find("B").cell == 1


def test_a_definition_twice_in_one_cell_is_kept_twice():
    assert module("A == 1\nA == 2").names() == ["A", "A"]


def test_a_variable_declared_again_is_not_declared_twice():
    m = module("VARIABLE x", "VARIABLE x")
    assert m.variables() == ["x"]


def test_extends_adds_modules_once():
    m = Module().define([], ("Bags", "TLC", "Bags"))
    assert m.extends == ("Integers", "Sequences", "FiniteSets", "TLC", "Bags")


def test_render_maps_lines_back_to_cells():
    m = module("A == 1\nB == A", "\\* c\nC == 3")
    source = m.render()
    assert source.text.splitlines()[:3] == [
        "---- MODULE Notebook ----",
        "EXTENDS Integers, Sequences, FiniteSets, TLC",
        "A == 1",
    ]
    assert source.text.endswith("====\n")
    assert source.locate(1) is None
    assert source.locate(3) == (1, 1)
    assert source.locate(4) == (1, 2)
    assert source.locate(5) == (2, 1)
    assert source.locate(6) == (2, 2)


def test_a_module_cell_gives_a_module_of_its_own():
    m = parse_module("---- MODULE Foo ----\nEXTENDS Naturals\n\nA == 1\n\\* b\nB == 2\n====\n", 7)
    assert (m.name, m.extends, m.names()) == ("Foo", ("Naturals",), ["A", "B"])
    assert [(u.cell, u.line) for u in m.units] == [(7, 4), (7, 5)]


def test_a_module_cell_without_a_header_is_an_error():
    with pytest.raises(ValueError, match="MODULE"):
        parse_module("A == 1", 1)


def test_find_does_not_take_a_recursive_declaration_for_the_definition():
    m = module("RECURSIVE F(_)\nF(n) == n")
    assert m.find("F").text == "F(n) == n"
    assert m.names() == ["F"]

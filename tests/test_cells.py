import pytest

from manyan_kernel.cells import classify, constants


@pytest.mark.parametrize(
    "code, kind",
    [
        ("", "empty"),
        ("  \n\n", "empty"),
        ("\\* only a comment", "empty"),
        ("\\* one\n\n\\* two", "empty"),
        ("(* only a\n block comment *)", "empty"),
        ("(* a *) \\* b\n(* c\n d *)", "empty"),
        ("(* note *) 1 + 1", "expr"),
        ("(* a\n b *) 1 + 1", "expr"),
        ("(* note *) Inc(n) == n + 1", "defs"),
        ("(* a *) (* b *) x == 1", "defs"),
        ("(* (* nested *) *) 1", "expr"),
        ("\\* c (*\n1", "expr"),
        ("(* a *)\n\\* b", "empty"),
        ("Foo == 1", "defs"),
        ("VARIABLE x", "defs"),
        ("1 + 1", "expr"),
        ("Foo(2)", "expr"),
        ("---- MODULE M ----\n====", "module"),
        ("\\* hi\n---- MODULE M ----\n====", "module"),
        ("%check", "magic"),
    ],
)
def test_kind(code, kind):
    assert classify(code).kind == kind


def test_a_magic_has_its_arguments_and_a_body():
    cell = classify("%check -workers 2\nINIT Init\nNEXT Next")
    assert (cell.magic, cell.args, cell.body) == ("check", "-workers 2", "INIT Init\nNEXT Next")


def test_the_column_of_an_expression_is_kept():
    assert classify("%eval 1 + 2").args_col == 6


def test_cfg_is_a_cell_magic_and_the_rest_are_line_magics():
    assert classify("%%cfg\nINIT Init").magic == "cfg"
    with pytest.raises(ValueError, match="unknown magic %cfg"):
        classify("%cfg")
    with pytest.raises(ValueError, match="unknown magic %%check"):
        classify("%%check")


def test_an_unknown_magic_names_the_known_ones():
    with pytest.raises(ValueError, match=r"unknown magic %foo; the magics are %check"):
        classify("%foo")


def test_constants_keeps_only_the_constant_sections():
    cfg = "INIT Init\nNEXT Next\nCONSTANT\n  N = 3\n  M = 4\nINVARIANT Inv\nCONSTANTS K = 1"
    assert constants(cfg) == "CONSTANT\n  N = 3\n  M = 4\nCONSTANTS K = 1"

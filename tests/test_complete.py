from manyan_kernel.complete import complete, word_at


def test_complete_names_of_the_module_and_the_standard_ones():
    start, matches = complete("x == Inc(Le", 11, ["Inc", "Init"])
    assert (start, matches) == (9, ["Len"])
    assert complete("In", 2, ["Inc", "Init"])[1] == ["Inc", "Init", "Int"]


def test_a_name_that_is_complete_is_not_offered_again():
    assert complete("Inc", 3, ["Inc"])[1] == []


def test_magics_complete_at_the_start_of_a_line():
    assert complete("%c", 2, []) == (0, ["%check"])
    assert complete("%%c", 3, []) == (0, ["%%cfg"])
    assert complete("1\n%ev", 5, []) == (2, ["%eval"])
    assert complete("1 + %ev", 7, []) == (4, [])


def test_word_at():
    assert word_at("Foo(Bar)", 5) == "Bar"
    assert word_at("Foo(Bar)", 3) == "Foo"
    assert word_at("%check", 3) == "check"

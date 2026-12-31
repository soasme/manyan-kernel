"""Each tests/cells/NAME.cells or .ipynb run in a real kernel gives tests/cells/NAME.out.
With MANYAN_KERNEL_TLC set (`make test` does), each %check is also run on TLC, which must agree."""

import difflib
import os
import shlex

import pytest

import golden

pytestmark = pytest.mark.kernel
TLC = shlex.split(os.environ.get("MANYAN_KERNEL_TLC", ""))


@pytest.mark.parametrize("path", golden.cases([]), ids=lambda p: p.name)
def test_the_messages_are_the_golden(path):
    got = golden.run(path, TLC or None)
    want = path.with_suffix(".out").read_text()
    assert got == want, "\n".join(
        difflib.unified_diff(want.splitlines(), got.splitlines(), "golden", "got", lineterm="")
    )

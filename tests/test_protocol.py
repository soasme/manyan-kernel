"""A real kernel, driven as Jupyter does. Each test is a property of specs/kernel."""

import os
import signal
import subprocess
import sys
import time

import pytest

from harness import notebook

pytestmark = pytest.mark.kernel

COUNTER = """VARIABLE x
Inc(n) == n + 1
Init == x = 0
Next == x' = Inc(x)
Inv == x < 3"""

FOREVER = """---- MODULE Forever ----
EXTENDS Naturals
VARIABLES x, y
Init == x = 0 /\\ y = 0
Next == \\/ x < 100000 /\\ x' = x + 1 /\\ y' = y
        \\/ y < 100000 /\\ y' = y + 1 /\\ x' = x
===="""

NOISY = """---- MODULE Noisy ----
EXTENDS Naturals, TLC
VARIABLE n
Init == n = 0
Next == n < 3000 /\\ n' = n + 1 /\\ PrintT(<<"line", n'>>)
===="""

CHECK_FOREVER = "%check -workers 1\nINIT Init\nNEXT Next\nCHECK_DEADLOCK FALSE"


def test_a_cell_gets_busy_output_one_reply_and_idle_in_order(nb):
    first = nb.run("%version")
    assert first.status == "ok" and first.count == 1
    assert first.kinds() == ["stream"]
    second = nb.run("1 + 1")
    assert (second.count, second.result()) == (2, "2")
    assert nb.run("Bogus(1)").status == "error"
    assert nb.run("3 * 3").count == 4


def test_a_failing_cell_leaves_the_module_as_it_was(nb):
    nb.run("A == 1\nB == A + 1")
    bad = nb.run("A == Missing")
    assert bad.status == "error"
    assert "Missing" in bad.error()["evalue"] or "Missing" in "".join(bad.error()["traceback"])
    assert nb.run("B").result() == "2"
    nb.run("C == Nope(")
    assert nb.run("A + B").result() == "3"


def test_a_redefinition_replaces_the_operator_where_it_stood(nb):
    nb.run("A == 1\nB == A + 1")
    done = nb.run("A == 10")
    assert done.lines() == ["replaced A"]
    assert nb.run("B").result() == "11"


def test_a_redefinition_that_would_make_a_cycle_is_refused(nb):
    nb.run("A == 1\nB == A + 1")
    refused = nb.run("A == B + 1")
    assert refused.status == "error"
    assert nb.run("B").result() == "2"


def test_a_module_cell_replaces_the_module_and_a_failing_one_does_not(nb):
    nb.run("A == 1")
    assert nb.run("---- MODULE Other ----\nEXTENDS Naturals\nB == 7\n====").status == "ok"
    assert nb.run("B * 2").result() == "14"
    assert nb.run("A").status == "error"
    assert nb.run("---- MODULE Broken ----\nC == D\n====").status == "error"
    assert nb.run("B").result() == "7"


def test_reset_empties_the_module(nb):
    nb.run("A == 1")
    nb.run("%reset")
    assert nb.run("A").status == "error"


def test_a_check_streams_its_output_and_shows_the_trace_as_a_table(nb):
    nb.run(COUNTER)
    check = nb.run("%check\nINIT Init\nNEXT Next\nINVARIANT Inv\nCHECK_DEADLOCK FALSE")
    assert check.status == "ok"
    assert "Error: Invariant Inv is violated." in check.lines()
    assert "State 1: <Initial predicate>" not in check.lines()
    [table] = [m for m in check.messages if m["msg_type"] == "display_data"]
    assert set(table["content"]["data"]) == {"text/html", "text/markdown", "text/plain"}
    assert "**3**" in table["content"]["data"]["text/markdown"]
    again = nb.run("%trace text")
    assert list(again.messages[0]["content"]["data"]) == ["text/plain"]


def test_a_check_that_fails_in_evaluation_still_shows_the_trace(nb):
    nb.run("VARIABLE x\nInit == x = 0\nNext == x' = IF x < 2 THEN x + 1 ELSE <<1>>[x]")
    check = nb.run("%check")
    assert check.status == "error"
    assert "Attempted to access index 2" in check.error()["evalue"] + "".join(
        check.error()["traceback"]
    )
    assert "State 1: <Initial predicate>" not in check.lines()
    [table] = [m for m in check.messages if m["msg_type"] == "display_data"]
    assert "**2**" in table["content"]["data"]["text/markdown"]
    assert nb.run("%trace text").status == "ok"


def test_a_cell_of_only_comments_does_nothing(nb):
    nb.run("A == 1")
    for code in ("\\* only a comment", "(* only a\nblock comment *)"):
        cell = nb.run(code)
        assert (cell.status, cell.kinds()) == ("ok", [])
    assert nb.run("A").result() == "1"


def test_a_cell_with_code_after_a_block_comment_runs_the_code(nb):
    assert nb.run("(* note *) 1 + 1").result() == "2"
    assert nb.run("(* (* nested *) *) 1").result() == "1"
    nb.run("(* a *) (* b *) x == 1")
    assert nb.run("x").result() == "1"


def test_a_cell_with_code_after_a_line_comment_runs_the_code(nb):
    assert nb.run("\\* c\n1 + 1").result() == "2"
    assert nb.run("\\* c (*\n2 + 2").result() == "4"


def test_a_cell_of_two_kinds_of_comment_does_nothing(nb):
    cell = nb.run("(* a *)\n\\* b")
    assert (cell.status, cell.kinds()) == ("ok", [])


def test_a_definition_after_a_line_comment_with_a_comment_opener_is_kept(nb):
    nb.run("D == 1 \\* see (*\nE == 2")
    assert nb.run("D == 5").text() == "replaced D\n"
    assert nb.run("E").result() == "2"


def test_a_check_with_no_config_uses_init_and_next(nb):
    nb.run(COUNTER)
    nb.run("Next == x < 3 /\\ x' = Inc(x)")
    check = nb.run("%check")
    assert check.status == "ok"
    assert "Error: Deadlock reached." in check.lines()


def test_an_interrupt_stops_a_running_check_and_the_kernel_goes_on(nb):
    nb.run(FOREVER)
    check = nb.send(CHECK_FOREVER)
    nb.stream_until(check, "Finished computing initial states")  # output arrives as it is written
    assert nb.processes()
    started = time.monotonic()
    nb.manager.interrupt_kernel()
    cell = nb.collect(check, CHECK_FOREVER, timeout=20)
    assert time.monotonic() - started < 10
    assert cell.status == "error" and cell.error()["ename"] == "KeyboardInterrupt"
    assert nb.processes() == []
    assert nb.run("2 + 2").result() == "4"


def test_an_interrupt_of_an_idle_kernel_is_dropped_not_kept_for_the_next_cell(nb):
    nb.run("A == 1")
    nb.manager.interrupt_kernel()
    time.sleep(0.5)
    assert nb.run("A + 1").result() == "2"
    nb.run(FOREVER)
    check = nb.send(CHECK_FOREVER)
    nb.stream_until(check, "Finished computing initial states")
    nb.manager.interrupt_kernel()
    nb.collect(check, CHECK_FOREVER, timeout=20)


def test_a_restart_ends_the_check_and_starts_with_an_empty_module(nb):
    nb.run("A == 1")
    nb.run(FOREVER)
    check = nb.send(CHECK_FOREVER)
    nb.stream_until(check, "Finished computing initial states")
    running = nb.processes()
    assert running
    nb.manager.restart_kernel(now=True)
    nb.client.wait_for_ready(timeout=60)
    deadline = time.monotonic() + 10
    while nb.alive(running) and time.monotonic() < deadline:
        time.sleep(0.1)
    assert nb.alive(running) == []
    nb.cells.clear()  # the counts begin again with the new kernel
    assert nb.run("A").status == "error"
    assert nb.cells[0].count == 1


def test_a_check_whose_process_dies_is_an_error_and_the_kernel_stays(nb):
    nb.run(FOREVER)
    check = nb.send(CHECK_FOREVER)
    nb.stream_until(check, "Finished computing initial states")
    for pid in nb.processes():
        os.kill(pid, signal.SIGKILL)
    cell = nb.collect(check, CHECK_FOREVER, timeout=20)
    assert cell.status == "error"
    assert nb.run("1").result() == "1"


def test_every_line_of_a_check_arrives_in_order_before_idle(nb):
    nb.run(NOISY)
    cell = nb.run("%check -workers 1\nINIT Init\nNEXT Next\nCHECK_DEADLOCK FALSE")
    lines = [x for x in cell.lines() if x.startswith('<<"line"')]
    assert lines == [f'<<"line", {i}>>' for i in range(1, 3001)]
    assert nb.run("1 + 1").kinds() == ["execute_result"]  # nothing of it is left to arrive


def test_an_interrupt_keeps_the_lines_already_written(nb):
    nb.run(NOISY.replace("3000", "100000000"))
    check = nb.send("%check -workers 1\nINIT Init\nNEXT Next\nCHECK_DEADLOCK FALSE")
    nb.stream_until(check, '<<"line", 100>>', timeout=120)
    nb.manager.interrupt_kernel()
    cell = nb.collect(check, "", timeout=30)
    numbers = [int(x.split(", ")[1].rstrip(">")) for x in cell.lines() if x.startswith('<<"line"')]
    assert numbers == list(range(1, len(numbers) + 1))
    assert nb.processes() == []


def test_completion_and_inspection(nb):
    nb.run("Increment(n) == n + 1")
    reply = nb.client.complete("Incr", 4)
    msg = nb.client.get_shell_msg(timeout=20)["content"]
    assert msg["matches"] == ["Increment"] and (msg["cursor_start"], msg["cursor_end"]) == (0, 4)
    nb.client.inspect("Increment(2)", 3)
    found = nb.client.get_shell_msg(timeout=20)["content"]
    assert found["found"] and "Increment(n) == n + 1" in found["data"]["text/plain"]
    assert reply


def test_a_local_module_is_found_beside_the_notebook(tmp_path):
    (tmp_path / "Mine.tla").write_text(
        "---- MODULE Mine ----\nEXTENDS Integers\nTwice(n) == 2 * n\n====\n"
    )
    with notebook(cwd=tmp_path) as nb:
        assert nb.run("EXTENDS Mine").status == "ok"
        assert nb.run("Twice(4)").result() == "8"


def test_the_kernelspec_installs_and_names_this_python(tmp_path):
    done = subprocess.run(
        [sys.executable, "-m", "manyan_kernel", "install", "--prefix", str(tmp_path)],
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr
    spec = (tmp_path / "share/jupyter/kernels/manyan/kernel.json").read_text()
    assert sys.executable in spec and "manyan_kernel" in spec

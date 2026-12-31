import itertools
import threading
from types import SimpleNamespace

from manyan_kernel.checker import _batches


def test_batches_come_out_while_a_process_writes_faster_than_they_are_taken():
    """With a queue, the wait for more output ended only when the queue was empty, which on
    Python 3.10 and 3.11 it was not for as long as Manyan wrote."""
    process = SimpleNamespace(stdout=(f"line {i}\n" for i in itertools.count()))
    first: list[list[str]] = []
    taken = threading.Event()

    def take() -> None:
        first.append(next(_batches(process)))  # ty: ignore[invalid-argument-type]
        taken.set()

    threading.Thread(target=take, daemon=True).start()
    assert taken.wait(5), "no batch in 5 seconds"
    assert first[0][0] == "line 0\n"


def test_every_line_comes_out_once_in_order_and_the_end_ends_it():
    process = SimpleNamespace(stdout=iter([f"{i}\n" for i in range(50000)]))
    lines = [line for batch in _batches(process) for line in batch]  # ty: ignore[invalid-argument-type]
    assert lines == [f"{i}\n" for i in range(50000)]


def test_a_process_with_no_output_gives_no_batch():
    assert list(_batches(SimpleNamespace(stdout=iter([])))) == []  # ty: ignore[invalid-argument-type]

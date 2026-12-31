"""Drive a real kernel with jupyter_client; check the design spec's invariants on its messages."""

import contextlib
import os
import queue
import subprocess
import tempfile
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from jupyter_client.manager import KernelManager

from manyan_kernel.install import install


def install_spec(prefix: Path) -> None:
    """Make `manyan` a kernel Jupyter finds, for this process and the kernels it starts."""
    install(prefix=str(prefix))
    os.environ["JUPYTER_PATH"] = str(prefix / "share" / "jupyter")


@dataclass
class Cell:
    code: str
    count: int = 0
    status: str = ""
    messages: list[dict[str, Any]] = field(default_factory=list)  # the IOPub messages, in order

    def kinds(self) -> list[str]:
        return [m["msg_type"] for m in self.messages]

    def text(self) -> str:
        return "".join(m["content"]["text"] for m in self.messages if m["msg_type"] == "stream")

    def lines(self) -> list[str]:
        return self.text().splitlines()

    def result(self) -> str:
        [r] = [m for m in self.messages if m["msg_type"] == "execute_result"]
        return r["content"]["data"]["text/plain"]

    def error(self) -> dict[str, Any]:
        [e] = [m for m in self.messages if m["msg_type"] == "error"]
        return e["content"]


class Notebook:
    """A kernel and a client of it."""

    def __init__(self, env: dict[str, str] | None = None, cwd: Path | None = None) -> None:
        self.dir = tempfile.mkdtemp(prefix="manyan-test-")
        self.manager = KernelManager(kernel_name="manyan")
        self.manager.start_kernel(
            env={**os.environ, "MANYAN_KERNEL_DIR": self.dir, **(env or {})},
            cwd=str(cwd) if cwd else None,
        )
        self.client = self.manager.client()
        self.client.start_channels()
        self.client.wait_for_ready(timeout=60)
        self.cells: list[Cell] = []
        self.backlog: list[dict[str, Any]] = []  # messages `stream_until` read on the way

    def send(self, code: str) -> str:
        return self.client.execute(code, store_history=True, stop_on_error=False)

    def collect(self, msg_id: str, code: str = "", timeout: float = 120) -> Cell:
        """The messages of a request until its idle, and its reply."""
        cell = Cell(code)
        deadline = time.monotonic() + timeout
        while True:
            try:
                msg = (
                    self.backlog.pop(0)
                    if self.backlog
                    else self.client.get_iopub_msg(timeout=max(deadline - time.monotonic(), 0.01))
                )
            except queue.Empty:
                raise TimeoutError(f"no idle for {code!r}; got {cell.kinds()}") from None
            if msg["parent_header"].get("msg_id") != msg_id:
                continue
            if msg["msg_type"] == "status" and msg["content"]["execution_state"] == "idle":
                break
            if msg["msg_type"] != "status" and msg["msg_type"] != "execute_input":
                cell.messages.append(msg)
        while True:
            reply = self.client.get_shell_msg(timeout=max(deadline - time.monotonic(), 0.01))
            if reply["parent_header"].get("msg_id") == msg_id:
                break
        cell.status = reply["content"]["status"]
        cell.count = reply["content"]["execution_count"]
        self.cells.append(cell)
        return cell

    def run(self, code: str, timeout: float = 120) -> Cell:
        return self.collect(self.send(code), code, timeout)

    def stream_until(self, msg_id: str, text: str, timeout: float = 60) -> None:
        """Wait for a line of output of a request still running."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with contextlib.suppress(queue.Empty):
                msg = self.client.get_iopub_msg(timeout=0.2)
                self.backlog.append(msg)
                if (
                    msg["parent_header"].get("msg_id") == msg_id
                    and msg["msg_type"] == "stream"
                    and text in msg["content"]["text"]
                ):
                    return
        raise TimeoutError(f"no {text!r} from a request that runs")

    def processes(self) -> list[int]:
        """The Manyan processes of this notebook's kernel that are alive: those that name its
        directory, and the kernel's descendants."""
        table = subprocess.run(
            ["ps", "-eo", "pid=,ppid=,stat=,args="], capture_output=True, text=True
        ).stdout
        rows = [line.split(None, 3) for line in table.splitlines()]
        parent = {int(r[0]): int(r[1]) for r in rows if len(r) == 4 and "Z" not in r[2]}
        kernel = self.manager.provisioner.pid  # ty: ignore[possibly-unbound-attribute]
        found = [
            int(r[0])
            for r in rows
            if len(r) == 4 and "Z" not in r[2] and self.dir in r[3] and "-DTLA-Library" in r[3]
        ]
        for pid in parent:
            up = pid
            while up in parent and up != kernel:
                up = parent[up]
            if up == kernel and pid != kernel and pid not in found:
                found.append(pid)
        return found

    def alive(self, pids: list[int]) -> list[int]:
        """Those of the processes that are still there."""
        table = subprocess.run(["ps", "-eo", "pid=,stat="], capture_output=True, text=True).stdout
        live = {
            int(r[0]) for r in map(str.split, table.splitlines()) if len(r) == 2 and "Z" not in r[1]
        }
        return [p for p in pids if p in live]

    def close(self) -> None:
        self.client.stop_channels()
        self.manager.shutdown_kernel(now=True)


@contextlib.contextmanager
def notebook(**kwargs: Any) -> Iterator[Notebook]:
    nb = Notebook(**kwargs)
    try:
        yield nb
    finally:
        nb.close()


def check_protocol(cells: list[Cell]) -> None:
    """Of the messages of the cells run in one kernel, what specs/kernel/Kernel.tla's invariants
    `Ordered` and `ReplyOnce` say: each request's output is between its busy and its idle (which
    `Notebook.collect` read), with at most one outcome, the last message; execution counts are
    1, 2, 3, ...; a cell with an `error` message replied with error, one without replied ok."""
    for i, cell in enumerate(cells, 1):
        assert cell.count == i, f"execution_count of {cell.code!r}"
        kinds = cell.kinds()
        outcomes = [k for k in kinds if k in ("error", "execute_result")]
        assert kinds.count("error") == (cell.status == "error"), kinds
        assert len(outcomes) <= 1, kinds
        assert "error" not in kinds or kinds[-1] == "error", kinds  # nothing after the outcome

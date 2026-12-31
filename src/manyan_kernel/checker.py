"""Manyan as a process of its own: its output as it is written, and a way to stop it."""

import json
import os
import queue
import re
import signal
import subprocess
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import manyan

# Manyan's exit statuses that are an answer to a check: no error, a deadlock,
# an invariant or a property violated.
ANSWERS = (0, 11, 12, 13)
BATCH = 0.05  # seconds
_TRACE_START = re.compile(
    r"Error: (The behavior up to this point is"
    r"|The following behavior constitutes a counter-example)"
)
_TRACE_END = re.compile(
    r"\d+ states generated|Error:|Model checking|The depth|Warning|Finished|Progress"
    r"|Trace exploration"
)


@dataclass
class Outcome:
    status: int
    output: str
    interrupted: bool = False
    states: list[dict] = field(default_factory=list)  # the counterexample, as TLA+ values
    actions: list[str] = field(default_factory=list)
    loop: int = 0


class TraceHider:
    """Passes Manyan's lines on but a counterexample's, which the notebook shows as a table."""

    def __init__(self) -> None:
        self.hidden: list[str] = []
        self._hiding = False

    def __call__(self, line: str) -> str | None:
        if self._hiding and _TRACE_END.match(line):
            self._hiding = False
        if self._hiding:
            self.hidden.append(line)
            return None
        if _TRACE_START.match(line):
            self._hiding = True
            return line + "\n(the trace is shown below)"
        return line


class Runner:
    """Runs Manyan. `interrupt` stops the run that is going on, or the next one of the cell."""

    def __init__(self, workdir: Path, library: Path) -> None:
        self.workdir = workdir
        self.library = library
        self.proc: subprocess.Popen[str] | None = None
        self.interrupted = False

    def begin(self) -> None:
        """A cell begins: an interrupt sent before is not for it."""
        self.interrupted = False

    def interrupt(self) -> None:
        self.interrupted = True
        proc = self.proc
        if proc is not None and proc.poll() is None:
            proc.terminate()

    def run(self, args: list[str], on_lines: Callable[[list[str]], None] | None = None) -> Outcome:
        """Run Manyan to its end. `on_lines` gets its output as it is written, in batches of what
        came within a twentieth of a second: a client that is sent a message for each of a
        million lines drops some."""
        if self.interrupted:
            return Outcome(130, "", True)
        result = self.workdir / "result.json"
        result.unlink(missing_ok=True)
        command = [
            manyan.find_manyan_bin(),
            f"-DTLA-Library={self.library}",
            "-result",
            str(result),
            *args,
        ]
        with subprocess.Popen(
            command,
            cwd=self.workdir,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        ) as proc:
            self.proc = proc
            if self.interrupted:  # an interrupt came before the process was there to stop
                proc.terminate()
            lines: list[str] = []
            try:
                for batch in _batches(proc):
                    lines += batch
                    if on_lines:
                        on_lines([line.rstrip("\n") for line in batch])
                try:
                    proc.wait(15)
                except subprocess.TimeoutExpired:
                    proc.kill()
            except BaseException:
                proc.kill()
                raise
            finally:
                self.proc = None
        interrupted = self.interrupted or proc.returncode in (-signal.SIGINT, -signal.SIGTERM)
        return _outcome(proc.returncode, "".join(lines), result, interrupted)

    def stop(self) -> None:
        """The kernel ends: no process of ours outlives it."""
        proc = self.proc
        if proc is not None and proc.poll() is None:
            os.kill(proc.pid, signal.SIGKILL)


def _batches(proc: subprocess.Popen[str]) -> Iterator[list[str]]:
    """The lines of a process's output, as batches of what came together. A thread reads, so that
    this one can wait with a time limit and still run a signal's handler."""
    found: queue.Queue[str | None] = queue.Queue()

    def read() -> None:
        for line in proc.stdout or ():
            found.put(line)
        found.put(None)

    threading.Thread(target=read, daemon=True).start()
    ended = False
    while not ended:
        item = found.get()
        batch = []
        end = time.monotonic() + BATCH
        while item is not None:
            batch.append(item)
            try:
                item = found.get(timeout=max(end - time.monotonic(), 0))
            except queue.Empty:
                break
        ended = item is None
        if batch:
            yield batch


def _outcome(status: int, output: str, result: Path, interrupted: bool) -> Outcome:
    outcome = Outcome(status, output, interrupted)
    try:  # absent, or cut short, where the run was stopped
        found: dict[str, Any] = json.loads(result.read_text(encoding="utf-8"))
        outcome.states = list(manyan.value(found["states"]))
        outcome.actions = [a["name"] for a in found["actions"]]
        outcome.loop = found["loop"]
    except (OSError, ValueError, KeyError):
        pass
    return outcome

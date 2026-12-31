"""Manyan as a process of its own: its output as it is written, and a way to stop it."""

import json
import os
import re
import signal
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import manyan

# Manyan's exit statuses that are an answer to a check: no error, a deadlock,
# an invariant or a property violated.
ANSWERS = (0, 11, 12, 13)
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

    def run(self, args: list[str], on_line: Callable[[str], None] | None = None) -> Outcome:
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
            lines = []
            try:
                for line in proc.stdout or ():
                    lines.append(line)
                    if on_line:
                        on_line(line.rstrip("\n"))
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

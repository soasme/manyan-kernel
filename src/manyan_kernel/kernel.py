"""The kernel. Its behaviour is specs/kernel/Kernel.tla."""

import contextlib
import os
import shlex
import shutil
import signal
import tempfile
import threading
import traceback
from collections.abc import Generator
from importlib.metadata import version
from pathlib import Path
from typing import Any

from ipykernel.kernelbase import Kernel

from . import __version__, checker, render
from .cells import MAGICS, Cell, classify, constants
from .complete import complete, word_at
from .errors import explain, problems
from .module import Module, Source, parse_module, split_units, take_extends

_HELP = {
    "check": "%check [manyan options] — model check the module; the lines after are its config",
    "simulate": "%simulate [num=N] [manyan options] — check random behaviors",
    "eval": "%eval EXPR — the value of an expression (a cell of only an expression does the same)",
    "trace": "%trace [text] — show the last counterexample again",
    "version": "%version — the versions of the kernel and Manyan",
    "reset": "%reset — empty the notebook's module",
    "cfg": "%%cfg — the config that %check uses",
}


def traceback_lines(e: BaseException) -> list[str]:
    return traceback.format_exception(e)


class CellError(Exception):
    def __init__(self, ename: str, evalue: str, traceback: list[str] | None = None) -> None:
        super().__init__(evalue)
        self.ename, self.evalue, self.traceback = ename, evalue, traceback or [evalue]


class ManyanKernel(Kernel):
    implementation = "manyan-kernel"
    implementation_version = __version__
    banner = f"manyan-kernel {__version__}: TLA+ checked by Manyan"
    language_info = {"name": "tla", "mimetype": "text/x-tla", "file_extension": ".tla"}

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        # MANYAN_KERNEL_DIR keeps the files the kernel gives Manyan, to look at them
        if keep := os.environ.get("MANYAN_KERNEL_DIR"):
            self.workdir = Path(keep) / f"kernel-{os.getpid()}"
            self.workdir.mkdir(parents=True, exist_ok=True)
        else:
            self.workdir = Path(tempfile.mkdtemp(prefix="manyan-kernel-"))
        self.runner = checker.Runner(self.workdir, Path.cwd())
        self.module = Module()
        self.cfg = ""
        self.last: checker.Outcome | None = None  # the last check that found a counterexample
        self.cell_lines: dict[int, list[str]] = {}
        self.quiet = False

    # Jupyter's own interrupt handling would raise in the middle of a cell; ours stops the check.
    def pre_handler_hook(self) -> None:
        pass

    def post_handler_hook(self) -> None:
        pass

    @contextlib.contextmanager
    def _interruptible(self) -> Generator[None]:
        if threading.current_thread() is not threading.main_thread():
            yield
            return
        old = signal.signal(signal.SIGINT, lambda *_: self.runner.interrupt())
        try:
            yield
        finally:
            signal.signal(signal.SIGINT, old)

    # Messages

    def _send(self, kind: str, content: dict[str, Any]) -> None:
        if not self.quiet:
            self.send_response(self.iopub_socket, kind, content)

    def _print(self, text: str, stream: str = "stdout") -> None:
        self._send("stream", {"name": stream, "text": text + "\n"})

    def _display(self, bundle: dict[str, str]) -> None:
        self._send("display_data", {"data": bundle, "metadata": {}})

    # Cells

    async def do_execute(
        self,
        code: str,
        silent: bool,
        store_history: bool = True,
        user_expressions: dict | None = None,
        allow_stdin: bool = False,
        **_: Any,
    ) -> dict[str, Any]:
        self.runner.begin()
        self.quiet = silent
        self.cell_lines[self.execution_count] = code.split("\n")
        try:
            with self._interruptible():
                self._execute(code)
        except Exception as e:  # a defect of ours is still one reply, with the error
            if not isinstance(e, CellError):
                e = CellError(type(e).__name__, str(e), traceback_lines(e))
            content = {"ename": e.ename, "evalue": e.evalue, "traceback": e.traceback}
            self._send("error", content)
            return {"status": "error", "execution_count": self.execution_count, **content}
        return {
            "status": "ok",
            "execution_count": self.execution_count,
            "payload": [],
            "user_expressions": {},
        }

    def _execute(self, code: str) -> None:
        try:
            cell = classify(code)
        except ValueError as e:
            raise CellError("MagicError", str(e)) from None
        n = self.execution_count
        if cell.kind == "module":
            try:
                self._accept(parse_module(code, n), n)
            except ValueError as e:
                raise CellError("ModuleError", str(e)) from None
        elif cell.kind == "defs":
            extends, text = take_extends(code)
            self._accept(self.module.define(split_units(text, n), extends), n)
        elif cell.kind == "expr":
            self._eval(code, n, 1)
        elif cell.kind == "magic":
            self._magic(cell, n)

    def _magic(self, cell: Cell, n: int) -> None:
        match cell.magic:
            case "check":
                self._check(shlex.split(cell.args), cell.body)
            case "simulate":
                args = shlex.split(cell.args)
                num = [a for a in args if a.startswith("num=")] or ["num=10"]
                self._check(["-simulate", *num, *[a for a in args if a not in num]], cell.body)
            case "eval":
                if not (cell.args + cell.body).strip():
                    raise CellError("MagicError", "%eval needs an expression")
                first = " " * cell.args_col + cell.args
                self._eval(first + "\n" + cell.body if cell.body else first, n, cell.line)
            case "trace":
                self._trace(cell.args.strip())
            case "version":
                self._print(f"manyan-kernel {__version__}\nmanyan {version('manyan')}")
            case "reset":
                self.module, self.cfg, self.last = Module(), "", None
                self._print("the module is empty")
            case "cfg":
                self.cfg = cell.body.strip()
                self._print(f"config of {len(self.cfg.splitlines())} lines for %check")
            case _:
                raise CellError("MagicError", f"no magic %{cell.magic}; the magics are {MAGICS}")

    # The module

    def _write(self, module: Module) -> Source:
        for old in [*self.workdir.glob("*.tla"), *self.workdir.glob("*.cfg")]:
            old.unlink()
        source = module.render()
        (self.workdir / f"{module.name}.tla").write_text(source.text, encoding="utf-8")
        return source

    def _accept(self, candidate: Module, n: int) -> None:
        """Keep the module a cell would make if the tools accept it; else leave it as it was."""
        source = self._write(candidate)
        out = self.runner.run(["-lint", candidate.name])
        self._stopped(out)
        if out.status != 0:
            raise self._error(out, candidate.name, {candidate.name: source})
        before = {u.key for u in self.module.units}
        made = [u for u in candidate.units if u.cell == n]
        self.module = candidate
        if not made:
            self._print(f"module {candidate.name}")
        if added := [u.name for u in made if u.key not in before and u.name]:
            self._print("defined " + ", ".join(added))
        if replaced := [u.name for u in made if u.key in before and u.name]:
            self._print("replaced " + ", ".join(replaced))

    def _stopped(self, out: checker.Outcome) -> None:
        if out.interrupted:
            raise CellError("KeyboardInterrupt", "interrupted", ["interrupted"])

    def _error(self, out: checker.Outcome, module: str, sources: dict[str, Source]) -> CellError:
        if not out.output.strip():  # it was killed, or died
            return CellError("ManyanError", f"manyan stopped with status {out.status}")
        found = problems(out.output, module)
        shown = [explain(p, sources, self.cell_lines) for p in found]
        return CellError("TLAError", found[0].message.split("\n")[0], shown)

    # Expressions

    def _eval(self, expr: str, n: int, line: int) -> None:
        """The value of an expression, as the first state of a behavior that has it in `_v`; the
        module's variables are 0 there."""
        source = self._write(self.module)
        lines = expr.split("\n")
        names = self.module.variables()
        init = "".join(f"{v} = 0 /\\ " for v in names)  # first: the expression reads them
        step = " /\\ ".join(["_v' = _v", *[f"{v}' = {v}" for v in names], "_v # _v"])
        wrapper = Source(
            "\n".join(
                [
                    "---- MODULE ManyanEval ----",
                    f"EXTENDS {self.module.name}",
                    "VARIABLE _v",
                    f"_Init == {init}_v = (",
                    *lines,
                    ")",
                    f"_Next == {step}",
                    "====",
                ]
            )
            + "\n",
            (
                (5, 4 + len(lines), n, line),
                (5 + len(lines), 5 + len(lines), n, line + len(lines) - 1),
            ),
        )
        (self.workdir / "ManyanEval.tla").write_text(wrapper.text, encoding="utf-8")
        (self.workdir / "ManyanEval.cfg").write_text(
            "INIT _Init\nNEXT _Next\n" + constants(self.cfg) + "\n", encoding="utf-8"
        )
        out = self.runner.run(["-noTE", "-nowarning", "-config", "ManyanEval.cfg", "ManyanEval"])
        self._stopped(out)
        if not out.states:
            raise self._error(out, "ManyanEval", {"ManyanEval": wrapper, self.module.name: source})
        self._send(
            "execute_result",
            {
                "execution_count": n,
                "metadata": {},
                "data": {"text/plain": render.tla(out.states[0]["_v"])},
            },
        )

    # Checks

    def _config(self, inline: str) -> str:
        if text := inline.strip() or self.cfg:
            return text
        names = set(self.module.names())
        if "Spec" in names:
            return "SPECIFICATION Spec"
        if {"Init", "Next"} <= names:
            return "INIT Init\nNEXT Next"
        raise CellError(
            "ConfigError",
            "the module has no Spec, nor Init and Next: "
            "give a config in the lines after %check, or in a %%cfg cell",
        )

    def _check(self, args: list[str], inline: str) -> None:
        cfg = self._config(inline)
        name = self.module.name
        source = self._write(self.module)
        (self.workdir / f"{name}.cfg").write_text(cfg + "\n", encoding="utf-8")
        if "-workers" not in args and "-simulate" not in args:
            args = ["-workers", "auto", *args]
        hide = checker.TraceHider()

        def show(batch: list[str]) -> None:
            if shown := [t for line in batch if (t := hide(line)) is not None]:
                self._print("\n".join(shown))

        out = self.runner.run(["-noTE", "-config", f"{name}.cfg", *args, name], show)
        self._stopped(out)
        if out.states:  # of an answer, or of a check that failed on the way: the trace first
            self.last = out
            self._display(render.trace(out.states, out.actions, out.loop))
        elif hide.hidden:
            self._print("\n".join(hide.hidden))
        if out.status not in (*checker.ANSWERS, 124, 125):
            raise self._error(out, name, {name: source})

    def _trace(self, how: str) -> None:
        if self.last is None:
            raise CellError("TraceError", "no counterexample yet: %check found none")
        bundle = render.trace(self.last.states, self.last.actions, self.last.loop)
        self._display({"text/plain": bundle["text/plain"]} if how == "text" else bundle)

    # Completion and inspection

    async def do_complete(self, code: str, cursor_pos: int) -> dict[str, Any]:
        start, matches = complete(code, cursor_pos, self.module.names())
        return {
            "status": "ok",
            "matches": matches,
            "cursor_start": start,
            "cursor_end": cursor_pos,
            "metadata": {},
        }

    async def do_inspect(
        self, code: str, cursor_pos: int, detail_level: int = 0, omit_sections: tuple = ()
    ) -> dict[str, Any]:
        word = word_at(code, cursor_pos)
        unit = self.module.find(word)
        text = f"{unit.text}\n\n(In [{unit.cell}])" if unit else _HELP.get(word.lstrip("%"), "")
        return {
            "status": "ok",
            "found": bool(text),
            "data": {"text/plain": text} if text else {},
            "metadata": {},
        }

    async def do_is_complete(self, code: str) -> dict[str, str]:
        header = "MODULE" in code and code.lstrip().startswith("-")
        return {"status": "incomplete" if header and "====" not in code else "complete"}

    async def do_shutdown(self, restart: bool) -> dict[str, Any]:
        self.runner.stop()
        if "MANYAN_KERNEL_DIR" not in os.environ:
            shutil.rmtree(self.workdir, ignore_errors=True)
        return {"status": "ok", "restart": restart}

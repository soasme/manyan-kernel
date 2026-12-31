"""Golden tests: the messages of a kernel that runs the cells of tests/cells/NAME.cells (cells
apart by a line `#%%`) or NAME.ipynb, against tests/cells/NAME.out.

    python tests/golden.py [--bless] [--tlc "java -cp tla2tools.jar tlc2.TLC"] [NAME ...]

--bless writes the .out files. --tlc runs each %check on TLC too, on the files the kernel gave
Manyan, and the verdict (and the counts of a check that finds no error) must be the same.
"""

import argparse
import json
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from harness import Cell, Notebook, install_spec  # noqa: E402

CELLS = Path(__file__).parent / "cells"
_TIME = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d")
_NOISE = [
    (re.compile(r"manyan version \S+"), "manyan version <version>"),
    (re.compile(r"^(manyan|manyan-kernel) \d\S*$", re.M), r"\1 <version>"),
    (re.compile(r"(Simulation using seed) \d+"), r"\1 <seed>"),
    (re.compile(r"/\S*manyan-test-\w+\S*"), "<dir>"),
]


def load(path: Path) -> list[str]:
    if path.suffix == ".ipynb":
        notebook = json.loads(path.read_text())
        return ["".join(c["source"]) for c in notebook["cells"] if c["cell_type"] == "code"]
    return path.read_text().removesuffix("\n").split("\n#%%\n")


def normalize(text: str) -> str:
    text = _TIME.sub("<time>", text)
    for pattern, to in _NOISE:
        text = pattern.sub(to, text)
    return text


def transcript(cell: Cell) -> str:
    out = [f"=== In [{cell.count}]"]
    out += [f"    {line}".rstrip() for line in cell.code.split("\n")]
    streams: list[str] = []  # how output is cut into messages depends on timing: join them
    for m in cell.messages:
        c, kind = m["content"], m["msg_type"]
        if kind == "stream":
            if streams and streams[-1] == c["name"]:
                out.append(c["text"].rstrip("\n"))
            else:
                out += [f"--- {c['name']}", c["text"].rstrip("\n")]
            streams = [c["name"]]
            continue
        streams = []
        if kind == "execute_result":
            out += ["--- result", c["data"]["text/plain"]]
        elif kind == "display_data":
            out += [
                f"--- display {' '.join(sorted(c['data']))}",
                c["data"].get("text/markdown") or c["data"]["text/plain"],
            ]
        elif kind == "error":
            out += [
                f"--- error {c['ename']}: {c['evalue'].splitlines()[0] if c['evalue'] else ''}",
                *c["traceback"],
            ]
    out.append(f"--- reply {cell.status}")
    return normalize("\n".join(out)) + "\n"


def verdict(text: str) -> tuple:
    """What a checker says: its verdict, and for no error its counts."""
    if m := re.search(r"Error: Invariant (\w+) is violated", text):
        return ("invariant", m[1])
    if "Error: Deadlock reached" in text:
        return ("deadlock",)
    if re.search(r"Error: Temporal propert", text):
        return ("property",)
    if "No error has been found" in text:
        counts = re.search(r"(\d+) states generated, (\d+) distinct states found", text)
        return ("ok", counts and counts.groups())
    return ("other", text.strip().splitlines()[-1:] and text.strip().splitlines()[-1])


def oracle(tlc: list[str], workdir: Path, kernel_text: str) -> str | None:
    """None where TLC says what the kernel's Manyan said, else the difference."""
    [kernel] = workdir.glob("kernel-*")
    with tempfile.TemporaryDirectory() as tmp:
        for f in [*kernel.glob("*.tla"), *kernel.glob("*.cfg")]:
            shutil.copy(f, tmp)
        [tla] = [f for f in Path(tmp).glob("*.tla")]
        done = subprocess.run(
            [*tlc, "-workers", "1", "-config", tla.stem + ".cfg", tla.stem],
            cwd=tmp,
            capture_output=True,
            text=True,
        )
    theirs, ours = verdict(done.stdout), verdict(kernel_text)
    return None if theirs == ours else f"TLC says {theirs}, Manyan {ours}"


def run(path: Path, tlc: list[str] | None = None) -> str:
    codes, report, problems = load(path), [], []
    nb = Notebook()
    try:
        for code in codes:
            cell = nb.run(code)
            report.append(transcript(cell))
            if (
                tlc
                and cell.status == "ok"
                and re.match(r"%check\b", code)
                and (difference := oracle(tlc, Path(nb.dir), cell.text()))
            ):
                problems.append(f"{path.name} In [{cell.count}]: {difference}")
    finally:
        nb.close()
    if problems:
        raise AssertionError("\n".join(problems))
    return "\n".join(report)


def cases(names: list[str]) -> list[Path]:
    found = sorted([*CELLS.glob("*.cells"), *CELLS.glob("*.ipynb")])
    return [p for p in found if not names or p.stem in names]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("names", nargs="*")
    parser.add_argument("--bless", action="store_true")
    parser.add_argument("--tlc")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        install_spec(Path(tmp))
        failed = 0
        for path in cases(args.names):
            got = run(path, args.tlc and shlex.split(args.tlc))
            golden = path.with_suffix(".out")
            if args.bless:
                golden.write_text(got)
            ok = golden.exists() and golden.read_text() == got
            failed += not ok and not args.bless
            print("blessed" if args.bless else "ok     " if ok else "FAIL   ", path.name)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

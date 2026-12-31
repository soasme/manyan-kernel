"""Check each design spec in specs/ with Manyan, and with TLC when given.

usage: check.py ENGINE [--tlc "TLC CMD"] [--specs DIR]

specs/FEATURE/Module.tla is a spec, with a config Module.cfg, and more as
Module_NAME.cfg. Manyan must check each config without error, unless the config
has a line `\\* expect: NAME violated` (a hunt: a defect the spec must still
see, so that its invariant is not vacuous). With --tlc, TLC checks the same
config and must give the same verdict and the same state counts (for a hunt, not
the same trace). Exit 1 on any failure, and when no config was found.
"""
import argparse
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def configs(root):
    """Each config with its module: the longest name the config's starts with."""
    for directory in sorted(p for p in root.iterdir() if p.is_dir()):
        modules = sorted(directory.glob("*.tla"), key=lambda m: -len(m.stem))
        for cfg in sorted(directory.glob("*.cfg")):
            for tla in modules:
                if cfg.stem == tla.stem or cfg.stem.startswith(tla.stem + "_"):
                    yield tla, cfg
                    break


def run(command, tla, cfg):
    with tempfile.TemporaryDirectory() as tmp:
        for file in tla.parent.iterdir():
            if file.is_file():
                shutil.copy(file, tmp)
        done = subprocess.run(command + ["-config", cfg.name, tla.stem], cwd=tmp,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        return done.stdout


def verdict(report):
    """What both checkers must agree on: the error or its absence, and the counts. A liveness
    violation has no counts to agree on: they depend on how far each checker had got."""
    lines = [line for line in report.splitlines()
             if re.match(r"Error: (Invariant|Temporal)|Model checking completed|\d+ states generated|The depth", line)]
    if any(line.startswith("Error: Temporal") for line in lines):
        lines = [line for line in lines if line.startswith("Error:")]
    # TLC does not name the property it says was violated
    lines = [re.sub(r"Error: Temporal propert.*", "violated a property", line) for line in lines]
    return [re.sub(r"Error: Invariant (\w+) is violated.*", r"violated \1", line) for line in lines]


def check(manyan, tlc, tla, cfg):
    mine = run(manyan + ["-noTE", "-nowarning", "-workers", "auto"], tla, cfg)
    hunt = re.search(r"^\\\* expect: (\w+) violated$", cfg.read_text(), flags=re.M)
    if hunt:
        ok = re.search(rf"^Error: (Invariant|Temporal property) {hunt.group(1)} (is|was) violated", mine, re.M)
    else:
        ok = "No error has been found" in mine
    if not ok:
        return False, mine
    if tlc:
        theirs = run(tlc + ["-workers", "4"], tla, cfg)
        if hunt:   # a violated invariant's counts depend on the order the states are met in
            same = [v for v in verdict(theirs) if v.startswith("violated")] == [
                v for v in verdict(mine) if v.startswith("violated")
            ]
        else:
            same = verdict(theirs) == verdict(mine)
        if not same:
            return False, mine + "TLC says:\n" + "\n".join(verdict(theirs)) + "\n"
    return True, mine


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("engine")
    parser.add_argument("--tlc")
    parser.add_argument("--specs", type=Path, default=Path(__file__).parent)
    args = parser.parse_args()
    manyan, tlc = shlex.split(args.engine), args.tlc and shlex.split(args.tlc)
    manyan[0] = str(Path(shutil.which(manyan[0]) or manyan[0]).resolve())  # checks run elsewhere
    todo = list(configs(args.specs))
    failed = 0
    with ThreadPoolExecutor(2) as pool:
        for (tla, cfg), (ok, mine) in zip(todo, pool.map(lambda c: check(manyan, tlc, *c), todo)):
            failed += not ok
            print("ok  " if ok else "FAIL", cfg.relative_to(args.specs.parent))
            if not ok:
                print(mine)
    print(f"{len(todo) - failed}/{len(todo)} configs checked")
    return 1 if failed or not todo else 0


if __name__ == "__main__":
    sys.exit(main())

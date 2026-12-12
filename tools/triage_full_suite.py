#!/usr/bin/env python3
"""Group the failures of a full test suite run by their cause.

The compiler re-implementation (src-next/) is measured against the whole test suite (media/specs/compiler-reimplementation.md,
WP 7.4). This script runs `test/run-tests.py` with the given compiler, or reads the log of an earlier run, and prints every failed
test case with the first line of its failure message, grouped by a short cause:

- incomplete: the checker leaves the body of a function incomplete (a construct that is not supported yet)
- unresolved: names the checker could not resolve (soft errors)
- no-error / diagnostic: an expected error is missing, or its text differs
- dump: a white-box dump (symbol table, type registry, cache stats) differs
- ir: the IR differs
- output: the output or exit code of the program differs
- link: the link failed
- other

Usage:
    python tools/triage_full_suite.py [--compiler build/spice-next] [--log <file>] [--ratchet test/next-ratchet.txt]
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
ANSI = re.compile(r"\x1b\[[0-9;]*m")
CASE_START = re.compile(r"^\[\d+/\d+\] FAILED\s+(\S+)")
SUMMARY = re.compile(r"^\d+ passed, \d+ failed, \d+ skipped in ", re.MULTILINE)


def classify(message: str) -> str:
    if "is incomplete" in message:
        return "incomplete"
    if "Unresolved soft errors" in message:
        return "unresolved"
    if "Expected error, but got no error" in message:
        return "no-error"
    if "exception.out" in message:
        return "diagnostic"
    if re.search(r"symbol-table|type-registry|cache-stats|syntax-tree|dependency-graph", message):
        return "dump"
    if re.search(r"ir-code|\.ll", message):
        return "ir"
    if "Linker error" in message:
        return "link"
    if re.search(r"cout\.out|exit-code\.out|non-zero exit code", message):
        return "output"
    return "other"


def parse(log: str) -> dict[str, str]:
    """Map every failed case to the text of its failure message (up to the next test case)"""
    failed: dict[str, list[str]] = {}
    current = None
    for line in ANSI.sub("", log).split("\n"):
        match = CASE_START.match(line)
        if match:
            current = match.group(1)
            failed[current] = []
        elif re.match(r"^\[\d+/\d+\] ", line):
            current = None
        elif current is not None:
            failed[current].append(line)
    return {name: "\n".join(lines).strip() for name, lines in failed.items()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--compiler", default="build/spice-next")
    parser.add_argument("--log", help="Read the log of an earlier run instead of running the suite")
    parser.add_argument("--ratchet", default="test/next-ratchet.txt")
    args = parser.parse_args()

    ratchet_path = ROOT_DIR / args.ratchet
    if not ratchet_path.is_file():
        # Without the ratchet, no regression could be detected and the script would report success
        print(f"error: the ratchet file {ratchet_path} does not exist", file=sys.stderr)
        return 2
    ratcheted = {line.strip() for line in ratchet_path.read_text().splitlines() if line.strip() and not line.startswith("#")}
    if args.log:
        log = Path(args.log).read_text()
    else:
        cmd = [sys.executable, "test/run-tests.py", "--compiler", args.compiler, "--variant", "next"]
        run = subprocess.run(cmd, cwd=ROOT_DIR, capture_output=True, text=True)
        log = run.stdout
        if not SUMMARY.search(ANSI.sub("", log)):
            # The runner rejected its arguments, or died, before it finished the suite. An exit code of 1 alone is fine: it means failed cases
            print(f"error: the test runner did not complete the suite (exit code {run.returncode}):\n{run.stderr.strip() or log.strip()}", file=sys.stderr)
            return 2
    if not SUMMARY.search(ANSI.sub("", log)):
        print("error: the log does not contain the summary line of a completed suite", file=sys.stderr)
        return 2
    failed = parse(log)
    groups: dict[str, list[str]] = defaultdict(list)
    for name, message in sorted(failed.items()):
        groups[classify(message)].append(name)
    for cause, names in sorted(groups.items()):
        print(f"== {cause} ({len(names)})")
        for name in names:
            marker = " [RATCHETED, REGRESSION]" if name in ratcheted else ""
            first_line = next((line.strip() for line in failed[name].split("\n") if line.strip()), "")
            print(f"  {name}{marker}" + (f": {first_line}" if first_line else ""))
    print(f"{len(failed)} failed cases")
    return 0 if not any(name in ratcheted for name in failed) else 1


if __name__ == "__main__":
    sys.exit(main())

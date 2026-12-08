#!/usr/bin/env python3
"""Compare the help and error output of the legacy compiler and of the re-implementation (media/specs/compiler-reimplementation.md, 9.5).

The cli of the re-implementation declares the same subcommands, flags and texts as legacy, so `--help` has to be identical for the
root command, for every subcommand and for its alias. The only text that is not stable is the year in the footer of the root help,
which both compilers take from the clock, so it is replaced before the comparison.

    python tools/check_cli_help.py --legacy build/spice --next build/spice-next
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

SUBCOMMANDS = [("build", "b"), ("run", "r"), ("test", "t"), ("lint", "l"), ("format", "fmt"), ("install", "i"), ("uninstall", "u")]
YEAR_PATTERN = re.compile(r"2021-\d{4}")
# Flags of the re-implementation that legacy cannot have, because they print its own IR (plan 5.11): the line of the flag is left out of the comparison
NEXT_ONLY_FLAGS = ("--dump-sir",)


def help_output(compiler: Path, args: list[str]) -> tuple[int, str]:
    """Run the compiler and return its exit code and its output (stdout and stderr) with the year of the footer normalized"""
    # Path("./spice") is "spice", which subprocess would look up in PATH, so the path is made absolute first
    executable = str(compiler.resolve())
    result = subprocess.run([executable, *args], capture_output=True, text=True, timeout=60)
    # The usage line starts with the path of the executable
    output = (result.stdout + result.stderr).replace(executable, "<spice>")
    output = "\n".join(line for line in output.split("\n") if not any(flag in line for flag in NEXT_ONLY_FLAGS))
    return result.returncode, YEAR_PATTERN.sub("2021-YYYY", output)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--legacy", type=Path, required=True, help="The legacy compiler, e.g. build/spice")
    parser.add_argument("--next", type=Path, required=True, help="The re-implementation, e.g. build/spice-next")
    options = parser.parse_args()

    invocations = [["--help"], ["-h"], []]
    for name, alias in SUBCOMMANDS:
        invocations += [[name, "--help"], [alias, "--help"], [name, "-h"]]

    # Arguments that the parser or the flags reject: the output and the exit code have to be identical as well
    invocations += [
        ["build"], ["build", "--unknown-option", "x.spice"], ["build", "--build-mode=fast", "x.spice"], ["build", "--sanitizer=leak", "x.spice"],
        ["build", "--backend=gcc", "x.spice"], ["build", "--cpu-features", "avx2", "x.spice"], ["lint", "-O3", "x.spice"], ["uninstall"], ["format"], ["-v"], ["--version"],
    ]

    failures = 0
    for args in invocations:
        legacy = help_output(options.legacy, args)
        new = help_output(options.next, args)
        label = " ".join(args) or "(no arguments)"
        if legacy == new:
            print(f"identical: {label}")
            continue
        failures += 1
        print(f"DIFFERENT: {label} (exit codes {legacy[0]} / {new[0]})")
        legacy_lines, new_lines = legacy[1].splitlines(), new[1].splitlines()
        for number, (a, b) in enumerate(zip(legacy_lines, new_lines), start=1):
            if a != b:
                print(f"  line {number}:\n    legacy: {a!r}\n    next:   {b!r}")
                break
        else:
            print(f"  the outputs have {len(legacy_lines)} and {len(new_lines)} lines")
    print(f"{len(invocations) - failures} of {len(invocations)} outputs are identical")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

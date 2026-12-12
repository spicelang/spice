#!/usr/bin/env python3
"""IR gate of the compiler re-implementation (media/specs/compiler-reimplementation.md, WP 6b).

The gate compares the unoptimized IR that spice-next dumps for a test case with the reference file of the case (the IR that legacy writes), byte for byte, after
the `dso_local` markers are erased like test/run-tests.py does. It needs no legacy build and ignores everything behind the dump: the compiler ends after the IR
dump (`--abort-after-dump`), so the cases need no object emitter or linker.

The cases are listed in test/next-ir-gate.txt, one path relative to test/test-files per line, e.g. `irgenerator/builtins/success-panic`. Empty lines and `#`
comments are ignored. A case that is not identical is a failure, so the list only grows.

Examples:
  python tools/check_ir_gate.py --compiler build/spice-next                       # check every listed case
  python tools/check_ir_gate.py --compiler build/spice-next --case builtins/success-panic -v
  python tools/check_ir_gate.py --compiler build/spice-next --scan irgenerator    # report all cases of a directory, to find new candidates
"""
from __future__ import annotations

import argparse
import difflib
import os
import platform
import shlex
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEST_FILES = ROOT / "test" / "test-files"
DEFAULT_LIST = ROOT / "test" / "next-ir-gate.txt"

IS_WINDOWS = sys.platform == "win32"
IS_MACOS = sys.platform == "darwin"
TARGET_OS = "windows" if IS_WINDOWS else "macos" if IS_MACOS else "linux"
TARGET_ARCH = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "aarch64", "arm64": "aarch64"}.get(platform.machine().lower())
REF_NAME = "ir-code.ll"


def parse_test_args(source_path: Path) -> list[str]:
    """The compiler args of the '// TEST: ' header in the first line of the source file, like test/run-tests.py reads them"""
    with open(source_path, encoding="utf-8", errors="surrogateescape") as f:
        first_line = f.readline().strip()
    if not first_line.startswith("// TEST: "):
        return []
    return [arg.strip() for arg in first_line[first_line.index(":") + 1:].strip().split(" ") if arg.strip()]


def test_main_args(case_dir: Path) -> list[str]:
    """`--test-main` for a case that runs the builtin tests (the `run-builtin-tests` marker file), like test/run-tests.py"""
    return ["--test-main"] if (case_dir / "run-builtin-tests").exists() else []


def find_ref(case_dir: Path) -> Path | None:
    """The most specific variant of the reference file, the -next variants first (expand_ref_paths of test/run-tests.py with --variant next)"""
    stem, ext = os.path.splitext(REF_NAME)
    names = [f"{stem}-next-{TARGET_OS}-{TARGET_ARCH}{ext}", f"{stem}-next-{TARGET_OS}{ext}", f"{stem}-next{ext}",
             f"{stem}-{TARGET_OS}-{TARGET_ARCH}{ext}", f"{stem}-{TARGET_OS}{ext}", REF_NAME]
    return next((case_dir / name for name in names if (case_dir / name).exists()), None)


def erase_dso_local_markers(ir_code: str) -> str:
    # The compiler uses the LLVM C API, which cannot mark global values as dso_local yet. The refs keep the dso_local markers, that the compiler is supposed to
    # emit (erase_dso_local_markers of test/run-tests.py)
    return ir_code.replace(" dso_local ", " ")


class Outcome:
    def __init__(self, case: str, ok: bool, message: str = "", skipped: bool = False):
        self.case = case
        self.ok = ok
        self.message = message
        self.skipped = skipped


def link_test_files(link: Path) -> None:
    """Link the test files into the work dir. Windows needs extra privileges for a symlink, a junction does not (like test/run-tests.py)"""
    try:
        link.symlink_to(TEST_FILES, target_is_directory=True)
    except OSError:
        if os.name != "nt":
            raise
        import _winapi
        _winapi.CreateJunction(str(TEST_FILES), str(link))


def check_case(compiler: Path, case: str, timeout: int) -> Outcome:
    case_dir = TEST_FILES / case
    source = case_dir / "source.spice"
    if not source.exists():
        return Outcome(case, False, f"No source.spice in {case_dir}")
    ref = find_ref(case_dir)
    if ref is None:
        # A case that has only references of other targets does not apply to this host (e.g. an x86-64 inline assembly case on aarch64). A case without any
        # reference stays a failure
        if any(not path.name.startswith("ir-code-O") for path in case_dir.glob("ir-code-*.ll")):
            return Outcome(case, True, f"No {REF_NAME} reference for {TARGET_OS}-{TARGET_ARCH}", skipped=True)
        return Outcome(case, False, f"No {REF_NAME} reference for {TARGET_OS}-{TARGET_ARCH}")
    with tempfile.TemporaryDirectory(prefix="spice-ir-gate-") as tmp:
        # Like test/run-tests.py: the compiler runs in a work dir with a link to the test files and gets the source file as a relative path, which debug info shows
        link_test_files(Path(tmp) / "test-files")
        args = [str(compiler), "build", "--test-mode", *parse_test_args(source), *test_main_args(case_dir), "--output", str(Path(tmp) / "object.o"), "-O0", "--output-container", "obj",
                "--dump-ir", "--dump-to-files", "--abort-after-dump", f"./test-files/{case}/source.spice"]
        env = {**os.environ, "SPICE_STD_DIR": os.environ.get("SPICE_STD_DIR", str(ROOT / "std"))}
        try:
            result = subprocess.run(args, cwd=tmp, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
        except subprocess.TimeoutExpired:
            return Outcome(case, False, f"Timed out after {timeout}s: {shlex.join(args)}")
        output = result.stdout.decode("utf-8", errors="replace")
        dump = Path(tmp) / "source-ir-code.ll"
        if result.returncode != 0 or not dump.exists():
            return Outcome(case, False, f"The compiler exited with code {result.returncode} and wrote no IR:\n{output.strip()[:2000]}")
        actual = erase_dso_local_markers(dump.read_text(encoding="utf-8", errors="surrogateescape"))
    expected = erase_dso_local_markers(ref.read_text(encoding="utf-8", errors="surrogateescape"))
    if actual == expected:
        return Outcome(case, True)
    diff = "".join(list(difflib.unified_diff(expected.splitlines(keepends=True), actual.splitlines(keepends=True), str(ref), "spice-next", n=2))[:60])
    return Outcome(case, False, f"The IR differs from {ref.name}:\n{diff}")


def read_list(path: Path) -> list[str]:
    lines = (line.split("#", 1)[0].strip() for line in path.read_text(encoding="utf-8").splitlines())
    return [line for line in lines if line]


def scan_cases(scope: str) -> list[str]:
    """Every case below a directory of test/test-files that has a source and an IR reference"""
    cases = []
    for source in sorted((TEST_FILES / scope).rglob("source.spice")):
        case_dir = source.parent
        if find_ref(case_dir) is not None:
            cases.append(str(case_dir.relative_to(TEST_FILES)))
    return cases


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare the IR dump of spice-next with the reference files of the listed test cases")
    parser.add_argument("--compiler", required=True, type=Path, help="The compiler re-implementation, e.g. build/spice-next")
    parser.add_argument("--list", type=Path, default=DEFAULT_LIST, help="The list of cases (default: test/next-ir-gate.txt)")
    parser.add_argument("--case", action="append", default=[], help="Check only the listed cases that end with this path (repeatable)")
    parser.add_argument("--scan", help="Check every case with an IR reference below this directory of test/test-files instead of the list, and report the result")
    parser.add_argument("-j", "--jobs", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--timeout", type=int, default=120, help="Seconds per case")
    parser.add_argument("-v", "--verbose", action="store_true", help="Print the diff of every failing case")
    args = parser.parse_args()
    args.compiler = args.compiler.resolve()

    if TARGET_ARCH is None:
        print(f"Unsupported architecture: {platform.machine()}", file=sys.stderr)
        return 2
    cases = scan_cases(args.scan) if args.scan else read_list(args.list)
    if args.case:
        cases = [case for case in cases if any(case.endswith(suffix) for suffix in args.case)]
    if not cases:
        print("No cases to check", file=sys.stderr)
        return 2
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        outcomes = list(pool.map(lambda case: check_case(args.compiler, case, args.timeout), cases))
    failures = [outcome for outcome in outcomes if not outcome.ok]
    for outcome in outcomes:
        if outcome.skipped:
            print(f"SKIPPED   {outcome.case}: {outcome.message}")
        elif outcome.ok:
            print(f"IDENTICAL {outcome.case}")
        else:
            first_line = outcome.message.splitlines()[0] if outcome.message else ""
            print(f"DIFFERENT {outcome.case}: {first_line}")
            if args.verbose and not args.scan:
                print(outcome.message)
    skipped = sum(1 for outcome in outcomes if outcome.skipped)
    print(f"{len(outcomes) - len(failures) - skipped} of {len(outcomes)} cases identical" + (f", {skipped} skipped on this host" if skipped else ""))
    return 0 if args.scan or not failures else 1


if __name__ == "__main__":
    sys.exit(main())

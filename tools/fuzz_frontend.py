#!/usr/bin/env python3
"""Mutation fuzzer for the front end (lexer, parser) and the formatter of the Spice compiler.

The fuzzer takes the Spice files of the repository as seeds, mutates them on token and byte level and runs a built
compiler on each mutant, in a separate process. A mutant is expected to produce a normal diagnostic (exit code 0 or 1),
never a crash. There are two targets:

- ``parse``: ``spice build <file> --dump-ast --abort-after-dump``. Findings: a crash (signal, e.g. SIGABRT of a panic), a hang, a
  sanitizer report, an internal compiler error, or an unexpected exit code.
- ``format``: ``spice format --stdout -``. Findings: the same as for ``parse``, plus properties of the formatter: the
  formatted code has to be accepted by the formatter again (``format-output-rejected``) and formatting it a second time
  must not change it (``format-not-idempotent``). With ``--check-tokens``, the formatter must not change anything but the
  whitespace (``format-changes-tokens``).

Run the compiler under test with AddressSanitizer to find memory errors, that do not crash (see below). Every unique finding
is saved to the output directory (default ``build/fuzz``) as ``<target>-<signature>/input.spice`` with an ``info.txt`` that
has the command, the exit code and the output. With ``--minimize``, the input is reduced first, as long as it still shows
the same finding. All runs are reproducible: mutant ``i`` of a run only depends on ``--seed`` and ``i``.

The exit code is 1 if there are findings, otherwise 0.

Usage:
    python test/run-tests.py --instrument asan   # Optional: builds the compiler with ASAN to build/test-tmp/compiler/
    python tools/fuzz_frontend.py --compiler build/spice [--target parse|format] [--count N | --time-limit SECONDS]
                                  [--jobs N] [--seed N] [--minimize] [--check-tokens] [--seeds DIR...] [--out DIR]
"""

from __future__ import annotations

import argparse
import hashlib
import os
import random
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_SEED_DIRS = [ROOT_DIR / "test" / "test-files", ROOT_DIR / "std"]
DEFAULT_OUT_DIR = ROOT_DIR / "build" / "fuzz"
LSAN_SUPPRESSIONS = ROOT_DIR / ".github" / "scripts" / "lsan.supp"
EXE_SUFFIX = ".exe" if os.name == "nt" else ""

MAX_SEED_SIZE = 64 * 1024  # Bytes. Larger seeds make the runs slow without reaching more code
MAX_INPUT_SIZE = 1024 * 1024  # Bytes. Mutants are cut to this size
ASAN_EXIT_CODE = 86  # Exit code of a sanitizer report, so that it can be told apart from the exit codes of the compiler
OK_EXIT_CODES = {0, 1}  # Success, and the error that ended the compilation (printed like any other diagnostic)
MINIMIZE_MAX_RUNS = 400

# Output of a compiler that crashed in a controlled way, which is as much a finding as a crash. Matches the first line
INTERNAL_ERROR_STDOUT = re.compile(r"^.*Internal compiler error.*$", re.IGNORECASE | re.MULTILINE)
INTERNAL_ERROR = re.compile(
    r"^.*(SUMMARY: \w*Sanitizer|ERROR: \w*Sanitizer|Internal compiler error|Assertion .* failed|terminate called"
    r"|Stack dump|PLEASE submit a bug report).*$",
    re.IGNORECASE | re.MULTILINE,
)
# Parts of a diagnostic line that change between runs of the same finding: addresses, thread ids, file locations
VOLATILE = re.compile(r"0x[0-9a-f]+|\b\d+\b|(?<=[ (])[^\s()]*fuzz\.spice[^\s()]*|\x1b\[[0-9;]*m", re.IGNORECASE)

# Keywords, operators and edge-case literals that the mutations insert. Identifiers of the seeds are added per input
KEYWORDS = (
    "f p type struct interface enum alias import ext const public inline compose unsafe heap stash if else while for foreach do "
    "switch case default break continue return fallthrough assert panic try catch throw as in this nil true false dyn "
    "sizeof alignof lenof typeid printf cast unsigned signed int long short byte char string bool double void "
    "yield async await default_ operator inc dec test main ctor dtor").split()
OPERATORS = (
    "{ } ( ) [ ] < > << >> <= >= == != && || ! ~ + - * / % & | ^ ++ -- += -= *= /= %= &= |= ^= <<= >>= = => -> :: : ; , . ... "
    "? #[ # @ $ \\ `").split()
LITERALS = (
    '"" "\\" "\\x" "\\u{110000}" "\\0" \'\' \'\\\' \'ab\' \'\\x\' 0x 0b 0o 0xg 0b2 0o9 0x_ 1_ 1__0 1e 1e+ 1.e 1..2 .5 5. '
    "9223372036854775807 9223372036854775808 18446744073709551616 -9223372036854775808 99999999999999999999999 "
    "1.7976931348623157e309 1e-400 0x7fffffffffffffff 0xffffffffffffffffff 1l 1s 1u 1ul 1.0f 1.0d /* /* */ // \\\n").split(" ")
SPECIAL_BYTES = (b"\x00", b"\xff", b"\xc0\x80", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xe2\x82", b"\r", b"\r\n", b"\x1b[0m",
                 b"\xef\xbb\xbf", b"\t", b"\x0b\x0c", b"\x7f", b"\xe2\x80\xae", b"\x01", b"\x1a")

TOKEN = re.compile(
    rb'//[^\n]*|/\*(?:.*?\*/|.*)|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|[A-Za-z_][A-Za-z0-9_]*'
    rb"|0[xXbBoO][0-9a-fA-F_]+|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d[\d_]*)?(?:(?:ul|[a-zA-Z])(?![A-Za-z0-9_]))?|\s+"
    # Operators of more than one character, so that a formatter that merges or splits them (`- -x` and `--x`) is found. Every `>` is a
    # token on its own, because the parser splits `>>` in nested generics, e.g. `List<List<int>>`
    rb"|<<=|\.\.\.|<<|<=|>=|==|!=|&&|\|\||\+\+|--|[-+*/%&|^]=|->|=>|::|#\[|.",
    re.DOTALL,
)
IDENTIFIER = re.compile(rb"[A-Za-z_][A-Za-z0-9_]{0,40}")


# ---------------------------------------------------------------------------------------------------------------------
# Mutations
# ---------------------------------------------------------------------------------------------------------------------


def tokenize(data: bytes) -> list[bytes]:
    return TOKEN.findall(data)


def code_positions(tokens: list[bytes]) -> list[int]:
    """Indices of the tokens that are no whitespace"""
    return [i for i, token in enumerate(tokens) if not token.isspace()]


def pick_position(rng: random.Random, tokens: list[bytes]) -> int:
    return rng.randrange(len(tokens)) if tokens else 0


def mutate_delete(rng, tokens, ctx):
    if tokens:
        start = pick_position(rng, tokens)
        del tokens[start:start + rng.choice((1, 1, 1, 2, 3, 8))]


def mutate_duplicate(rng, tokens, ctx):
    if tokens:
        start = pick_position(rng, tokens)
        chunk = tokens[start:start + rng.choice((1, 1, 2, 5, 20))]
        tokens[start:start] = chunk * rng.choice((1, 1, 2, 3, 100))


def mutate_swap(rng, tokens, ctx):
    positions = code_positions(tokens)
    if len(positions) > 1:
        i = rng.randrange(len(positions) - 1)
        a, b = positions[i], positions[i + 1]
        tokens[a], tokens[b] = tokens[b], tokens[a]


def mutate_replace(rng, tokens, ctx):
    positions = code_positions(tokens)
    if positions:
        tokens[rng.choice(positions)] = rng.choice(ctx.dictionary)


def mutate_insert(rng, tokens, ctx):
    tokens.insert(pick_position(rng, tokens), rng.choice((b" ", b"")) + rng.choice(ctx.dictionary) + b" ")


def mutate_splice(rng, tokens, ctx):
    other = tokenize(rng.choice(ctx.corpus))
    if other:
        start = rng.randrange(len(other))
        tokens[pick_position(rng, tokens):0] = other[start:start + rng.choice((3, 10, 50, 300))]


def mutate_truncate(rng, tokens, ctx):
    if tokens:
        del tokens[pick_position(rng, tokens):]


def mutate_nest(rng, tokens, ctx):
    """Deep nesting of brackets, which breaks recursive descent parsers (stack overflow) and recursive tree walks"""
    opener, closer = rng.choice(((b"(", b")"), (b"{", b"}"), (b"[", b"]"), (b"!", b""), (b"-", b""), (b"*", b""), (b"f<int>(", b")"),
                                 (b"List<", b">"), (b"if x {", b"}"), (b"(1 + ", b")"), (b"a.", b""), (b"-", b""), (b"cast<int>(", b")")))
    depth = rng.choice((10, 100, 1000, 5000, 20000))
    tokens.insert(pick_position(rng, tokens), opener * depth + (closer * depth if rng.random() < 0.7 else b""))


def mutate_long_literal(rng, tokens, ctx):
    length = rng.choice((100, 1000, 10000, 100000))
    literal = rng.choice((b"9" * length, b"0x" + b"f" * length, b'"' + b"a" * length + (b'"' if rng.random() < 0.7 else b""),
                          b"a" * length, b"/*" + b"*" * length, b"// " + b"x" * length, b"'" + b"a" * length + b"'"))
    tokens.insert(pick_position(rng, tokens), literal + b" ")


def mutate_bytes(rng, tokens, ctx):
    """Byte-level damage inside a token or between two tokens, e.g. invalid UTF-8, NUL and CR"""
    if tokens:
        i = pick_position(rng, tokens)
        token = tokens[i]
        at = rng.randrange(len(token) + 1)
        action = rng.randrange(3)
        if action == 0:
            tokens[i] = token[:at] + rng.choice(SPECIAL_BYTES) + token[at:]
        elif action == 1 and token:
            tokens[i] = token[:at] + bytes([token[min(at, len(token) - 1)] ^ (1 << rng.randrange(8))]) + token[at + 1:]
        else:
            tokens[i] = token[:at] + bytes(rng.randrange(256) for _ in range(rng.choice((1, 2, 8)))) + token[at:]


def mutate_repeat_region(rng, tokens, ctx):
    """Repeat a part of the file, e.g. to create many declarations, fields or arguments"""
    if tokens:
        start = pick_position(rng, tokens)
        chunk = tokens[start:start + rng.choice((5, 30, 200))]
        tokens[start:start] = chunk * rng.choice((10, 100, 1000))


MUTATIONS = (
    (mutate_delete, 4), (mutate_duplicate, 3), (mutate_swap, 4), (mutate_replace, 6), (mutate_insert, 6), (mutate_splice, 4),
    (mutate_truncate, 1), (mutate_nest, 1), (mutate_long_literal, 1), (mutate_bytes, 3), (mutate_repeat_region, 1),
)


@dataclass
class MutationContext:
    corpus: list[bytes]
    dictionary: list[bytes] = field(default_factory=list)


def build_dictionary(seed: bytes) -> list[bytes]:
    identifiers = sorted(set(IDENTIFIER.findall(seed)))[:200]  # Sorted: the order of a set of bytes differs between processes
    return [word.encode() for word in KEYWORDS + OPERATORS + LITERALS] + identifiers


def mutate(rng: random.Random, corpus: list[bytes]) -> bytes:
    """Create a mutant of a random seed of the corpus, with a stack of one to six mutations"""
    seed = rng.choice(corpus)
    tokens = tokenize(seed)
    ctx = MutationContext(corpus, build_dictionary(seed))
    functions, weights = zip(*MUTATIONS)
    for _ in range(rng.choice((1, 1, 2, 2, 3, 4, 6))):
        rng.choices(functions, weights)[0](rng, tokens, ctx)
        if sum(map(len, tokens)) > MAX_INPUT_SIZE:
            break
    return b"".join(tokens)[:MAX_INPUT_SIZE]


# ---------------------------------------------------------------------------------------------------------------------
# Running the compiler and judging the result
# ---------------------------------------------------------------------------------------------------------------------


@dataclass
class RunResult:
    command: list[str]
    exit_code: int | None  # None: timeout
    stdout: bytes = b""
    stderr: bytes = b""

    @property
    def output(self) -> str:
        return (self.stdout + b"\n" + self.stderr).decode("utf-8", errors="replace")

    @property
    def error_output(self) -> str:
        """Only what the compiler printed to stderr. The stdout holds the dumped or formatted source, which can quote anything"""
        return self.stderr.decode("utf-8", errors="replace")


def run_process(command: list[str], cwd: Path, stdin: bytes | None, timeout: float, env: dict[str, str]) -> RunResult:
    try:
        proc = subprocess.run(command, cwd=cwd, input=stdin, capture_output=True, timeout=timeout, env=env, check=False)
        return RunResult(command, proc.returncode, proc.stdout, proc.stderr)
    except subprocess.TimeoutExpired as timeout_error:
        return RunResult(command, None, timeout_error.stdout or b"", timeout_error.stderr or b"")


def make_environment() -> dict[str, str]:
    env = dict(os.environ)
    env.setdefault("SPICE_STD_DIR", str(ROOT_DIR / "std"))
    # Reports of a compiler built with ASAN end the run with an own exit code. Without a compiler with ASAN, these have no effect
    env.setdefault("ASAN_OPTIONS", f"exitcode={ASAN_EXIT_CODE}:detect_stack_use_after_return=1:abort_on_error=0")
    if LSAN_SUPPRESSIONS.is_file():
        env.setdefault("LSAN_OPTIONS", f"suppressions={LSAN_SUPPRESSIONS}")
    return env


def normalize_line(line: str) -> str:
    return " ".join(VOLATILE.sub("#", line).split())[:120]


def classify_crash(result: RunResult) -> str | None:
    """The signature of a crash, hang or internal error of a run. None if the compiler behaved well"""
    if result.exit_code is None:
        return "hang"
    match = INTERNAL_ERROR.search(result.error_output)
    if match is None and result.exit_code != 0:
        # The formatter prints its controlled internal errors (e.g. changed tokens) to stdout. The stdout of a successful run is
        # the formatted source, which can quote anything
        match = INTERNAL_ERROR_STDOUT.search(result.stdout.decode("utf-8", errors="replace"))
    if match:
        # The sanitizer summary names the kind and the function. Everything else is unstable between runs of the same finding
        summary = re.search(r"^.*SUMMARY: .*$", result.error_output, re.MULTILINE)
        return "internal-" + normalize_line((summary or match).group(0))
    if result.exit_code < 0:
        return f"signal-{-result.exit_code}"
    if result.exit_code not in OK_EXIT_CODES:
        return f"exit-{result.exit_code}"
    return None


def significant_tokens(data: bytes) -> list[bytes]:
    """The tokens without the whitespace between them. Whitespace in comments is normalized, since the formatter may reindent
    them. Whitespace in literals is kept, so that a formatter that changes the text of a string is found, as well as one that
    merges two tokens"""
    tokens = [token for token in tokenize(data) if not token.isspace()]
    return [b" ".join(token.split()) if token.startswith((b"//", b"/*")) else token for token in tokens]


class Target:
    """What to run on a mutant and which properties of the result are checked"""

    name = ""

    def __init__(self, compiler: Path, timeout: float, check_tokens: bool) -> None:
        self.compiler = compiler
        self.timeout = timeout
        self.check_tokens = check_tokens
        self.env = make_environment()

    def check(self, data: bytes) -> tuple[str, RunResult] | None:
        """Run the target on the input. Returns the signature of the finding and the run that shows it, or None"""
        raise NotImplementedError


class ParseTarget(Target):
    name = "parse"

    def check(self, data: bytes) -> tuple[str, RunResult] | None:
        with tempfile.TemporaryDirectory(prefix="spice-fuzz-") as work_dir:
            (Path(work_dir) / "fuzz.spice").write_bytes(data)
            command = [str(self.compiler), "build", "fuzz.spice", "--dump-ast", "--abort-after-dump"]
            result = run_process(command, Path(work_dir), None, self.timeout, self.env)
        signature = classify_crash(result)
        return (signature, result) if signature else None


class FormatTarget(Target):
    name = "format"

    def format(self, data: bytes) -> RunResult:
        command = [str(self.compiler), "format", "--stdout", "-"]
        return run_process(command, Path(tempfile.gettempdir()), data, self.timeout, self.env)

    def check(self, data: bytes) -> tuple[str, RunResult] | None:
        first = self.format(data)
        signature = classify_crash(first)
        if signature:
            return signature, first
        if first.exit_code != 0:
            return None  # The input has an error, which the formatter reported
        second = self.format(first.stdout)
        signature = classify_crash(second)
        if signature:
            return "second-run-" + signature, second
        if second.exit_code != 0:
            return "format-output-rejected", second
        if second.stdout != first.stdout:
            return "format-not-idempotent", second
        if self.check_tokens and significant_tokens(first.stdout) != significant_tokens(data):
            return "format-changes-tokens", first
        return None


TARGETS = {"parse": ParseTarget, "format": FormatTarget}


# ---------------------------------------------------------------------------------------------------------------------
# Minimization
# ---------------------------------------------------------------------------------------------------------------------


def minimize(data: bytes, target: Target, signature: str, deadline: float) -> bytes:
    """Remove parts of the input, as long as the same finding shows. Chunks of lines first, then of tokens"""

    runs = 0

    def still_fails(candidate: bytes) -> bool:
        nonlocal runs
        runs += 1
        found = target.check(candidate)
        return found is not None and found[0] == signature

    def reduce(parts: list[bytes]) -> list[bytes]:
        chunk = max(len(parts) // 2, 1)
        while chunk >= 1 and parts:
            start = 0
            while start < len(parts):
                if runs >= MINIMIZE_MAX_RUNS or time.monotonic() > deadline:
                    return parts
                candidate = parts[:start] + parts[start + chunk:]
                if candidate != parts and still_fails(b"".join(candidate)):
                    parts = candidate
                else:
                    start += chunk
            chunk //= 2
        return parts

    lines = reduce(data.splitlines(keepends=True))
    return b"".join(reduce(tokenize(b"".join(lines))))


# ---------------------------------------------------------------------------------------------------------------------
# Corpus, findings and the main loop
# ---------------------------------------------------------------------------------------------------------------------


def load_corpus(seed_dirs: list[Path]) -> list[bytes]:
    corpus = []
    for seed_dir in seed_dirs:
        for path in sorted(seed_dir.rglob("*.spice")) if seed_dir.is_dir() else [seed_dir]:
            data = path.read_bytes()
            if 0 < len(data) <= MAX_SEED_SIZE:
                corpus.append(data)
    return corpus


@dataclass
class Finding:
    signature: str
    iteration: int
    data: bytes
    result: RunResult
    count: int = 1


def slugify(signature: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", signature.lower()).strip("-")[:48].strip("-")
    return f"{slug}-{hashlib.sha1(signature.encode()).hexdigest()[:8]}"


def save_finding(out_dir: Path, target: Target, finding: Finding) -> Path:
    directory = out_dir / f"{target.name}-{slugify(finding.signature)}"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "input.spice").write_bytes(finding.data)
    command = " ".join(finding.result.command)
    exit_code = "timeout" if finding.result.exit_code is None else finding.result.exit_code
    output = finding.result.output
    info = (f"signature: {finding.signature}\nmutant: {finding.iteration}\ncommand: {command}\nexit code: {exit_code}\n"
            f"occurrences: {finding.count}\n\n{output[:20000]}\n")
    (directory / "info.txt").write_text(info, encoding="utf-8")
    return directory


def fuzz(args: argparse.Namespace) -> int:
    corpus = load_corpus(args.seeds)
    if not corpus:
        print("error: no seed files found", file=sys.stderr)
        return 2
    target = TARGETS[args.target](args.compiler, args.timeout, args.check_tokens)
    deadline = time.monotonic() + args.time_limit if args.time_limit else None
    count = args.count if args.count else (sys.maxsize if deadline else 1000)
    print(f"Fuzzing '{target.name}' with {args.compiler}: {len(corpus)} seeds, seed {args.seed}, {args.jobs} jobs, "
          f"{'until ' + str(args.time_limit) + 's are over' if deadline else str(count) + ' mutants'}", flush=True)

    findings: dict[str, Finding] = {}
    executed = 0
    started = time.monotonic()

    def run_one(iteration: int) -> tuple[int, bytes, tuple[str, RunResult] | None] | None:
        if deadline and time.monotonic() > deadline:
            return None  # Submitted before the time limit, but not started
        data = mutate(random.Random(f"{args.seed}:{iteration}"), corpus)
        return iteration, data, target.check(data)

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        iteration = 0
        pending = []
        # Submit in batches, so that the time limit can end the run and the memory use stays bounded
        while iteration < count and not (deadline and time.monotonic() > deadline):
            batch = range(iteration, min(iteration + args.jobs * 8, count))
            pending = [pool.submit(run_one, i) for i in batch]
            iteration += len(batch)
            for future in pending:
                outcome = future.result()
                if outcome is None:
                    continue
                index, data, found = outcome
                executed += 1
                if found is None:
                    continue
                signature, result = found
                if signature in findings:
                    findings[signature].count += 1
                    continue
                print(f"[mutant {index}] new finding: {signature}", flush=True)
                findings[signature] = Finding(signature, index, data, result)
                # Save right away, so that an interrupted campaign keeps its reproducers. The minimized input replaces it later
                save_finding(args.out, target, findings[signature])
            if executed % 1000 < len(batch):
                rate = executed / max(time.monotonic() - started, 1e-9)
                print(f"  {executed} mutants, {rate:.0f}/s, {len(findings)} unique findings", flush=True)

    for finding in findings.values():
        if args.minimize:
            reduced = minimize(finding.data, target, finding.signature, time.monotonic() + args.minimize_time)
            print(f"Minimized '{finding.signature}': {len(finding.data)} -> {len(reduced)} bytes", flush=True)
            found = target.check(reduced)
            if found is not None and found[0] == finding.signature:
                finding.data, finding.result = reduced, found[1]
        directory = save_finding(args.out, target, finding)
        print(f"  {finding.signature} (x{finding.count}): {directory.relative_to(args.out.parent) if args.out.parent in directory.parents else directory}")

    elapsed = time.monotonic() - started
    print(f"Done: {executed} mutants in {elapsed:.1f}s, {len(findings)} unique findings"
          + (f", saved to {args.out}" if findings else ""))
    return 1 if findings else 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Mutation fuzzer for the front end and the formatter of the Spice compiler.")
    parser.add_argument("--compiler", type=Path, default=ROOT_DIR / "build" / f"spice{EXE_SUFFIX}",
                        help="Compiler under test (default: build/spice)")
    parser.add_argument("--target", choices=sorted(TARGETS), default="parse", help="What to fuzz (default: parse)")
    parser.add_argument("--count", type=int, default=0, help="Number of mutants (default: 1000, or unlimited with --time-limit)")
    parser.add_argument("--time-limit", type=float, default=0, help="Stop after this many seconds")
    parser.add_argument("--jobs", "-j", type=int, default=os.cpu_count() or 1, help="Parallel compiler processes (default: CPU count)")
    parser.add_argument("--seed", type=int, default=0, help="Seed of the random number generator, for reproducible runs (default: 0)")
    parser.add_argument("--timeout", type=float, default=10, help="Seconds until a run counts as a hang (default: 10)")
    parser.add_argument("--seeds", type=Path, nargs="+", default=DEFAULT_SEED_DIRS,
                        help="Directories (or files) with seed .spice files (default: test/test-files and std)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR, help="Directory for the findings (default: build/fuzz)")
    parser.add_argument("--minimize", action="store_true", help="Reduce the input of each finding before saving it")
    parser.add_argument("--minimize-time", type=float, default=60, help="Seconds per finding for --minimize (default: 60)")
    parser.add_argument("--check-tokens", action="store_true",
                        help="format target: also report a formatter that changes anything but whitespace")
    args = parser.parse_args(argv)
    if not args.compiler.is_file():
        parser.error(f"compiler not found: {args.compiler} (build it with 'python build.py' or pass --compiler)")
    args.compiler = args.compiler.resolve()
    args.jobs = max(args.jobs, 1)
    return args


if __name__ == "__main__":
    sys.exit(fuzz(parse_args(sys.argv[1:])))

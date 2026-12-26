#!/usr/bin/env python3
"""Mutation fuzzer for the front end (lexer, parser), the semantic analysis and the formatter of the Spice compiler.

The fuzzer takes the Spice files of the repository as seeds, mutates them on token and byte level and runs a built
compiler on each mutant, in a separate process. A mutant is expected to produce a normal diagnostic (exit code 0 or 1),
never a crash. There are four targets:

- ``parse``: ``spice build <file> --dump-ast --abort-after-dump``. Findings: a crash (signal, or a panic, which exits like a
  diagnostic), a hang, a sanitizer report, an internal compiler error, or an unexpected exit code.
- ``check``: ``spice build <file> --dump-symtab --abort-after-dump``, which runs the semantic analysis, too. The analysis goes
  on behind an error, so it has to cope with the incomplete results of the failed parts. Findings: like for ``parse``.
- ``lsp``: ``spice lsp``, one session per mutant: the mutant is opened, saved again, cut in half, restored, formatted and
  queried (document symbols, definition, hover, completion, references, rename). The
  server analyzes again after each step in the same process. Findings: like for ``parse``, plus ``lsp-diagnostics-changed``
  (other diagnostics for the same text) and ``lsp-protocol`` (a missing answer).

For ``check`` and ``lsp``, the files that a seed imports from its own directory tree are put next to the mutant.
- ``format``: ``spice format --stdout -``. Findings: the same as for ``parse``, plus properties of the formatter: the
  formatted code has to be accepted by the formatter again (``format-output-rejected``) and formatting it a second time
  must not change it (``format-not-idempotent``). With ``--check-tokens``, the formatter must not change anything but the
  whitespace (``format-changes-tokens``).

Run the compiler under test with AddressSanitizer to find memory errors, that do not crash (see below). Every unique finding
is saved to the output directory (default ``build/fuzz``) as ``<target>-<signature>/fuzz.spice`` with an ``info.txt`` that
has the command, the exit code and the output. With ``--minimize``, the input is reduced first, as long as it still shows
the same finding. All runs are reproducible: mutant ``i`` of a run only depends on ``--seed`` and ``i``.

With ``--mode stress``, the fuzzer does not mutate the seeds. It generates programs, that scale with a size n (n nested
parentheses, a chain of n member accesses, n statements, ...), and runs them with growing n. Mutations rarely find the bugs
that only show at a large size: a crash on deep nesting (stack overflow of a recursive rule or tree walk) and a runtime that
grows faster than linear with the size of the input (quadratic search, copy or lookup). A finding of the stress mode is
a crash or hang at some size (reduced to the smallest size that crashes), or a time that grows with an exponent above
``--stress-exponent``. The timings are only reliable on an idle machine, so a growth is measured again alone before it is reported.

The exit code is 1 if there are findings, otherwise 0.

Usage:
    python test/run-tests.py --instrument asan   # Optional: builds the compiler with ASAN to build/test-tmp/compiler/
    python tools/fuzz_frontend.py --compiler build/spice [--target parse|check|lsp|format] [--count N | --time-limit SECONDS]
                                  [--jobs N] [--seed N] [--minimize] [--check-tokens] [--seeds DIR...] [--out DIR]
    python tools/fuzz_frontend.py --compiler build/spice --mode stress [--target parse|format] [--shapes NAME...]
                                  [--stress-max-size N] [--stress-exponent X] [--timeout SECONDS]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable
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
PANIC_SIGNATURE_FRAMES = 3  # The innermost frames of a panic, that are part of its signature

# Output of a compiler that crashed in a controlled way, which is as much a finding as a crash. Matches the first line
# Only at the start of a line or behind the header: a diagnostic quotes the source, which can contain any text
INTERNAL_ERROR_STDOUT = re.compile(r"^(?:\[Error\|Compiler\] )?Internal compiler error.*$", re.IGNORECASE | re.MULTILINE)
INTERNAL_ERROR = re.compile(
    r"^.*(SUMMARY: \w*Sanitizer|ERROR: \w*Sanitizer|Internal compiler error|Assertion .* failed|terminate called"
    r"|Stack dump|PLEASE submit a bug report|^Program panicked at).*$",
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
    """Create a mutant of a random seed of the corpus"""
    return mutate_seed(rng, rng.choice(corpus), corpus)


def mutate_seed(rng: random.Random, seed: bytes, corpus: list[bytes]) -> bytes:
    """Create a mutant of the seed, with a stack of one to six mutations"""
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
        signature = normalize_line((summary or match).group(0))
        # A panic is often in a std container, so the functions, that called it, are what tells two panics apart
        frames = re.findall(r"^\s*#\d+ +0x[0-9a-f]+ +([^(\n]+)", result.error_output, re.MULTILINE)
        if signature.startswith("Program panicked") and frames:
            signature += " in " + " < ".join(frame.strip() for frame in frames[:PANIC_SIGNATURE_FRAMES])
        return "internal-" + signature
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

    def command(self) -> list[str]:
        """The command line of a run, as shown in the report of a finding"""
        raise NotImplementedError

    def check(self, data: bytes, files: dict[str, bytes] | None = None) -> tuple[str, RunResult] | None:
        """Run the target on the input, with the files that it imports next to it. Returns the signature of the finding and the
        run that shows it, or None"""
        raise NotImplementedError


class ParseTarget(Target):
    name = "parse"

    def command(self) -> list[str]:
        return [str(self.compiler), "build", "fuzz.spice", "--dump-ast", "--abort-after-dump"]

    def check(self, data: bytes, files: dict[str, bytes] | None = None) -> tuple[str, RunResult] | None:
        with tempfile.TemporaryDirectory(prefix="spice-fuzz-") as work_dir:
            write_files(Path(work_dir), files)
            (Path(work_dir) / "fuzz.spice").write_bytes(data)
            result = run_process(self.command(), Path(work_dir), None, self.timeout, self.env)
        signature = classify_crash(result)
        return (signature, result) if signature else None


class CheckTarget(ParseTarget):
    name = "check"

    def command(self) -> list[str]:
        return [str(self.compiler), "build", "fuzz.spice", "--dump-symtab", "--abort-after-dump"]


class FormatTarget(Target):
    name = "format"

    def command(self) -> list[str]:
        return [str(self.compiler), "format", "--stdout", "-"]

    def format(self, data: bytes) -> RunResult:
        return run_process(self.command(), Path(tempfile.gettempdir()), data, self.timeout, self.env)

    def check(self, data: bytes, files: dict[str, bytes] | None = None) -> tuple[str, RunResult] | None:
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


def write_files(directory: Path, files: dict[str, bytes] | None) -> None:
    for name, content in (files or {}).items():
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


def lsp_frame(message: dict) -> bytes:
    content = json.dumps({"jsonrpc": "2.0", **message}).encode()
    return b"Content-Length: %d\r\n\r\n" % len(content) + content


def lsp_messages(output: bytes) -> list[dict]:
    """The messages of the server. A message, that the server did not finish to write, ends the list"""
    messages = []
    position = 0
    while (header := re.compile(rb"Content-Length: (\d+)\r\n\r\n").match(output, position)) is not None:
        position = header.end() + int(header.group(1))
        try:
            messages.append(json.loads(output[header.end():position]))
        except ValueError:
            break
    return messages


def lsp_navigation(uri: str, text: str, label: str, count: int = 8) -> list[dict]:
    """Outline, definition, hover, completion, references and rename requests, at names that are spread over the text"""
    document = {"uri": uri}
    requests = [{"method": "textDocument/documentSymbol", "id": f"{label}-symbols", "params": {"textDocument": document}}]
    names = list(re.finditer(r"[A-Za-z_]\w*", text))
    for index, match in enumerate(names[::max(1, len(names) // count)][:count]):
        line = text.count("\n", 0, match.start())
        position = {"line": line, "character": match.start() - (text.rfind("\n", 0, match.start()) + 1)}
        for method in ("definition", "hover", "completion", "references", "rename"):
            requests.append({"method": f"textDocument/{method}", "id": f"{label}-{method}-{index}",
                             "params": {"textDocument": document, "position": position, "newName": "renamed"}})
    return requests


def lsp_session(uri: str, text: str) -> list[list[dict]]:
    """The steps of a session: the client messages of each step, that a sync request ends"""
    def change(new_text: str) -> list[dict]:
        return [{"method": "textDocument/didChange",
                 "params": {"textDocument": {"uri": uri, "version": 2}, "contentChanges": [{"text": new_text}]}},
                {"method": "textDocument/didSave", "params": {"textDocument": {"uri": uri}}}]

    document = {"uri": uri, "languageId": "spice", "version": 1, "text": text}
    return [
        [{"method": "textDocument/didOpen", "params": {"textDocument": document}}],
        [{"method": "textDocument/didSave", "params": {"textDocument": {"uri": uri}}}],
        change(text[:len(text) // 2]),
        # The names of the previous analysis may be gone or at other places
        change("\n" + text)[:1] + lsp_navigation(uri, "\n" + text, "stale") + change(text),
        [{"method": "textDocument/formatting", "id": "format", "params": {"textDocument": {"uri": uri}}}] +
        lsp_navigation(uri, text, "fresh"),
    ]


# The steps of lsp_session, that have the text of the mutant and are analyzed. All of them have to give the same diagnostics
LSP_SAME_TEXT_STEPS = (0, 1, 3)


def compare_lsp_steps(messages: list[dict], step_count: int, requests: tuple = ()) -> str | None:
    """The signature of a finding in the answers of a session, whose steps end with a sync request with the step as id"""
    published: dict[str, list] = {}  # The diagnostics, that the client shows, per URI
    states: list[dict[str, list]] = []
    for message in messages:
        if message.get("method") == "textDocument/publishDiagnostics":
            published[message["params"]["uri"]] = message["params"]["diagnostics"]
        elif message.get("id") == f"sync-{len(states)}":
            states.append({uri: diagnostics for uri, diagnostics in published.items() if diagnostics})
    answered = {message["id"] for message in messages if "id" in message and "method" not in message}
    if len(states) != step_count or not answered.issuperset(requests):
        return "lsp-protocol"
    if any(states[step] != states[LSP_SAME_TEXT_STEPS[0]] for step in LSP_SAME_TEXT_STEPS[1:]):
        return "lsp-diagnostics-changed"
    return None


class LspTarget(Target):
    name = "lsp"

    def command(self) -> list[str]:
        return [str(self.compiler), "lsp"]

    def check(self, data: bytes, files: dict[str, bytes] | None = None) -> tuple[str, RunResult] | None:
        text = data.decode("utf-8", errors="replace")
        with tempfile.TemporaryDirectory(prefix="spice-fuzz-") as work_dir:
            directory = Path(work_dir).resolve()
            write_files(directory, files)
            (directory / "fuzz.spice").write_bytes(text.encode())
            steps = lsp_session((directory / "fuzz.spice").as_uri(), text)
            folders = [{"uri": directory.as_uri(), "name": "fuzz"}]
            messages = [{"method": "initialize", "id": 0, "params": {"capabilities": {}, "workspaceFolders": folders}}]
            for index, step in enumerate(steps):
                messages += step + [{"method": "test/sync", "id": f"sync-{index}"}]
            messages += [{"method": "shutdown", "id": 1}, {"method": "exit"}]
            result = run_process(self.command(), directory, b"".join(map(lsp_frame, messages)), self.timeout, self.env)
        signature = classify_crash(result) or compare_lsp_steps(
            lsp_messages(result.stdout), len(steps), [message["id"] for message in messages if "id" in message])
        return (signature, result) if signature else None


TARGETS = {"parse": ParseTarget, "check": CheckTarget, "lsp": LspTarget, "format": FormatTarget}


# ---------------------------------------------------------------------------------------------------------------------
# Minimization
# ---------------------------------------------------------------------------------------------------------------------


def minimize(data: bytes, target: Target, signature: str, deadline: float, files: dict[str, bytes] | None = None) -> bytes:
    """Remove parts of the input, as long as the same finding shows. Chunks of lines first, then of tokens"""

    runs = 0

    def still_fails(candidate: bytes) -> bool:
        nonlocal runs
        runs += 1
        found = target.check(candidate, files)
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


# An import of a file, that is no part of the std
LOCAL_IMPORT = re.compile(rb'^\s*(?:public\s+)?import\s+"(?!std/)([^"\n]+)"', re.MULTILINE)
# The platform specific variants of a file: <stem>_<os>_<arch>, <stem>_<os> and <stem>_<arch>
PLATFORM_SUFFIX = r"(_(linux|darwin|windows|freestanding))?(_(x86_64|aarch64))?"


def imported_files(path: Path) -> dict[str, bytes]:
    """The files, that the file imports from its directory tree, directly or indirectly, by their path relative to it. All
    platform specific variants of an import belong to them. ``@/`` imports are relative to the file itself, as the main file"""
    root = path.parent.resolve()
    files: dict[str, bytes] = {}
    pending = [(root, path.read_bytes())]
    while pending:
        directory, data = pending.pop()
        for match in LOCAL_IMPORT.finditer(data):
            name = match.group(1).decode("utf-8", errors="replace")
            base = root / name[2:] if name.startswith("@/") else directory / name
            variant = re.compile(re.escape(base.name) + PLATFORM_SUFFIX + r"\.spice")
            for candidate in sorted(base.parent.iterdir()) if base.parent.is_dir() else []:
                imported = candidate.resolve()
                if not variant.fullmatch(candidate.name) or not imported.is_relative_to(root) or not imported.is_file() \
                        or imported.stat().st_size > MAX_SEED_SIZE:
                    continue
                relative = imported.relative_to(root).as_posix()
                if relative != "fuzz.spice" and relative not in files:
                    files[relative] = imported.read_bytes()
                    pending.append((imported.parent, files[relative]))
    return files


def load_corpus(seed_dirs: list[Path], imports: dict[int, dict[str, bytes]] | None = None) -> list[bytes]:
    """The seeds. ``imports`` receives the imported files of each seed, that has some, by the index of the seed"""
    corpus = []
    for seed_dir in seed_dirs:
        for path in sorted(seed_dir.rglob("*.spice")) if seed_dir.is_dir() else [seed_dir]:
            data = path.read_bytes()
            if 0 < len(data) <= MAX_SEED_SIZE:
                if imports is not None and (files := imported_files(path)):
                    imports[len(corpus)] = files
                corpus.append(data)
    return corpus


@dataclass
class Finding:
    signature: str
    iteration: int
    data: bytes
    result: RunResult
    count: int = 1
    note: str = ""  # What the finding shows, if the output of the compiler does not tell
    files: dict[str, bytes] = field(default_factory=dict)  # The files next to the input


def slugify(signature: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", signature.lower()).strip("-")[:48].strip("-")
    return f"{slug}-{hashlib.sha1(signature.encode()).hexdigest()[:8]}"


def save_finding(out_dir: Path, target: Target, finding: Finding) -> Path:
    directory = out_dir / f"{target.name}-{slugify(finding.signature)}"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "fuzz.spice").write_bytes(finding.data)
    write_files(directory, finding.files)
    command = " ".join(finding.result.command)
    exit_code = "timeout" if finding.result.exit_code is None else finding.result.exit_code
    output = finding.result.output
    info = (f"signature: {finding.signature}\nmutant: {finding.iteration}\ncommand: {command}\nexit code: {exit_code}\n"
            f"occurrences: {finding.count}\n" + (f"{finding.note}\n" if finding.note else "") + f"\n{output[:20000]}\n")
    (directory / "info.txt").write_text(info, encoding="utf-8")
    return directory


# ---------------------------------------------------------------------------------------------------------------------
# Stress mode: programs that scale with a size
# ---------------------------------------------------------------------------------------------------------------------

STRESS_FACTOR = 4  # Growth of the size from one run to the next. A quadratic time is 16 times longer, a linear one 4 times
STRESS_BASELINE_RUNS = 3  # Runs of a tiny program, for the time that does not depend on the size (startup, reading the std)
STRESS_CONFIRM_RUNS = 3  # Runs of each of the two sizes of a suspicious growth, the fastest counts
BISECT_MAX_RUNS = 12  # Runs for the search of the smallest size of a crash


@dataclass(frozen=True)
class Shape:
    """A family of programs of a size n: n levels of nesting, n elements of a chain or a list, n bytes of a literal"""

    name: str
    build: Callable[[int], bytes]


def in_main(body: bytes) -> bytes:
    return b"f<int> main() {\n    " + body + b"\n}\n"


SHAPES = (
    # Nesting. Every construct, that has a rule of its own that calls itself, can overflow the stack on its own
    Shape("paren", lambda n: in_main(b"int x = " + b"(" * n + b"1" + b")" * n + b";")),
    Shape("prefix-not", lambda n: in_main(b"bool x = " + b"! " * n + b"true;")),
    Shape("prefix-neg", lambda n: in_main(b"int x = " + b"- " * n + b"1;")),
    Shape("deref", lambda n: in_main(b"int x = " + b"*" * n + b"ptr;")),
    Shape("cast", lambda n: in_main(b"int x = " + b"cast<int>(" * n + b"1" + b")" * n + b";")),
    Shape("call", lambda n: in_main(b"int x = " + b"foo(" * n + b"1" + b")" * n + b";")),
    Shape("index", lambda n: in_main(b"int x = " + b"a[" * n + b"1" + b"]" * n + b";")),
    Shape("ternary", lambda n: in_main(b"int x = " + b"a ? (" * n + b"1" + b") : 2" * n + b";")),
    Shape("sizeof", lambda n: in_main(b"int x = " + b"sizeof(" * n + b"1" + b")" * n + b";")),
    Shape("lambda", lambda n: in_main(b"x = " + b"f<int>() { return " * n + b"1;" + b" };" * n)),
    Shape("struct-init", lambda n: in_main(b"x = " + b"S { " * n + b"1" + b" }" * n + b";")),
    Shape("array-lit", lambda n: in_main(b"int[3] x = " + b"[" * n + b"1" + b"]" * n + b";")),
    Shape("blocks", lambda n: in_main(b"{ " * n + b"} " * n)),
    Shape("if-blocks", lambda n: in_main(b"if x { " * n + b"} " * n)),
    Shape("while-blocks", lambda n: in_main(b"while x { " * n + b"} " * n)),
    Shape("else-if", lambda n: in_main(b"if x { }\n" + b"else if x { }\n" * n)),
    Shape("generics", lambda n: in_main(b"List<" * n + b"int" + b">" * n + b" x;")),
    Shape("pointers", lambda n: in_main(b"int" + b"*" * n + b" x;")),
    # Chains and lists of a size. These are no nesting, but the tree gets as deep as the chain is long, or the lists are long. One
    # element per line, so that a cost per column does not hide the other costs. That one has a shape of its own: long-line
    Shape("member", lambda n: in_main(b"x = a" + b"\n.a" * n + b";")),
    Shape("additive", lambda n: in_main(b"int x = 1" + b"\n+ 1" * n + b";")),
    Shape("logical-and", lambda n: in_main(b"bool x = a" + b"\n&& a" * n + b";")),
    Shape("assign", lambda n: in_main(b"a =\n" * n + b"1;")),
    Shape("call-chain", lambda n: in_main(b"a" + b"\n()" * n + b";")),
    Shape("index-chain", lambda n: in_main(b"a" + b"\n[0]" * n + b";")),
    Shape("statements", lambda n: in_main(b"x = 1;\n" * n)),
    Shape("arguments", lambda n: in_main(b"foo(" + b"1,\n" * n + b"1);")),
    Shape("array-elems", lambda n: in_main(b"int[3] a = [" + b"1,\n" * n + b"1];")),
    Shape("params", lambda n: b"f<int> g(" + b"int a,\n" * n + b"int b) {}\n"),
    Shape("fields", lambda n: b"type S struct {\n" + b"    int a\n" * n + b"}\n"),
    Shape("enum-items", lambda n: b"type E enum { " + b"A,\n" * n + b"B }\n"),
    Shape("functions", lambda n: b"f<int> g() {}\n" * n),
    Shape("constants", lambda n: b"const int A = 1;\n" * n),
    Shape("switch-cases", lambda n: in_main(b"switch x {\n" + b"    case 1: { }\n" * n + b"}")),
    # Long tokens and lines
    Shape("long-string", lambda n: in_main(b'string s = "' + b"a" * n + b'";')),
    Shape("long-identifier", lambda n: in_main(b"int " + b"a" * n + b" = 1;")),
    Shape("long-comment", lambda n: in_main(b"/* " + b"x " * n + b"*/")),
    Shape("newlines", lambda n: in_main(b"\n" * n + b"int x = 1;")),
    Shape("long-line", lambda n: in_main(b"x = 1; " * n)),
)
SHAPE_NAMES = [shape.name for shape in SHAPES]

# A run of a program and its duration: what the target found (None if the compiler behaved well) and the seconds
Measure = Callable[[bytes], "tuple[tuple[str, RunResult] | None, float]"]


def timed_check(target: Target) -> Measure:
    def measure(data: bytes) -> tuple[tuple[str, RunResult] | None, float]:
        started = time.monotonic()
        found = target.check(data)
        return found, time.monotonic() - started

    return measure


def stress_sizes(start: int, max_size: int) -> list[int]:
    sizes = []
    size = start
    while size <= max_size:
        sizes.append(size)
        size *= STRESS_FACTOR
    return sizes


def growth_exponent(small_time: float, large_time: float, small_size: int, large_size: int) -> float:
    """The exponent k of time ~ size^k between two runs: 1 is linear, 2 quadratic"""
    return math.log(large_time / small_time) / math.log(large_size / small_size)


def measure_baseline(shape: Shape, measure: Measure) -> float:
    return min(measure(shape.build(1))[1] for _ in range(STRESS_BASELINE_RUNS))


@dataclass
class ShapeScan:
    shape: Shape
    finding: Finding | None = None  # A crash or hang
    growth: tuple[int, int] | None = None  # The two sizes of a suspicious growth of the time, that has to be confirmed
    largest: int = 0  # The largest size that ran well
    largest_time: float = 0.0


def reduce_crash(shape: Shape, measure: Measure, ok_size: int, bad_size: int, found: tuple[str, RunResult]) -> Finding:
    """Search the smallest size, between a size that ran well and one that crashed, that still shows the finding"""
    signature, result = found
    data = shape.build(bad_size)
    runs = 0
    while bad_size - ok_size > 1 and runs < BISECT_MAX_RUNS and signature != "hang":  # A hang takes the whole timeout per run
        middle = (ok_size + bad_size) // 2
        candidate = shape.build(middle)
        again, _ = measure(candidate)
        runs += 1
        if again is not None and again[0] == signature:
            bad_size, data, result = middle, candidate, again[1]
        else:
            ok_size = middle
    note = f"shape: {shape.name}\nsize: {bad_size} (no finding with {ok_size})"
    return Finding(f"stress-{shape.name}-{signature}", bad_size, data, result, note=note)


def scan_shape(shape: Shape, measure: Measure, args: argparse.Namespace) -> ShapeScan:
    """Run the shape with growing sizes. Stops at the first crash, or the first pair of runs, where the time grows too fast"""
    scan = ShapeScan(shape)
    baseline = measure_baseline(shape, measure)
    previous: tuple[int, float] | None = None  # The size and the time above the baseline of the run before
    for size in stress_sizes(args.stress_start, args.stress_max_size):
        data = shape.build(size)
        if len(data) > MAX_INPUT_SIZE:
            break
        found, elapsed = measure(data)
        if found is not None:
            scan.finding = reduce_crash(shape, measure, previous[0] if previous else 0, size, found)
            return scan
        scan.largest, scan.largest_time = size, elapsed
        excess = max(elapsed - baseline, 1e-6)
        # Only a run above the noise is the base of a comparison
        if previous and previous[1] >= args.stress_min_time:
            if growth_exponent(previous[1], excess, previous[0], size) > args.stress_exponent:
                scan.growth = (previous[0], size)
                return scan
        previous = (size, excess)
    return scan


def confirm_growth(shape: Shape, measure: Measure, sizes: tuple[int, int], args: argparse.Namespace) -> tuple[float, float, float] | None:
    """Time the two sizes of a suspicious growth again, one after the other and without other runs in parallel. Returns the
    exponent and the times above the baseline, if the growth is real"""
    baseline = measure_baseline(shape, measure)
    small, large = (max(min(measure(shape.build(size))[1] for _ in range(STRESS_CONFIRM_RUNS)) - baseline, 1e-6) for size in sizes)
    exponent = growth_exponent(small, large, *sizes)
    # The small run has to be above the noise, otherwise the ratio is meaningless
    if small >= args.stress_min_time / 2 and exponent > args.stress_exponent:
        return exponent, small, large
    return None


def stress(args: argparse.Namespace) -> int:
    target = TARGETS[args.target](args.compiler, args.timeout, False)
    shapes = [shape for shape in SHAPES if not args.shapes or shape.name in args.shapes]
    measure = timed_check(target)
    print(f"Stress test of '{target.name}' with {args.compiler}: {len(shapes)} shapes, sizes {args.stress_start} to "
          f"{args.stress_max_size} (x{STRESS_FACTOR}), {args.jobs} jobs", flush=True)
    if args.jobs > 1:
        print("  The runs share the machine, a growth of the time is measured again alone before it is reported", flush=True)

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        scans = list(pool.map(lambda shape: scan_shape(shape, measure, args), shapes))

    findings = []
    for scan in scans:
        shape = scan.shape
        if scan.growth:
            confirmed = confirm_growth(shape, measure, scan.growth, args)
            if confirmed:
                exponent, small, large = confirmed
                size = scan.growth[1]
                note = (f"shape: {shape.name}\nsize: {size}\ntime grows like size^{exponent:.1f}: {small:.2f} s at {scan.growth[0]}, "
                        f"{large:.2f} s at {size} (times above those of a tiny program)")
                result = RunResult(target.command(), 0)
                scan.finding = Finding(f"stress-{shape.name}-superlinear-time", size, shape.build(size), result, note=note)
        if scan.finding:
            findings.append(scan.finding)
            save_finding(args.out, target, scan.finding)
            what = scan.finding.note.splitlines()[-1] if "superlinear" in scan.finding.signature else \
                f"{scan.finding.signature.removeprefix(f'stress-{shape.name}-')} at size {scan.finding.iteration}"
            print(f"  {shape.name:16} FINDING  {what}", flush=True)
        else:
            print(f"  {shape.name:16} ok       size {scan.largest}: {scan.largest_time:.2f} s", flush=True)

    print(f"Done: {len(shapes)} shapes, {len(findings)} findings" + (f", saved to {args.out}" if findings else ""))
    return 1 if findings else 0


def fuzz(args: argparse.Namespace) -> int:
    imports: dict[int, dict[str, bytes]] = {}
    corpus = load_corpus(args.seeds, imports)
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

    def run_one(iteration: int) -> tuple[int, bytes, dict[str, bytes], tuple[str, RunResult] | None] | None:
        if deadline and time.monotonic() > deadline:
            return None  # Submitted before the time limit, but not started
        rng = random.Random(f"{args.seed}:{iteration}")
        index = rng.randrange(len(corpus))  # Draws like rng.choice, so the mutants are those of mutate()
        data = mutate_seed(rng, corpus[index], corpus)
        files = imports.get(index, {})
        return iteration, data, files, target.check(data, files)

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
                index, data, files, found = outcome
                executed += 1
                if found is None:
                    continue
                signature, result = found
                if signature in findings:
                    findings[signature].count += 1
                    continue
                print(f"[mutant {index}] new finding: {signature}", flush=True)
                findings[signature] = Finding(signature, index, data, result, files=files)
                # Save right away, so that an interrupted campaign keeps its reproducers. The minimized input replaces it later
                save_finding(args.out, target, findings[signature])
            if executed % 1000 < len(batch):
                rate = executed / max(time.monotonic() - started, 1e-9)
                print(f"  {executed} mutants, {rate:.0f}/s, {len(findings)} unique findings", flush=True)

    for finding in findings.values():
        if args.minimize:
            reduced = minimize(finding.data, target, finding.signature, time.monotonic() + args.minimize_time, finding.files)
            print(f"Minimized '{finding.signature}': {len(finding.data)} -> {len(reduced)} bytes", flush=True)
            found = target.check(reduced, finding.files)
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
    parser.add_argument("--mode", choices=("mutate", "stress"), default="mutate",
                        help="mutate: mutants of the seeds. stress: programs of growing size, for crashes on deep nesting and for "
                             "a runtime that grows faster than linear (default: mutate)")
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
    stress_group = parser.add_argument_group("stress mode")
    stress_group.add_argument("--shapes", nargs="+", metavar="NAME", default=[], help="Only these shapes (default: all). One of: " + ", ".join(SHAPE_NAMES))
    stress_group.add_argument("--stress-start", type=int, default=64, help="The first size (default: 64)")
    stress_group.add_argument("--stress-max-size", type=int, default=100000,
                              help="The largest size. Inputs over 1 MiB are not run (default: 100000)")
    stress_group.add_argument("--stress-exponent", type=float, default=1.5,
                              help="Report a time that grows like size^k with a k above this: 1 is linear, 2 quadratic (default: 1.5)")
    stress_group.add_argument("--stress-min-time", type=float, default=0.05,
                              help="Seconds above the time of a tiny program, from which a run is compared (default: 0.05)")
    args = parser.parse_args(argv)
    unknown = [name for name in args.shapes if name not in SHAPE_NAMES]
    if unknown:
        parser.error(f"unknown shape: {', '.join(unknown)} (one of: {', '.join(SHAPE_NAMES)})")
    if not args.compiler.is_file():
        parser.error(f"compiler not found: {args.compiler} (build it with 'python build.py' or pass --compiler)")
    args.compiler = args.compiler.resolve()
    args.jobs = max(args.jobs, 1)
    return args


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    return stress(args) if args.mode == "stress" else fuzz(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

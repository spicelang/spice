#!/usr/bin/env python3
"""Differential negative testing of the compiler re-implementation (media/specs/compiler-reimplementation.md, section 9, WP 5h).

The script derives erroneous variants ("mutants") of the passing test programs with simple, textual mutations, compiles every
mutant with both compilers and compares what is observable of the error: the exit code and the console output (the diagnostics).
That tests the diagnostic parity far beyond the reference files of the test suites.

Mutations (--mutations, comma separated):
  remove-statement    delete a statement line
  remove-argument     drop the first or the last argument of a call
  rename-symbol       rename one use of a declared variable, so that it is unknown
  change-type         replace a primitive type of a declaration by another one
  add-const           add `const` to a variable declaration
  swap-arguments      swap two adjacent arguments of a call
  duplicate-declaration  declare a variable twice

The mutants are chosen deterministically from the seed. A mutant is classified by what the two compilers did:
  accepted     both compile it (the mutation did not break the program). Not counted
  match        both report the same error
  mismatch     both report an error, but not the same one                 -> difference
  missed       legacy reports an error, the re-implementation accepts it   -> difference
  spurious     the re-implementation reports an error, legacy accepts it   -> difference
  unfinished   legacy compiles it, the re-implementation stops with `The compiler pipeline is not implemented yet`. Not counted
  crash        legacy fails an assertion or crashes on it (a bug of the oracle, which a diagnostic cannot be compared with). Not counted

The run fails if there is a difference. Recorded deviations (media/specs/compiler-reimplementation-deviations.md) are
triaged by hand: pass a JSON report (--json) to the review.

Examples:
  python tools/mutate_corpus.py --legacy build/spice --next build/spice-next --scope TypeCheckerTests --per-case 3
  python tools/mutate_corpus.py --legacy build/spice --next build/spice --scope all    # sanity check: zero differences
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import diff_compilers as dc  # noqa: E402
import ir_normalize  # noqa: E402

ROOT_DIR = dc.ROOT_DIR
CRASH_MARKERS = re.compile(r"Assertion failed|^Stack trace:|Segmentation fault|AddressSanitizer", re.MULTILINE)
NOT_IMPLEMENTED = "The compiler pipeline is not implemented yet"
# Builtins that assert on their arguments in legacy: mutating the arguments crashes the oracle, which tells nothing
ASSERTING_BUILTINS = {"printf"}
PRIMITIVE_TYPES = ["int", "double", "string", "bool", "long", "short", "byte", "char"]
KEYWORDS = {"if", "else", "while", "for", "foreach", "do", "switch", "case", "return", "assert", "f", "p", "type", "import", "ext", "sizeof",
            "alignof", "typeid", "len", "unsafe", "thread", "lambda", "new", "dyn", "alias", "interface", "struct", "enum", "union", "default"}
DECL_TYPES = "|".join(PRIMITIVE_TYPES)
# `<indent>[const ]<type> <name>[ = ...];` with a primitive type
DECLARATION = re.compile(rf"^(?P<indent>\s+)(?P<const>const\s+)?(?P<type>{DECL_TYPES})\s+(?P<name>[A-Za-z_]\w*)\s*(?P<rest>(=.*)?;)\s*$")
CALL = re.compile(r"\b(?P<name>[A-Za-z_]\w*)\s*(?:<[^<>()]*>)?\s*\(")
IDENT = re.compile(r"\b[A-Za-z_]\w*\b")
MUTATIONS = ["remove-statement", "remove-argument", "rename-symbol", "change-type", "add-const", "swap-arguments", "duplicate-declaration"]


@dataclass(frozen=True)
class Mutant:
    case: str  # Name of the test case, e.g. 'TypeCheckerTests.variables_foo'
    mutation: str  # One of MUTATIONS
    line: int  # 1-based line of the mutation
    description: str
    text: str  # The complete source of the mutant


@dataclass
class MutantResult:
    mutant: Mutant
    verdict: str = ""  # accepted, match, mismatch, missed, spurious, unfinished, crash
    lines: list[str] = field(default_factory=list)  # First differing lines
    error: str = ""  # A harness failure


# ------------------------------------------------------------------------------------------------------------- mutations

def is_code_line(line: str) -> bool:
    """A line that a mutation may touch: no comment, import, attribute or directive"""
    stripped = line.strip()
    return bool(stripped) and not stripped.startswith(("//", "/*", "*", "import ", "#[", "#"))


def split_code_and_comment(line: str) -> tuple[str, str]:
    """Cut a trailing `//` comment off, if the `//` is outside of a string or a char literal"""
    quote = ""
    i = 0
    while i < len(line):
        c = line[i]
        if quote:
            if c == "\\":
                i += 1
            elif c == quote:
                quote = ""
        elif c in "\"'":
            quote = c
        elif line.startswith("//", i):
            return line[:i], line[i:]
        i += 1
    return line, ""


def in_literal(line: str, pos: int) -> bool:
    """Whether the position is inside a string or a char literal of the line"""
    quote = ""
    i = 0
    while i < pos:
        c = line[i]
        if quote:
            if c == "\\":
                i += 1
            elif c == quote:
                quote = ""
        elif c in "\"'":
            quote = c
        i += 1
    return bool(quote)


def has_balanced_angles(text: str) -> bool:
    """Whether the `<` and `>` of the text outside of string and char literals are balanced and never close before they open.
    A split at a generic comma is not, and neither is a comparison, so such text is conservatively treated as ambiguous"""
    balance = 0
    quote = ""
    i = 0
    while i < len(text):
        c = text[i]
        if quote:
            if c == "\\":
                i += 1
            elif c == quote:
                quote = ""
        elif c in "\"'":
            quote = c
        elif c == "<":
            balance += 1
        elif c == ">":
            balance -= 1
            if balance < 0:
                return False
        i += 1
    return balance == 0


def find_call_args(line: str, open_paren: int) -> tuple[int, list[tuple[int, int]]] | None:
    """The arguments of the call whose `(` is at open_paren: the position of the `)` and the spans of the arguments, without the blanks around.
    None if the call does not end in the line"""
    depth = 0
    quote = ""
    spans = []
    start = open_paren + 1
    i = open_paren
    while i < len(line):
        c = line[i]
        if quote:
            if c == "\\":
                i += 1
            elif c == quote:
                quote = ""
        elif c in "\"'":
            quote = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                spans.append((start, i))
                trimmed = [(s + len(line[s:e]) - len(line[s:e].lstrip()), e - (len(line[s:e]) - len(line[s:e].rstrip()))) for s, e in spans]
                found = [(s, e) for s, e in trimmed if s < e]
                # A comma inside the angle brackets of a generic type is no argument boundary: such a call is not mutated
                if any(not has_balanced_angles(line[s:e]) for s, e in found):
                    return None
                return i, found
        elif c == "," and depth == 1:
            spans.append((start, i))
            start = i + 1
        i += 1
    return None


def calls_of(line: str) -> list[tuple[int, int, list[tuple[int, int]]]]:
    """The calls of a code line: the position of the name, the `)`, and the argument spans. Definitions, keywords and literals are skipped"""
    code, _ = split_code_and_comment(line)
    if re.match(r"\s*(public\s+|inline\s+|const\s+)*(f<|p\s|type\s|ext\s|import\s)", code) or not is_code_line(code):
        return []
    found = []
    for m in CALL.finditer(code):
        if m.group("name") in KEYWORDS or m.group("name") in ASSERTING_BUILTINS or in_literal(code, m.start()):
            continue
        parsed = find_call_args(code, m.end() - 1)
        if parsed:
            found.append((m.start(), parsed[0], parsed[1]))
    return found


def match_declaration(line: str) -> re.Match | None:
    """The declaration of a variable with a primitive type in the line, a trailing comment is ignored"""
    code, _ = split_code_and_comment(line)
    return DECLARATION.match(code.rstrip())


def remove_statement(lines: list[str]) -> list[tuple[int, str, list[str]]]:
    out = []
    for i, line in enumerate(lines):
        code, _ = split_code_and_comment(line)
        if line.startswith("    ") and code.rstrip().endswith(";") and is_code_line(line):
            out.append((i, f"remove the statement `{line.strip()}`", lines[:i] + lines[i + 1:]))
    return out


def remove_argument(lines: list[str]) -> list[tuple[int, str, list[str]]]:
    out = []
    for i, line in enumerate(lines):
        code, comment = split_code_and_comment(line)
        for _, close, spans in calls_of(line):
            if not spans:
                continue
            for which, name in ((len(spans) - 1, "last"), (0, "first")):
                if which == 0 and len(spans) == 1 and name == "first":
                    continue
                s, e = spans[which]
                # Remove the argument together with its comma
                if len(spans) == 1:
                    cut = (s, e)
                elif which == 0:
                    cut = (s, spans[1][0])
                else:
                    cut = (spans[which - 1][1], e)
                new = code[:cut[0]] + code[cut[1]:] + comment
                out.append((i, f"remove the {name} argument `{code[s:e]}`", lines[:i] + [new] + lines[i + 1:]))
    return out


def swap_arguments(lines: list[str]) -> list[tuple[int, str, list[str]]]:
    out = []
    for i, line in enumerate(lines):
        code, comment = split_code_and_comment(line)
        for _, _, spans in calls_of(line):
            for k in range(len(spans) - 1):
                (s1, e1), (s2, e2) = spans[k], spans[k + 1]
                a, b = code[s1:e1], code[s2:e2]
                if a == b:
                    continue
                new = code[:s1] + b + code[e1:s2] + a + code[e2:] + comment
                out.append((i, f"swap the arguments `{a}` and `{b}`", lines[:i] + [new] + lines[i + 1:]))
    return out


def declared_names(lines: list[str]) -> set[str]:
    names = set()
    for line in lines:
        m = match_declaration(line)
        if m:
            names.add(m.group("name"))
    return names


def rename_symbol(lines: list[str]) -> list[tuple[int, str, list[str]]]:
    names = declared_names(lines)
    out = []
    for i, line in enumerate(lines):
        code, comment = split_code_and_comment(line)
        if not is_code_line(code):
            continue
        declaration = match_declaration(line)
        for m in IDENT.finditer(code):
            if declaration and m.start() == declaration.start("name"):
                continue
            if m.group() in names and not in_literal(code, m.start()) and code[max(0, m.start() - 1):m.start()] != ".":
                new = code[:m.start()] + m.group() + "Renamed" + code[m.end():] + comment
                out.append((i, f"rename the use of `{m.group()}`", lines[:i] + [new] + lines[i + 1:]))
    return out


def change_type(lines: list[str]) -> list[tuple[int, str, list[str]]]:
    out = []
    for i, line in enumerate(lines):
        m = match_declaration(line)
        if not m:
            continue
        for other in PRIMITIVE_TYPES:
            if other == m.group("type"):
                continue
            new = line[:m.start("type")] + other + line[m.end("type"):]
            out.append((i, f"change the type `{m.group('type')}` of `{m.group('name')}` to `{other}`", lines[:i] + [new] + lines[i + 1:]))
    return out


def add_const(lines: list[str]) -> list[tuple[int, str, list[str]]]:
    out = []
    for i, line in enumerate(lines):
        m = match_declaration(line)
        if m and not m.group("const"):
            new = line[:m.start("type")] + "const " + line[m.start("type"):]
            out.append((i, f"declare `{m.group('name')}` const", lines[:i] + [new] + lines[i + 1:]))
    return out


def duplicate_declaration(lines: list[str]) -> list[tuple[int, str, list[str]]]:
    out = []
    for i, line in enumerate(lines):
        m = match_declaration(line)
        if m:
            out.append((i, f"declare `{m.group('name')}` twice", lines[:i + 1] + [line] + lines[i + 1:]))
    return out


OPERATORS = {
    "remove-statement": remove_statement,
    "remove-argument": remove_argument,
    "rename-symbol": rename_symbol,
    "change-type": change_type,
    "add-const": add_const,
    "swap-arguments": swap_arguments,
    "duplicate-declaration": duplicate_declaration,
}


def mutate(case: str, text: str, mutations: list[str], per_case: int, seed: int) -> list[Mutant]:
    """Choose per_case mutants of the source, round robin over the mutations, deterministic for the case name and the seed"""
    lines = text.split("\n")
    rng = random.Random(f"{seed}:{case}")
    pools = {}
    for name in mutations:
        candidates = OPERATORS[name](lines)
        rng.shuffle(candidates)
        pools[name] = candidates
    chosen = []
    while len(chosen) < per_case and any(pools.values()):
        for name in mutations:
            if pools[name] and len(chosen) < per_case:
                line, description, new_lines = pools[name].pop()
                chosen.append(Mutant(case, name, line + 1, description, "\n".join(new_lines)))
    return chosen


# -------------------------------------------------------------------------------------------------------------- running

def classify(legacy: tuple[int, str], nxt: tuple[int, str]) -> tuple[str, list[str]]:
    """Compare the exit code and the output of the two compilers for one mutant"""
    (lcode, lout), (ncode, nout) = legacy, nxt
    if CRASH_MARKERS.search(lout) or lcode < 0:
        return "crash", [f"legacy (exit {lcode}):", *lout.strip().split("\n")[:2]]
    if NOT_IMPLEMENTED in nout:
        return ("unfinished", []) if lcode == 0 else ("missed", [f"legacy (exit {lcode}):", *lout.strip().split("\n")[:6]])
    if lcode == 0 and ncode == 0:
        return "accepted", []
    if lcode == 0:
        return "spurious", [f"next (exit {ncode}):", *nout.strip().split("\n")[:6]]
    if ncode == 0:
        return "missed", [f"legacy (exit {lcode}):", *lout.strip().split("\n")[:6]]
    if (lcode, lout) == (ncode, nout):
        return "match", []
    return "mismatch", [f"exit code: legacy {lcode}, next {ncode}", *ir_normalize.first_diff_lines(lout, nout)]


def run_compiler(cmd: list[str], cwd: Path) -> tuple[str, int]:
    """Run a compiler. A process that ended by a signal has the negative exit code of subprocess (-11 for SIGSEGV), which no ordinary exit code equals"""
    try:
        proc = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=dc.COMPILE_TIMEOUT)
    except subprocess.TimeoutExpired as e:
        raise RuntimeError(f"{cmd[0]} timed out after {dc.COMPILE_TIMEOUT}s") from e
    return proc.stdout.decode("utf-8", errors="surrogateescape").replace("\r\n", "\n"), proc.returncode


def compile_mutant(compiler: Path, case: dc.Case, source: Path, work: Path, side: str) -> tuple[int, str]:
    out_dir = work / side
    out_dir.mkdir(parents=True)
    args = ["build", "--test-mode", *case.args, "--output-container", "obj", "--output", str(out_dir / "object.o"), str(source)]
    output, code = run_compiler([str(compiler), *args], case.cwd or out_dir)
    return code, dc.ANSI_ESCAPE.sub("", output).replace(str(out_dir), "<out>").replace(str(work), "<case>")


def run_mutant(legacy: Path, nxt: Path, case: dc.Case, mutant: Mutant, work_dir: Path, index: int) -> MutantResult:
    result = MutantResult(mutant)
    work = work_dir / f"{index:05d}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    try:
        # The mutant lives next to a copy of the files of the case, so that its relative imports work
        case_dir = work / "case"
        shutil.copytree(case.source.parent, case_dir)
        source = case_dir / case.source.name
        source.write_text(mutant.text, encoding="utf-8", newline="")
        legacy_run, next_run = (compile_mutant(c, case, source, work, side) for side, c in (("legacy", legacy), ("next", nxt)))
        result.verdict, result.lines = classify(legacy_run, next_run)
    except Exception as e:  # noqa: BLE001 - a harness failure on one mutant must not stop the run
        result.error = f"{type(e).__name__}: {e}"
    return result


def select_cases(scopes: list[str], name_filter: str) -> list[dc.Case]:
    """The passing programs: the cases of the suites without an expected error output"""
    cases = []
    for case in dc.collect_cases(scopes, name_filter):
        if case.scope == "tests" and not (case.source.parent / "exception.out").exists():
            cases.append(case)
    return cases


def report(results: list[MutantResult], max_details: int) -> int:
    counts = Counter(r.verdict or "error" for r in results)
    print("Mutants:", ", ".join(f"{v} {n}" for v, n in sorted(counts.items())))
    by_mutation: dict[str, Counter] = {}
    for r in results:
        by_mutation.setdefault(r.mutant.mutation, Counter())[r.verdict or "error"] += 1
    for name, c in sorted(by_mutation.items()):
        print(f"  {name:24} " + ", ".join(f"{v} {n}" for v, n in sorted(c.items())))
    differences = [r for r in results if r.verdict in ("mismatch", "missed", "spurious")]
    for r in differences[:max_details]:
        m = r.mutant
        print(f"\n[{r.verdict}] {m.case} line {m.line} ({m.mutation}): {m.description}")
        for line in r.lines:
            print("    " + line)
    if len(differences) > max_details:
        print(f"\n... and {len(differences) - max_details} more (see --json)")
    errors = [r for r in results if r.error]
    for r in errors:
        print(f"\n[harness error] {r.mutant.case} line {r.mutant.line}: {r.error}")
    return len(differences) + len(errors)


def to_json(results: list[MutantResult]) -> list[dict]:
    return [{"case": r.mutant.case, "mutation": r.mutant.mutation, "line": r.mutant.line, "description": r.mutant.description,
             "verdict": r.verdict, "lines": r.lines, "error": r.error} for r in results]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--legacy", type=Path, required=True, help="The legacy compiler (the oracle)")
    p.add_argument("--next", type=Path, required=True, help="The compiler re-implementation")
    p.add_argument("--scope", default="tests", help="Comma separated: tests or a suite name. The programs without an exception.out are mutated")
    p.add_argument("--filter", default="*", help="GoogleTest-style filter on the case names")
    p.add_argument("--mutations", default=",".join(MUTATIONS), help=f"Comma separated, default: all ({', '.join(MUTATIONS)})")
    p.add_argument("--per-case", type=int, default=4, help="Mutants per case (default: 4)")
    p.add_argument("--max-mutants", type=int, default=0, help="Stop after this many mutants (default: no limit)")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--list", action="store_true", help="List the mutants and exit")
    p.add_argument("-j", "--jobs", type=int, default=os.cpu_count() or 1)
    p.add_argument("--work-dir", type=Path, default=None, help="Default: a temp dir, removed afterwards")
    p.add_argument("--json", type=Path, default=None, help="Write all results to this file")
    p.add_argument("--max-details", type=int, default=30, help="Max. number of differences to detail in the report")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    # Like the test runner: the compilers find the std of this checkout
    os.environ["SPICE_STD_DIR"] = str(ROOT_DIR / "std")
    mutations = [m for m in args.mutations.split(",") if m]
    unknown = [m for m in mutations if m not in OPERATORS]
    if unknown:
        sys.exit(f"Unknown mutations: {unknown}")
    cases = select_cases([s for s in args.scope.split(",") if s], args.filter)
    jobs: list[tuple[dc.Case, Mutant]] = []
    for case in cases:
        text = case.source.read_text(encoding="utf-8", errors="surrogateescape")
        jobs += [(case, m) for m in mutate(case.name, text, mutations, args.per_case, args.seed)]
    if args.max_mutants:
        jobs = jobs[:args.max_mutants]
    if args.list:
        for _, m in jobs:
            print(f"{m.case}:{m.line} {m.mutation}: {m.description}")
        return 0
    if not jobs:
        sys.exit("No mutants")
    for compiler in (args.legacy, args.next):
        if not compiler.exists():
            sys.exit(f"Compiler not found: {compiler}")
    legacy, nxt = args.legacy.resolve(), args.next.resolve()
    work_dir = (args.work_dir or Path(tempfile.mkdtemp(prefix="mutate-corpus-"))).resolve()
    work_dir.mkdir(parents=True, exist_ok=True)
    print(f"Running {len(jobs)} mutants of {len(cases)} cases, work dir: {work_dir}\n", flush=True)
    try:
        with ThreadPoolExecutor(args.jobs) as pool:
            results = list(pool.map(lambda it: run_mutant(legacy, nxt, it[1][0], it[1][1], work_dir, it[0]), enumerate(jobs)))
    finally:
        if args.work_dir is None:
            shutil.rmtree(work_dir, ignore_errors=True)
    if args.json:
        args.json.write_text(json.dumps(to_json(results), indent=1), encoding="utf-8")
    return 1 if report(results, args.max_details) else 0


if __name__ == "__main__":
    sys.exit(main())

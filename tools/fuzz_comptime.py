#!/usr/bin/env python3
"""Differential fuzzer for the compile-time evaluation of the Spice compiler.

The fuzzer generates functions that compute random expressions over the integer, floating point and bool operators. Every function is
evaluated twice with the same arguments: at compile time for the initializer of a ``const`` global, and at runtime by a call. The program
prints both results, and they have to be the same. The findings are:

- ``mismatch``: the two results differ,
- ``rejected``: the compiler does not accept the program. The expressions are well-typed and have no undefined behavior by construction,
- ``crash`` and ``hang``: the compiler or the program crashes or does not end.

Many functions share a program. A program with a finding is split until the function that causes it is alone. Then the expression is reduced as
long as it shows the same kind of finding, and the program is saved to the output directory (default ``build/fuzz-comptime``). Only the first
20 findings are reduced and saved. A finding that needs several functions in one program is saved as it is.

All runs are reproducible: program ``i`` of a run only depends on ``--seed`` and ``i``.

The exit code is 1 if there are findings, otherwise 0.

Usage:
    python tools/fuzz_comptime.py --compiler build/spice [--count N] [--jobs N] [--seed N] [--opt-level O0|O1|O2|O3|Os|Oz] [--out DIR]
"""

from __future__ import annotations

import argparse
import os
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

ROOT_DIR = Path(__file__).resolve().parent.parent
EXE_SUFFIX = ".exe" if os.name == "nt" else ""
MAX_REDUCTIONS = 200  # Programs that are tried to reduce one finding
MAX_SAVED = 20  # A bug of a common operator is found by many functions

INT, UINT, SHORT, USHORT, LONG, ULONG = "int", "unsigned int", "short", "unsigned short", "long", "unsigned long"
BYTE, CHAR, BOOL, DOUBLE = "byte", "char", "bool", "double"
BITS = {INT: 32, UINT: 32, SHORT: 16, USHORT: 16, LONG: 64, ULONG: 64, BYTE: 8, CHAR: 8}
SUFFIX = {INT: "", UINT: "u", SHORT: "s", USHORT: "us", LONG: "l", ULONG: "ul"}
INTEGERS = tuple(SUFFIX)  # The types that most operators take
TYPES = (*INTEGERS, BYTE, CHAR, BOOL, DOUBLE)
PRINTF = {INT: "%d", UINT: "%u", LONG: "%lld", ULONG: "%llu", DOUBLE: "%.17g"}

# The types that can be cast to a type, see the operator CAST in src/sema/model/ops.def. A double is converted by a helper function
CAST_SOURCES = {
    **{t: (*INTEGERS, BYTE, CHAR, BOOL) for t in (INT, UINT)},
    **{t: (*INTEGERS, BOOL) for t in (SHORT, USHORT, LONG, ULONG)},
    BYTE: (INT, UINT, CHAR, BOOL),
    CHAR: (*INTEGERS, BYTE),
    BOOL: (BOOL,),
    DOUBLE: (*INTEGERS, DOUBLE),
}

# A conversion of a double that does not fit into the integer is undefined behavior, so the range is checked before
DOUBLE_RANGE = {INT: ("-2.0e9", "2.0e9"), UINT: ("0.0", "4.0e9"), SHORT: ("-32000.0", "32000.0"), USHORT: ("0.0", "65000.0"),
                LONG: ("-9.0e18", "9.0e18"), ULONG: ("0.0", "1.8e19")}


def helper_name(target: str) -> str:
    return "to" + target.title().replace(" ", "")


HELPERS = "\n".join(
    f"f<{t}> {helper_name(t)}(double value) {{\n    return value >= {low} && value <= {high} ? cast<{t}>(value) : cast<{t}>(7);\n}}\n"
    for t, (low, high) in DOUBLE_RANGE.items())


@dataclass(frozen=True)
class Expr:
    """An expression: the text with a ``{}`` for each operand"""

    type: str
    template: str
    operands: tuple["Expr", ...] = ()

    def __str__(self) -> str:
        return self.template.format(*self.operands)

    def size(self) -> int:
        return 1 + sum(operand.size() for operand in self.operands)


@dataclass(frozen=True)
class Case:
    """A function: `T value = init; value <op>= operand; ...; return value;`"""

    type: str
    init: Expr
    updates: tuple[tuple[str, Expr], ...]  # The operator and its right side
    params: tuple[str, ...]  # The types
    args: tuple[Expr, ...]

    def render(self, index: int) -> str:
        params = ", ".join(f"{t} a{i}" for i, t in enumerate(self.params))
        args = ", ".join(str(arg) for arg in self.args)
        updates = "".join(f"    value {op} {operand};\n" for op, operand in self.updates)
        return (f"f<{self.type}> case{index}({params}) {{\n    {self.type} value = {self.init};\n{updates}    return value;\n}}\n"
                f"const {self.type} CASE_{index} = case{index}({args});\n")

    def render_print(self, index: int) -> str:
        args = ", ".join(str(arg) for arg in self.args)
        values = [f"CASE_{index}", f"case{index}({args})"]
        value_type = self.type
        if value_type not in PRINTF:
            values = [f"cast<int>({value})" for value in values]
            value_type = INT
        return f'    printf("{index} {PRINTF[value_type]} {PRINTF[value_type]}\\n", {", ".join(values)});\n'

    def size(self) -> int:
        return self.init.size() + sum(1 + operand.size() for _, operand in self.updates) + sum(arg.size() for arg in self.args)


def render_program(cases: list[Case]) -> str:
    functions = "\n".join(case.render(i) for i, case in enumerate(cases))
    prints = "".join(case.render_print(i) for i, case in enumerate(cases))
    return f"{HELPERS}\n{functions}\nf<int> main() {{\n{prints}}}\n"


# ---------------------------------------------------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------------------------------------------------


def is_signed(value_type: str) -> bool:
    return value_type in (INT, SHORT, LONG)


def make_integer(value_type: str, value: int) -> Expr:
    if value_type in (BYTE, CHAR):
        return Expr(value_type, f"cast<{value_type}>({value})")
    suffix = SUFFIX[value_type]
    if value >= 0:
        return Expr(value_type, f"{value}{suffix}")
    if value == -(1 << (BITS[value_type] - 1)):  # The positive value does not fit into the type
        text = f"(-{-(value + 1)}{suffix} - 1{suffix})"
        return Expr(value_type, f"cast<{value_type}>({text})")
    return Expr(value_type, f"(-{-value}{suffix})")


def make_literal(rng: random.Random, value_type: str) -> Expr:
    if value_type == BOOL:
        return Expr(BOOL, rng.choice(("true", "false")))
    if value_type == DOUBLE:
        value = rng.choice((0.0, 1.0, 0.1, 0.5, 3.0, 1.0e300, 1.0e-300, 4294967296.0, 9007199254740993.0, rng.uniform(0, 100), rng.uniform(0, 1e12)))
        text = repr(value)
        mantissa, exponent, power = text.partition("e")
        text = (mantissa if "." in mantissa else mantissa + ".0") + exponent + power.replace("+", "")
        return Expr(DOUBLE, f"(-{text})" if rng.random() < 0.4 else text)
    bits = BITS[value_type]
    low, high = (-(1 << (bits - 1)), (1 << (bits - 1)) - 1) if is_signed(value_type) else (0, (1 << bits) - 1)
    if value_type == CHAR:
        high = 127
    return make_integer(value_type, rng.choice((low, high, 0, 1, low + 1, high - 1, rng.randint(low, high), rng.randint(max(low, -9), 9))))


class Generator:
    """Random expressions. A prefix operator needs parentheses, because no cast can follow it and a minus would be a part of a literal"""

    def __init__(self, rng: random.Random, params: tuple[str, ...]):
        self.rng = rng
        self.params = params

    def leaf(self, value_type: str) -> Expr:
        names = [f"a{i}" for i, t in enumerate(self.params) if t == value_type]
        if names and self.rng.random() < 0.75:
            return Expr(value_type, self.rng.choice(names))
        return make_literal(self.rng, value_type)

    def shift_amount(self, shifted: str, depth: int) -> Expr:
        """An amount that is smaller than the width of the shifted type"""
        value_type = self.rng.choice(INTEGERS)
        return Expr(value_type, f"({{}} & {BITS[shifted] - 1}{SUFFIX[value_type]})", (self.expr(value_type, depth),))

    def divisor(self, value_type: str, depth: int) -> Expr:
        """A divisor that is neither 0 nor -1. The quotient of the smallest value and -1 does not fit into the type"""
        suffix = SUFFIX[value_type]
        text = f"(({{}} & 1022{suffix}) | 1{suffix})"
        if is_signed(value_type) and self.rng.random() < 0.4:
            text = f"(-3{suffix} - {text})"
        return Expr(value_type, text, (self.expr(value_type, depth),))

    def expr(self, value_type: str, depth: int) -> Expr:
        rng = self.rng
        if depth <= 0 or rng.random() < 0.1:
            return self.leaf(value_type)
        depth -= 1
        choice = rng.random()
        if choice < 0.08:
            return Expr(value_type, "({} ? {} : {})", (self.expr(BOOL, depth), self.expr(value_type, depth), self.expr(value_type, depth)))
        if value_type == BOOL:
            return self.bool_expr(depth)
        if choice < 0.3 or value_type == CHAR:
            if value_type in DOUBLE_RANGE and rng.random() < 0.25:
                return Expr(value_type, f"{helper_name(value_type)}({{}})", (self.expr(DOUBLE, depth),))
            return Expr(value_type, f"cast<{value_type}>({{}})", (self.expr(rng.choice(CAST_SOURCES[value_type]), depth),))
        if value_type == DOUBLE:
            return self.double_expr(depth)
        if value_type == BYTE:
            op = rng.choice(("|", "^", "&", "+", "-", "*", "<<", ">>", "~"))
            if op == "~":
                return Expr(BYTE, "(~({}))", (self.expr(BYTE, depth),))
            right = self.shift_amount(BYTE, depth) if op in ("<<", ">>") else self.expr(BYTE, depth)
            return Expr(BYTE, f"cast<byte>({{}} {op} {{}})", (self.expr(BYTE, depth), right))
        return self.integer_expr(value_type, depth)

    def integer_expr(self, value_type: str, depth: int) -> Expr:
        rng = self.rng
        op = rng.choice(("+", "-", "*", "/", "%", "<<", ">>", "|", "^", "&", "neg", "~"))
        if op in ("neg", "~"):
            return Expr(value_type, f"cast<{value_type}>({'-' if op == 'neg' else '~'}({{}}))", (self.expr(value_type, depth),))
        left = value_type
        right = value_type
        if op in ("+", "-", "*", "/", "%") and rng.random() < 0.5:
            left, right = rng.choice(INTEGERS), rng.choice(INTEGERS)
        elif op in ("<<", ">>"):
            left = rng.choice(INTEGERS)
        if op in ("<<", ">>"):
            second = self.shift_amount(left, depth)
        elif op in ("/", "%"):
            second = self.divisor(right, depth)
        else:
            second = self.expr(right, depth)
        # The cast fixes the type of the result, whatever the operands are
        return Expr(value_type, f"cast<{value_type}>({{}} {op} {{}})", (self.expr(left, depth), second))

    def double_expr(self, depth: int) -> Expr:
        rng = self.rng
        if rng.random() < 0.1:
            return Expr(DOUBLE, "(-({}))", (self.expr(DOUBLE, depth),))
        types = [DOUBLE, rng.choice((DOUBLE, *INTEGERS))]
        rng.shuffle(types)
        # A division of doubles by zero is defined
        return Expr(DOUBLE, f"({{}} {rng.choice('+-*/')} {{}})", (self.expr(types[0], depth), self.expr(types[1], depth)))

    def bool_expr(self, depth: int) -> Expr:
        rng = self.rng
        op = rng.choice(("==", "!=", "<", ">", "<=", ">=", "<", ">=", "&&", "||", "!", "&", "|", "^"))
        if op == "!":
            return Expr(BOOL, "(!({}))", (self.expr(BOOL, depth),))
        if op in ("&&", "||", "&", "|", "^"):
            left = right = BOOL
        else:
            left, right = rng.choice((DOUBLE, *INTEGERS)), rng.choice((DOUBLE, *INTEGERS))
            if rng.random() < 0.2:
                left = right = rng.choice((BYTE, CHAR))
        return Expr(BOOL, f"({{}} {op} {{}})", (self.expr(left, depth), self.expr(right, depth)))

    def update(self, value_type: str, depth: int) -> tuple[str, Expr]:
        """A compound assignment to a variable of an integer type"""
        op = self.rng.choice(("+=", "-=", "*=", "/=", "%=", "<<=", ">>=", "|=", "^=", "&="))
        if op in ("<<=", ">>="):
            return op, self.shift_amount(value_type, depth)
        right = self.rng.choice(INTEGERS)
        if op in ("/=", "%="):
            # The right side is converted to the type of the variable, which must not make a 0 or a -1 of it
            text = f"(({{}} & 1022{SUFFIX[right]}) | 1{SUFFIX[right]})"
            return op, Expr(right, text, (self.expr(right, depth),))
        return op, self.expr(right, depth)


def make_case(rng: random.Random) -> Case:
    params = tuple(rng.choice(TYPES) for _ in range(rng.randint(1, 4)))
    generator = Generator(rng, params)
    value_type = rng.choice(TYPES)
    init = generator.expr(value_type, rng.randint(1, 5))
    updates = tuple(generator.update(value_type, 2) for _ in range(rng.randint(0, 3))) if value_type in INTEGERS else ()
    return Case(value_type, init, updates, params, tuple(make_literal(rng, t) for t in params))


# ---------------------------------------------------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Outcome:
    kind: str  # Empty if there is no finding
    detail: str = ""


def normalize_value(value: str) -> str:
    """The sign and the payload of a NaN are not specified"""
    return "nan" if "nan" in value.lower() else value


def compare_output(output: str, count: int) -> Outcome:
    lines = output.splitlines()
    if len(lines) != count:
        return Outcome("crash", f"the program printed {len(lines)} of {count} results")
    for line in lines:
        fields = line.split()
        if len(fields) != 3:
            return Outcome("crash", f"the program printed the malformed line '{line}'")
        index, comptime, runtime = fields
        if normalize_value(comptime) != normalize_value(runtime):
            return Outcome("mismatch", f"case {index}: {comptime} at compile time, {runtime} at runtime")
    return Outcome("")


class Runner:
    def __init__(self, compiler: Path, opt_level: str, timeout: float):
        self.compiler = compiler.resolve()
        self.opt_level = opt_level
        self.timeout = timeout

    def run(self, cases: list[Case]) -> Outcome:
        with tempfile.TemporaryDirectory(prefix="spice-fuzz-comptime-") as directory:
            source = Path(directory) / "source.spice"
            program = Path(directory) / f"program{EXE_SUFFIX}"
            source.write_text(render_program(cases), encoding="utf-8")
            try:
                build = self.execute([str(self.compiler), "build", f"-{self.opt_level}", "-o", str(program), str(source)], directory)
                if build.returncode not in (0, 1):
                    return Outcome("crash", f"the compiler exited with {build.returncode}\n{build.stderr[-2000:]}")
                if build.returncode == 1 or not program.exists():
                    errors = build.stdout + build.stderr
                    return Outcome("rejected", errors[max(errors.find("[Error"), 0):][:2000])
                result = self.execute([str(program)], directory)
            except subprocess.TimeoutExpired as error:
                return Outcome("hang", str(error))
            if result.returncode != 0:
                return Outcome("crash", f"the program exited with {result.returncode}\n{result.stderr[-2000:]}")
            return compare_output(result.stdout, len(cases))

    def execute(self, command: list[str], directory: str) -> subprocess.CompletedProcess:
        return subprocess.run(command, cwd=directory, capture_output=True, text=True, errors="replace", timeout=self.timeout, check=False)


def find_cases(runner: Runner, cases: list[Case], outcome: Outcome) -> Iterator[tuple[list[Case], Outcome]]:
    """Split the program until each case with a finding is alone. The cases stay together if no half of them shows a finding"""
    if len(cases) == 1:
        yield cases, outcome
        return
    middle = len(cases) // 2
    found = False
    for half in (cases[:middle], cases[middle:]):
        half_outcome = runner.run(half)
        if half_outcome.kind:
            found = True
            yield from find_cases(runner, half, half_outcome)
    if not found:
        yield cases, outcome


# ---------------------------------------------------------------------------------------------------------------------
# Reduction
# ---------------------------------------------------------------------------------------------------------------------


def make_simplest(value_type: str) -> list[Expr]:
    if value_type == BOOL:
        return [Expr(BOOL, "false"), Expr(BOOL, "true")]
    if value_type == DOUBLE:
        return [Expr(DOUBLE, "0.0"), Expr(DOUBLE, "1.0")]
    return [make_integer(value_type, 0), make_integer(value_type, 1)]


def is_guard(expr: Expr) -> bool:
    """A divisor or a shift amount, whose value is limited by a mask"""
    return "& " in expr.template and len(expr.operands) == 1


def reduce_expr(expr: Expr) -> Iterator[Expr]:
    """Smaller expressions of the same type. An operand of a guard (a divisor, a shift amount) only gets smaller inside of the guard"""
    if expr.operands and not is_guard(expr):
        yield from (operand for operand in expr.operands if operand.type == expr.type)
        yield from make_simplest(expr.type)
    for i, operand in enumerate(expr.operands):
        for smaller in reduce_expr(operand):
            yield Expr(expr.type, expr.template, (*expr.operands[:i], smaller, *expr.operands[i + 1:]))


def reduce_case(case: Case) -> Iterator[Case]:
    for i in range(len(case.updates)):
        yield Case(case.type, case.init, case.updates[:i] + case.updates[i + 1:], case.params, case.args)
    for init in reduce_expr(case.init):
        yield Case(case.type, init, case.updates, case.params, case.args)
    for i, (op, operand) in enumerate(case.updates):
        for smaller in reduce_expr(operand):
            yield Case(case.type, case.init, (*case.updates[:i], (op, smaller), *case.updates[i + 1:]), case.params, case.args)


def reduce_finding(runner: Runner, case: Case, outcome: Outcome) -> tuple[Case, Outcome]:
    runs = 0
    progress = True
    while progress:
        progress = False
        for smaller in reduce_case(case):
            if smaller.size() >= case.size():
                continue
            if runs >= MAX_REDUCTIONS:
                return case, outcome
            runs += 1
            smaller_outcome = runner.run([smaller])
            if smaller_outcome.kind == outcome.kind:
                case, outcome, progress = smaller, smaller_outcome, True
                break
    return case, outcome


# ---------------------------------------------------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------------------------------------------------


def save_finding(out_dir: Path, name: str, cases: list[Case], outcome: Outcome) -> Path:
    directory = out_dir / name
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "source.spice").write_text(render_program(cases), encoding="utf-8")
    (directory / "info.txt").write_text(f"{outcome.kind}: {outcome.detail}\n", encoding="utf-8")
    return directory


def fuzz(args: argparse.Namespace) -> int:
    runner = Runner(args.compiler, args.opt_level, args.timeout)
    sizes = [min(args.batch, args.count - start) for start in range(0, args.count, args.batch)]

    def run_program(index: int) -> list[tuple[list[Case], Outcome]]:
        rng = random.Random(f"{args.seed}:{index}")
        cases = [make_case(rng) for _ in range(sizes[index])]
        outcome = runner.run(cases)
        return list(find_cases(runner, cases, outcome)) if outcome.kind else []

    def reduce(finding: tuple[int, list[Case], Outcome]) -> tuple[list[Case], Outcome]:
        _, cases, outcome = finding
        if len(cases) > 1:
            return cases, outcome
        case, outcome = reduce_finding(runner, cases[0], outcome)
        return [case], outcome

    with ThreadPoolExecutor(args.jobs) as pool:
        findings = [(index, *finding) for index, found in enumerate(pool.map(run_program, range(len(sizes)))) for finding in found]
        saved = findings[:MAX_SAVED]
        reduced = list(pool.map(reduce, saved))
    for number, ((index, _, _), (cases, outcome)) in enumerate(zip(saved, reduced)):
        directory = save_finding(args.out, f"{outcome.kind}-{args.seed}-{index}-{number}", cases, outcome)
        text = cases[0].render(0) if len(cases) == 1 else f"only {len(cases)} functions together show it\n"
        print(f"{outcome.kind}: {outcome.detail.strip()}\n{text}  saved to {directory}\n")
    print(f"{args.count} functions in {len(sizes)} programs, {len(findings)} findings")
    return 1 if findings else 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare the compile-time evaluation of random expressions with the runtime")
    parser.add_argument("--compiler", type=Path, default=ROOT_DIR / "build" / f"spice{EXE_SUFFIX}", help="Built compiler (default: build/spice)")
    parser.add_argument("--count", type=int, default=5000, help="Number of functions (default: 5000)")
    parser.add_argument("--batch", type=int, default=50, help="Functions per program (default: 50)")
    parser.add_argument("--jobs", "-j", type=int, default=os.cpu_count() or 1, help="Parallel programs (default: CPU count)")
    parser.add_argument("--seed", type=int, default=0, help="Seed of the random number generator (default: 0)")
    parser.add_argument("--opt-level", choices=("O0", "O1", "O2", "O3", "Os", "Oz"), default="O0", help="Optimization level (default: O0)")
    parser.add_argument("--timeout", type=float, default=60, help="Seconds until a run counts as a hang (default: 60)")
    parser.add_argument("--out", type=Path, default=ROOT_DIR / "build" / "fuzz-comptime", help="Directory for the findings")
    args = parser.parse_args(argv)
    if args.count < 1 or args.batch < 1 or args.jobs < 1:
        parser.error("--count, --batch and --jobs have to be at least 1")
    if not args.compiler.is_file():
        parser.error(f"The compiler '{args.compiler}' does not exist. Build it with 'python build.py'")
    return args


if __name__ == "__main__":
    sys.exit(fuzz(parse_args(sys.argv[1:])))

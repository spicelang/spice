#!/usr/bin/env python3
"""Unit tests of tools/fuzz_comptime.py. Run: python -m unittest tools/test_fuzz_comptime.py

The tests need no Spice compiler. A stub of the runner decides which functions have a finding
"""
import argparse
import contextlib
import io
import random
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(TOOLS_DIR))
import fuzz_comptime as fc  # noqa: E402


class StubRunner:
    """Reports a mismatch for each program that contains the text"""

    def __init__(self, text: str):
        self.text = text

    def run(self, cases):
        found = any(self.text in case.render(0) for case in cases)
        return fc.Outcome("mismatch", "stub") if found else fc.Outcome("")


def make_cases(count: int, seed: int = 0) -> list:
    rng = random.Random(seed)
    return [fc.make_case(rng) for _ in range(count)]


class GeneratorTest(unittest.TestCase):
    def test_is_reproducible(self):
        self.assertEqual(fc.render_program(make_cases(50)), fc.render_program(make_cases(50)))
        self.assertNotEqual(fc.render_program(make_cases(50)), fc.render_program(make_cases(50, seed=1)))

    def test_smallest_integers_are_no_literals(self):
        self.assertEqual(str(fc.make_integer(fc.INT, -(1 << 31))), "cast<int>((-2147483647 - 1))")
        self.assertEqual(str(fc.make_integer(fc.SHORT, -5)), "(-5s)")
        self.assertEqual(str(fc.make_integer(fc.ULONG, 5)), "5ul")

    def test_covers_all_types_and_operators(self):
        program = fc.render_program(make_cases(2000))
        for value_type in fc.TYPES:
            self.assertIn(f"f<{value_type}> case", program)
        for op in ("+", "-", "*", "/", "%", "<<", ">>", "&&", "||", "+=", "/=", "%=", "<<=", ">>=", "^="):
            self.assertIn(f" {op} ", program)


class CompareTest(unittest.TestCase):
    def test_equal_and_different_values(self):
        self.assertEqual(fc.compare_output("0 1 1\n1 -2 -2\n", 2).kind, "")
        self.assertEqual(fc.compare_output("0 1 1\n1 -2 2\n", 2).kind, "mismatch")
        self.assertEqual(fc.compare_output("0 -0 0\n", 1).kind, "mismatch")

    def test_sign_of_nan_is_ignored(self):
        self.assertEqual(fc.compare_output("0 -nan nan\n", 1).kind, "")

    def test_missing_lines(self):
        self.assertEqual(fc.compare_output("0 1 1\n", 2).kind, "crash")

    def test_malformed_line(self):
        self.assertEqual(fc.compare_output("0 1\n", 1).kind, "crash")


class ReductionTest(unittest.TestCase):
    def test_finds_every_case(self):
        cases = make_cases(20)
        cases[3] = cases[17] = fc.Case(fc.INT, fc.Expr(fc.INT, "MARK"), (), (), ())
        runner = StubRunner("MARK")
        found = list(fc.find_cases(runner, cases, runner.run(cases)))
        self.assertEqual([found_cases for found_cases, _ in found], [[cases[3]], [cases[17]]])

    def test_keeps_cases_that_only_fail_together(self):
        cases = make_cases(20)
        runner = unittest.mock.Mock()
        runner.run.side_effect = lambda part: fc.Outcome("hang" if len(part) >= 10 else "")
        found = list(fc.find_cases(runner, cases, fc.Outcome("hang")))
        self.assertEqual([found_cases for found_cases, _ in found], [cases[:10], cases[10:]])

    def test_reduces_to_the_cause(self):
        mark = fc.Expr(fc.INT, "MARK")
        init = fc.Expr(fc.INT, "({} + {})", (fc.Expr(fc.INT, "({} * {})", (mark, fc.make_integer(fc.INT, 9))), fc.make_integer(fc.INT, 8)))
        case = fc.Case(fc.INT, init, (("+=", fc.make_integer(fc.INT, 3)),), (), ())
        reduced, outcome = fc.reduce_finding(StubRunner("MARK"), case, fc.Outcome("mismatch"))
        self.assertEqual((reduced.init, reduced.updates, outcome.kind), (mark, (), "mismatch"))

    def test_keeps_the_guard_of_a_divisor(self):
        divisor = fc.Generator(random.Random(0), ()).divisor(fc.UINT, 3)
        for smaller in fc.reduce_expr(divisor):
            self.assertIn("| 1u", str(smaller))


class FuzzTest(unittest.TestCase):
    def run_fuzz(self, runner) -> tuple:
        with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stdout(io.StringIO()) as output, \
                unittest.mock.patch.object(fc, "Runner", lambda *_: runner):
            args = argparse.Namespace(compiler=Path("spice"), opt_level="O0", timeout=1, count=30, batch=20, jobs=2, seed=0, out=Path(directory))
            code = fc.fuzz(args)
            return code, output.getvalue(), sorted(path.name for path in Path(directory).glob("*/*"))

    def test_no_findings(self):
        code, output, files = self.run_fuzz(StubRunner("NOT THERE"))
        self.assertEqual((code, files), (0, []))
        self.assertIn("30 functions in 2 programs, 0 findings", output)

    def test_saves_findings(self):
        code, output, files = self.run_fuzz(StubRunner("f<int> case0"))
        self.assertEqual(code, 1)
        self.assertEqual(set(files), {"info.txt", "source.spice"})
        self.assertIn("mismatch", output)

    def test_saves_a_finding_of_a_whole_program(self):
        runner = unittest.mock.Mock()
        runner.run.side_effect = lambda cases: fc.Outcome("crash" if len(cases) == 20 else "", "stub")
        code, output, files = self.run_fuzz(runner)
        self.assertEqual((code, files), (1, ["info.txt", "source.spice"]))
        self.assertIn("only 20 functions together", output)


if __name__ == "__main__":
    unittest.main()

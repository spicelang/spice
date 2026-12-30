#!/usr/bin/env python3
"""Unit tests of tools/fuzz_ownership.py. Run: python -m unittest tools/test_fuzz_ownership.py

The tests need no Spice compiler
"""
import sys
import unittest
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(TOOLS_DIR))
import fuzz_ownership as fo  # noqa: E402


class MatrixTest(unittest.TestCase):
    def test_every_case_renders(self):
        cases = fo.make_cases()
        self.assertEqual(len(cases), len({case.name for case in cases}))
        for case in cases:
            program = fo.render(case)
            self.assertNotIn("{e}", program, case.name)
            self.assertNotIn("{T}", program, case.name)
            self.assertNotIn("{new}", program, case.name)
            self.assertEqual(program.count('printf("BEGIN'), 1, case.name)

    def test_known_failures_are_cases(self):
        names = {case.name for case in fo.make_cases()}
        self.assertLessEqual(set(fo.known_failures()), names)

    def test_expected_operations(self):
        self.assertEqual(fo.expected_operations(fo.Case("local", "decl", "copy")), (1, 0))
        self.assertEqual(fo.expected_operations(fo.Case("valueCall", "decl", "copy")), (0, 0))
        self.assertEqual(fo.expected_operations(fo.Case("move", "decl", "move")), (0, 1))
        self.assertEqual(fo.expected_operations(fo.Case("move", "decl", "copy")), (1, 0))
        self.assertEqual(fo.expected_operations(fo.Case("refParam", "declDyn", "copy")), (0, 0))
        self.assertEqual(fo.expected_operations(fo.Case("local", "declDyn", "copy")), (1, 0))
        self.assertEqual(fo.expected_operations(fo.Case("local", "returnValue", "copy")), (0, 0))
        # Every element of an array counts
        self.assertEqual(fo.expected_operations(fo.Case("local", "decl", "array")), (2, 0))
        self.assertEqual(fo.expected_operations(fo.Case("move", "decl", "arrayHolder")), (0, 2))
        self.assertIsNone(fo.expected_operations(fo.Case("local", "decl", "plain")))


class CheckOutputTest(unittest.TestCase):
    CASE = fo.Case("local", "decl", "copy")

    def test_balanced_and_copied(self):
        self.assertEqual(fo.check_output(self.CASE, "C\nBEGIN\nK\nEND\nD\nD\n"), ("", ""))

    def test_missing_destructor(self):
        self.assertEqual(fo.check_output(self.CASE, "C\nBEGIN\nK\nEND\nD\n")[0], "unbalanced")

    def test_bit_copy(self):
        self.assertEqual(fo.check_output(self.CASE, "C\nBEGIN\nEND\nD\n")[0], "operations")

    def test_array_elements_are_destructed(self):
        for case in (fo.Case("arrayItem", "decl", "copy"), fo.Case("local", "arrayAssign", "copy")):
            self.assertEqual(fo.check_output(case, "C\nBEGIN\nK\nEND\nD\nD\n"), ("", ""))
            self.assertEqual(fo.check_output(case, "C\nBEGIN\nK\nEND\nD\n")[0], "unbalanced")
            self.assertEqual(fo.check_output(case, "C\nBEGIN\nK\nEND\nD\nD\nD\n")[0], "unbalanced")


class EvaluateTest(unittest.TestCase):
    def test_new_and_stale_failures(self):
        outcomes = {"new": "memory", "known": "leak", "fixed": "", "changed": "crash", "fine": ""}
        known = {"known": "leak", "fixed": "leak", "changed": "leak"}
        self.assertEqual(fo.evaluate(outcomes, known), (["new", "changed"], ["fixed", "changed"]))


if __name__ == "__main__":
    unittest.main()

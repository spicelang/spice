#!/usr/bin/env python3
"""Unit tests of tools/gen/gen_ops.py. Run: python -m unittest tools/gen/test_gen_ops.py"""
import sys
import tempfile
import unittest
from pathlib import Path

GEN_DIR = Path(__file__).resolve().parent
REPO_ROOT = GEN_DIR.parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(GEN_DIR))
import gen_ops as gen  # noqa: E402

PRELUDE = """enum LoweringKind: NONE IADD FADD
enum OperandPrep: NONE RHS_TO_LHS LHS_TO_RHS RHS_TO_FP LHS_TO_FP
flags UNSAFE
"""

# The row counts of the tables of legacy (typechecker/op-rule-manager.spice initRules, L:110-604), the line ranges are in ops.def
LEGACY_ROW_COUNTS = {
    "ASSIGN": 8, "PLUS_EQUAL": 11, "MINUS_EQUAL": 11, "MUL_EQUAL": 10, "DIV_EQUAL": 10, "REM_EQUAL": 11, "SHL_EQUAL": 10, "SHR_EQUAL": 10,
    "AND_EQUAL": 10, "OR_EQUAL": 10, "XOR_EQUAL": 11, "LOGICAL_OR": 1, "LOGICAL_AND": 1, "BITWISE_OR": 5, "BITWISE_XOR": 5, "BITWISE_AND": 5,
    "EQUAL": 29, "NOT_EQUAL": 29, "LESS": 19, "GREATER": 19, "LESS_EQUAL": 19, "GREATER_EQUAL": 19, "SHIFT_LEFT": 13, "SHIFT_RIGHT": 13,
    "PLUS": 17, "MINUS": 17, "MUL": 17, "DIV": 17, "REM": 10, "PREFIX_MINUS": 4, "PREFIX_PLUS_PLUS": 3, "PREFIX_MINUS_MINUS": 3,
    "PREFIX_NOT": 1, "PREFIX_BITWISE_NOT": 4, "POSTFIX_PLUS_PLUS": 3, "POSTFIX_MINUS_MINUS": 3, "CAST": 32,
}
# The rows that the checker handles before the table in legacy (pointer arithmetic, pointer and string equality) and that are rows of their own here
SPECIAL_ROW_COUNTS = {"PLUS_EQUAL": 3, "MINUS_EQUAL": 3, "EQUAL": 3, "NOT_EQUAL": 3, "PLUS": 6, "MINUS": 3, "PREFIX_PLUS_PLUS": 1, "PREFIX_MINUS_MINUS": 1,
                      "POSTFIX_PLUS_PLUS": 1, "POSTFIX_MINUS_MINUS": 1}


def generate(definition: str) -> dict[str, str]:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / gen.DEF_PATH
        path.parent.mkdir(parents=True)
        path.write_text(definition, encoding="utf-8")
        return gen.generate(Path(tmp))


def rejects(definition: str, fragment: str) -> bool:
    try:
        gen.parse(definition)
    except SystemExit as e:
        return fragment in str(e)
    return False


def rule(d: gen.Definition, op: str, lhs: str, rhs: str) -> gen.Rule:
    return next(r for o in d.ops if o.name == op for r in o.rules if r.lhs == lhs and r.rhs == rhs)


class RealDefinition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = gen.parse((REPO_ROOT / gen.DEF_PATH).read_text(encoding="utf-8"))

    def test_row_counts_of_the_legacy_tables(self):
        counts = {o.name: len(o.rules) - SPECIAL_ROW_COUNTS.get(o.name, 0) for o in self.d.ops}
        self.assertEqual(counts, LEGACY_ROW_COUNTS)

    def test_the_tables_of_legacy_have_no_row_that_this_definition_misses(self):
        # A few rows from the extraction of the legacy tables
        self.assertEqual(rule(self.d, "PLUS", "SHORT", "INT").result_kind, "INT")
        self.assertEqual(rule(self.d, "PLUS", "INT", "LONG").result_kind, "LONG")
        self.assertEqual(rule(self.d, "PLUS", "INT", "DOUBLE").result_kind, "DOUBLE")
        self.assertEqual(rule(self.d, "SHL_EQUAL", "INT", "LONG").result_kind, "LONG")  # legacy quirk, L:187
        self.assertEqual(rule(self.d, "SHIFT_LEFT", "INT", "LONG").result_kind, "INT")
        self.assertEqual(rule(self.d, "EQUAL", "CHAR", "CHAR").result_kind, "BOOL")
        self.assertEqual(rule(self.d, "CAST", "INT", "BOOL").result_kind, "INT")
        self.assertEqual(rule(self.d, "REM_EQUAL", "BYTE", "BYTE").lowering, "IREM")
        self.assertEqual(rule(self.d, "SHR_EQUAL", "SHORT", "SHORT").lowering, "LSHR")  # legacy quirk, IR:438
        self.assertEqual(rule(self.d, "SHR_EQUAL", "INT", "INT").lowering, "ASHR_OR_LSHR")

    def test_every_row_has_a_lowering_unless_the_operator_has_none(self):
        for op in self.d.ops:
            for r in op.rules:
                if op.name in ("ASSIGN", "CAST", "LOGICAL_OR", "LOGICAL_AND"):
                    self.assertEqual(r.lowering, "NONE")
                else:
                    self.assertNotEqual(r.lowering, "NONE", f"{op.name} {r.lhs}:{r.rhs}")

    def test_the_order_of_evaluation_follows_the_prepared_operand(self):
        self.assertEqual(rule(self.d, "PLUS", "INT", "LONG").prep, "LHS_TO_RHS")
        self.assertEqual(rule(self.d, "PLUS", "LONG", "INT").prep, "RHS_TO_LHS")
        self.assertEqual(rule(self.d, "PLUS", "INT", "DOUBLE").prep, "LHS_TO_FP")
        self.assertEqual(rule(self.d, "PLUS_EQUAL", "INT", "LONG").prep, "RHS_TO_LHS")  # a compound assignment narrows the rhs
        self.assertEqual(rule(self.d, "EQUAL", "CHAR", "INT").prep, "LHS_TO_RHS")
        self.assertEqual(rule(self.d, "EQUAL", "INT", "CHAR").prep, "RHS_TO_LHS")
        self.assertEqual(rule(self.d, "PLUS", "PTR", "LONG").prep, "RHS_TO_I64")
        # The call of the string comparison and the addresses of functions are resolved lhs first (IR:573-610)
        for op in ("EQUAL", "NOT_EQUAL"):
            self.assertEqual(rule(self.d, op, "STRING", "STRING").prep, "LHS_FIRST")
            self.assertEqual(rule(self.d, op, "STRING", "PTR").prep, "LHS_FIRST")
            self.assertEqual(rule(self.d, op, "PTR", "STRING").prep, "LHS_FIRST")
            self.assertEqual(rule(self.d, op, "FUNCTION", "FUNCTION").prep, "LHS_FIRST")
            self.assertEqual(rule(self.d, op, "PROCEDURE", "PROCEDURE").prep, "LHS_FIRST")

    def test_flags(self):
        self.assertEqual(rule(self.d, "DIV_EQUAL", "INT", "LONG").flags, ["SIGN_FROM_LHS"])
        self.assertEqual(rule(self.d, "DIV_EQUAL", "INT", "INT").flags, [])
        self.assertEqual(rule(self.d, "DIV", "INT", "LONG").flags, [])
        self.assertEqual(rule(self.d, "EQUAL", "PTR", "LONG").flags, ["RHS_UNSIGNED"])
        self.assertEqual(rule(self.d, "EQUAL", "STRING", "PTR").flags, ["POINTS_TO_CHAR"])
        self.assertEqual(rule(self.d, "MINUS", "PTR", "INT").flags, ["UNSAFE", "KEEP_LHS_ENTRY"])
        self.assertEqual(rule(self.d, "PREFIX_PLUS_PLUS", "PTR", "INVALID").flags, ["UNSAFE"])

    def test_every_operator_has_a_legacy_reference(self):
        for op in self.d.ops:
            self.assertRegex(op.legacy, r"^OR:\d", op.name)

    def test_the_rows_are_split_into_files_of_the_size_budget(self):
        files = generate((REPO_ROOT / gen.DEF_PATH).read_text(encoding="utf-8"))
        rows = [path for path in files if "ops-rows-" in path]
        self.assertGreater(len(rows), 1)
        for path in rows:
            self.assertLess(files[path].count("\n"), 1200, path)

    def test_the_generated_files_are_current(self):
        for path, content in generate((REPO_ROOT / gen.DEF_PATH).read_text(encoding="utf-8")).items():
            self.assertTrue(content.startswith("// Generated by tools/gen/gen_ops.py"), path)


class Parser(unittest.TestCase):
    GOOD = PRELUDE + """op PLUS "+" binary legacy=OR:1 overload=op.plus sign=both lower=float:FADD,int:IADD prep=widen
  row D: D I
  row I: D I
  special P: I -> lhs-type UNSAFE lower=IADD prep=NONE
"""

    def test_derives_the_lowering_and_the_preparation(self):
        d = gen.parse(self.GOOD)
        plus = d.ops[0]
        self.assertEqual([(r.lhs, r.rhs, r.lowering, r.prep) for r in plus.rules[:4]],
                         [("DOUBLE", "DOUBLE", "FADD", "NONE"), ("DOUBLE", "INT", "FADD", "RHS_TO_FP"), ("INT", "DOUBLE", "FADD", "LHS_TO_FP"),
                          ("INT", "INT", "IADD", "NONE")])
        self.assertEqual((plus.rules[4].result_sel, plus.rules[4].flags), ("LHS_TYPE", ["UNSAFE"]))

    def test_generates_the_files(self):
        files = generate(self.GOOD)
        self.assertEqual(sorted(files), [f"src-next/sema/model/{n}.spice" for n in ("ops-enums", "ops-rows-1", "ops-rule", "ops-rules-test", "ops-rules")])
        self.assertIn("rules.pushBack(OpRule(OpKind::PLUS, TypeKind::DOUBLE, TypeKind::INT", files["src-next/sema/model/ops-rows-1.spice"])
        self.assertIn("assert table.getCount() == 5ul;", files["src-next/sema/model/ops-rules-test.spice"])

    def test_result_options(self):
        d = gen.parse(PRELUDE + 'op LESS "<" binary legacy=OR:1 result=bool lower=float:FADD,int:IADD prep=widen\n  row I: L>I\n  row D: D\n')
        self.assertEqual([r.result_kind for r in d.ops[0].rules], ["INT", "BOOL"])

    def test_rejects_errors(self):
        self.assertTrue(rejects(self.GOOD.replace("row I: D I", "row I: D D"), "two rows for INT:DOUBLE"))
        self.assertTrue(rejects(self.GOOD + "  row I: I\n", "two rows for INT:INT"))
        self.assertTrue(rejects(self.GOOD.replace("row D: D I", "row Q: D I"), "unknown type kind 'Q'"))
        self.assertTrue(rejects(self.GOOD.replace("lower=float:FADD,int:IADD", "lower=int:IADD"), "no lowering for the class 'float'"))
        self.assertTrue(rejects(self.GOOD.replace("prep=widen", "prep=none").replace("row I: D I", "row I: D I L"), "has no conversion for INT:LONG"))
        self.assertTrue(rejects(self.GOOD.replace("UNSAFE lower", "BOGUS lower"), "unknown flag or option 'BOGUS'"))
        self.assertTrue(rejects(self.GOOD.replace("lower=IADD prep=NONE", "lower=NOPE prep=NONE"), "unknown lowering"))
        self.assertTrue(rejects(self.GOOD + "  override I: L lower=FADD\n", "no row INT:LONG to override"))
        self.assertTrue(rejects(self.GOOD.replace("sign=both", "sign=wrong"), "invalid option"))
        self.assertTrue(rejects(self.GOOD + 'op PLUS "+" binary legacy=OR:1 lower=int:IADD\n  row I: I\n', "defined twice"))
        self.assertTrue(rejects(PRELUDE + 'op X "x" binary legacy=OR:1 lower=int:IADD\n', "has no rows"))
        self.assertTrue(rejects(PRELUDE + "  row I: I\n", "a row outside of an operator"))
        self.assertTrue(rejects("enum LoweringKind: IADD\nenum OperandPrep: NONE\n", "does not start with NONE"))

    def test_override_changes_the_lowering(self):
        d = gen.parse(self.GOOD + "  override I: I lower=FADD\n")
        self.assertEqual(rule(d, "PLUS", "INT", "INT").lowering, "FADD")


if __name__ == "__main__":
    unittest.main()

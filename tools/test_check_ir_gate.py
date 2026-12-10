#!/usr/bin/env python3
"""Unit tests of tools/check_ir_gate.py. Run: python -m unittest tools/test_check_ir_gate.py

The gate is tested with a fake compiler (a small Python script that writes `source-ir-code.ll` like the dump flags do) and a temporary test-files directory, so
that no real compiler is needed.
"""
import stat
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(TOOLS_DIR))
import check_ir_gate as gate  # noqa: E402

FAKE_COMPILER = """#!/usr/bin/env python3
import sys
open("source-ir-code.ll", "w").write(%r)
sys.exit(0)
"""


class CheckIrGateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.old_files, self.old_os, self.old_arch = gate.TEST_FILES, gate.TARGET_OS, gate.TARGET_ARCH
        gate.TEST_FILES = self.root / "cases"
        gate.TARGET_OS, gate.TARGET_ARCH = "linux", "amd64"
        self.addCleanup(self.restore)

    def restore(self):
        gate.TEST_FILES, gate.TARGET_OS, gate.TARGET_ARCH = self.old_files, self.old_os, self.old_arch

    def make_case(self, name, refs):
        case_dir = gate.TEST_FILES / name
        case_dir.mkdir(parents=True)
        (case_dir / "source.spice").write_text("// TEST: -O0\nf<int> main() { return 0; }\n")
        for ref_name, text in refs.items():
            (case_dir / ref_name).write_text(text)

    def make_compiler(self, ir):
        compiler = self.root / "fake-compiler.py"
        compiler.write_text(FAKE_COMPILER % ir)
        compiler.chmod(compiler.stat().st_mode | stat.S_IEXEC)
        return compiler

    def test_identical_ir_passes_and_dso_local_is_erased(self):
        self.make_case("a/same", {"ir-code.ll": "define dso_local i32 @main() {}\n"})
        outcome = gate.check_case(self.make_compiler("define i32 @main() {}\n"), "a/same", 30)
        self.assertTrue(outcome.ok and not outcome.skipped, outcome.message)

    def test_different_ir_fails_with_a_diff(self):
        self.make_case("a/diff", {"ir-code.ll": "define i32 @main() {}\n"})
        outcome = gate.check_case(self.make_compiler("define i64 @main() {}\n"), "a/diff", 30)
        self.assertFalse(outcome.ok)
        self.assertIn("The IR differs", outcome.message)

    def test_platform_reference_of_the_host_is_compared(self):
        self.make_case("a/host", {"ir-code-linux-amd64.ll": "define i32 @main() {}\n"})
        outcome = gate.check_case(self.make_compiler("define i32 @main() {}\n"), "a/host", 30)
        self.assertTrue(outcome.ok and not outcome.skipped, outcome.message)

    def test_case_with_only_references_of_other_targets_is_skipped(self):
        self.make_case("a/other", {"ir-code-linux-amd64.ll": "x\n", "ir-code-O2-linux-amd64.ll": "y\n"})
        gate.TARGET_ARCH = "aarch64"
        outcome = gate.check_case(self.make_compiler("irrelevant\n"), "a/other", 30)
        self.assertTrue(outcome.ok and outcome.skipped)

    def test_case_without_any_reference_fails(self):
        self.make_case("a/none", {})
        outcome = gate.check_case(self.make_compiler("irrelevant\n"), "a/none", 30)
        self.assertFalse(outcome.ok or outcome.skipped)
        self.assertIn("reference", outcome.message)

    def test_case_with_only_an_optimized_reference_fails(self):
        self.make_case("a/opt", {"ir-code-O2-linux-amd64.ll": "y\n"})
        outcome = gate.check_case(self.make_compiler("irrelevant\n"), "a/opt", 30)
        self.assertFalse(outcome.ok or outcome.skipped)


if __name__ == "__main__":
    unittest.main()

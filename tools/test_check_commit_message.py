#!/usr/bin/env python3
"""Unit tests of tools/check_commit_message.py. Run: python -m unittest tools/test_check_commit_message.py"""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(TOOLS_DIR))
import check_commit_message as ccm  # noqa: E402


def run_main(*args: str) -> tuple[int, str]:
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        code = ccm.main(list(args))
    return code, err.getvalue()


class Headlines(unittest.TestCase):
    def assert_valid(self, headline: str):
        self.assertEqual(ccm.check_headline(headline), [], headline)

    def assert_invalid(self, headline: str, fragment: str):
        errors = ccm.check_headline(headline)
        self.assertTrue(any(fragment in error for error in errors), f"{headline!r}: {errors}")

    def test_valid(self):
        self.assert_valid("[Compiler][NFC] Simplify function xy")
        self.assert_valid("[Std] Introduce new container type Abc")
        self.assert_valid("[Docs] Add how-to OOM page")
        self.assert_valid("[CI] Use the mold linker")
        self.assert_valid("[Compiler][Sema] Fix overload resolution")
        self.assert_valid("[Std][NFC] `Vector`: rename the field")
        self.assert_valid("[Compiler] 128-bit integers")
        self.assert_valid("[Build-System] Bump the stage0 compiler")

    def test_any_case_is_allowed(self):
        self.assert_valid("[compiler][nfc] Simplify function xy")
        self.assert_valid("[COMPILER][Nfc] Simplify function xy")
        self.assert_valid("[std] Introduce new container type Abc")
        self.assert_valid("[ci] Use the mold linker")

    def test_generated_headlines_are_not_checked(self):
        self.assert_valid("Merge branch 'main' into feature/abc")
        self.assert_valid("Merge pull request #12 from spicelang/fix/abc")
        self.assert_valid('Revert "[Std] Introduce new container type Abc"')
        self.assert_valid("fixup! [Std] Introduce new container type Abc")
        self.assert_valid("squash! [Std] Introduce new container type Abc")

    def test_missing_tag(self):
        self.assert_invalid("Simplify function xy", "must start with a topic tag")
        self.assert_invalid("fix: simplify function xy", "must start with a topic tag")
        self.assert_invalid("Simplify [Compiler] function xy", "must start with a topic tag")
        self.assert_invalid("", "must start with a topic tag")

    def test_invalid_tags(self):
        self.assert_invalid("[] Add Abc", "Invalid tag")
        self.assert_invalid("[compiler sema] Add Abc", "Invalid tag")
        self.assert_invalid("[compiler/sema] Add Abc", "Invalid tag")
        self.assert_invalid("[-std] Add Abc", "Invalid tag")
        self.assert_invalid("[Std][Std] Add Abc", "more than once")
        self.assert_invalid("[Std][std] Add Abc", "more than once")

    def test_nfc(self):
        self.assert_invalid("[NFC][Compiler] Simplify function xy", "must be the last tag")
        self.assert_invalid("[NFC] Simplify function xy", "cannot be the only tag")
        self.assert_invalid("[nfc] Simplify function xy", "cannot be the only tag")
        self.assert_invalid("[Compiler][NFC][Sema] Simplify function xy", "must be the last tag")
        self.assert_invalid("[Compiler][nfc][Sema] Simplify function xy", "must be the last tag")

    def test_spacing(self):
        self.assert_invalid("[Std]Add Abc", "exactly one space")
        self.assert_invalid("[Std]  Add Abc", "exactly one space")
        self.assert_invalid("[Compiler] [NFC] Simplify function xy", "without spaces")
        self.assert_invalid("[Std]", "description")

    def test_description(self):
        self.assert_invalid("[Std] add new container", "capital letter")
        self.assert_invalid("[Std] Add new container.", "period")
        self.assert_invalid("[Std] " + "x" * 70, "at most 72")
        self.assert_valid("[Std] " + "X" * 66)

    def test_headline_of(self):
        self.assertEqual(ccm.headline_of("# comment\n\n[Std] Add Abc  \n\nBody\n"), "[Std] Add Abc")
        self.assertIsNone(ccm.headline_of("# only a comment\n\n"))
        self.assertIsNone(ccm.headline_of(""))


class CommandLine(unittest.TestCase):
    def commit_message(self, text: str) -> int:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "COMMIT_EDITMSG"
            path.write_text(text, encoding="utf-8")
            code, _ = run_main(str(path))
            return code

    def test_commit_message_file(self):
        self.assertEqual(self.commit_message("[Std] Add Abc\n\nBody line.\n\nFixes #1\n"), 0)
        self.assertEqual(self.commit_message("# Please enter the commit message\n[Std] Add Abc\n"), 0)
        self.assertEqual(self.commit_message("Add Abc\n\n[Std] in the body does not count\n"), 1)
        self.assertEqual(self.commit_message("# Only comments\n"), 0)

    def test_title(self):
        self.assertEqual(run_main("--title", "[Docs] Add how-to OOM page")[0], 0)
        code, err = run_main("--title", "docs: add how-to OOM page")
        self.assertEqual(code, 1)
        self.assertIn("Expected format", err)

    def test_no_length_limit(self):
        long_title = "[CI] Bump " + "x" * 70
        self.assertEqual(run_main("--title", long_title)[0], 1)
        self.assertEqual(run_main("--title", long_title, "--no-length-limit")[0], 0)
        self.assertEqual(run_main("--title", "Bump " + "x" * 70, "--no-length-limit")[0], 1)


if __name__ == "__main__":
    unittest.main()

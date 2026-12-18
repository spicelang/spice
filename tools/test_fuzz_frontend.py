#!/usr/bin/env python3
"""Unit tests of tools/fuzz_frontend.py. Run: python -m unittest tools/test_fuzz_frontend.py

The tests need no Spice compiler. A small Python script stands in for it and misbehaves on marker words in the input
"""
import argparse
import contextlib
import io
import os
import random
import stat
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(TOOLS_DIR))
import fuzz_frontend as ff  # noqa: E402

FAKE_COMPILER = """#!{python}
import os, signal, sys, time
args = sys.argv[1:]
if args[0] == "format":
    source = sys.stdin.buffer.read()
    mode = "format"
else:
    source = open(args[1], "rb").read()
    mode = "parse"
if b"SEGV" in source:
    os.kill(os.getpid(), signal.SIGSEGV)
if b"HANG" in source:
    time.sleep(30)
if b"ASAN" in source:
    sys.stderr.write("==1==ERROR: AddressSanitizer: heap-buffer-overflow on address 0x6020000000f1\\n")
    sys.stderr.write("SUMMARY: AddressSanitizer: heap-buffer-overflow /src/a.cpp:12:3 in foo(int)\\n")
    sys.exit(86)
if b"ERROR" in source:
    sys.stderr.write("[Error|Parser] fuzz.spice:1:1: Parsing failed\\n")
    sys.exit(1)
if b"WEIRDEXIT" in source:
    sys.exit(7)
if mode == "format":
    # GROW does not reach a fixed point: every run appends a line. DROP loses a token
    out = source + (b"\\n// more" if b"GROW" in source else b"")
    out = out.replace(b"drop_me", b"") if b"DROP" in source else out
    sys.stdout.buffer.write(out)
else:
    sys.stdout.buffer.write(source)  # Like the AST dump, that quotes the source
"""


def make_compiler(directory: Path) -> Path:
    path = directory / "fake-spice"
    path.write_text(FAKE_COMPILER.format(python=sys.executable), encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


class MutationTest(unittest.TestCase):
    def test_tokenize_roundtrip(self):
        rng = random.Random(1)
        samples = [b"f<int> main() { string s = \"a\\\"b\"; /* c */ // d\n}", b"0x1f 1_000 'a' \"unterminated", bytes(range(256))]
        samples += [bytes(rng.randrange(256) for _ in range(200)) for _ in range(20)]
        for sample in samples:
            self.assertEqual(sample, b"".join(ff.tokenize(sample)))

    def test_mutants_are_reproducible_and_bounded(self):
        corpus = [b"f<int> main() { return 0; }\n", b"type S struct { int x }\n"]
        first = [ff.mutate(random.Random(f"3:{i}"), corpus) for i in range(200)]
        second = [ff.mutate(random.Random(f"3:{i}"), corpus) for i in range(200)]
        self.assertEqual(first, second)
        self.assertGreater(len(set(first)), 100)
        self.assertTrue(all(len(mutant) <= ff.MAX_INPUT_SIZE for mutant in first))


class ClassifyTest(unittest.TestCase):
    def result(self, exit_code, stdout=b"", stderr=b""):
        return ff.RunResult(["spice"], exit_code, stdout, stderr)

    def test_well_behaved_runs(self):
        self.assertIsNone(ff.classify_crash(self.result(0)))
        self.assertIsNone(ff.classify_crash(self.result(1, stderr=b"[Error|Parser] fuzz.spice:1:1: Parsing failed")))

    def test_crashes(self):
        self.assertEqual("hang", ff.classify_crash(self.result(None)))
        self.assertEqual("signal-11", ff.classify_crash(self.result(-11)))
        self.assertEqual("exit-7", ff.classify_crash(self.result(7)))

    def test_sanitizer_report_signature_ignores_addresses(self):
        def report(address, line):
            return (f"ERROR: AddressSanitizer: heap-use-after-free on address {address}\n"
                    f"SUMMARY: AddressSanitizer: heap-use-after-free /src/a.spice:{line} in foo").encode()
        a = ff.classify_crash(self.result(86, stderr=report("0x6020000000f1", 12)))
        b = ff.classify_crash(self.result(86, stderr=report("0x7f0000001234", 98)))
        self.assertTrue(a.startswith("internal-"))
        self.assertEqual(a, b)

    def test_stdout_is_not_searched_for_internal_errors(self):
        self.assertIsNone(ff.classify_crash(self.result(0, stdout=b"// Assertion x failed\n")))


class RunTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.compiler = make_compiler(self.tmp)

    def target(self, name, check_tokens=False):
        return ff.TARGETS[name](self.compiler, 2, check_tokens)

    def signature(self, name, data, **kwargs):
        found = self.target(name, **kwargs).check(data)
        return found[0] if found else None

    def test_parse_target(self):
        self.assertIsNone(self.signature("parse", b"f<int> main() {}"))
        self.assertIsNone(self.signature("parse", b"ERROR"))
        self.assertIsNone(self.signature("parse", b"// Assertion x failed, but only quoted from the source\n"))
        self.assertEqual("signal-11", self.signature("parse", b"SEGV"))
        self.assertEqual("hang", self.signature("parse", b"HANG"))
        self.assertEqual("exit-7", self.signature("parse", b"WEIRDEXIT"))
        self.assertTrue(self.signature("parse", b"ASAN").startswith("internal-"))

    def test_format_target(self):
        self.assertIsNone(self.signature("format", b"f<int> main() {}"))
        self.assertIsNone(self.signature("format", b"ERROR"))
        self.assertIsNone(self.signature("format", b"// Assertion x failed, but only quoted from the source\n"))
        self.assertEqual("signal-11", self.signature("format", b"SEGV"))
        self.assertEqual("format-not-idempotent", self.signature("format", b"GROW"))

    def test_format_target_token_check_is_optional(self):
        self.assertIsNone(self.signature("format", b"DROP drop_me"))
        self.assertEqual("format-changes-tokens", self.signature("format", b"DROP drop_me", check_tokens=True))

    def test_minimize_keeps_the_finding(self):
        target = self.target("parse")
        data = b"".join(b"line %d\n" % i for i in range(60)) + b"before SEGV after\n" + b"tail\n" * 40
        reduced = ff.minimize(data, target, "signal-11", float("inf"))
        self.assertIn(b"SEGV", reduced)
        self.assertLess(len(reduced), 20)

    def test_fuzz_saves_unique_findings(self):
        seeds, out = self.tmp / "seeds", self.tmp / "out"
        seeds.mkdir()
        (seeds / "a.spice").write_bytes(b"f<int> main() { SEGV; }\n")
        (seeds / "b.spice").write_bytes(b"f<int> main() { ASAN; }\n")
        args = argparse.Namespace(compiler=self.compiler, target="parse", count=80, time_limit=0, jobs=2, seed=1, timeout=2,
                                  seeds=[seeds], out=out, minimize=True, minimize_time=10, check_tokens=False)
        with contextlib.redirect_stdout(io.StringIO()):
            exit_code = ff.fuzz(args)
        self.assertEqual(1, exit_code)
        saved = sorted(path.name for path in out.iterdir())
        self.assertEqual(2, len(saved), saved)
        self.assertTrue(any(name.startswith("parse-signal-11-") for name in saved))
        for directory in out.iterdir():
            self.assertTrue((directory / "input.spice").is_file())
            self.assertIn("occurrences:", (directory / "info.txt").read_text())

    def test_fuzz_without_findings_exits_0(self):
        seeds = self.tmp / "seeds"
        seeds.mkdir()
        (seeds / "a.spice").write_bytes(b"f<int> main() {}\n")
        args = argparse.Namespace(compiler=self.compiler, target="parse", count=30, time_limit=0, jobs=2, seed=1, timeout=2,
                                  seeds=[seeds], out=self.tmp / "out", minimize=False, minimize_time=10, check_tokens=False)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(0, ff.fuzz(args))
        self.assertFalse((self.tmp / "out").exists())


if __name__ == "__main__":
    unittest.main()

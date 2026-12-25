#!/usr/bin/env python3
"""Unit tests of tools/fuzz_frontend.py. Run: python -m unittest tools/test_fuzz_frontend.py

The tests need no Spice compiler. A small Python script stands in for it and misbehaves on marker words in the input
"""
import argparse
import contextlib
import io
import os
import random
import re
import stat
import sys
import subprocess
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(TOOLS_DIR))
import fuzz_frontend as ff  # noqa: E402

FAKE_COMPILER = """#!{python}
import os, signal, sys, time
time.sleep(float(os.environ.get("FAKE_SLEEP", "0")))
args = sys.argv[1:]
if args[0] == "format":
    source = sys.stdin.buffer.read()
    mode = "format"
else:
    source = open(args[1], "rb").read()
    mode = "parse"
if b"SEGV" in source:
    os.kill(os.getpid(), signal.SIGSEGV)
if b"PANIC" in source:
    sys.stderr.write("Program panicked at ../std/data/vector.spice:201:9: Access index out of bounds\\n")
    sys.exit(1)
if b"HANG" in source:
    time.sleep(30)
if b"ASAN" in source:
    sys.stderr.write("==1==ERROR: AddressSanitizer: heap-buffer-overflow on address 0x6020000000f1\\n")
    sys.stderr.write("SUMMARY: AddressSanitizer: heap-buffer-overflow /src/a.cpp:12:3 in foo(int)\\n")
    sys.exit(86)
if b"ERROR" in source:
    sys.stderr.write("[Error|Parser] fuzz.spice:1:1: Parsing failed\\n")
    sys.exit(1)
if mode == "format" and b"TOKENS" in source:
    sys.stdout.write("[Error|Compiler] Internal compiler error: the tokens changed\\n")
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

    def test_unterminated_block_comments_are_tokenized_in_linear_time(self):
        data = b"/* " * 40000
        started = time.monotonic()
        tokens = ff.tokenize(data)
        self.assertLess(time.monotonic() - started, 2)
        self.assertEqual(data, b"".join(tokens))
        self.assertEqual([b"/* " * 40000], tokens)  # The rest of the file is the comment

    def test_significant_tokens(self):
        same = ff.significant_tokens
        self.assertEqual(same(b"int  x=1;\n"), same(b"int x=1; "))
        self.assertEqual(same(b"// a   b\n"), same(b"//    a b\n"))
        self.assertNotEqual(same(b'"a b"'), same(b'"ab"'))  # Whitespace in a literal is no layout
        self.assertNotEqual(same(b"a b"), same(b"ab"))  # Merged tokens

    def test_significant_tokens_find_merged_and_split_operators(self):
        same = ff.significant_tokens
        self.assertNotEqual(same(b"- -x"), same(b"--x"))
        self.assertNotEqual(same(b"a < < b"), same(b"a << b"))
        self.assertNotEqual(same(b"a > = b"), same(b"a >= b"))
        self.assertNotEqual(same(b"a & & b"), same(b"a && b"))
        self.assertEqual(same(b"a>=b"), same(b"a >= b"))
        self.assertEqual(same(b"a->b"), same(b"a -> b"))
        # The parser splits the closing brackets of nested generics, so the formatter may write them with or without a space
        self.assertEqual(same(b"List<List<int>> l;"), same(b"List<List<int> > l;"))

    def test_number_suffix_is_only_a_suffix_at_the_end_of_the_word(self):
        self.assertEqual([b"7", b"double"], ff.tokenize(b"7double"))
        self.assertEqual([b"1ul", b";"], ff.tokenize(b"1ul;"))
        self.assertEqual([b"2l"], ff.tokenize(b"2l"))
        self.assertEqual([b"12", b"abc"], ff.tokenize(b"12abc"))
        self.assertNotEqual(ff.significant_tokens(b"x = 12;"), ff.significant_tokens(b"x = 1 2;"))
        self.assertEqual(ff.significant_tokens(b"int x = 7double y"), ff.significant_tokens(b"int x = 7 double y"))

    def test_numbers_do_not_swallow_a_member_access(self):
        self.assertEqual([b"1.5e10", b".", b"insert"], ff.tokenize(b"1.5e10.insert"))
        self.assertEqual(ff.significant_tokens(b"309.insert(1)"), ff.significant_tokens(b"309 .insert(1)"))

    def test_dictionary_and_mutants_do_not_depend_on_the_hash_seed_of_the_process(self):
        script = ("import sys, random; sys.path.insert(0, %r); import fuzz_frontend as ff; "
                  "seed = b' '.join(b'name%%d' %% i for i in range(500)); "
                  "print(ff.build_dictionary(seed)[-200:]); "
                  "print([ff.mutate(random.Random('1:%%d' %% i), [seed]).hex() for i in range(30)])" % str(TOOLS_DIR))
        outputs = {subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, check=True,
                                  env={**os.environ, "PYTHONHASHSEED": str(hash_seed)}).stdout for hash_seed in (1, 2, 3)}
        self.assertEqual(1, len(outputs))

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

    def test_source_quoted_by_a_diagnostic_is_no_internal_error(self):
        output = b'[Error|Semantic] ./fuzz.spice:2:12:\n\n2  return "Internal compiler error";\n'
        self.assertIsNone(ff.classify_crash(self.result(1, stdout=output)))
        header = b"[Error|Compiler]:\nInternal compiler error: broken\n"
        self.assertTrue(ff.classify_crash(self.result(1, stdout=header)).startswith("internal-"))

    def test_panics_are_told_apart_by_the_calling_function(self):
        def panic(function):
            return f"Program panicked at v.spice:1:1: x\n  #0  0x5ebb  get(int) + 0x1\n  #1  0x5ebc  {function}(int) + 0x1f".encode()

        self.assertNotEqual(ff.classify_crash(self.result(1, stderr=panic("a"))), ff.classify_crash(self.result(1, stderr=panic("b"))))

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

    def test_format_target_finds_internal_error_on_stdout(self):
        # The formatter prints its controlled internal errors to stdout and exits with 1
        self.assertTrue(self.signature("format", b"TOKENS").startswith("internal-"))

    def test_panic_is_a_finding(self):
        # A panic exits like a diagnostic
        self.assertTrue(self.signature("parse", b"PANIC").startswith("internal-Program panicked at"))

    def test_lsp_answers_are_compared_per_step(self):
        def publish(*messages):
            return {"method": "textDocument/publishDiagnostics", "params": {"uri": "file:///a", "diagnostics": list(messages)}}

        def answers(*per_step):
            return [message for index, step in enumerate(per_step) for message in (*step, {"id": f"sync-{index}"})]

        same = [[publish("x")], [publish("x")], [publish()], [publish("x")], []]
        self.assertIsNone(ff.compare_lsp_steps(answers(*same), 5))
        changed = [[publish("x")], [publish("x")], [publish()], [publish("x", "y")], []]
        self.assertEqual("lsp-diagnostics-changed", ff.compare_lsp_steps(answers(*changed), 5))
        self.assertEqual("lsp-protocol", ff.compare_lsp_steps(answers(*same[:2]), 5))
        self.assertEqual("lsp-protocol", ff.compare_lsp_steps(answers(*same), 5, ["format"]))
        self.assertIsNone(ff.compare_lsp_steps(answers(*same) + [{"id": "format", "result": None}], 5, ["format"]))

    def test_lsp_messages_end_at_an_incomplete_one(self):
        output = ff.lsp_frame({"id": 1}) + ff.lsp_frame({"id": 2})[:-3]
        self.assertEqual([1], [message["id"] for message in ff.lsp_messages(output)])

    def test_imported_files_of_a_seed(self):
        (self.tmp / "sub").mkdir()
        (self.tmp / "source.spice").write_bytes(b'import "std/data/vector";\nimport "sub/a";\nimport "missing";\n')
        (self.tmp / "sub" / "a.spice").write_bytes(b'public import "b" as b;\n')
        (self.tmp / "sub" / "b.spice").write_bytes(b"")
        self.assertEqual({"sub/a.spice", "sub/b.spice"}, set(ff.imported_files(self.tmp / "source.spice")))

    def test_imported_platform_variants_and_main_relative_imports(self):
        (self.tmp / "sub").mkdir()
        (self.tmp / "source.spice").write_bytes(b'import "sub/a";\n')
        (self.tmp / "sub" / "a_x86_64.spice").write_bytes(b'import "@/shared";\n')
        (self.tmp / "sub" / "a_linux_aarch64.spice").write_bytes(b"")
        (self.tmp / "sub" / "a_other.spice").write_bytes(b"")
        (self.tmp / "shared.spice").write_bytes(b"")
        self.assertEqual({"sub/a_x86_64.spice", "sub/a_linux_aarch64.spice", "shared.spice"},
                         set(ff.imported_files(self.tmp / "source.spice")))

    def test_identical_seeds_keep_their_own_imports(self):
        for name in ("one", "two"):
            (self.tmp / name).mkdir()
            (self.tmp / name / "source.spice").write_bytes(b'import "dep";\n')
            (self.tmp / name / "dep.spice").write_bytes(name.encode())
        imports = {}
        corpus = ff.load_corpus([self.tmp / "one" / "source.spice", self.tmp / "two" / "source.spice"], imports)
        self.assertEqual(corpus[0], corpus[1])
        self.assertEqual([b"one", b"two"], [imports[index]["dep.spice"] for index in (0, 1)])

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
            self.assertTrue((directory / "fuzz.spice").is_file())
            self.assertIn("occurrences:", (directory / "info.txt").read_text())

    def test_fuzz_saves_findings_before_minimizing(self):
        seeds, out = self.tmp / "seeds", self.tmp / "out"
        seeds.mkdir()
        (seeds / "a.spice").write_bytes(b"f<int> main() { SEGV; }\n")
        args = argparse.Namespace(compiler=self.compiler, target="parse", count=20, time_limit=0, jobs=2, seed=1, timeout=2,
                                  seeds=[seeds], out=out, minimize=True, minimize_time=10, check_tokens=False)
        with contextlib.redirect_stdout(io.StringIO()), unittest.mock.patch.object(ff, "minimize", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                ff.fuzz(args)
        self.assertTrue(any((directory / "fuzz.spice").is_file() for directory in out.iterdir()))

    def test_fuzz_does_not_start_mutants_after_the_time_limit(self):
        seeds = self.tmp / "seeds"
        seeds.mkdir()
        (seeds / "a.spice").write_bytes(b"f<int> main() {}\n")
        args = argparse.Namespace(compiler=self.compiler, target="parse", count=0, time_limit=0.3, jobs=2, seed=1, timeout=5,
                                  seeds=[seeds], out=self.tmp / "out", minimize=False, minimize_time=10, check_tokens=False)
        output = io.StringIO()
        with unittest.mock.patch.dict(os.environ, {"FAKE_SLEEP": "0.3"}), contextlib.redirect_stdout(output):
            self.assertEqual(0, ff.fuzz(args))
        executed = int(re.search(r"Done: (\d+) mutants", output.getvalue()).group(1))
        # A batch has jobs * 8 = 16 mutants. Without the skipping, all of them would run, 0.3 seconds each
        self.assertGreater(executed, 0)
        self.assertLess(executed, 16)

    def test_fuzz_without_findings_exits_0(self):
        seeds = self.tmp / "seeds"
        seeds.mkdir()
        (seeds / "a.spice").write_bytes(b"f<int> main() {}\n")
        args = argparse.Namespace(compiler=self.compiler, target="parse", count=30, time_limit=0, jobs=2, seed=1, timeout=2,
                                  seeds=[seeds], out=self.tmp / "out", minimize=False, minimize_time=10, check_tokens=False)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(0, ff.fuzz(args))
        self.assertFalse((self.tmp / "out").exists())


class StressTest(unittest.TestCase):
    """The stress mode. The logic runs on a measure function with a made-up time, so that the tests are fast and exact"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.args = argparse.Namespace(stress_start=64, stress_max_size=100000, stress_exponent=1.5, stress_min_time=0.05)

    @staticmethod
    def shape(name="x"):
        """A shape of n bytes"""
        return ff.Shape(name, lambda n: b"x" * n)

    @staticmethod
    def measure(timing, crash_from=None, signature="signal-11"):
        """A run of a program of n bytes: it takes timing(n) seconds, or it ends with the finding if n is at least crash_from"""
        calls = []

        def measure(data):
            calls.append(len(data))
            if crash_from is not None and len(data) >= crash_from:
                return (signature, ff.RunResult(["fake"], -11)), 0.01
            return None, timing(len(data))

        measure.calls = calls
        return measure

    def test_shape_names_are_unique_and_the_programs_grow_with_the_size(self):
        self.assertEqual(len(ff.SHAPES), len(set(ff.SHAPE_NAMES)))
        for shape in ff.SHAPES:
            self.assertTrue(shape.build(1), shape.name)
            self.assertLess(len(shape.build(10)), len(shape.build(100)), shape.name)
            self.assertLess(len(shape.build(100)), len(shape.build(1000)), shape.name)

    def test_the_shapes_cover_nesting_chains_and_long_tokens(self):
        names = set(ff.SHAPE_NAMES)
        self.assertLessEqual({"paren", "blocks", "generics", "else-if", "member", "additive", "statements", "long-string", "long-line"}, names)
        self.assertEqual(b"(((1)))", ff.SHAPES[ff.SHAPE_NAMES.index("paren")].build(3)[len(b"f<int> main() {\n    int x = "):][:7])

    def test_sizes_grow_by_the_factor(self):
        self.assertEqual([64, 256, 1024], ff.stress_sizes(64, 1500))
        self.assertEqual([], ff.stress_sizes(64, 10))

    def test_growth_exponent(self):
        self.assertAlmostEqual(1.0, ff.growth_exponent(1.0, 4.0, 100, 400))
        self.assertAlmostEqual(2.0, ff.growth_exponent(1.0, 16.0, 100, 400))

    def test_linear_time_is_no_finding(self):
        measure = self.measure(lambda size: 0.01 + size / 1000 * 0.02)
        scan = ff.scan_shape(self.shape(), measure, self.args)
        self.assertIsNone(scan.finding)
        self.assertIsNone(scan.growth)
        self.assertEqual(65536, scan.largest)

    def test_a_constant_startup_time_is_not_a_growth(self):
        measure = self.measure(lambda size: 0.3 + size / 1000 * 0.001)
        self.assertIsNone(ff.scan_shape(self.shape(), measure, self.args).growth)

    def test_quadratic_time_is_found_at_the_first_pair_above_the_noise(self):
        measure = self.measure(lambda size: 0.01 + (size / 1000) ** 2 * 0.1)
        scan = ff.scan_shape(self.shape(), measure, self.args)
        self.assertIsNone(scan.finding)
        self.assertEqual((1024, 4096), scan.growth)
        self.assertNotIn(16384, measure.calls)  # The scan stops at the growth

    def test_confirm_growth_reports_a_real_growth_only(self):
        quadratic = self.measure(lambda size: 0.01 + (size / 1000) ** 2 * 0.1)
        exponent, small, large = ff.confirm_growth(self.shape(), quadratic, (1024, 4096), self.args)
        self.assertAlmostEqual(2.0, exponent, places=1)
        self.assertGreater(large, small)
        # A noisy run: slow once, fast when it is repeated
        runs = iter([0.01, 0.01, 0.01, 0.2, 0.01, 0.01, 0.01, 0.011, 0.01, 0.01])
        noisy = lambda data: (None, next(runs))
        self.assertIsNone(ff.confirm_growth(self.shape(), noisy, (1024, 4096), self.args))

    def test_a_crash_is_reduced_to_the_smallest_size(self):
        measure = self.measure(lambda size: 0.01, crash_from=500)
        scan = ff.scan_shape(self.shape("deep"), measure, self.args)
        finding = scan.finding
        self.assertEqual("stress-deep-signal-11", finding.signature)
        self.assertEqual(500, finding.iteration)
        self.assertEqual(b"x" * 500, finding.data)
        self.assertIn("size: 500 (no finding with 499)", finding.note)

    def test_a_hang_is_not_reduced(self):
        measure = self.measure(lambda size: 0.01, crash_from=500, signature="hang")
        finding = ff.scan_shape(self.shape(), measure, self.args).finding
        self.assertEqual("stress-x-hang", finding.signature)
        self.assertEqual(1024, finding.iteration)

    def test_inputs_over_the_size_limit_are_not_run(self):
        measure = self.measure(lambda size: 0.01)
        scan = ff.scan_shape(self.shape(), measure, argparse.Namespace(**{**vars(self.args), "stress_max_size": 10 ** 9}))
        self.assertLessEqual(max(measure.calls), ff.MAX_INPUT_SIZE)
        self.assertEqual(ff.MAX_INPUT_SIZE, scan.largest)  # 64 * 4^7 is exactly the limit

    def test_unknown_shapes_are_rejected(self):
        compiler = make_compiler(self.tmp)
        with contextlib.redirect_stderr(io.StringIO()) as error, self.assertRaises(SystemExit):
            ff.parse_args(["--compiler", str(compiler), "--mode", "stress", "--shapes", "paren", "nope"])
        self.assertIn("unknown shape: nope", error.getvalue())

    def stress_args(self, **overrides):
        values = dict(compiler=make_compiler(self.tmp), target="parse", timeout=5, jobs=2, shapes=[], out=self.tmp / "out",
                      stress_start=64, stress_max_size=300, stress_exponent=1.5, stress_min_time=0.05)
        values.update(overrides)
        return argparse.Namespace(**values)

    def test_stress_saves_the_smallest_crash(self):
        shapes = (ff.Shape("fine", lambda n: b"x" * n), ff.Shape("crashy", lambda n: b"SEGV" if n >= 200 else b"x" * n))
        output = io.StringIO()
        with unittest.mock.patch.object(ff, "SHAPES", shapes), contextlib.redirect_stdout(output):
            exit_code = ff.stress(self.stress_args())
        self.assertEqual(1, exit_code)
        self.assertRegex(output.getvalue(), r"fine\s+ok")
        self.assertRegex(output.getvalue(), r"crashy\s+FINDING\s+signal-11 at size 200")
        saved = [path for path in (self.tmp / "out").iterdir()]
        self.assertEqual(1, len(saved))
        self.assertTrue(saved[0].name.startswith("parse-stress-crashy-signal-11-"), saved[0].name)
        self.assertEqual(b"SEGV", (saved[0] / "fuzz.spice").read_bytes())
        info = (saved[0] / "info.txt").read_text()
        self.assertIn("shape: crashy", info)
        self.assertIn("size: 200", info)

    def test_stress_without_findings_exits_0(self):
        shapes = (ff.Shape("fine", lambda n: b"x" * n),)
        with unittest.mock.patch.object(ff, "SHAPES", shapes), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(0, ff.stress(self.stress_args(shapes=["fine"])))
        self.assertFalse((self.tmp / "out").exists())

    def test_stress_runs_only_the_selected_shapes(self):
        shapes = (ff.Shape("a", lambda n: b"x" * n), ff.Shape("b", lambda n: b"SEGV"))
        output = io.StringIO()
        with unittest.mock.patch.object(ff, "SHAPES", shapes), contextlib.redirect_stdout(output):
            self.assertEqual(0, ff.stress(self.stress_args(shapes=["a"])))
        self.assertNotIn("FINDING", output.getvalue())


if __name__ == "__main__":
    unittest.main()

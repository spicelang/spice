#!/usr/bin/env python3
"""Unit tests of tools/ir_normalize.py, tools/diff_compilers.py and tools/mutate_corpus.py. Run: python -m unittest tools/test_diff_tools.py

The harness is tested with fake compilers (small Python scripts that mimic the CLI dump flags), so that no real compiler is
needed.
"""
import contextlib
import io
import json
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(TOOLS_DIR))
import ir_normalize as irn  # noqa: E402

IR = """; ModuleID = 'source'
%struct.Vec = type { i32 }

@anon.string.0 = private constant [3 x i8] c"hi\\00"

define dso_local i32 @main() #0 !dbg !10 {
entry:
  %result = alloca i32, align 4
  br label %cond.true.L3C4
cond.true.L3C4:                                   ; preds = %entry
  %0 = load i32, ptr %result, align 4, !dbg !11
  ret i32 %0
}

define void @helper() #1 {
entry:
  ret void
}

declare void @puts(ptr)

attributes #0 = { noinline }
attributes #1 = { nounwind }
!10 = distinct !DISubprogram(name: "main")
!11 = !DILocation(line: 3, scope: !10)
"""


class NormalizeTests(unittest.TestCase):
    def test_identical(self):
        self.assertEqual(irn.classify(IR, IR), [irn.IDENTICAL])

    def test_order(self):
        helper_start = IR.index("define void @helper")
        helper_end = IR.index("declare void")
        swapped = IR[:IR.index("define dso_local")] + IR[helper_start:helper_end] + IR[IR.index("define dso_local"):helper_start] \
            + IR[helper_end:]
        self.assertNotEqual(swapped, IR)
        self.assertEqual(irn.classify(IR, swapped), [irn.ORDER])

    def test_names(self):
        renamed = IR.replace("%result", "%res").replace("cond.true.L3C4", "if.then")
        self.assertEqual(irn.classify(IR, renamed), [irn.NAMES])

    def test_unnamed_values_are_names(self):
        self.assertEqual(irn.classify(IR, IR.replace("%0", "%tmp")), [irn.NAMES])

    def test_metadata_numbering(self):
        renumbered = IR.replace("!10", "!20").replace("!11", "!5").replace("#0", "#2").replace("#1", "#3")
        self.assertEqual(irn.classify(IR, renumbered), [irn.METADATA])

    def test_combined(self):
        other = IR.replace("%result", "%res").replace("!10", "!20")
        self.assertEqual(irn.classify(IR, other), [irn.NAMES, irn.METADATA])

    def test_structural(self):
        self.assertEqual(irn.classify(IR, IR.replace("align 4", "align 8")), [irn.STRUCTURAL])
        self.assertEqual(irn.classify(IR, IR.replace("ret void", "unreachable")), [irn.STRUCTURAL])

    def test_type_names_are_not_renamed(self):
        a = IR + "define void @f() {\n  %p = alloca %struct.Vec\n  ret void\n}\n"
        b = a.replace("%struct.Vec\n", "%struct.Other\n")
        self.assertEqual(irn.classify(a, b), [irn.STRUCTURAL])

    def test_first_diff_lines_limit(self):
        lines = irn.first_diff_lines("a\nb\nc", "a\nx\ny", limit=1)
        self.assertLessEqual(len(lines), 3)


FAKE_COMPILER = """#!{python}
import sys
from pathlib import Path
args = sys.argv[1:]
out = Path(args[args.index("--output") + 1]).parent
source = Path(args[-1])
mode = Path(__file__).with_suffix(".mode").read_text().strip()
o = next((a for a in args if a.startswith("-O")), "-O0")[2:]
text = source.read_text()
if "error" in text:
    print("[Error|Semantic] boom")
    sys.exit(1)
if "--dump-ir" in args:
    ir = "define i32 @main() {{\\nentry:\\n  %x = alloca i32\\n  ret i32 0\\n}}\\n"
    if mode == "names":
        ir = ir.replace("%x", "%y")
    if mode == "structural" and o == "2":
        ir = ir.replace("ret i32 0", "ret i32 1")
    (out / ("source-ir-code-O" + o + ".ll")).write_text(ir)
    (out / ("dep-ir-code-O" + o + ".ll")).write_text("declare void @f()\\n")
if "--dump-assembly" in args:
    (out / "source-assembly-code.s").write_text("ret\\n")
if "--dump-symtab" in args:
    (out / "source-symbol-table.json").write_text('{{"mode": "' + mode + '"}}')
if "--dump-instances" in args:
    (out / "source-instances.out").write_text("Module source.spice:\\n" + ("  struct S\\n" if mode == "names" else ""))
if "--dump-ast" in args:
    print("Serialized AST:\\n\\n" + ("digraph {{ " + mode + " }}"))
"""


def make_compiler(directory: Path, name: str, mode: str) -> Path:
    path = directory / name
    path.write_text(FAKE_COMPILER.format(python=sys.executable))
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    path.with_suffix(".mode").write_text(mode)
    return path


class HarnessTests(unittest.TestCase):
    def run_harness(self, legacy_mode: str, next_mode: str, extra: list[str] | None = None):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            legacy = make_compiler(tmp, "legacy", legacy_mode)
            nxt = make_compiler(tmp, "next", next_mode)
            report = tmp / "report.json"
            proc = subprocess.run([sys.executable, str(TOOLS_DIR / "diff_compilers.py"), "--legacy", str(legacy), "--next",
                                   str(nxt), "--scope", "compiler,std", "--filter", "std.io_filepath:compiler.*",
                                   "--json", str(report), *(extra or [])],
                                  capture_output=True, text=True)
            return proc, json.loads(report.read_text()) if report.exists() else None

    def test_same_compiler_has_no_differences(self):
        proc, report = self.run_harness("same", "same")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertTrue(all(not c["differences"] and not c["error"] for c in report))
        self.assertIn("0 gating differences", proc.stdout)

    def test_name_difference_is_classified(self):
        proc, report = self.run_harness("same", "names", ["--stages", "ir-O0"])
        self.assertEqual(proc.returncode, 1)
        diffs = [d for c in report for d in c["differences"]]
        self.assertTrue(diffs)
        self.assertTrue(all(d["classes"] == ["names"] and d["stage"] == "ir-O0" for d in diffs), diffs)

    def test_structural_difference_only_at_O2(self):
        proc, report = self.run_harness("same", "structural", ["--stages", "ir-O0,ir-O2"])
        self.assertEqual(proc.returncode, 1)
        stages = {d["stage"] for c in report for d in c["differences"]}
        self.assertEqual(stages, {"ir-O2"})

    def test_whitebox_differences_do_not_gate(self):
        proc, report = self.run_harness("same", "names", ["--stages", "whitebox-console,whitebox-files,whitebox-instances"])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        diffs = [d for c in report for d in c["differences"]]
        self.assertTrue(diffs and all(not d["gating"] for d in diffs))


    def test_instance_dump_difference_does_not_gate(self):
        proc, report = self.run_harness("same", "names", ["--stages", "whitebox-instances"])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        diffs = [d for c in report for d in c["differences"]]
        self.assertTrue(diffs and all(d["stage"] == "whitebox" and not d["gating"] for d in diffs))
        self.assertTrue(any(d["subject"] == "source-instances.out" for d in diffs), diffs)
        proc, report = self.run_harness("same", "same", ["--stages", "whitebox-instances"])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertTrue(all(not c["differences"] for c in report))


def ast_block(label: str) -> str:
    return f"\nSerialized AST:\n\ndigraph {{\n label=\"{label}\";\n}}\n"


NOT_IMPLEMENTED = "The compiler pipeline is not implemented yet in the re-implementation\n"
IMPORT_ERROR = "[Error|Semantic] ./source.spice:2:1:\nImported source file not existing: The source file 'x.spice' was not found\n"
LATER_ERROR = "[Error|Semantic] ./source.spice:2:1:\nAssertion condition must be bool: The asserted condition must be of type bool\n"


class FrontEndComparisonTests(unittest.TestCase):
    """The 'ast' stage compares the front end only: the legacy compiler may go on after it, the re-implementation stops there"""

    def compare(self, legacy_output: str, legacy_code: int, next_output: str, next_code: int):
        import diff_compilers as dc
        return dc.compare_front_end(dc.StageRun(legacy_code, legacy_output, {}), dc.StageRun(next_code, next_output, {}))

    def kinds(self, *args):
        return [d.kind for d in self.compare(*args)]

    def test_split(self):
        import diff_compilers as dc
        blocks, tail = dc.split_ast_output("x" + ast_block("a") + ast_block("b") + "tail\n")
        self.assertEqual(blocks, [ast_block("a"), ast_block("b")])
        self.assertEqual(tail, "tail\n")

    def test_legacy_may_dump_runtime_modules_and_fail_later(self):
        legacy = ast_block("/p/a.spice") + ast_block("/std/runtime/string_rt.spice") + ast_block("/std/data/vector.spice") + LATER_ERROR
        self.assertEqual(self.compare(legacy, 1, ast_block("/p/a.spice") + NOT_IMPLEMENTED, 2), [])
        self.assertEqual(self.compare(ast_block("/p/a.spice") + ast_block("/std/runtime/impl/x.spice"), 0, ast_block("/p/a.spice"), 0), [])

    def test_extra_ast_of_legacy_that_is_no_runtime_module(self):
        # The re-implementation lost the AST of an import
        legacy = ast_block("/p/a.spice") + ast_block("/p/b.spice")
        self.assertEqual(self.kinds(legacy, 0, ast_block("/p/a.spice"), 0), ["ast"])

    def test_no_ast_at_all(self):
        self.assertEqual(self.kinds(ast_block("/p/a.spice"), 0, "", 0), ["ast"])
        self.assertEqual(self.kinds(ast_block("/p/a.spice"), 0, "garbage\n", 2), ["output"])

    def test_different_ast(self):
        diffs = self.compare(ast_block("a"), 0, ast_block("b"), 0)
        self.assertEqual([d.kind for d in diffs], ["ast"])
        self.assertTrue(diffs[0].gating)

    def test_next_prints_more_than_its_asts(self):
        self.assertEqual(self.kinds(ast_block("a"), 0, ast_block("a") + "other text\n", 2), ["output"])
        self.assertEqual(self.kinds(ast_block("a"), 0, ast_block("a"), 2), ["output"])
        # A compiler with a pipeline prints more than its ASTs, e.g. warnings, which is no difference
        self.assertEqual(self.compare(ast_block("a"), 0, ast_block("a") + "[Warning] ./a.spice:1:1: Unused import\n", 0), [])

    def test_legacy_stopped_in_its_front_end_earlier(self):
        legacy = ast_block("a") + IMPORT_ERROR
        self.assertEqual(self.kinds(legacy, 1, ast_block("a") + ast_block("b"), 0), ["ast"])

    def test_front_end_error_that_the_re_implementation_misses(self):
        # The ASTs are the same, but legacy stopped with an import error, and the re-implementation went through
        self.assertEqual(self.kinds(ast_block("a") + IMPORT_ERROR, 1, ast_block("a") + NOT_IMPLEMENTED, 2), ["front-end-error-missed"])
        parser_error = "[Error|Parser] ./source.spice:1:1: Parsing failed: Unexpected token 'x'\n"
        self.assertEqual(self.kinds(parser_error, 1, NOT_IMPLEMENTED, 2), ["front-end-error-missed"])
        # An error while the runtime modules load comes after the front end, also an unresolved import in one of them
        runtime = ast_block("/p/a.spice") + ast_block("/std/runtime/string_rt.spice") + IMPORT_ERROR
        self.assertEqual(self.compare(runtime, 1, ast_block("/p/a.spice") + NOT_IMPLEMENTED, 2), [])
        # An error of a later stage is no front end error
        self.assertEqual(self.compare(ast_block("a") + LATER_ERROR, 1, ast_block("a") + NOT_IMPLEMENTED, 2), [])

    def test_front_end_error_has_to_be_the_one_of_legacy(self):
        error = ast_block("a") + IMPORT_ERROR
        self.assertEqual(self.compare(error, 1, error, 1), [])
        self.assertEqual(self.kinds(error, 1, error.replace("x.spice", "y.spice"), 1), ["front-end-error"])
        # An error of the front end of the re-implementation that legacy only knows as a later error or not at all
        self.assertEqual(self.kinds(ast_block("a"), 0, error, 1), ["front-end-error"])

    def test_crash_of_the_re_implementation(self):
        self.assertEqual(self.kinds(ast_block("a"), 0, ast_block("a"), 134), ["exit-code"])


class DocsSourceTest(unittest.TestCase):
    def test_case_args_stay_positional(self):
        import diff_compilers as dc
        case = dc.Case("tests", "S", "S.x", Path("a.spice"), ("--flag",))
        self.assertEqual(case.args, ("--flag",))
        self.assertIsNone(case.text)

    def test_undecodable_bytes_are_printable(self):
        lines = irn.first_diff_lines("a\udcff", "b\udcfe")
        "\n".join(lines).encode("utf-8")  # must not raise


    def test_docs_example_is_written_unchanged(self):
        import diff_compilers as dc
        code = "// see https://example.org//path\nf<int> main() {\r\n    return 0;\n}\n"
        with tempfile.TemporaryDirectory() as tmp:
            case = dc.Case("docs", "docs", "docs.x_1", Path(tmp) / "x.md", text=code)
            source = dc.prepare_case_source(case, Path(tmp))
            self.assertEqual(source.read_bytes().decode("utf-8"), code)


SOURCE = """import "std/io/print";

f<int> add(int a, double b) {
    return a + cast<int>(b);
}

f<int> main() {
    int x = 1; // a comment with add(1, 2)
    double d = 2.0;
    int y = add(x, d);
    printf("%d\\n", y);
    return 0;
}
"""


class MutateCorpusTest(unittest.TestCase):
    def setUp(self):
        import mutate_corpus as mc
        self.mc = mc
        self.lines = SOURCE.split("\n")

    def texts(self, operator):
        return ["\n".join(new) for _, _, new in self.mc.OPERATORS[operator](self.lines)]

    def test_remove_statement_only_removes_statements_of_bodies(self):
        texts = self.texts("remove-statement")
        self.assertTrue(texts)
        for text in texts:
            self.assertEqual(len(text.split("\n")), len(self.lines) - 1)
            self.assertIn("import", text)  # The import stays
        self.assertFalse(any("f<int> main()" not in t for t in texts))

    def test_remove_and_swap_arguments_work_on_calls_only_and_skip_printf_and_comments(self):
        removed = self.texts("remove-argument")
        self.assertIn("    int y = add(x);", [line for t in removed for line in t.split("\n")])
        self.assertIn("    int y = add(d);", [line for t in removed for line in t.split("\n")])
        swapped = [line for t in self.texts("swap-arguments") for line in t.split("\n")]
        self.assertIn("    int y = add(d, x);", swapped)
        for text in removed + self.texts("swap-arguments"):
            self.assertIn('printf("%d\\n", y);', text)  # printf asserts in legacy
            self.assertIn("// a comment with add(1, 2)", text)  # a comment is not code

    def test_generic_arguments_are_not_split(self):
        line = "    v.pushBack(Pair<int, string>(0, 1));"
        # The outer call is skipped, the inner call has plain arguments
        self.assertEqual([c[0] for c in self.mc.calls_of("    foo(Pair<int, string>(0, 1), 2);")], [8])
        lines = ["f<int> main() {", line, "}"]
        self.assertEqual([d for _, d, _ in self.mc.remove_argument(lines)], ["remove the last argument `1`", "remove the first argument `0`"])
        self.assertEqual(self.mc.swap_arguments(lines)[0][1], "swap the arguments `0` and `1`")

    def test_angle_brackets_in_literals_do_not_count(self):
        line = '    consume(">" == Pair<int, string>(0, "<").getSecond());'
        calls = self.mc.calls_of(line)
        # The call of `consume` is skipped (its only argument holds a generic comma), the split at that comma would have balanced the literals
        self.assertNotIn(4, [c[0] for c in calls])
        self.assertTrue(self.mc.has_balanced_angles('">" == x'))
        self.assertFalse(self.mc.has_balanced_angles("Pair<int"))

    def test_comparisons_hide_no_generic_comma(self):
        line = '    consume(1 > 0 && Pair<int, string>(0, "a").getSecond() == "a" && 1 < 2);'
        # Each split part holds one `<` and one `>`, but the `>` of the comparison comes first
        self.assertNotIn(4, [c[0] for c in self.mc.calls_of(line)])
        self.assertFalse(self.mc.has_balanced_angles("1 > 0 && Pair<int"))
        self.assertFalse(self.mc.has_balanced_angles(" string>(0"))

    def test_definitions_are_not_calls(self):
        self.assertEqual(self.mc.calls_of("f<int> add(int a, double b) {"), [])

    def test_rename_symbol_renames_a_use_not_the_declaration(self):
        news = [t for t in self.texts("rename-symbol")]
        self.assertTrue(news)
        for text in news:
            self.assertIn("int x = 1;", text)
            self.assertIn("Renamed", text)
        self.assertTrue(any("add(xRenamed, d)" in t for t in news))

    def test_change_type_add_const_and_duplicate_declaration(self):
        self.assertTrue(any("string x = 1;" in t for t in self.texts("change-type")))
        self.assertTrue(any("const int x = 1;" in t for t in self.texts("add-const")))
        for text in self.texts("duplicate-declaration"):
            self.assertEqual(len(text.split("\n")), len(self.lines) + 1)

    def test_mutants_are_deterministic_and_round_robin(self):
        a = self.mc.mutate("S.x", SOURCE, self.mc.MUTATIONS, 5, 7)
        b = self.mc.mutate("S.x", SOURCE, self.mc.MUTATIONS, 5, 7)
        self.assertEqual(a, b)
        self.assertEqual(len(a), 5)
        self.assertEqual(len({m.mutation for m in a}), 5)
        self.assertNotEqual(a, self.mc.mutate("S.x", SOURCE, self.mc.MUTATIONS, 5, 8))

    def test_classification(self):
        c = self.mc.classify
        err = "[Error|Semantic] ./source.spice:3:5:\nboom"
        self.assertEqual(c((0, ""), (0, ""))[0], "accepted")
        self.assertEqual(c((1, err), (1, err))[0], "match")
        self.assertEqual(c((1, err), (1, err + "x"))[0], "mismatch")
        self.assertEqual(c((1, err), (0, ""))[0], "missed")
        self.assertEqual(c((0, ""), (1, err))[0], "spurious")
        self.assertEqual(c((0, ""), (2, self.mc.NOT_IMPLEMENTED))[0], "unfinished")
        self.assertEqual(c((1, err), (2, self.mc.NOT_IMPLEMENTED))[0], "missed")
        self.assertEqual(c((134, "Assertion failed: x\nStack trace:\n"), (1, err))[0], "crash")
        self.assertEqual(c((-11, ""), (1, err))[0], "crash")  # A signal without a marker in the output
        self.assertEqual(c((139, err), (139, err))[0], "match")  # 139 is an ordinary exit code

    def test_end_to_end_with_fake_compilers(self):
        fake = "#!/usr/bin/env python3\nimport sys\nsrc = open(sys.argv[-1]).read()\n{body}\n"
        legacy_body = "if 'Renamed' in src:\n    print('[Error|Semantic] ./x:1:1:\\nunknown'); sys.exit(1)"
        next_bodies = {"same": legacy_body, "lax": "pass"}
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            case_dir = tmp / "case"
            case_dir.mkdir()
            source = case_dir / "source.spice"
            source.write_text(SOURCE, encoding="utf-8")
            case = self.mc.dc.Case("tests", "S", "S.x", source, (), cwd=tmp)
            verdicts = {}
            for name, body in next_bodies.items():
                compilers = []
                for side, b in (("legacy", legacy_body), (name, body)):
                    path = tmp / f"{side}-{name}"
                    path.write_text(fake.format(body=b), encoding="utf-8")
                    path.chmod(path.stat().st_mode | stat.S_IEXEC)
                    compilers.append(path)
                mutants = [m for m in self.mc.mutate("S.x", SOURCE, ["rename-symbol"], 1, 0)]
                self.assertEqual(len(mutants), 1)
                result = self.mc.run_mutant(compilers[0], compilers[1], case, mutants[0], tmp / f"work-{name}", 0)
                self.assertEqual(result.error, "")
                verdicts[name] = result.verdict
            self.assertEqual(verdicts, {"same": "match", "lax": "missed"})

    def test_a_signal_has_a_negative_exit_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "die"
            script.write_text("#!/usr/bin/env python3\nimport os, signal\nos.kill(os.getpid(), signal.SIGSEGV)\n", encoding="utf-8")
            script.chmod(script.stat().st_mode | stat.S_IEXEC)
            _, code = self.mc.run_compiler([str(script)], Path(tmp))
            self.assertEqual(code, -11)

    def test_a_harness_error_fails_the_run(self):
        mutant = self.mc.Mutant("S.x", "rename-symbol", 1, "d", "")
        failed = self.mc.MutantResult(mutant, error="RuntimeError: boom")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.mc.report([failed], 5), 1)


if __name__ == "__main__":
    unittest.main()

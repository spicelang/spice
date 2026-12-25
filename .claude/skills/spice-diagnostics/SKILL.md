---
name: spice-diagnostics
description: Locate or add a Spice compiler diagnostic — errors (semantic, parser, lexer, compiler-internal, linker, CLI) and warnings. Covers the diagnostics catalog (diagnostics.def, generated codes.spice), the Diagnostic and DiagnosticEngine in src/diag, how to report a diagnostic from a stage, the policies for when the compilation stops, and the matching test convention (exception.out / warning.out). Use when adding a new error/warning or tracking down where a message comes from.
---

# Spice compiler diagnostics

All diagnostics are **data**. A stage creates a `Diagnostic` (`src/diag/diagnostic.spice`) and gives it to an
`IDiagnosticSink`. It never prints and never exits. The `DiagnosticEngine` (`src/diag/diagnostic-engine.spice`) collects
them, applies the policies of when the compilation has to stop, and the driver prints the text that `src/diag/render.spice`
renders. The rendered text is the contract of the test suite (`exception.out`, `warning.out`).

Spice has no exceptions. Internal compiler errors are panics (`panic(...)`, failed `assert`s), which print the location in
the compiler sources and a stack trace. A compile error caused by user input is a `Diagnostic`, without a stack trace.

## The catalog — `src/diag/diagnostics.def`

The codes of all families are defined in `src/diag/diagnostics.def` (format described in its header) and **generated** into
`src/diag/codes.spice`. Do not edit `codes.spice`.

| Family (`DiagnosticFamily`) | Enum in the catalog | Raised for |
|-----------------------------|---------------------|-----------|
| `SEMANTIC` | `SemanticErrorType` (130+ values) | Name resolution, types, generics, memory-safety rules |
| `PARSER` | `ParserErrorType` | Syntax errors |
| `LEXER` | `LexerErrorType` | Tokenization errors |
| `COMPILER` | `CompilerErrorType` | Internal/IO/target failures |
| `LINKER` | `LinkerErrorType` | Linking failures |
| `CLI` | `CliErrorType` | Bad CLI usage |
| `WARNING` | `CompilerWarningType` | Warnings |
| `LINT` | none (rule ids) | Findings of the `lint` command |

A member line is `<MEMBER> = <prefix>`: the prefix is the text before the message (`<prefix>: <message>`). The code of a
member is its index within its family, so **a new member goes at the end of its family**: the order must not change.
The rendered semantic error looks like `[Error|Semantic] <path>:<line>:<col>:\n<prefix>: <message>` plus a source snippet.

## Add a new error

1. Add the member and its prefix at the end of its family in `src/diag/diagnostics.def`.
2. Regenerate: `python src/gen/generate.py` (`pip install -r src/gen/requirements.txt` once). CI fails if the generated
   file is out of date (`python src/gen/generate.py --check`).
3. Report it from the stage that detects the condition:
   - **Body checker** (`src/sema/check/`), through the `FnCheckContext`:
     ```spice
     // Soft error: reported, the check goes on, the compilation fails at the next flush
     this.ctx.softError(SemanticErrorType::YOUR_NEW_TYPE, node, String("Specific detail about what went wrong"));
     // Hard error: the check goes on, the compilation stops at the next checkpoint
     this.ctx.hardError(SemanticErrorType::YOUR_NEW_TYPE, node, String("Specific detail about what went wrong"));
     // Fatal error: the compilation stops at once, pending soft errors are dropped
     this.ctx.fatalError(SemanticErrorType::YOUR_NEW_TYPE, node, String("Specific detail about what went wrong"));
     ```
     The check does not unwind after a `hardError`: return an unresolved result, like the neighboring checks do.
   - **Collector and resolver** (`src/sema/collect/`, `src/sema/resolve/`): `this.report(...)` / `this.softError(code, span, message)`.
   - **Parser** (`src/syntax/parser/`): `this.state.fail(ParserErrorType::..., span, message)`. The parser recovers and reports further errors. Its tree leaves the failed parts out, so the semantic analysis checks the rest.
   - Elsewhere: `makeDiagnostic(DiagnosticFamily::..., cast<unsigned int>(code), span, message)` and `sink.report(file, diagnostic)`.
   Use the span of the offending node, so the snippet is correct.

Keep prefixes terse and consistent with existing entries; put the specifics in the per-call message string.

### Policies of the `DiagnosticEngine`

- CLI, compiler and linker errors are fatal: the first one is kept, later ones are dropped.
- Lexer and parser errors are all kept. They stop the pipeline behind the semantic analysis, which does not report failed
  lookups of names from the left out parts (`ResolvedTables.isBrokenName`).
- A semantic error with `immediate` set is fatal like those. A hard semantic error stops the pipeline at the next
  `mustStop()` checkpoint, and the code between the report and the checkpoint still runs, so the bodies behind it are
  checked, too. A soft semantic error is reported at `flushSoftErrors` (as the details of one `UNRESOLVED_SOFT_ERRORS`
  compiler error), unless there is a hard error. Hard and soft errors are collected for the whole compilation and printed
  together, one per position.

The order and the stop points are visible in the output, so they are part of the contract: keep them when you change a stage.

## Warnings

Warnings use `DiagnosticFamily::WARNING` with a `CompilerWarningType` member of the `[Warning]` family of `diagnostics.def`.
Add the member (and regenerate), then report it where it is detected: `this.ctx.addWarning(type, node, message)` in the body
checker, `reportWarning(...)` in the declaration preparer, or the unused-symbol warnings in `src/sema/warnings/`. The
scheduler prints the warnings of all modules when the compilation went through (`Scheduler.printWarnings`).

## Test convention (see `spice-add-test` skill)

- An error is asserted by an **`exception.out`** file in the test case dir containing the expected message. The runner
  fails the case if no error is raised when `exception.out` exists.
- Warnings are asserted by a **`warning.out`** file (one warning message per line).
- Use `python test/run-tests.py --update-refs` to capture the exact current message text, then review it. Add both a
  triggering `source.spice` and the expectation file.
- Unit tests of a stage can assert on the diagnostics directly (see `resolve-test.spice` for `hasError(location, text)`).

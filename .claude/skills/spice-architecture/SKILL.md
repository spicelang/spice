---
name: spice-architecture
description: Orientation map of the Spice compiler codebase — the layers (base, source, diag, syntax, modules, sema, codegen, link, tools, driver), the compilation pipeline (loader → collector → preparer → body checker → SIR → code generator → optimizer → object emitter → linker), the key file for each stage and the rules for imports between layers. Use when navigating the compiler, deciding where a change belongs, or understanding how a stage feeds the next.
---

# Spice compiler architecture

The compiler is self-hosted: it is written in Spice and lives in `src/`. It is built by a released Spice compiler (the
stage0 compiler, see the `spice-build` skill). Imports of compiler files use the `@/` prefix (e.g.
`import "@/syntax/ast/ast-store";`), which resolves relative to the main source file `src/main.spice`. The compiler emits LLVM IR through
the LLVM C API bindings of the `llvm` package and uses TPDE through the `tpde` package
([spicelang/packages](https://github.com/spicelang/packages)). They are declared in `src/spice.toml`, pinned in
`src/spice.lock` and installed into `src/spice_packages` (see the `spice-build` skill), and imported with
`import "@/spice_packages/llvm/llvm" as llvm;`.

The stages are described in `media/specs/compile-stages.md`, the import rules between the layers are checked by
`tools/check_layering.py`.

## Principles

- **One decision, one place.** Every semantic decision (overload choice, conversions, copy/move/drop, vtable slots) is made
  once, in `sema`, and recorded in the SIR. `codegen` consumes it and never looks anything up.
- **Immutable artifacts per stage.** A stage reads the artifacts of the earlier stages and produces its own.
- **Ids, not pointers or strings.** `FileId`, `ModuleId`, `NodeId`, `Symbol`, `TypeId`, `DeclId`, `SirId`, ... are dense
  32-bit ids. Names are interned (`src/base/interner.spice`). Strings are only built for output.
- **No global state.** All state of a compilation hangs off the `CompileContext` (`src/driver/context/compile-context.spice`).
- **Diagnostics are data.** Components report `Diagnostic` values to an `IDiagnosticSink`. They never print or exit.
- **Layers are a DAG**, checked in CI by `tools/check_layering.py`.

## Layers (`src/`)

A layer may import any lower layer (and `@/spice_packages/...` like std imports). The table of exceptions is in
`tools/check_layering.py` (run `python tools/check_layering.py src`). File and function size budgets
(~1,200 / ~150 lines) are reported as warnings.

| Layer | Dir | Purpose |
|-------|-----|---------|
| L0 | `src/base/` | arena, interner, ids, id-indexed vectors, hashing, small containers, concurrency, manifest (`spice.toml`) reader |
| L1 | `src/source/` | `SourceManager` (file id → buffer + line table), `Span`, locations, snippets |
| L1 | `src/diag/` | `Diagnostic`, `DiagnosticEngine` (policies), renderer, message catalog (generated, `diagnostics.def`) |
| L2 | `src/syntax/` | lexer, parser (hand-written), AST (generated from `ast.def`), `IAstVisitor`, AST dot printer, literal decoding |
| L3 | `src/modules/` | import resolution, module loader, `ModuleGraph` (SCCs, orders), runtime module catalog, file system abstraction |
| L4 | `src/sema/` | semantic analysis, see below |
| L5 | `src/codegen/` | `llvm/` (SIR → LLVM IR), `opt/` (pass pipelines), `emit/` (LLVM and TPDE object emitters), `abi/`, `mangle/`, `target/` |
| L6 | `src/link/` | linker command builders per platform, external linker runner, archiver, bitcode linker |
| L7 | `src/tools/` | `format/` (the `format` command), `lint/` (the `lint` command), `viz/` (dependency graph dot) |
| L8 | `src/driver/` | CLI, option resolver, host abstractions, `CompileContext`, the `Scheduler`, commands, stats, progress, dump observers |

`src/main.spice` is the entry point: it parses the command line, resolves the options and runs the command.

### `sema` components (in dependency order)

| Dir | Purpose |
|-----|---------|
| `types/` | `TypeStore` (interned types), `TypeId`, qualified types, type printer, type relations |
| `model/` | declarations (`FunctionDecl`, `StructDecl`, ...) and instances, `ConstValue`, the operator rule table (generated from `ops.def`) |
| `names/` | module scope, member tables, lexical scopes, export tables, lookup |
| `collect/` | declaration collector (per module) |
| `resolve/` | type expression and signature resolution, struct layouts |
| `ops/`, `overload/`, `instantiate/`, `consteval/` | operator queries, overload resolution and generic inference, instance worklist (monomorphization), constant folding |
| `members/`, `lifetime/` | implicit default members, interface conformance, vtable layout; init/move state, escaping-reference checks |
| `check/` | the body checker: statements, expressions, calls, builtins (`builtins.def`), inline asm, lambdas, switch |
| `lower/` | SIR → SIR: drop elaboration, implicit member bodies |
| `sir/` | SIR nodes (generated from `sir.def`), store, printer (`--dump-sir`), verifier |
| `warnings/`, `dump/` | unused-symbol warnings; symbol table, type registry and instance dumps |

`codegen` may import only `sema/types`, `sema/model` and `sema/sir` (read-only) from `sema`, never `sema/check`,
`sema/overload` or `sema/instantiate`.

## Pipeline and orchestration

`src/driver/pipeline/scheduler.spice` (`Scheduler.runFrontEnd`) runs the stages for a compilation. Read it first:

1. **Load** (`modules/loader/module-loader.spice`): lex + parse each module (`syntax/`), discover its imports, build the
   `ModuleGraph`. `PipelineHooks.afterFrontEnd` (`driver/pipeline/pipeline-hooks.spice`) runs the declaration collector
   for every module as soon as it is parsed.
2. **Middle end** (`PipelineHooks.runMiddleEnd`): merge the names of the imports, prepare the declarations (signatures,
   layouts), check the bodies in rounds over the instance worklist, check the exports, elaborate drops, lower the implicit
   members, verify the SIR (debug builds).
3. **Dumps** that need the middle end (`--dump-symtab`, `--dump-types`, `--dump-instances`, `--dump-sir`,
   `--dump-dependency-graph`) run behind it; `--abort-after-dump` ends the compilation there.
4. **Back end** (`driver/pipeline/back-end.spice`): per module in post-order (dependencies first), serial or on a thread
   pool, see `media/specs/parallel-backend.md`: code generator → IR optimizer (`codegen/opt`) → object emitter
   (`codegen/emit`). With LTO, `back-end-lto.spice` runs the pre-link optimizer, the bitcode linker and the post-link
   optimizer instead. With ThinLTO (`-lto=thin`), `back-end-thin-lto.spice` serializes the modules after the thin pre-link
   optimizer and runs the ThinLTO code generator of the `llvm` package.
5. **Link** (`driver/pipeline/link-step.spice`, `link/`): object files → executable, library or archive.
6. **Finish**: warnings (or lint findings), `--dump-stats`.

Commands (`build`, `run`, `test`, `lint`, `format`, `install`, `uninstall`) live in `src/driver/commands/` and
`src/tools/`. The CLI is declared in `src/driver/cli/cli-declaration.spice`.

## Notes

- Spice has no exceptions. The `DiagnosticEngine` decides when the pipeline stops (see the `spice-diagnostics` skill).
  Internal compiler errors are panics.
- The generated files (`src/syntax/ast/*`, `src/sema/sir/*`, `src/diag/codes.spice`, `src/sema/model/ops-*`,
  `src/sema/check/builtin-data.spice`) start with `// Generated by src/gen/... - do not edit`. Edit the definition
  (`ast.def`, `sir.def`, `diagnostics.def`, `ops.def`, `builtins.def`) and run `python src/gen/generate.py`.
- Unit tests are `#[test]` functions next to the code (`*-test.spice`), run by `python test/run-tests.py` as
  `CompilerTests.BuiltinTests`.
- `media/specs/` holds design notes for language features — useful background before changing semantics.
- To see any stage's output for a file, use the `spice-dump` skill (`-ast`, `--dump-symtab`, `--dump-types`, `--dump-sir`,
  `-ir`, `-s`).

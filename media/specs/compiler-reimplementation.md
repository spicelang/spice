# Compiler re-implementation plan

This document plans a complete re-implementation of the Spice compiler (`src/`). The goal is a compiler that is easier to
keep correct and to extend: clear components, one place for each semantic decision, and no hidden coupling between
stages. Compile performance must stay at least as good as today. The new compiler must keep all existing tests green and
keep all existing functionality.

It is a re-architecture that ports the existing behavior, not a clean-room rewrite. The test suite pins exact error
texts, warning orders and LLVM IR text (see [the test contract](#31-the-test-contract)). So the rules are moved into new
components, but the order in which they run, and the output they produce, are kept.

## Table of contents

1. [Summary](#1-summary)
2. [Current state](#2-current-state)
3. [Constraints](#3-constraints)
4. [Target architecture](#4-target-architecture)
5. [Components in detail](#5-components-in-detail)
6. [Cross-cutting concerns](#6-cross-cutting-concerns)
7. [Use of Spice language features](#7-use-of-spice-language-features)
8. [Keeping the tests green](#8-keeping-the-tests-green)
9. [Migration plan](#9-migration-plan)
10. [Work packages for AI agents](#10-work-packages-for-ai-agents)
11. [Risks and mitigations](#11-risks-and-mitigations)
12. [Alternatives considered](#12-alternatives-considered)
13. [Decisions](#13-decisions)
14. [Appendix A: legacy to new mapping](#appendix-a-legacy-to-new-mapping)
15. [Appendix B: SIR node catalog](#appendix-b-sir-node-catalog)
16. [Appendix C: glossary](#appendix-c-glossary)

## 1. Summary

The compiler is 51,297 lines of Spice in 92 files. Most of its complexity comes from five structural decisions, not
from individual bugs:

1. **Semantic results are stored on the AST.**
   - Every expression node has a vector of types, indexed by the generic manifestation (`manIdx`, 283 uses).
   - About 25 more per-manifestation vectors (`FctCallData`, `DeclStmtData`, cleanup lists, …) are filled by the type
     checker and read by the IR generator.
2. **Generic instantiation copies scopes.**
   - Every manifestation deep-copies its scope subtree.
   - The copies hold pointers that have to be patched up afterwards.
   - Type identity includes a `Scope*`, so copying a scope creates new types.
3. **Type checking is a fixpoint.**
   - A prepare and a check mode are followed by whole-file re-visits, which repeat until no file requests another one.
   - Import cycles are handled by guard flags and a global sweep instead of an SCC computation.
4. **Semantic decisions are split between the type checker and the IR generator.** The IR generator re-runs overload
   resolution, decides copy vs. move vs. memcpy, and re-derives conversions and cleanups. Operator rules exist twice
   (`op-rule-manager.spice` and `op-rule-conversion-manager.spice`), and default-member bodies exist twice.
5. **There are no layers.** The directory import graph is cyclic (`ast` ↔ `typechecker`, `symboltablebuilder` ↔
   `irgenerator`, `model` ↔ `irgenerator`, …). Two god objects (`SourceFile`, `GlobalResourceManager`) and ten
   process-wide `ACTIVE_*` singletons connect everything.

The plan fixes the five root causes like this:

| Root cause                     | Replacement                                                                                                                                                               |
|--------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Semantic state on the AST      | An immutable AST. Semantic results live in the **Spice IR (SIR)**, a typed intermediate representation with one body per function instance.                                                 |
| Scope copies per manifestation | **Instances** `(DeclId, [TypeId])` with substitutions. Lexical scopes are built while checking an instance body.                                                          |
| Pre/post fixpoint, re-visits   | **Demand-driven instantiation** with a deterministic, round-based worklist. Each body is checked exactly once.                                                            |
| Decisions split sema/IRG       | **All** semantic decisions are made in sema and written into the SIR as explicit nodes. Codegen is a mechanical SIR → LLVM lowering. Operator rules come from one table. |
| No layers, global state        | **Eight layers** with an enforced dependency DAG. One `CompileContext` (CC) object is passed explicitly, with no singletons.                                                  |

The migration builds the new compiler in `src-next/`, next to the legacy compiler in `src/`, which stays the production
compiler until cutover. A **differential harness** compares both compilers on every test case, the whole std and the
compiler sources. Each phase has an exit gate that is measured by the existing test suite. A **ratchet** prevents
regressions of test cases that already pass.

Everything a user observes stays the same: program behavior, diagnostics, IR, assembly, formatter and linter output.
Dumps of compiler internals (AST, symbol table, type registry, …) follow the new data model, and their refs change. The
open GitHub issues are fixed directly in the new compiler, not in the legacy one. Cutover happens when the complete test
suite, the bootstrap fixed point and the performance budget are green for the new compiler.

## 2. Current state

### 2.1 Size and hot spots

| File                                             |  Lines | Notes                                                                    |
|--------------------------------------------------|-------:|--------------------------------------------------------------------------|
| `typechecker/type-checker.spice`                 |  8,165 | one struct; Spice requires all methods of a struct in the struct's file  |
| `irgenerator/ir-generator.spice`                 |  7,847 | one struct, same reason                                                  |
| `ast/ast-nodes.spice`                            |  3,948 | 78 node kinds, plus constant folding and control-flow analysis           |
| `parser/parser.spice`                            |  2,939 | also allocates type ids, evaluates literals, registers strings           |
| `source-file.spice`                              |  1,991 | pipeline driver, import graph node, name registry, LLVM state, dumps     |
| `driver.spice`                                   |  1,763 | CLI declaration, option resolution, run-binary, 13 unit tests            |
| `typechecker/op-rule-manager.spice`              |  1,547 | operator rule tables (rebuilt per `TypeChecker` instance)                |
| `symboltablebuilder/qual-type.spice`             |  1,372 | type API that also triggers instantiation and lowers to LLVM             |
| `irgenerator/op-rule-conversion-manager.spice`   |  1,298 | the same operator rules again, as `isComb` chains                        |

- There are 2,091 functions. 47 of them have 100 or more lines and 9 have 200 or more. The longest are
  `OpRuleManager.initRules` (494 lines), `TypeChecker.visitFctCall` (349) and `IRGenerator.visitFctCall` (347).
- 578 functions return `Any`, which heap-boxes every non-trivial visit result.
- `cliOptions.` is used 603 times in 16 files. Every pass can read every option.
- `abortWithError` (print and `exit`) has 42 call sites, some of them on back-end worker threads.

### 2.2 Root causes in detail

**R1: semantic state on the AST.** Passes write these annotations onto AST nodes:

- `symbolTypes[manIdx]`, plus `data[manIdx]` of `FctCallData`, `VarAccessData`, `DeclStmtData`, `ReturnStmtData`,
  `TernaryExprData`, `ForeachLoopData` and `ErrPropagationData`.
- Per-call and per-operator data: `argInfos`, `opFct[manIdx][opIdx]`, `lhsDtorFct` and `rhsMoveCtor`.
- Cleanup and instantiation data: `resourcesToCleanup`, `instantiatedStructs`, `fieldCopyCtors` and `returnedLocals`.
- Control-flow and layout flags: `compileThenBranch`, `unreachable`, `coversAllEnumItems`, `emitVTable` and
  `actualSize`.

Even the parser adds type ids, compile-time values and attribute targets. `customItemsInitialization` allocates
per-manifestation slots for 20 node kinds. The AST file imports 14 middle-end modules. The same node is shared by all
manifestations, so the semantic state of one instance is reached through a mutable cursor (`CompilerPass.manIdx`). The
IR generator even overwrites `manIdx` temporarily for field default values.

**R2: instantiation by scope copy.**

- `Scope.copyChildScope` and `deepCopyScope` copy symbols, captures, registries and children for every function, struct,
  interface and union manifestation, and for every optional-parameter arity.
- The copied `SymbolTableEntry.scope`, `Function.bodyScope` and `declNode` pointers stay stale until the managers patch
  them.
- `CompilerPass.changeToScope` rewrites `scope.parent` on every scope entry, so the shape of the scope graph depends on
  time. It is also a latent data race in the parallel back end.
- `bodyScope` is part of type identity, so a struct type before and after manifestation are different `Type*`.

**R3: the fixpoint type checker.**

- PRE runs bottom-up over the dependencies and POST runs top-down. POST repeats whole-file visits while
  `reVisitRequested` is set. Five call sites set the flag, including any lookup cache miss in `matchFunction`.
- The loop has no iteration cap.
- Struct manifestations are re-checked on every re-visit.
- Cycles are handled by the guards `typeCheckerPreRunning` and `typeCheckerPostRunning`, the `dependsOn` BFS over path
  strings, the `haveAllDependantsBeenTypeChecked` gate and a global sweep.
- Runtime modules are loaded in the middle of type checking. They change the source file list while the sweep iterates
  over it.

**R4: the back end re-derives semantics.** The IR generator itself does the following (line numbers in
`ir-generator.spice`):

- It re-runs overload resolution for ctors, copy ctors and dtors (`lookupFunction`, e.g. :1114, :2262-2290, :6585,
  :6793, :6884, :7009, :7083).
- It decides the semantics of struct assignment (:942-1175) and raises `COPY_CTOR_REQUIRED` from the back end (:1124).
- It re-matches arguments to parameters and chooses conversions (:4448, :4586-4640, :6102, :6179-6224).
- It builds cleanup paths for jumps by walking AST parents (:6399-6440).
- It desugars foreach (:2533-2725) and lowers `Result`/error propagation (:4237-4296).
- It decides linkage, vtable layouts and thunks.

Unreachability is tracked twice: `stmt.unreachable` in the type checker and `blockAlreadyTerminated` in the IR
generator. A bug fix in copy, move or dtor semantics regularly has to touch both stages. That pattern runs through many
of the recent fixes.

**R5: duplicated rules.**

- Operator typing is written twice, in two different encodings.
- The question "are these types equal or compatible" has about ten partial implementations:
  - `TypeChainElement ==`, `Type.matches`, `QualType ==` and `QualType.matches`;
  - `haveSameBodyScopes`, `GenericType.checkTypeConditionOf` and `type-matcher.spice`;
  - the function, struct, interface and union managers.
- There are two inconsistent `hashQualType` functions.
- Runtime function signatures exist in three places: the std source, type checker name lists and
  `std-function-manager.spice`.
- The function prologue is copy-pasted four times (main, function, lambda, implicit function).
- `struct-`, `interface-` and `union-manager.spice` are near clones.

**R6: no layering.**

- Cycles exist between `ast`, `symboltablebuilder`, `typechecker`, `model`, `irgenerator` and `global`.
- `Type.toLLVMType` lives in the type model and imports name mangling and `SourceFile`.
- `QualType.getStruct` calls the struct manager, so a getter can trigger instantiation.
- `sizeof` in the type checker needs LLVM's data layout.
- `SourceFile` combines six roles. `GlobalResourceManager` owns allocators, caches, timers, the linker, the error
  manager and freestanding hooks, and installs the `ACTIVE_*` singletons. So there can be only one compilation per
  process: the formatter creates and destroys a full resource manager, including LLVM initialization, for each file.

**R7: errors terminate the process.** Lexer and parser errors call `exit()`. Semantic errors are recorded on a global
error manager. These are the rules that the new compiler has to keep:

- Only the first hard error is kept.
- Soft errors are deduplicated by code location and flushed as one `UNRESOLVED_SOFT_ERRORS` block.

But the mechanism prevents reuse by a language server or by unit tests, and prevents error recovery.

**R8: performance smells.** These are fixed by design in the new compiler:

- `Any` boxing on every visit.
- String keys on hot paths, for example `"fct:" + codeLoc`, signature-keyed manifestation maps and `"struct:Name"`
  scope names.
- A builtin dispatch that compares strings.
- Operator tables that are rebuilt for each checker, and a scan of all files for operator overloads.
- An O(n) `orderIndex` loop per symbol insert.
- Error snippets that re-read the source file from disk.
- An LLVM context, builder and target machine created for every source file, even for lint.
- A second copy of the source text in the `Reader`.
- One heap-allocated `children` vector per AST node.

### 2.3 What works and is kept

- The **hand-written lexer and recursive descent parser**, including their accepted language and their error messages.
  The speculative lookahead rules are kept, so that exactly the same programs parse.
- **Hash-consed types** (`TypeRegistry`), **block allocation** (`BlockAllocator`), and the **ordered maps** where order
  is visible in the output.
- The **parallel back end** and its determinism rules (`media/specs/parallel-backend.md`), including the serial linker
  input order.
- The **diagnostic catalog**: the `SemanticErrorType` codes (128), the warning kinds (22), the message prefixes and
  the rendering format.
- The **test runner** (`test/run-tests.py`), which uses the compiler as a black-box process. The
  **benchmark suite** (`benchmark/run-benchmarks.py run --compiler NAME=PATH …`) can already compare several compilers.
- The **package-based LLVM and TPDE bindings** (`src/spice.toml`).

## 3. Constraints

### 3.1 The test contract

There are 1,029 reference test cases in 11 suites, plus 67 builtin `#[test]` unit tests in 19 files under `src/`.
`run-tests.py` compares these artifacts:

| Reference                                      | Count               | Comparison                                                                                   | What it pins                                                                                                                                                                        |
|------------------------------------------------|--------------------:|----------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `cout.out`                                     | 514                 | exact stdout of the compiled program                                                         | behavior                                                                                                                                                                           |
| `exception.out`                                | 417                 | exact text from the first `[Error\|` header                                                  | error codes, prefixes, messages, code snippet and marker, **which error is reported first**                                                                                         |
| `ir-code*.ll` (O0 to Oz, OS and arch variants) | ~290 files, 31.9k lines | exact text after removing ` dso_local ` and `!DIFile` lines (debug cases); x86_64 hosts only | value and block names (e.g. `cond.true.L6C14`), instruction and alloca order, function and declaration order, globals (`@anon.string.N`), attribute groups, metadata numbering |
| `exit-code.out`                                | 36                  | exact                                                                                        | behavior                                                                                                                                                                           |
| `warning.out`                                  | 24                  | exact, ordered, main file only                                                               | warning texts and order                                                                                                                                                             |
| `assembly-*.asm`                               | 16                  | exact, not on GitHub Actions                                                                 | back end and target                                                                                                                                                                 |
| `syntax-tree.dot`                              | 9                   | exact                                                                                        | node kinds, child order, node ids `L<line>C<col>_<Kind>`                                                                                                                            |
| `symbol-table.json`                            | 9                   | exact                                                                                        | scope tree incl. expression scopes (`expr:L19C20`), symbol order and states                                                                                                         |
| `type-registry.out`                            | 7                   | exact                                                                                        | the set of interned types (sorted names)                                                                                                                                            |
| `format.out`                                   | 7                   | exact, plus idempotence                                                                      | formatter                                                                                                                                                                           |
| `lint.out`                                     | 4                   | exact, exit code                                                                             | linter                                                                                                                                                                              |
| `debug.out`                                    | 4                   | GDB transcript (local only)                                                                  | debug info                                                                                                                                                                          |
| `dependency-graph.dot`                         | 2                   | exact                                                                                        | module graph traversal                                                                                                                                                              |
| `cache-stats.out`                              | 1                   | exact                                                                                        | lookup-cache hit and miss counters, i.e. the cache implementation                                                                                                                   |

There are more checks on top of the reference files:

- Every case must run through all stages without a crash or a sanitizer report.
- 121 cases set flags in a `// TEST:` header (`--target`, `--freestanding`, `--backend=tpde`, `-lto`, `-g`, …).
- CI runs Linux x86_64 and aarch64, Windows x86_64 and macOS aarch64, then `bootstrap.py`. The bootstrap requires a
  bit-identical fixed point, so the compiler must be deterministic.
- ASAN, coverage, nightly benchmarks and the docs examples check (`tools/check_doc_examples.py`) run as separate
  workflows.

**What this means for the rewrite:**

- **About 260 cases only pass with byte-identical LLVM IR.** The new codegen must reproduce the legacy lowering
  recipes: names, order and attributes (see [8.3](#83-byte-identical-ir)).
- **417 cases pin the diagnostic order.** "First hard error wins" and the soft-error blocks mean that the new checker
  must visit constructs in the legacy order and bail out at the same points.
- The **white-box dumps** (`syntax-tree.dot`, `symbol-table.json`, `type-registry.out`, `dependency-graph.dot`,
  `cache-stats.out`, 28 cases) serialize compiler internals. They are **allowed to change** (decision
  [D2](#13-decisions)). The new compiler dumps its own data model, and these refs get new versions (see
  [8.6](#86-white-box-dumps)).
- The 67 builtin unit tests call internal APIs (`Driver`, `SourceFile`, `GlobalResourceManager`, …). They are
  **ported** to the equivalent new APIs, test by test (see [8.5](#85-builtin-unit-tests)). They cannot run unchanged
  against code that no longer exists.

### 3.2 Constraints from Spice as the implementation language

The compiler is self-hosted and built by the pinned stage0 compiler (`.github/stage0-version`). It is bumped from 0.30.1
to 0.30.2 in [#1887](https://github.com/spicelang/spice/pull/1887) (decision [D3](#13-decisions)). That leads to these constraints:

| Constraint                                                                                             | Consequence for the design                                                                                                                                                                 |
|--------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| All methods of a struct have to live in the file of the struct                                         | No big structs. Each component is several small structs, one per file, plus free functions. They share state through explicit context structs. File budget: about 1,200 lines.           |
| A type has to be declared before use within a file (no forward declarations); cycles across files work | One struct per file. Reference across layers by **integer ids**, not by pointers to types of another layer. This breaks import cycles.                                                    |
| Globals can only be primitives                                                                         | No singletons. Everything hangs off an explicitly passed `CompileContext`.                                                                                                                 |
| Pointers cannot be hashed                                                                              | Dense **integer ids** and id-indexed vectors instead of `UnorderedMap<long, …>` keyed by addresses.                                                                                         |
| No exceptions                                                                                          | `Result<T>` for operations that can fail (IO, module loading, linking), and a `DiagnosticEngine` for compile errors. Only the driver exits.                                                |
| No virtual dispatch through plain structs                                                              | `switch` over node kinds on hot paths. Interfaces where pluggability is needed (emitters, sinks, observers).                                                                                |
| Lambdas cannot safely capture state                                                                    | Callbacks are small structs that implement an interface.                                                                                                                                    |
| Default methods of generic interfaces are not supported                                                | Generic interfaces have no default methods. Default traversal is on non-generic visitor interfaces.                                                                                         |
| `<` cannot be overloaded, no static methods                                                            | Explicit `compare` functions for sorting. Free functions for constructors of ids.                                                                                                          |
| Reference fields must be bound from a variable                                                         | Prefer pointers or ids for long-lived context fields.                                                                                                                                       |
| Members of a type that a generic from another module instantiates have to be `public` (spike, WP 1.1)  | Element types of `Vector<T>`, `IdVec<T>` and friends get `public` ctors, dtors and members, also in `impl/` directories. A non-`public` member is not exported, and linking the instance fails.      |
| Only stage0 features are available                                                                     | Stage0 0.30.2 supports `T&&` and `move` ([#1881](https://github.com/spicelang/spice/pull/1881)) and parameter names in interface signatures ([#1864](https://github.com/spicelang/spice/pull/1864)). Newer language features need another stage0 bump. See [decision D3](#13-decisions).                    |
| The bootstrap requires a fixed point                                                                   | No output can depend on pointer values or hash-map iteration order. Iteration order comes from ids or ordered containers.                                                                  |
| LLVM C API limits                                                                                      | No `dso_local`, no moving of instructions (allocas are hoisted by inserting at a marker), no `createMethod` debug info, no module summary. These stay as they are.                         |

### 3.3 Properties of the Spice language that the design exploits

| Language property                                                                                  | Design consequence                                                                                                                                                                                |
|----------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Structs, interfaces, unions, enums, aliases, generic types, functions and globals exist only at module level. Methods are defined outside the struct (`p Car.drive()`). | One declaration pass per module collects everything without looking at bodies. It can run in parallel per module.                                                                                 |
| Every function, procedure and method has explicit parameter and return types (`f<T>`, `p`).          | Checking a body only needs **signatures**, never another body. So each body is checked independently and exactly once. There is no global fixpoint.                                              |
| Inference is local: `dyn` declarations, inline lambda result expressions.                            | Inference stays inside one body. There is no cross-function constraint solving.                                                                                                                  |
| Generics are monomorphized. Template lists are explicit, constraints are lists of types (`type T int\|long`). | An instance is the key `(DeclId, [TypeId])` in a memo table. Constraints are checked when an instance is created.                                                                                |
| Type names are lexically distinct (capitalized `TYPE_IDENTIFIER`).                                   | The parser keeps telling declarations from expressions with cheap token probes.                                                                                                                  |
| Control flow is structured: no `goto`; `break`, `continue`, `fallthrough` and `return` are structured exits. | Definite initialization, move state and drop elaboration run on a **structured** SIR. No CFG is needed, and the legacy block structure and block names are preserved for free.                   |
| The compiled language has no exceptions.                                                            | No unwind paths or landing pads. Cleanups only run on structured exits, and functions stay `nounwind`.                                                                                           |
| Interfaces are used only through pointers and references. Vtables exist per (struct, interface).     | Vtable layout is computed once, when a struct instance is resolved.                                                                                                                              |
| Union fields are trivially copyable.                                                                 | No lifetime handling inside unions, only tag checks.                                                                                                                                             |
| Imports are explicit at the top of a file. Cycles only exist between declarations.                   | The module graph is known before semantic analysis. SCCs matter only for signature resolution, not for body checking.                                                                            |
| Operators are overloaded only through named functions (`op.plus`, …).                                | Operator resolution is a lookup in the primitive rule table, followed by an overload lookup by a fixed name in an index built once.                                                             |
| `unsafe` is a lexical block.                                                                         | "Unsafe allowed" is a flag of the checking context.                                                                                                                                              |
| Visibility is per file (`public`).                                                                   | One export table per module, built once.                                                                                                                                                         |

## 4. Target architecture

### 4.1 Design principles

- **P1: one decision, one place.** Every semantic decision is made exactly once, in sema, and recorded explicitly. This
  covers overload choice, conversions, copy/move/drop, cleanups, vtable slots and linkage. Later stages consume these
  decisions and never re-derive them.
- **P2: immutable artifacts per stage.** A stage produces an artifact, for example tokens, the AST, declarations,
  instances, SIR, an LLVM module or an object file. Later stages only read it. No stage writes into the artifact of an
  earlier stage.
- **P3: ids, not pointers or strings.**
  - Cross-component references are dense 32-bit ids: `FileId`, `ModuleId`, `NodeId`, `Symbol`, `TypeId`, `DeclId`,
    `InstanceId`, `LocalId` and `SirId`.
  - Identifiers and names are interned once.
  - Strings are only built for output: diagnostics, mangling and dumps.
- **P4: explicit context, no global state.** All state hangs off one `CompileContext` (CC). Several compile contexts per
  process are possible, which the formatter, language-server and test use cases need.
- **P5: small structs, one responsibility per file.** About 1,200 lines per file at most, and about 150 lines per
  function at most. Both are checked in CI as warnings.
- **P6: diagnostics are data.** Components report `Diagnostic` values to a sink. Rendering and the decision to stop
  belong to the driver. The rendered text is byte-identical to the legacy text.
- **P7: layers are a DAG, enforced in CI.** A component imports only components of lower layers, and only through
  their façade files.
- **P8: observable outputs stay, internals may change.** Everything a user observes stays identical: program behavior,
  diagnostics, IR, assembly, formatter and linter output. Dumps of compiler internals follow the new data model (D2).
  The core data model never bends to the legacy dumps.
- **P9: port behavior, re-home structure.** The order of checks, the bail-out points and the lowering recipes are
  ported from the legacy code. The structure around them is new.

### 4.2 Pipeline

```mermaid
graph TD;
    CLI["driver: CLI + option resolver"] --> CC["CompileContext (CC)"];
    CC --> Load["modules: load root module"];
    Load --> Parse["syntax: lex + parse (per module)"];
    Parse --> Imports["modules: resolve imports, discover modules (worklist)"];
    Imports --> Parse;
    Imports --> Graph["modules: ModuleGraph + SCCs"];
    Graph --> Collect["sema/collect: declarations per module"];
    Collect --> Names["sema/names: export tables + merge"];
    Names --> Sigs["sema/resolve: signatures, layouts (SCC order, lazy across cycles)"];
    Sigs --> Bodies["sema/check: body checking rounds, instance worklist"];
    Bodies --> Runtime{"runtime module needed?"};
    Runtime -- yes --> Load;
    Bodies --> Finalize["sema: per-module finalization (soft errors, warnings, inference check)"];
    Finalize --> Lower["sema/lower: desugar, default members, drop elaboration"];
    Lower --> Verify["sema/sir: verifier (debug builds)"];
    Verify --> Codegen["codegen/llvm: SIR → LLVM per module (parallel)"];
    Codegen --> Opt["codegen/opt: pass pipeline (LTO: pre-link, link, post-link)"];
    Opt --> Emit["codegen/emit: LLVM or TPDE object emitter"];
    Emit --> Link["link: external linker / archiver"];
```

Dumps (`--dump-ast`, `--dump-symtab`, `--dump-types`, `--dump-ir`, …) and stage timers are **observers** of the stage
artifacts. They are not code inside the stages.

### 4.3 Layers and components

The final layout after cutover is shown below. During the migration the same tree lives in `src-next/`.

```
src/
├── main.spice                 entry point: constructs the driver, nothing else
├── base/          L0  arena, interner, ids, id-indexed vectors, hashing, small containers, timer, concurrency,
│                      process/file-system helpers, manifest (spice.toml) reader
├── source/        L1  SourceManager (FileId → buffer + line table), Span, location formatting, snippet extraction
├── diag/          L1  Diagnostic, DiagnosticEngine (policies), renderers, message catalogs (generated)
├── syntax/        L2  token, lexer, ast (generated), parser/*, literal decoding, IAstVisitor, AST dot printer
├── modules/       L3  import resolution (pure), module loader, ModuleGraph (SCC, orders), module attributes,
│                      runtime module catalog
├── sema/          L4
│   ├── types/         TypeStore (interned), QualType, type printer, TypeRelations, ITargetLayout (interface)
│   ├── model/         declarations (FunctionDecl, StructDecl, …) and instances (FunctionInstance, …); the read-only data that sema and
│   │                  codegen share: the operator rule table `OpRuleTable` with `LoweringKind`/`OperandPrep` (generated from `ops.def`),
│   │                  `ConstValue` and `ConstPool` (decision of 6a.0: codegen may not import `sema/ops` and `sema/consteval`)
│   ├── names/         module scope, member tables, lexical scopes, export tables, lookup
│   ├── collect/       declaration collector (per module)
│   ├── resolve/       type expression resolver, signature resolver, struct layouts, cycle handling
│   ├── ops/           queries on the operator rule table (the table itself is in `sema/model`)
│   ├── overload/      candidate index, argument matching, scoring, generic inference
│   ├── instantiate/   instance memo tables + round-based worklist
│   ├── consteval/     constant folding (`ConstValue` and `ConstPool` are in `sema/model`)
│   ├── members/       implicit default members, interface conformance, vtable layout, union checks
│   ├── lifetime/      init/move state tracker, escaping-reference checks, temporaries
│   ├── check/         body checker: statements, expressions, calls, builtins, inline asm, lambdas, switch
│   ├── lower/         SIR → SIR passes: foreach/`!`/Result desugaring, default member bodies, drop elaboration
│   ├── sir/           SIR nodes (generated), builder, printer (`--dump-sir`), verifier
│   ├── warnings/      unused-symbol and other warnings
│   └── dump/          symbol table, type registry and cache statistics dumps (white-box, see 8.6)
├── codegen/       L5
│   ├── target/        TargetInfo, data layout (implements ITargetLayout)
│   ├── abi/           call signature lowering (sret, coercion), per target
│   ├── mangle/        Itanium-style name mangling of instances
│   ├── llvm/          CodegenUnit, type lowering, function/expr/stmt/call/builtin/op emitters, cleanups,
│   │                  vtables + thunks, lambdas, runtime declarations, test main, debug info, metadata
│   ├── opt/           pass pipelines, sanitizers, coverage, LTO
│   └── emit/          IObjectEmitter, LLVM emitter, TPDE emitter
├── link/          L6  linker command builders per platform (pure), external linker runner, archiver, bitcode linker
├── tools/         L7  format/, lint/ (rules), viz/ (dependency graph dot)
└── driver/        L8  cli/, options/ (resolver), host/ (real clock, file system, LLVM), context/, pipeline/ (scheduler), commands/ (build, run, test, lint,
                       format, install, uninstall), stats/, progress/
```

**Allowed dependencies:** each layer may import any lower layer. Imports within a layer go through the
sub-component's façade. The exceptions are listed in this table:

| Component             | May import                                                                                                                                                                                      |
|-----------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `base`                | std and packages                                                                                                                                                                                 |
| `source`, `diag`      | `base`; `diag` also `source`                                                                                                                                                                      |
| `syntax`              | `base`, `source`, `diag`                                                                                                                                                                          |
| `modules`             | + `syntax`                                                                                                                                                                                       |
| `sema/*`              | + `modules`. Internal order: `types` → `model` → `names` → `collect`/`resolve` → `ops`/`overload`/`instantiate`/`consteval` → `members`/`lifetime` → `check` → `lower`; `sir` is used from `check` onwards; `dump` and `warnings` read everything. |
| `codegen/*`           | `sema/types`, `sema/model`, `sema/sir` (read-only), lower layers. **Never** `sema/check`, `sema/overload`, `sema/instantiate`.                                                                       |
| `link`                | `base`, `diag`, `codegen/target`                                                                                                                                                                  |
| `tools/format`        | `syntax` only                                                                                                                                                                                    |
| `tools/lint`, `tools/viz` | `syntax`, `modules`, read-only sema views                                                                                                                                                    |
| `driver`              | everything                                                                                                                                                                                       |

The table lives in `tools/check_layering.py`. That script checks every `import "@/…"` line and fails CI on a
violation. The file and function size budgets (10.2) are reported as warnings.

The script reads the points the table leaves open like this:

- Components of the same tier of the sema order (`collect`/`resolve`, `ops`/`overload`/`instantiate`/`consteval`,
  `members`/`lifetime`) may import each other, and the `codegen/*` components may import each other.
- `tools/format` may import `syntax` and the layers below it. `tools/lint` and `tools/viz` may additionally import
  `modules` and the read-only sema views `sema/types`, `sema/model`, `sema/names` and `sema/sir`.
- `sema/sir` may import `sema/types` and `sema/model`. Only `sema/check`, `sema/lower`, `sema/dump`, `sema/warnings`
  and `codegen/*` may import it.
- Imports from `@/spice_packages/` count like std imports in every layer, `base` included (decision of WP 1.2c: `base/manifest` uses the
  `manifest` package). Files directly in `src-next/` belong to the driver layer.
- The façade rule is not checked.

### 4.4 Core data model

**Ids and storage.**

- Every id is a single-field struct (for example `type TypeId struct { unsigned int index }`), so the type checker
  catches mixed-up ids. Phantom-typed generics would avoid one struct per id kind. Whether stage0 supports them is
  checked in a spike in phase 1.
- `IdVec<T>` is a dense vector indexed by an id.
- `Arena<T>` is the typed successor of `BlockAllocator`.
- `Interner` maps strings to `Symbol` ids. All maps on hot paths are keyed by ids.

**Source.**

- `SourceManager` reads each file once and keeps a line-start table.
- `Span { FileId file; unsigned int start; unsigned int stop }` is 12 bytes. It replaces the 40-byte `CodeLoc`, which is
  copied into every token and node.
- Line and column are computed on demand.
- Formatting helpers reproduce the legacy strings: `L<line>C<col>`, pretty paths, the snippet with a `^^^` marker.

**AST (syntax only).**

- The 78 node kinds of today stay, including the precedence-level expression nodes with operand and operator lists.
  The language does not change, and the formatter depends on the kinds. `syntax-tree.dot` is expected to stay the
  same, but as a white-box dump it is allowed to change (D2).
- Every node has a header `{kind, NodeId id, Span span, NodeId parent}`, typed child fields, and a child range into a
  per-module child array instead of a heap-allocated `children` vector.
- No semantic fields. Literal values, type ids, attribute evaluation, string registration and scope pointers are
  removed from the parser and the nodes. The parser keeps only syntactic facts, for example "this data type is in a
  parameter position", which the formatter and checker need.
- `NodeId` is dense per module and assigned in creation order. That replaces the global `nodeToNodeId` hash map.
  Sorting by `(ModuleId, NodeId)` reproduces the legacy parse order where order is visible (anonymous symbol order,
  dtor order).
- Node definitions are **generated** from `syntax/ast/ast.def`: kind enum, structs, `accept`, child iteration, kind
  names, visitor interface with defaults, and the destruct switch. Adding a node kind then means editing one
  definition, not twelve places (see [6.6](#66-code-generation-of-boilerplate)).

**Types (`sema/types`).**

- `TypeStore` interns structural keys and returns `TypeId`. The type kinds are:
  - `Prim(kind)`, `Ptr(TypeId)`, `Ref(TypeId, rvalue)`, `Array(TypeId, size)`;
  - `Fn(ret, params, hasCaptures)`;
  - `Struct(StructInstanceId)`, `Interface(InterfaceInstanceId)`, `Union(UnionInstanceId)`, `Enum(DeclId)`;
  - `Generic(GenericParamId)`, plus `Dyn`, `Invalid` and `Unresolved`.
- Identity is integer equality. No `Scope*` is part of identity: nominal types are identified by their instance.
- `QualType { TypeId type; QualifierBits quals }` is 8 bytes. The seven bools of `TypeQualifiers` become one bitset
  with a single implementation of merge and hash.
- Derived properties are cached per `TypeId`: base type, "contains generics", "trivially copyable", "trivially
  destructible" (the last two are filled by `sema/members`).
- `TypeRelations` is the **single** module for identity, matching (`matchesType`, `matchesQual`), the conversions that need no rule
  table (`getCommonConversion`, which returns a conversion kind and an error code, the checker reports it) and generic
  unification (`unify(candidate, requested, mapping)`). The casts and the operator rules stay in `sema/ops`. It replaces the ten partial implementations listed in R5.
- Size, alignment and field offsets (`sizeof`, `alignof`, `offsetof`) are computed in `sema/types/target-layout` from the scalar
  layouts of `ITargetLayout` and the element lists of `IAggregateShapes`. That interface
  is implemented by `codegen/target` and passed into sema by the driver. So sema needs no LLVM module.

**Declarations and instances (`sema/model`).**

- Declarations are immutable after collection:
  - `FunctionDecl` (name, owner type, template params, params with optional flags, return type expression, attributes,
    AST node), `StructDecl`, `InterfaceDecl`, `UnionDecl`, `EnumDecl`, `AliasDecl`, `GlobalVarDecl`, `ExtDecl` and
    `GenericParamDecl`.
- Instances are created on demand and keyed by `(DeclId, [TypeId])`:
  - `FunctionInstance`: substituted signature, mangled name (lazy), flags (`used`, `virtual`, vtable slot, attributes)
    and `SirBodyId`.
  - `StructInstance`: field types, the method table, implemented interface instances, vtable layout and default
    members.
  - `InterfaceInstance` and `UnionInstance`.
- An optional-parameter arity is a separate `FunctionInstance` of the same declaration, as it is today, but without
  copying a scope.
- Each declaration keeps its instances in creation order (`Vector<InstanceId>`). Codegen emits them in this order
  (see [8.3](#83-byte-identical-ir)).
- Mutable analysis results are kept in side tables owned by sema, not in the declarations. Examples are `used` flags,
  lifecycle state and capture access types. The side tables are frozen before the back end, which then only reads
  them.

**Names (`sema/names`).**

- The module scope holds one entry per top-level name, `Symbol → DeclId`.
- Member tables per struct, interface, union and enum declaration map `Symbol → member`.
- `ExportTable` per module.
- The `NameRegistry` of a module is its own names plus the merged imports. It keeps the legacy rules:
  - each imported name is registered as `import::name` and as `name`;
  - a bare name that two imports expose becomes ambiguous and is recorded for the error message;
  - the module's own names win.
- It is built once, in dependency order, as a sorted flat table.
- Lexical scopes for locals are created **while checking an instance body**. They live with that body's SIR, not in a
  global scope tree.
- Captures are recorded explicitly by the lambda checker, not as a side effect of lookup.

**Spice IR (SIR, `sema/sir`).**

- There is one `SirBody` per function instance, lambda, global initializer and field default value (the body of a lambda is reached through its `Lambda` node, not through an instance). Nodes are allocated in a
  per-module arena.
- The SIR is **structured**: it mirrors the syntax of statements, so the LLVM block structure and names stay the same.
  But every implicit operation is explicit:
  - resolved callees (`InstanceId`), virtual call slots, conversions with a kind;
  - copy, move and drop operations with their instance;
  - temporaries with their destruction points, cleanups attached to scope exits and jumps;
  - folded constants, pruned branches, union tag checks, error propagation and lifetime markers.
- Each node carries the `Span` of its AST origin. Debug locations, block names and diagnostics come from it.
- See [Appendix B](#appendix-b-sir-node-catalog) for the node set.

### 4.5 Ownership and lifetimes

```
CompileContext, CC (driver/context)        lives for one compilation
├── ResolvedOptions                         immutable slices: FrontendOptions, SemaOptions, CodegenOptions,
│                                           LinkOptions, DumpOptions, ToolOptions
├── SourceManager, Interner                 append-only
├── DiagnosticEngine                        collects, applies policies, renders through the driver
├── ModuleGraph                             Module[ModuleId]: path, flags, attributes, AST arena, deps, exports
├── SemaContext                             TypeStore, decl/instance tables, name registries, rule tables,
│                                           lookup caches, SIR arenas per module, side tables
├── BackendContext                          TargetInfo; CodegenUnit per module (LLVM context/module/builder/
│                                           target machine created lazily when the back end starts)
├── Linker
└── observers                               StageTimers, StatsCollector, ProgressReporter, DumpSinks
```

- AST arenas live until the end of sema. They can be released earlier once the dumps have run, and the
  formatter frees them per file.
- A SIR arena is freed after its codegen unit is emitted. That keeps peak memory close to today's, even with many
  instances.
- LLVM resources are created when the back end starts, so `lint`, `format` and sema-only runs never initialize them.

## 5. Components in detail

Each component description lists what it is responsible for, its main types, the legacy code it replaces, and any notes
that matter for compatibility or performance. A complete file mapping is in
[Appendix A](#appendix-a-legacy-to-new-mapping).

### 5.1 `base`

- **Responsibility.** Infrastructure that knows nothing about the compiler:
  - `Arena<T>`;
  - `Interner` (open addressing, `Symbol` ids, stable `const char*` views);
  - `IdVec<T>` and `SmallVec`;
  - `hashMix`, `hashPointer` and the `combineHashes` of the std; maps keyed by an id use `IdMap`;
  - `ConditionalLock` and `ParallelSection` (kept as they are);
  - `Timer`, process execution, file system helpers, the `spice.toml` reader.
- **Replaces.** `util/block-allocator`, `util/memory`, `util/custom-hash-functions`, `util/lookup-cache` (the generic
  part), `util/concurrency`, `util/system-util`, `util/manifest`, `util/save-and-restore` and `util/common-util`.
- **Notes.** `unsafe` is confined to `base` and the LLVM glue in `codegen/llvm`. Micro-benchmarks for the interner and
  the arena run as `#[test]` functions with timing output.

### 5.2 `source`

- **Responsibility.** `SourceManager` (reads a file or a string once, line-start table, UTF-8 aware column computation
  as in `Reader`), `Span`, the location formatters used by diagnostics, dumps and block names, and snippet extraction.
- **Replaces.** `reader/reader.spice`, `reader/code-loc.spice` and `ASTNode.getErrorMessage`. The snippet is now cut
  from the cached buffer instead of re-reading the file.
- **Notes.** The legacy pretty path depends on the global `ROOT_SOURCE_FILE_PATH`. It becomes a field of the
  `SourceManager`, set by the driver.

### 5.3 `diag`

- **Responsibility.**
  - `Diagnostic { Severity, Family, code, Span, message, withSnippet }`, where `Family` is one of Lexer, Parser,
    Semantic, Compiler, Linker, Cli, Warning or Lint. Three more fields carry what legacy kept in the class of
    a diagnostic: `soft` and `immediate` (semantic errors) and `rule` (lint findings, which have the rule id where the others
    have the prefix).
  - `IDiagnosticSink`.
  - `DiagnosticEngine`, which implements the legacy policies:
    - lexer, parser, CLI and compiler errors are fatal;
    - for semantic errors the first hard error wins;
    - soft errors are collected for the whole compilation (legacy has one `ErrorManager`) and deduplicated by span start;
    - at a checkpoint, all soft errors collected so far are flushed into one `UNRESOLVED_SOFT_ERRORS` block;
    - warnings are deduplicated per module.
  - Renderers for the exact legacy texts (`[Error|Semantic] <loc>:\n<prefix>: <message>\n\n<snippet>`, the colored
    `[Warning]` lines, lint findings).
- **Catalogs.** `SemanticErrorType`, `ParserErrorType`, `CompilerErrorType`, `CliErrorType`, `LinkerErrorType`,
  `LexerErrorType` and `CompilerWarningType`, with their prefixes, are generated from `diag/diagnostics.def`.
- **Replaces.** `exception/*`, `util/compiler-warning.spice`, and the soft/hard logic in `SourceFile`.
- **Notes.** Nothing calls `exit()` except `driver/main`. A component that hits a fatal error reports it and returns
  `Result` errors upwards, or a poisoned value. The pipeline stops at the next checkpoint. That is the point where the
  legacy compiler aborted, so the output is the same.

### 5.4 `syntax`

- **Lexer.**
  - Works on the `SourceManager` buffer. A token is `{TokenType kind, Span span}`; the text is sliced on demand, there
    is no `String` per token.
  - Keyword lookup uses a switch on the length followed by a comparison, as today.
  - Comments stay in the token stream, as today, and the parser reads the comment-free index. A separate side array of
    trivia tokens was not built in WP 2.2: the formatter (WP 2.6) can take the comments from the stream.
  - `>>` and `<<` keep their legacy treatment: the lexer always merges them and the parser splits them. The splitting moves
    into one helper, `TokenCursor`, that WP 2.3 writes. The lexer has no such helper.
  - A `Token` has two more fields than `{kind, span}`: the range of its text, because the text of a literal or a comment
    differs from its span (see the results of WP 2.2).
- **Parser.**
  - The same grammar functions, split by area into separate structs and files that share a `ParserState` struct (one
    struct per file is the language constraint): `decl-parser`, `stmt-parser`, `expr-parser`, `type-parser`,
    `attr-parser`, `lookahead` (the speculative `is…Ahead` probes, unchanged).
  - The 14 binary precedence functions become one precedence-table-driven loop. It builds the same node kinds with the
    same operand and operator lists, so the AST stays identical.
  - Literal decoding (numbers with range checks, char and string escapes) moves into `syntax/literal`. That module is
    called by sema, which turns literals into `ConstValue`s. The legacy parser reports some literal errors as parser
    errors, for example "base prefix without digits". Those checks stay in the parser so that the error family and
    timing stay the same.
  - The parser returns `ParseResult { AstModule, Vector<Diagnostic> }`. In legacy mode the driver stops on the first
    error, which reproduces today's output. Error recovery is a later, opt-in improvement.
- **AST.** Generated nodes (see [4.4](#44-core-data-model)), `IAstVisitor` (a non-generic interface with a
  default-traversal method per node, used by tools), `forEachChild`, and the AST dot printer (`ASTVisualizer`). Its output is
  expected to stay the same, because the node kinds stay, but it may change (D2).
- **Replaces.** `lexer/*`, `parser/*`, `ast/*`, and the parse-time parts of `GlobalResourceManager` (`astNodeAlloc`,
  `nodeToNodeId`, `compileTimeStringValues`, `getNextCustomTypeId`).
- **Notes.**
  - Type ids are no longer assigned by the parser. `sema/collect` assigns them (decision of WP 4.3a: at collect time, so a dependency gets the lower ids, see the results of 4.3a). Legacy ids start at
    256 and follow parse order across files, and the `core.compiler.fixedTypeId` attribute is applied the same way.
  - Removing `children` vectors and `Any` makes parsing cheaper. The target is at least 1.3× the legacy parse
    throughput.

### 5.5 `modules`

- **Responsibility.**
  - `resolveImport(importPath, importer, roots) → Result<ResolvedImport>`. It is pure and unit-tested with a fake file
    system (`IFileSystem`). It covers the `std/`, `@/` and relative roots, the "no `..`" rule, symlink containment with
    the `spice_packages` exception, and platform and architecture suffixes.
  - The module loader (dedup by canonical path).
  - `ModuleGraph` with ordered dependency lists, dependants, Tarjan SCCs (cached, computed again after an edge or module is added, see the results of WP 3.3b), and the legacy traversal orders
    (front end, PRE, POST and back end, see [8.4](#84-diagnostic-and-warning-order)).
  - Module attributes (`core.compiler.alwaysKeepOnNameCollision`, `core.compiler.warnings.ignore`, `core.compiler.requiresOs`, …).
  - The runtime module catalog: which type and function names need which `std/runtime/*_rt` module. It is data,
    not string lists spread over the type checker.
- **Replaces.** `importcollector/*`, the graph parts of `SourceFile` (`dependencies`, `dependants`, `dependsOn`, the
  guard flags), and `global/runtime-module-manager.spice`.
- **Notes.** Runtime modules are still requested lazily by sema, because the set of loaded modules is visible in the IR
  and in the dependency graph. A request runs the loader, the parser, `collect` and `names` for the new module. The new
  module is appended to the graph in a defined position, the same as in legacy.

### 5.6 `sema/types`, `sema/model`, `sema/names`

- These are described in [4.4](#44-core-data-model). They replace `symboltablebuilder/{type, type-chain, qual-type,
  type-qualifiers, super-type, symbol-table, symbol-table-entry, scope, scope-handle, capture, lifecycle}`,
  `global/type-registry`, `global/type-name-disambiguator`, `model/*`, and the name registry parts of `SourceFile`.
- `TypeNameDisambiguator` becomes a deterministic pass: all type names are claimed once, ranked by type id, after
  collection. That also removes the known non-determinism noted in `parallel-backend.md`.

### 5.7 `sema/collect` and `sema/resolve`

- **Collect.** One declaration collector per module. It registers every top-level declaration in the module scope and
  the export table, checks duplicates and redeclarations, and processes attributes. It assigns type ids, mirroring the
  legacy parser order. It replaces `SymbolTableBuilder` and the declaration half of PRE (`prepareFctOrProcDef`,
  `visitStructDefPrepare`, …).
- **Resolve.**
  - The type expression resolver turns AST data types into `QualType`s. It covers modifiers, qualifiers, array sizes
    from const globals, aliases and generic coverage. It replaces `visitDataType`, `visitBaseDataType` and
    `visitCustomDataType`.
  - The signature resolver computes the parameter and return types of every function declaration, the field types of
    every struct declaration, and generic constraints.
  - Resolution is lazy and memoized. An import cycle that references a struct before it is resolved gets an opaque
    type on demand, as `assignDeferredOpaqueType` does today. Its fields are filled in when its resolution completes.
    Resolution of by-value struct recursion through fields reports the legacy error.
- **Order.** Signatures are resolved in the legacy PRE order: dependencies first, source order within a module. Errors
  found while resolving are reported in the same order as before.

### 5.8 `sema/ops`, `sema/overload`, `sema/instantiate`, `sema/consteval`

- **ops.** One rule table, `ops.def`, generated into Spice (WP 5a.3). A row is keyed by `operator × lhs kind × rhs kind` (the
  `TypeKind`s after the removal of reference wrappers, `INVALID` as rhs of a unary operator) and has this shape:
  `result (a kind, or the whole type of an operand), flags, LoweringKind, OperandPrep`.
  - The checker uses the result and the flags `UNSAFE`, `KEEP_LHS_ENTRY`, `RHS_UNSIGNED` and `POINTS_TO_CHAR`. The sign policy of
    the operator is `applyIntegerSignedness` of legacy.
  - The SIR stores an `OpRuleId`, the index of the row in the order of `ops.def`.
  - Codegen switches over the `LoweringKind` (int add, FP add, pointer GEP, int compare, FP compare, string compare, ...). The
    signedness of a row (`nsw`, `sdiv`/`udiv`, `ashr`/`lshr`, the predicates) stays with the operand types, as in legacy.
    `OperandPrep` says how the operands are prepared: which one is converted and which one is evaluated first (the rhs, except for
    `LHS_FIRST`, the rows of a string and a function, and the `LHS_TO_*` conversions). The flag `SIGN_FROM_LHS` is codegen's too: `/=` and
    `%=` with two kinds take the signedness of the lhs for both.
  - The table is a value (`OpRuleTable`, in `sema/model` with the generated `ops-*.spice` files, so that codegen can read it), built once per compilation. It replaces `typechecker/op-rule-manager.spice` and the
    `isComb` chains of `irgenerator/op-rule-conversion-manager.spice`. The special cases that legacy checks before its table
    (pointer arithmetic, `ptr == unsigned long`, `string == char*`) are rows of their own with flags, so a key never has two rows.
  - Not table-driven: the casts. `getCastResultType` is `checkCast` (a verdict `OK`, `NEEDS_UNSAFE` or `REJECTED`, in the order
    of legacy), the table holds only its primitive part (`CAST` rows, result only). A cast is lowered by its `ConvKind` in the SIR,
    not by an `OpRuleId`. The assignment and the logical operators have rows for the type check only (`LoweringKind::NONE`).
  - Legacy quirks that the rows reproduce, to be filed as issues: `int <<= long` (and `&=`, `|=`, `^=`, `>>=`, and the same for
    `short`) is a `long`; `short >>= short` is always a logical shift; `/=` and `%=` with two kinds take the signedness of the lhs
    for both; `ptr -= int` negates after the conversion to `i64`, `ptr - int` before.
  - Operator overload lookup uses an index `opName → [FunctionDeclId]` that is built after collection. It replaces the
    scan over all source files.
- **overload.**
  - The candidate index `(owner, Symbol) → [FunctionDeclId]` replaces the linear scan over `scope.functions`.
  - Argument matching goes through `TypeRelations`. Specificity scoring is ported as it is: +1 constify, +100 const
    loss, +1000 implicit upcast, the rvalue-ref preference, and non-generic beats generic.
  - Binding rejections become hard errors only if nothing matches, as today.
  - The lookup cache is keyed by a **verified** key `(owner, name, this type, args with temporary flags, template
    hints, strictness)`: the hash is checked with full key equality, which fixes the hash-only cache and the missing
    `strictQualifierMatching` component.
  - It replaces `function-manager`, `struct-manager`, `interface-manager`, `union-manager` (one generic
    `NominalTypeMatcher`) and `type-matcher`.
- **instantiate.**
  - `instantiateFunction(decl, typeArgs)` and `instantiateStruct/Interface/Union(decl, typeArgs)` return an
    `InstanceId` immediately. They are memoized, and they enqueue new function bodies on the worklist.
  - **Round-based worklist.** Bodies are checked in rounds that mirror the legacy re-visit loop. Round *n* processes
    every pending instance, ordered by (module in legacy POST order, declaration in source order, instance creation
    order). Instances discovered in round *n* are checked in round *n + 1*. This reproduces the legacy creation order
    of manifestations, which determines the IR emission order, without whole-file re-visits.
  - Runtime module requests and the struct default-member decisions run at the legacy points within a round.
  - It replaces `reVisitRequested`, `alreadyTypeChecked`, `isNewlyInserted`, `STRUCT_DEFAULT_MEMBERS_DECIDABLE`, the
    dependants gate and the global sweep.
- **consteval.**
  - `ConstValue` is a **kind and the raw bits** (`int`, `short`, `long`, `byte`, `char`, `bool`, `double`, string id), not a
    union. The cross-member reads of legacy (for example the long value of an int constant) are masks and truncations of
    the bits, so the explicit conversion functions are the accessors (WP 5a.2). Strings get a new id per literal, like the
    legacy offsets, in one `ConstPool` per compilation.
  - Operator folding as pure functions (WP 5a.2), with the division by zero as a flag of the result. Division-by-zero
    checks, `if` pruning, `sizeof`/`alignof`/`offsetof` (through `ITargetLayout`), and const-global references belong to
    the checker work of 5a.4 and 5a.5.
  - It replaces `ASTNode.hasCompileTimeValue` and `getCompileTimeValue`, `CompileTimeValue`, and
    `compileTimeStringValues`.

### 5.9 `sema/members`, `sema/lifetime`

- **members.**
  - Decides which implicit ctor, copy ctor, move ctor and dtor a struct instance gets, with the legacy timing rules:
    the deferred decisions and the move ctor decided only on request.
  - Checks interface conformance and default-method inheritance, assigns vtable slots and thunks, and checks unions.
  - Answers `isTriviallyCopyable/Destructible/Constructible` (cached per `TypeId`).
  - Implements fields with manual lifetime (D8): the implicit members and the preambles of user-written ctors, copy
    ctors and dtors neither construct, copy nor destruct such a field. The struct manages it itself.
  - It replaces `TypeChecker.createImplicitDefaultMembers` and its relatives (TC:7010-7705),
    `visitStructDefCheck`/`visitUnionDefCheck`, `QualType.isTrivially*`, and `Struct.interfaceMethods`.
- **lifetime.**
  - A `LifetimeTracker` service that the body checker calls at the legacy points. It tracks the per-local state
    DECLARED, INITIALIZED or MOVED, anonymous temporaries with their destruction scope, captures with their access
    type, and the escaping-reference checks (`returnedLocals`, references to locals, capturing lambdas in fields or
    returns).
  - It reports diagnostics **inline**, at the same moment the legacy code did, so the "first hard error" stays the
    same.
  - It replaces `symboltablebuilder/lifecycle.spice`, TC:3527-3826 and TC:7937-8165.

### 5.10 `sema/check`

The body checker turns an AST body under a substitution into SIR. It is split into structs that share an
`FnCheckContext`. That context holds the current instance, the substitution, the lexical scope stack, the unsafe flag,
the loop and switch targets, and handles to the services.

| Struct (file)                                              | Legacy origin                                                                                                                                        |
|------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------|
| `StmtChecker` (`check/stmt-checker.spice`)                 | `visitDeclStmt`, `visitReturnStmt`, `visitIfStmt`, loops, `visitSwitchStmt`, `visitAssertStmt`, `visitUnsafeBlock`, …                                  |
| `ExprChecker` (`check/expr-checker.spice`)                 | assign, ternary, logical, bitwise, equality, relational, shift, additive, multiplicative, cast, prefix and postfix, atomic expressions                  |
| `CallChecker` (`check/call-checker.spice`)                 | `visitFctCall` (349 lines) split into ordinary, method, ctor, function-pointer and expression-based calls                                              |
| `InitChecker` (`check/init-checker.spice`)                 | struct instantiation, array initialization, default values                                                                                            |
| `BuiltinChecker` (`check/builtin-checker.spice`)           | 28 builtins, dispatched through a `BuiltinKind` resolved at parse or collect time (no string compare chain)                                           |
| `AsmChecker` (`check/asm-checker.spice`)                   | `typechecker/inline-asm.spice`                                                                                                                         |
| `asm-constraints` (`sir/asm-constraints.spice`)            | `typechecker/inline-asm.spice` (the parser of the constraints and the template, std only, read by the check and by the code generation) |
| `LambdaChecker` (`check/lambda-checker.spice`)             | lambda functions, procedures and expressions, captures                                                                                                |
| `ResultChecker` (`check/result-checker.spice`)             | `!` propagation, `Result<T>` rules, error trace origins                                                                                               |
| `IteratorChecker` (`check/iterator-checker.spice`)         | foreach protocol resolution (`getIterator`, `get`, `isValid`, `next`) and the decisions it implies                                                     |

- **Visit order and bail-outs are ported one-to-one.** Examples: the rhs is checked before the lhs for assignment,
  equality and relational operators; bodies are skipped after an unresolved condition; unreachable statements are
  skipped. The diagnostic order depends on this order. Each ported visit method keeps a comment with its legacy
  reference until cutover.
- Expression results are a concrete `TypedExpr { SirId node; QualType type; ValueCategory cat; flags }`, returned
  directly instead of through `Any`.
- `returnsOnAllControlPaths` moves to `check/control-flow.spice` (WP 5a.4, `ControlFlowAnalyzer`). It works on the checked SIR, so
  it can use resolved `noreturn` callees and folded conditions, and it serves both of its legacy uses: after each statement of a
  list the checker asks it, and a statement behind one that returns is not checked and gets the `Unreachable code` warning. The
  check for a missing return asks it for the whole body. **Deviation from legacy (decision of 5a.4):** legacy marks the
  statements on the AST in the prepare stage, where only literals, the builtin `panic` and the loops count, so code behind a call
  of a user `noReturn` function or behind an `if` with a folded condition is still checked and generated there. The legacy
  quirks of the analysis itself are kept (a `break` does not end the path, an `if` looks at its else branch only if the then
  branch returns, an assignment of `result` ends the path and stops the marking), but the marking reaches every nested list, where
  legacy reaches only those that its `&&` chains visit. A failed `return` stays in the block as a placeholder, so it still ends the
  path. See the deviations log.
- **The seam to the expression checker.** `StmtChecker` asks an `IExprChecker` (`check/typed-expr`): `checkExpr`,
  `checkConditionExpr` (the expression scope of a condition), `resolveDataType` and `checkAssignment` (`getAssignResultType` for
  a declaration and a return). The checker of 5a.5 implements it, and the tests of 5a.4 use a scripted one.
- **The expression checker of 5a.5** is split in files that share the context: `check/expr-checker` (dispatch of the AST kinds, `IExprChecker`), `check/binary-checker`,
  `check/unary-checker`, `check/atomic-checker`, `check/op-checker` (`ensureNoConstAssign`, `ensureUnsafeAllowed`, the rule lookup with the hard errors),
  `check/assign-rules` and `check/expr-util` (`ConstChain`, the division by zero check). The legacy order is kept: the right operand of an assignment, equality and
  relational operator first, the bool check of a ternary condition after both branches, the type of a cast before its operand, and no bail-out after a hard error
  (`FnCheckContext.hardError`, the engine keeps the first one). **Decisions of 5a.5:** (1) the result of an operator is a temporary and a place is a local, global,
  dereference or subscript (`TypedExpr.isTemporary` and `local`, no symbol table entry), see the deviations log; (2) a construct of a later package calls
  `FnCheckContext.markUnsupported`: the expression is unresolved, the rest of the body is checked, and the missing return check is skipped, so the hook can run on real programs
  while 5b to 5g are not there; the places are `// 5b`, `// 5c` and so on in the code; (3) the checked bodies live in `sema/sir/SirBodyTable` (a `SirStore` and the block of
  the body per instance, `FunctionInstance.body` is the id; a lambda has a body without an instance, the node `Lambda` holds the id, 5f.3), since `sema/model` may not import `sema/sir`; the main function has no instance, so its body is in the table only;
  (4) the hook runs in `PipelineHooks.afterFrontEnd` behind the preparation, for modules that are not std. The check of a std body needs calls, structs and generics.
- **`FnCheckContext`** (`check/fn-check-context`) holds the scope stack (the scope kinds that decide a check: loop nesting
  depth, case branch, unsafe block, the function of a `return`), the locals of the body with their lifecycle state, the services
  and the diagnostics helpers. A scope is closed with its block: `Block.locals` lists the locals that the scope declared.
- **Left to later work packages**, with the legacy order kept in `StmtChecker`: the struct no-args constructor and the unknown
  struct type of a declaration (5b, 5c), copy and move constructors and temporary stealing (5c), the return value optimization
  and the dangling return checks (5c, 5h), the capturing lambda that is returned (5f), the runtime module of an assert (5g), the
  cleanups at scope ends (5i), and foreach, switch and the anonymous block (5e, 5g). The scope queries (loop depth, case branch,
  unsafe block) see one body and go on in the parent context of a lambda body (`FnCheckContext.parent`, 5f.3), which reproduces that legacy also sees the scopes of the enclosing function.

### 5.11 `sema/lower`

These SIR → SIR passes produce no diagnostics. They run after a body has been checked successfully. A lambda body is a body of its own: the passes reach it through its `Lambda` node, and the entries of the body table are not one per function instance:

1. **Desugar.** foreach becomes the iterator protocol, keeping a `Foreach` node with explicit protocol calls so the
   legacy block layout (`foreach.head`, `foreach.body`, `foreach.tail`) is kept. `!` becomes a `Result` check and early
   return. Error trace push and reset are inserted where error return tracing is enabled.
2. **Implicit member bodies.** It synthesizes the bodies of the implicit ctor, copy ctor, move ctor and dtor, and the
   preambles of user-written ones: field-wise construction in field order, destruction in reverse order, and vtable
   pointer stores. Fields with manual lifetime (D8) are skipped. This replaces both legacy copies (TC:7726-7927 and IRG:6743-7110).
3. **Drop elaboration.** It attaches to every scope exit (block end, `break`, `continue`, `fallthrough`, `return`) the
   list of drops and frees. The order is the legacy dtor order: by declaration location, then node id. It also attaches
   per-expression temporary cleanups and lifetime markers. This replaces `resourcesToCleanup`,
   `temporaryDtorsToCall`, `generateScopeCleanupUpTo` and `getVarsGoingOutOfScope`.

A `SirVerifier` runs in debug builds after `lower`. It replaces `PostTypeCheckingVerifier`. It checks that every call
has a callee, every place has a type, every drop has a dtor instance and every jump has a target.

### 5.12 `codegen`

- **target.** `TargetInfo` (triple, CPU, features, data layout, reloc and code model). It is created once by the
  driver. It implements `ITargetLayout` for sema by using a data layout string, without a module.
- **abi.** `classifyReturn` (ported) and `classifyParam` (today parameters are passed as plain `toLLVMType`; this stays
  the same, and the function only gets the hook). The result is a `CallSignature` shared by definitions and calls.
- **mangle.** Ported `name-mangling.spice`, with instances as input. It moves out of `irgenerator/` because sema
  already needs mangled names, for example for runtime functions and predefined names.
- **llvm.** Each struct in its own file. They share a `FnEmitContext` that holds the builder, the current function,
  the alloca insert point, the address map from `LocalId` to a value, and the break and continue targets:
  - `CodegenUnit`: the LLVM context, module, builder and target machine of one module, created lazily.
  - `TypeLowering`: `TypeId → llvm::Type`, cached per unit. It replaces `Type.toLLVMType` and
    `SourceFile.typeToLLVMTypeMapping`.
  - `FunctionEmitter`: **one** prologue and epilogue for all function kinds, replacing the four copies.
  - `StmtEmitter`, `ExprEmitter`, `CallEmitter` (`declare if missing → sret → call → bind temporary`, once),
    `OpEmitter` (switches over the `LoweringKind`), `CleanupEmitter`, `VTableEmitter` (vtables, typeinfo, thunks),
    `LambdaEmitter`, `BuiltinEmitter`.
  - `RuntimeDecls`: declarations of libc functions, intrinsics and runtime functions. Runtime function ids are resolved
    from the runtime module's declarations, not hand-mangled.
  - `TestMainEmitter`, `DebugInfoEmitter`, `MetadataEmitter`.
- **opt, emit.** Ported `iroptimizer` and `objectemitter`. The backend choice moves from `SourceFile` into the
  pipeline.
- **Rule.** Codegen performs no lookups. Every callee, conversion, drop and layout comes from SIR or the model. That
  removes `symbolRegistryMutex` and the lookup-cache locks from the back end. Only the append-only `TypeStore` keeps a
  `ConditionalLock`, as a defensive measure. The SIR verifier checks that all needed types are interned before the back
  end starts.

### 5.13 `link`

- **Responsibility.**
  - The platform command builders are pure functions: `(LinkOptions, TargetInfo, inputs) → argv`. They are
    unit-tested with the legacy command lines as golden data.
  - The external linker runner (it finds gcc or clang, uses `-fuse-ld`) and the archiver.
  - Compiling additional C sources in the background.
  - The bitcode linker for LTO.
  - The libm request becomes a flag in the SIR, collected after sema, instead of a mutex-protected call from workers.
- **Replaces.** `linker/*`.

### 5.14 `tools`

- **format.** It depends on `syntax` only: tokens, trivia and AST kinds. It does not need a compile context with LLVM or the
  linker, so formatting a directory does not create one compiler instance per file anymore. It replaces `formatter/*`.
- **lint.** The rules (naming convention, too many parameters, cyclomatic complexity) operate on the AST, as today.
  The lint command keeps running sema first, because semantic errors are reported by `lint` today. Rules that need
  types get a read-only sema view.
- **viz.** The dependency graph dot output works over `ModuleGraph`. The AST dot output is in `syntax`.

### 5.15 `driver`

- **cli.** The declaration of subcommands and flags with `std/io/cli-parser`. All flags stay, with the same names and
  help texts.
- **options.** `OptionResolver` is a pure function from parsed flags and the host environment to `ResolvedOptions`. It
  ports `Driver.enrich`, `finalizeOptions` and `resolveRelocAndCodeModel`. The ad-hoc "set explicitly" booleans become
  `Optional<T>`. The resolver is unit-tested (it ports the 13 driver tests). LLVM calls such as triple normalization go
  through `ITargetQueries`, so tests can fake them.
- **context.** `CompileContext` (CC, see [4.5](#45-ownership-and-lifetimes)).
- **pipeline.** A `Scheduler` runs the stages over the `ModuleGraph` in the legacy orders. It owns the checkpoints
  where fatal diagnostics stop the pipeline, the `--abort-after-dump` handling, the serial vs. parallel back end
  decision (same rules as today), and the deterministic `concludeCompilation` order. It replaces the `run*` methods and
  the guard flags of `SourceFile`.
- **commands.** `build`, `run`, `test`, `lint`, `format`, `install` and `uninstall` as separate structs, each driving
  the pipeline differently.
- **stats, progress.** `--dump-stats` (same JSON format v1), the compile progress bar, stage timers. They are observers
  of the scheduler.

## 6. Cross-cutting concerns

### 6.1 Diagnostics

- Components never print. Every message is a `Diagnostic`. The renderer reproduces the legacy text character for
  character, including the snippet logic of `ASTNode.getErrorMessage`. It has these parts:
  - 20 characters of context;
  - no cutting inside an identifier;
  - trimming;
  - the `^` marker length;
  - the line number prefix.
- The family-specific headers stay: `[Error|Lexer]`, `[Error|Parser]`, `[Error|Semantic]`, `[Error|Compiler]`,
  `[Error|Linker]` and `[Error|CLI]`.
- Panics remain internal compiler errors. Their output (`Program panicked at`) is not a compile error.
- **Policy objects** encode when to stop: fatal-at-first for lexer and parser errors, first-hard-wins for semantic
  errors, soft-flush at module checkpoints. They live in the engine, not in the stages, so a language server can use a
  collect-all policy later without changing a single stage.

### 6.2 Determinism

- All output order comes from ids or ordered containers, never from hash-map iteration or pointer values. That covers
  IR, dumps, diagnostics, the linker command line and the object file order.
- Instance creation order, type id order, anonymous symbol order (`(ModuleId, NodeId)`) and string literal numbering
  (`@anon.string.N`, per unit in emission order) are defined explicitly. Each is tested by the differential harness.
- Type name disambiguation is computed once, after collection. It no longer depends on back-end scheduling.
- Object file names are derived from the path of the source file below its root (subdirectories of the output dir, decided with
  the owner in 7.2). Legacy has no race here (`reserveObjectFileStem` numbers the names under a mutex), but its numbers depend on the
  order of the creation of the source files. The paths are planned before the back end starts. The link command lines of programs
  with imports differ from legacy by the paths of the object files (deviations log).

### 6.3 Parallelism

- **At cutover.** The back end runs in parallel exactly as today (`-j`, serial for LTO, dumps, a single file and
  `--test-mode`). Because codegen performs no lookups (5.12), the shared state during the back end is read-only, apart
  from the defensive `TypeStore` lock.
- **Enabled later** by the architecture, but not required for cutover:
  - lexing and parsing per module in parallel, while discovering imports from a worklist, with diagnostics re-ordered
    deterministically;
  - per-module declaration collection;
  - body checking of independent instances. Monomorphization only reads signatures, but deterministic instance ids
    need care.

### 6.4 Memory

- Arenas per module: AST, child arrays and SIR. Global arenas hold types, declarations and instances. Nothing is freed
  individually.
- AST nodes keep no heap containers. Children and lists live in per-module arrays and are referenced as `(start,
  count)` ranges.
- A SIR arena is released after its unit is emitted (serial back end) or after the parallel batch. LLVM modules are
  released after emission, as today.

### 6.5 Performance budget

Performance is measured with the existing benchmark suite: `benchmark/run-benchmarks.py run --compiler legacy=…
--compiler next=…` followed by `compare --baseline legacy --candidate next`.

| Measure                                                    | Budget at cutover                                    |
|------------------------------------------------------------|------------------------------------------------------|
| Instructions: self-compile (compiler sources, `-O0`)       | ≤ legacy, with a target of −20 %                     |
| Instructions: compile benchmarks (`benchmark/compile`)     | ≤ legacy                                             |
| Peak RSS, one job                                          | ≤ legacy + 10 %                                      |
| Runtime and size of the emitted binaries                   | identical, because the IR is identical               |
| Test suite wall time                                       | ≤ legacy                                             |
| Per stage (`--dump-stats`)                                 | parse ≤ legacy, sema ≤ legacy, IR generation ≤ legacy |

These are the reasons to expect the new compiler to be faster:

- no `Any` boxing;
- id-keyed maps instead of string keys;
- no whole-file re-visits;
- no scope deep copies;
- interned names for builtins and scopes;
- operator tables built once;
- an overload candidate index;
- no file re-reads for snippets;
- no per-file LLVM setup for front-end-only commands;
- O(1) symbol order indexes.

These are the costs: SIR construction, and the indirection through side tables. Each phase measures its stage against
legacy. A phase does not pass its exit gate if its stage regresses.

### 6.6 Code generation of boilerplate

Python generators in `tools/gen/` produce Spice code from declarative definitions. A generator parses and validates its
definition and derives the facts the output needs, for example default values and groupings, in Python. The Spice text
itself comes from [Jinja2](https://jinja.palletsprojects.com/) templates in `tools/gen/templates/`
(`<name>.spice.j2`), which read like the code they produce. `tools/gen/templating.py` holds the shared environment, and
`tools/gen/templates/_file-start.j2` and `_macros.j2` the parts that every generated file needs (header, imports, enums).
The only dependency is Jinja2, pinned in `tools/gen/requirements.txt` (`pip install -r tools/gen/requirements.txt`). The
generated files carry a `// Generated by tools/gen/… - do not edit` header and are committed, so the stage0 build needs no
extra step. CI runs `python tools/gen/generate.py --check`.

`tools/gen/generate.py` is a small driver. Each generator is a module `tools/gen/gen_<name>.py` with `NAME` and
`generate(root) -> {path: content}`. The driver writes the files or, with `--check`, fails if one is missing or stale.
Outputs must be below `src-next/` and start with the generated header. The CI job `next-tooling` runs the check.

| Definition                      | Generates                                                                                                                                   |
|---------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------|
| `syntax/ast/ast.def`            | `AstNodeKind` and its names, node structs with typed child fields and child ranges, `AstStore` (`add<Kind>`, `get<Kind>`), `collectChildren`, `acceptAstNode`, `IAstVisitor` with defaults. The dot printer is written by hand; there is no destruct switch (WP 2.1) |
| `sema/sir/sir.def`              | `SirKind`, node structs, the `SirStore` with `add<Kind>`/`get<Kind>`, `collectSirChildren`, the one-line text printer (WP 5a.1). The header field is `valueType`, because `type` is a keyword. The verifier skeletons follow with 5i |
| `diag/diagnostics.def`          | error and warning enums, their prefixes, the code counts and a test that visits every code                                                  |
| `sema/model/ops.def`            | the operator rule tables for sema (result kind and flags) and the `LoweringKind` mapping for codegen                                        |
| `sema/check/builtins.def`       | the name of every builtin and its counts of template types and arguments (`BuiltinInfo`), checked against `enum BuiltinKind` of `sir.def` (WP 5b.2) |

**Trade-off.** A generator is one more tool to maintain, and Jinja2 is a dependency of the tooling. In exchange, adding a
language construct needs about four edits instead of about twelve: definition, parser rule, checker, emitter. The
Python of a generator is the parser and the derived facts, and the output of each file is readable in its template.

### 6.7 Unit testing

Each component gets `#[test]` unit tests next to its code, which today exist only for driver and utility code:

- lexer token streams;
- parser fragments into AST dumps;
- `TypeStore` interning;
- `TypeRelations` tables;
- overload scoring cases;
- the instantiation order;
- `ConstValue` folding;
- mangling and ABI classification;
- linker command lines;
- the option resolver;
- module resolution over a fake file system.

They run in `CompilerTests.BuiltinTests` as today. The test count must not go below the 67 legacy tests (see
[8.5](#85-builtin-unit-tests)).

## 7. Use of Spice language features

### 7.1 Features the new code uses

| Feature                                                           | Use in the new compiler                                                                                                                                                            |
|-------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Interfaces with default methods                                   | `IAstVisitor` (default traversal for tools), `IDiagnosticSink`, `ITargetLayout`, `ITargetQueries`, `IFileSystem`, `IObjectEmitter`, `ILinkerDriver`, `IStageObserver`, `IProgressReporter` |
| Generic structs (`type T dyn`)                                    | `Arena<T>`, `IdVec<T>`, `Worklist<T>`, `MemoCache<K, V>`, `SmallVec<T>`                                                                                                               |
| Constrained generics (`type T int\|long\|…`)                      | numeric helpers in `consteval` and `syntax/literal`                                                                                                                                  |
| Enums + `switch`                                                  | node kinds, SIR kinds, `LoweringKind`, conversion kinds, diagnostic codes, stage ids, builtin kinds. Every `switch` over a kind has `default: panic(…)`, and a generated unit test visits every kind. |
| Tagged unions                                                     | `ConstValue` replaces the emulated untagged `CompileTimeValue`. The runtime tag check turns silent misreads into panics.                                                            |
| `compose`                                                         | node headers, SIR node headers, option slices composing `ResolvedOptions`                                                                                                           |
| `const` methods and `const` references                            | read-only APIs: the AST after parsing, `TypeStore` queries, declaration tables after collection, the SIR after lowering                                                            |
| `public` visibility                                               | façade discipline. Visibility is per file, so the layering checker enforces that only façade files are imported across components. Internals live in `impl/` subdirectories, as in the std. |
| `Result<T>` and `err<T>`                                          | IO, module loading, option resolution, target creation, linking. Errors travel up to the driver.                                                                                    |
| RAII (ctor and dtor)                                              | scope guards for lexical scopes, diagnostic context, timers and locks                                                                                                               |
| `#[test]`, `--build-mode test`                                    | unit tests per component (see 6.7)                                                                                                                                                   |
| Attributes                                                        | `#[ignoreUnusedReturnValue]`, `#[core.compiler.noReturn]` for the fatal helpers                                                                                                      |
| `heap`, `unsafe`                                                  | only in `base` (arenas, interner) and the LLVM glue                                                                                                                                  |
| `std/os/thread-pool`, `recursive-mutex`, `atomic`                 | parallel back end (as today)                                                                                                                                                        |
| Packages (`spice.toml`, Spice Shaker)                             | the `llvm`, `tpde` and `manifest` packages as today. Later, `syntax` and `sema` can be published as a package for a language server.                                                |
| `T&&` and `move` (stage0 0.30.2)                                  | moving arenas, vectors and results without copies                                                                                                                                    |

### 7.2 Language limits and how the design works around them

See [3.2](#32-constraints-from-spice-as-the-implementation-language).

- The "methods in the struct's file" rule is turned into an advantage. It forces small, cohesive structs, and the
  `FnCheckContext`, `FnEmitContext` and `ParserState` structs make the shared state explicit.
- Ids instead of cross-layer pointers avoid the forward-declaration problem and import cycles at the same time.

### 7.3 Spikes in phase 1

Some idioms have to be confirmed against the stage0 compiler before they are used widely. Each spike is a small
`#[test]` program:

- phantom-typed generic ids (`type Id<T> struct { unsigned int index }` with an unused `T`);
- generic `IdVec<T>` holding structs with `heap` fields;
- an interface with default methods implemented by a generic struct;
- a tagged union with eight members in a hot loop, to measure the cost of the tag check;
- one struct per file with mutual imports between those files (the expected pattern in `sema/check`);
- performance of `switch` dispatch vs. interface dispatch on 78 kinds.

The results are recorded in this document. An idiom that stage0 does not support is replaced before phase 2 starts.

**Split of WP 1.2.** WP 1.2 is too large for one PR (10.2), so it is delivered in three: **1.2a** `Id<T>`, `IdVec<T>`,
`SmallVec<T>`, `Arena<T>`, `IMemoryManager`, hashing, the string helpers and the test helpers; **1.2b** the `Interner`;
**1.2c** concurrency, `Timer`, process and file system helpers, the manifest reader and their tests.

**Results (WP 1.2a).**

- `Arena<T>` is typed: `reserve()` returns a `T*`, and the dtor destructs every object as `T`. The legacy `BlockAllocator<Base>`
  destructed everything as `Base`, which made a pool of different node types leak members. The legacy test that mixed two
  types in one allocator is ported as two arenas (`testArenaMixedAlignment`). The other three tests keep their facts.
- `SmallVec<T>` keeps four elements inline and the rest in a heap `Vector<T>`. Spice has no value parameters for generics,
  so the inline capacity is a constant. It is meant for trivially copyable elements.
- `buildVersionInfo()` of `common-util` needs the `llvm` package, so it is not part of `base/strings`. It moves to the
  driver layer (phase 3).
- `Id<T>` cannot be a key of the std `UnorderedMap`: the table calls `hash()` from the std module, which cannot see an
  overload of the compiler, and `IHashable` would add a vtable pointer to the 4-byte id. `IdMap<K, V>` wraps
  `UnorderedMap<unsigned int, V>`, takes `Id<K>` and keys the table by the index, so mixed-up ids are still rejected. Hot-path
  maps use it. The `Interner` of 1.2b brings its own open-addressing table.
- `hashQualType` and the other hash functions that depend on legacy types are not ported. Of the generic ones, only `hashMix`
  and `hashPointer` are. `hashCombine64` is not ported: the new compiler combines hashes with `combineHashes` of the std, to
  reuse it. That changes the hash values, so a map order that shows up in a dump differs, which the white-box refs (8.6)
  allow. `test-util` has no `#[test]` function of its own (the count of 1 in 8.5 is the helper
  library), so it is ported as is. `SaveAndRestore` is not part of 1.2a.

**Results (WP 1.2b).**

- `Interner` (`base/interner.spice`) maps NUL-terminated strings to `Symbol` ids and back. `Symbol` is `Id<InternedString>`
  (an alias, so ids are 4 bytes and index an `IdVec<InternedString>`). It is append-only: a symbol and the address of its
  string view stay valid until the interner is destructed, also when the table grows. The strings live in 64 KiB blocks
  of their own, NUL-terminated, so a view is a plain `string`. A string longer than a block gets a block of its own.
- The table is open addressing with linear probing over a power-of-two slot array (symbol index + 1, 0 is empty), at most
  70 % full. Every string keeps its hash, so growing does not touch the bytes, and a probe compares the hash before it
  calls `strcmp`. The hash is `hashMix(hash(string))`: the FNV-1a of the std, mixed for its low bits.
- A copy of an interner interns all strings of the original again, in the same order, so the symbols stay the same and the
  copy owns its strings. The default copy would share the string blocks and free them twice (found in the review of 1.2b).
  Normally an interner is passed by reference. It owns a `DefaultMemoryManager` instead of borrowing an `IMemoryManager`
  like the `Arena`, so tests cannot count its allocations.
- There is no interning of a string slice by length yet. The lexer (phase 2) either needs `intern(string, length)` or
  terminates the slice, which is decided there.
- `hash(Id<T>)` of 1.2a is removed. Its overload made `hash` ambiguous in every file that imports `@/base/id` and
  `std/math/hash`, and no table could use it anyway (`IdMap` keys by the index).
- Micro-benchmark (`testInternerBenchmarkAgainstUnorderedMap`, best of 3, 400,000 lookups of 20,000 names, one lookup per
  name on a hit on both sides, `spice test -O2 src-next/main.spice`): the interner took 16.5-23.3 ms and the `UnorderedMap<String,
  unsigned int>` 18.9-29.9 ms on a 4 vCPU Xeon at 2.1 GHz, so the interner is faster in every run, by 2-25 %, which is within the noise of the machine. The test prints the times
  and asserts only that both sides compute the same result, because wall time is too noisy for an assertion in CI.
  The probe loop reads the slot and entry arrays through their data pointers: with the bounds-checked `Vector.get` and
  `IdVec.get` the interner was only on par with the map.

**Results (WP 1.2c).**

- `base/concurrency`: `ParallelSection`, `ConditionalLock` and `areConcurrentPassesRunning`, as they are, with both tests. The one global
  is the process-wide switch. `setActiveSymbolRegistryMutex` and `getSymbolRegistryMutex` are not ported: they guard the lookup caches of
  the legacy managers, which the new back end does not share (5.12).
- `base/save-and-restore`: `SaveAndRestore<T>`, as it is. Legacy had no test, so there are two.
- `Timer` is the std type `std/time/timer`, not a util of the compiler, so `base` has no code for it. `base` uses the std type.
- `base/system`: the part of `util/system-util` that needs std and nothing of the compiler: `exec`, `run`, `renderCommandForDisplay`,
  `isCommandAvailable`, `splitAtWhitespace`, `getLinkerFlagCommandArgs`, `expandLinkerFlag`, `findStdDir`, `getStdRuntimeLibDir`,
  `getStdTPDEFlags`, `getSpiceBinDir` and `resolvePlatformSpecificSourceFile`. A test of `getStdRuntimeLibDir` (legacy had none) found a leak
  in it: it returned another value after it had assigned the implicit result variable. The port uses a local, which changes no behavior. The five tests that need no `llvm::Triple` are ported,
  and the resolver test is ported with the OS and arch names that the triples lead to. The rest moves to the layer that owns what it
  needs: `findLinker`, `getOutputFileExtension`, `exportStdTPDEFlags` and `isWildSupportedTarget` (CLI options and target: link and
  driver), `findLinkerInvoker` and `findArchiver` (raise a `LinkerError`: link), `getStdDir` (raises a `CompilerError`: diag) and
  `isGraphvizInstalled` (viz), and `ExternalBinaryFinderResult` with the finders (link). The test `testIsWildSupportedTarget` moves with
  `isWildSupportedTarget`.
- Where legacy aborts with a diagnostic, base has none, so the functions return a `Result`. `Error` holds a `string` pointer and no
  copy of the message, so a message built at run time cannot travel in it. `exec` and `run` pass on the error of the std. `expandLinkerFlag`
  returns an error with a constant message and names the failing command in an out-parameter (`failedCommand`): the program, if it could
  not be started (legacy: `IO_ERROR`), or the whole command, if it exited with an error (legacy: `LINKER_ERROR`). The driver builds the
  legacy texts from it.
- `base/manifest`: the generic reader of `spice.toml`: `ManifestReader` (`parse`, `readBool`, `readInteger`, `readOneOf`, `expectTable`,
  `reportUnknownKey`). It is the port of `util/manifest.spice`, which sits on top of the `manifest` package. `src-next` depends on the
  package like `src` does (`src-next/spice.toml`, `src-next/spice.lock`, installed into `src-next/spice_packages` by `build.py`), and
  `base/manifest` takes `manifestDisplayPath` and `makeAbsolutePath` from it instead of copying them. This needed a change of the
  layering rule: `base` may import packages now (4.3). The reader records the message of the first error instead of aborting, in the
  legacy text with the display path in front, and every read fails after the first error. A nil value, e.g. of a missing key, is a
  mismatch of the type, as a wrong type is. `readLintConfig` and `readFormatConfig` need `LintConfig` and `FormatConfig`, so the lint
  and format tools re-create them on top of the reader. The legacy `testManifestConfig` needs both configs and `findManifest`, so it
  moves with them. The reader tests cover the values, the exact messages (also those of `formatter/manifest-invalid` and
  `linter/manifest-invalid`), a missing key, an unreadable and an invalid manifest, and the display paths of the legacy test. The
  builtin tests of the package (`manifest`, `manifest-file`, `semver`) run in the test build of `src-next` now, as they do for `src`.
- Not ported to `base`, with the phase that owns them: `lookup-cache` (its hash-keyed pointer map and hit and miss counters are
  covered by `IdMap`, the statistics format of `cache-stats.out` has to be reproduced in `sema`), `compile-progress` (driver), and
  `compiler-warning` (diag).
- Phase 1 gate, arena: in a release build, `Arena<T>` and the legacy `BlockAllocator` take the same time (2,000,000 objects of 24 bytes,
  best of 5, three runs: 48.6-51.9 ms against 48.7-51.9 ms, so within 0.5 %). The arena is a straight port, so it is on par, not faster. The
  measurement is a scratch project, because a test cannot import the legacy allocator. The interner gate was met in 1.2b.

**Results (WP 1.3).**

- `source` has five files: `source-file` (`SourceFile`, `FileId`), `span` (`Span`), `source-manager` (`SourceManager`,
  `LineAndColumn`), `location` (the formatters and the pretty paths) and `snippet` (`getSnippet`). There is no `Reader`: the
  `SourceManager` holds the text, and the lexer of phase 2 scans the buffer by offset. The `Reader` API (`peekChar`, `expect`,
  `isEOF`, `getOffset`, `advance`) has no replacement in `source`; the lexer keeps its own cursor.
- `Span { FileId file; unsigned int start; unsigned int stop }` is 12 bytes (asserted by a test). `stop` is the offset **after** the
  last byte, where the `CodeLoc` interval held the offset of the last byte (inclusive). A `Span` whose `stop` lies before its `start`
  is clamped to the empty span, because legacy tolerates such an interval (a node that consumes no token, `parser.spice:104`). A
  default `Span` has the invalid file id (`noFileId()`) and takes the place of the empty interval `-1 .. -2` and of the default
  `CodeLoc`: it has no snippet and formats as `L0C0`, `L0` and `0:0`, like the default `CodeLoc`. A synthetic location such as the
  `CodeLoc(1, 1, path)` of the IR generator for a nil node is `Span(file, 0, 0)`. `FileId` is an alias of `Id<SourceFile>`;
  an alias cannot be called, so `makeFileId` creates one. `isBefore` and `isAfter` compare the start offsets, which is the order of
  line and column within one file.
- Line and column are computed from a line table by binary search. They keep the numbers of the legacy `Reader`: columns count code
  points (every byte except a UTF-8 continuation byte, up to and including the byte at the offset), `\r` counts as a column, there is
  no tab handling, a `\n` has the next line and column 0, and the offset behind the last byte is the end of the file, which counts as a
  column. Tests cover all of it (`\r`, tab, multibyte, newlines, the end of the file), with the ported tests of `reader` and
  `code-loc`.
- The formatters take the `SourceManager` and a `Span`: `formatLineAndColumn` (`toString` and `toPrettyLineAndColumn`, which are the
  same in legacy), `formatPrettyLine`, `formatPrettyLocation` (`toPrettyString`) and `getPrettyFilePath`. The global
  `ROOT_SOURCE_FILE_PATH` is the field `rootSourceFilePath` of the `SourceManager`, which the driver sets where
  `GlobalResourceManager.createSourceFile` called `setRootSourceFilePath`.
- `getSnippet` is `ASTNode.getErrorMessage` with the same steps, cut from the cached text. Its tests contain a snippet that the
  legacy compiler printed for the same source, and the `dyn*` snippet of the `typechecker` reference files. The quirks stay: byte
  offsets, so a marker below multibyte characters is misaligned, and a multi-line span loses its left context.
- Intended differences: a source that the manager got from memory has a snippet, where legacy had none, because it read the
  file from disk again and could not find it. Only the formatter reads stdin (display name `<stdin>`), and it reports lexer and
  parser errors, which have no snippet, so nothing changes in the output today. The difference is recorded in the
  [deviations log](compiler-reimplementation-deviations.md) with the approval of the PR reviewer (D1). A source without a path
  has no snippet, as in legacy. `SourceManager.addFile` returns an error with a constant message instead of the
  `IO_ERROR` abort of the `Reader` ctor; the driver builds the text `Source file at path '<path>' cannot be opened.`. A path is read
  once: `addFile` of a path that it read before returns the known id (a string added with `addString` is never found). `CodeLoc.operator==` (path, line, column) is replaced by the `Span` comparison
  (file and offsets). `isBefore` and `isAfter` of legacy compared only line and column.

**Results (WP 1.4).**

- `diag` has five files: `diagnostics.def` (the catalog) and its generated `codes.spice`, `diagnostic` (`Diagnostic`, `Severity`,
  `DiagnosticFamily`, `IDiagnosticSink`, `getPrefix`), `render` (the renderers) and `diagnostic-engine` (`DiagnosticEngine`). The
  golden test is `golden-test.spice`.
- The catalog has 128 semantic codes, not 129 as the plan said before, and 1 lexer, 9 parser, 13 compiler, 5 linker, 13 CLI codes
  and 22 warnings. `tools/gen/extract_diagnostics_def.py` extracts `diagnostics.def` from the legacy enums and prefix tables once. The
  legacy compiler is frozen, so the definition is maintained by hand afterwards, and a unit test compares it with the legacy sources
  (`--check`), which the `next-tooling` workflow runs for pull requests that touch `src/exception/` or `compiler-warning.spice`
  as well. Remove that test at the cutover. `gen_diagnostics.py` writes one enum per family (codes are the
  enum values of legacy, in the same order), the prefix function, the count and a unit test that visits every code.
- `Diagnostic` has the fields of 5.3 plus `soft`, `immediate` and `rule`. `immediate` makes a semantic error fatal at once, like
  `abortWithSemanticError` (7 call sites in legacy), which beats a hard error that was recorded before. A `Diagnostic` of a family with a catalog has `code`, the index of its
  member. An invalid `Span` means that there is no location. `withSnippet` defaults to true for semantic errors only. There is no
  `IRError`, `ErrorManager` or `SoftError` any more: the engine holds the first fatal error, the first hard error and the lists.
- Renderers. `renderDiagnostic` returns the legacy text without color and without the final line break. `renderDiagnosticLine` adds
  what `abortWithError` and `CompilerWarning.print` added: warnings are yellow, lint findings are info cyan, warning yellow and error
  red, errors are plain, and every line ends with `\n`. Warnings and lint findings go to **stdout**, like legacy (its doc comment says
  stderr). A semantic error without a location formats as `0:0`, as the default `CodeLoc` did.
- `DiagnosticEngine`. Fatal errors (lexer, parser, CLI, compiler, linker, and an `immediate` semantic error) keep the first one. A
  hard semantic error is kept if it is the first, and a fatal error wins over a hard error, because legacy printed it at once and the
  hard error at the next checkpoint. Soft errors are global, like the one `ErrorManager` of legacy: a soft error is dropped if there is
  one at the same position already (legacy compared the `CodeLoc` with path, line and column, which is the same position in a file).
  `flushSoftErrors` combines all soft errors collected so far, of every module, in report order, into the `UNRESOLVED_SOFT_ERRORS`
  compiler error with the legacy text. It bails out only for an earlier fatal error. A hard error does not stop it, because legacy
  calls `checkForSoftErrors` also without a `checkForHardError` before (`type-checker.spice:1804`, `source-file.spice:1293`). Where
  legacy checks for the hard error first, the scheduler calls `mustStop()` first. `collectWarnings` returns the warnings of a module in
  report order and drops one whose text was returned already (legacy: `warningMessage` equality per file), to be printed with
  `renderDiagnosticLine`. `collectLintFindings` returns the findings of a module. What stays with the driver and the scheduler: no
  warnings and findings for std and package files or with `ignoreWarnings`, and the guard against visiting a module twice. The engine
  takes the `SourceManager` as an argument where it renders. It never prints and never exits.
- Lint findings are collected, never deduplicated, and counted by severity (`getLintErrorCount`), like `collectAndPrintLintFindings`.
- Golden test: 50 cases (20 hard semantic, 12 with soft errors, 4 parser, 3 lexer, 3 CLI, 8 warning) sampled with a fixed seed by
  `tools/sample_diag_golden.py` into `test/fixtures/diag-golden.txt`. The test rebuilds each diagnostic from its reference file (family,
  code from the prefix, location, marker length) and the sources next to it, runs it through the engine and compares the output with
  the reference. All 50 match. The reference files contain `/` where the output has `\`, because the test runner normalizes the
  separators, so the test does the same. The cases are plain ASCII, because the offset is built from the column by byte.
- Ported builtin test: `testCliErrorMessages` of `exception/cli-error.spice` runs in `render.spice` with the same assertions.
- Known limit: the legacy snippet is cut from the file on disk and the new one from the buffer of the `SourceManager`. They differ
  only if the file changed during the compilation, or for a source that was read from memory (the deviation of WP 1.3).

**Results (WP 2.1).**

- `syntax/ast` has `ast.def` and its generated files: `ast-enums` (the 13 syntactic enums, `TypeModifier`, `AstNodeKind`, the kind names),
  `nodes-<group>` (the structs, five files by group), `ast-store`, `ast-children` and `ast-visitor`. `ast-node` (`AstNode`, `NodeId`,
  `ChildRange`, `AstHeader`) and `dot-printer` are written by hand. `tools/gen/gen_ast.py` is the generator. The 78 kinds are in the
  order of the legacy `ASTNodeKind`, which `test_gen_ast.py` checks against the legacy source until the cutover.
- Storage (decision of the WP): one struct per kind with `AstHeader` (`kind`, `id`, `span`, `parent`), a `NodeId` per child, a
  `ChildRange` per list and the syntactic fields. `AstStore` holds one `IdVec` per kind, a node table (`NodeId` to kind and index)
  and the child array. `NodeId` is the index in the node table, so it is dense per module. A node that is added gets the next id,
  unless `reserveNode()` reserved one before: the parser reserves the id when a rule starts and passes it in `header.id`, so a node has a
  smaller id than its descendants, as the legacy `createNode` does (it matters for the anonymous symbol names and `isDeclaredAfter`). Structs have no methods
  besides the ctor, so the file rule of 3.2 does not matter. The structs are stored by value, so there is no destruct switch: the
  `IdVec` of a kind runs the dtors of its nodes.
- The children of a node are visited in the order of their declaration in `ast.def`. That is the order of `children` in the legacy
  AST, so the dot output keeps it: the parser (WP 2.3) has to attach the children of `ENTRY` regrouped (module attributes, imports,
  definitions) and the attribute of a lambda last, as legacy does. Binary levels have a `list operands`, and the operators are in `opQueue`.
- Semantic fields of the legacy nodes are not in the nodes (scopes, entries, symbol types, type ids, manifestations, compile time
  values, `unreachable`, the `switchStmts` side list). Flags that only say that a child exists are dropped (`hasValue` of a field,
  `isElseIf`, `hasDefaultBranch`, `isShortened`, `ENUM_ITEM.hasValue` (the span of the value says it), ...). `breakTimes` and
  `continueTimes` default to 1 like legacy. The kinds after a child in `ast.def` are documentation, and `EXPR` stands for any expression kind,
  because a slot can hold a lower level that legacy returns unwrapped. Names keep both the joined `Symbol` and the `nameFragments` that sema reads.
  Texts of literals are taken from the span. `ALIAS_DEF.dataTypeString` and `ASSERT_STMT.expressionString` are the text of the span of
  a child. The legacy fields that nothing sets (`PostfixUnaryExpr.atomicExpr`, `AssignExpr.ternaryExpr`, `ExtDecl.hasReturnType`) are gone.
  `ENUM_ITEM` keeps `hasValue` and the span of the value, which sema decodes. `CONSTANT` keeps the sign, because legacy folds `-1` into the constant.
- `IAstVisitor` has `visit`, `visitChildren` and one `visit<Name>` per kind. The names follow the kind without exception, so
  `TOP_LEVEL_DEF_ATTR` is `visitTopLevelDefAttr` (legacy: `visitTopLevelDefinitionAttr`). The methods return nothing, because only
  tools use the visitor and the passes dispatch with `switch` (`acceptAstNode` is that switch). `collectChildren` replaces
  `forEachChild`: it appends to a vector, because callbacks are structs.
- The dot printer (`printAstDot`) prints the body of the graph in the legacy format: the node id is `L<line>C<col>_<Name>Node` with the
  `_2`, `_3` suffix, one leading space per line. The driver adds the preamble and the closing brace. A hand-built tree tests it. The
  corpus comparison belongs to WP 2.5.
- Stage0 findings: (1) `SmallVec<T>` with a `T` that has a field initializer that is not a constant (`Span`) crashes the IR
  generator with "Constant fall-through" (the default value of the inline array). `TYPE_LST.paramSpans` is a `Vector<Span>` for that
  reason. (2) The methods of an interface have to be declared `public` inside the interface, and so do the implementing methods that a
  caller reaches through the interface.
- Open for the parser: `FCT_NAME` holds the mangled operator name of legacy (`op.less`, ...). WP 2.3 decides where the mangling
  happens; the node keeps the name as a `Symbol` for now.

**Results (WP 2.2).**

- `syntax/lexer` has `token` (`TokenType`, `Token`), `token-stream` (`TokenStream`) and `lexer` (the scanner and `lex()`), plus `lexer-test`.
  `TokenType` keeps the legacy names and values (0 to 109). `lex(sourceManager, file, sink)` tokenizes the whole file up front and returns
  a `TokenStream` with the legacy lookahead API (`peekRelevantType`, `getToken`, `getPreviousRelevantToken`, `advance`, `getTokenIndex`,
  `getTokenText`, `getSourceCode`). The stream holds no pointer to the source, so the functions that return text take the `SourceManager`.
- Decision of the open question of 1.3: **no interning in the lexer.** A `Token` is `{ tokenType, span, textStart, textStop }` (24 bytes)
  and its text is a range of the source. The legacy text of every token kind is a contiguous range of the source: the whole token, but
  for integer literals (digits and an optional `u`, without the `s` and `l` suffixes), char and string literals (between the quotes,
  escapes as written) and line comments (without the line break). `EOF` has an empty range, and `getText` returns the legacy text
  `EOF`. So the lexer allocates nothing per token, and the parser interns an identifier once, when it builds the node that needs a `Symbol`.
- `span.stop` is the legacy `endOffset`, so the span of a line comment covers its line break and the span of `1ul` covers the suffix.
- The first error is reported to the sink (family LEXER, `TOKENIZING_FAILED`, the span from the start of the token to the offending
  byte) and ends the tokenizing. The stream then ends with an EOF token at the start of the token, and `failed` is set. The legacy
  `abortWithError` ended the process. The text and the location are the same, so the renderer prints the legacy line.
- Three legacy lexer bugs were found while porting. [#1906](https://github.com/spicelang/spice/issues/1906): `..` that no third `.`
  follows (`..x`), a string that ends in a `\` at the end of the input and a block comment that ends in a `*` at the end of the
  input made the legacy `Reader` fail an assertion. [#1907](https://github.com/spicelang/spice/issues/1907): `/**/` started a doc
  comment that went on after its `/`, and `**/` did not end a block comment. [#1908](https://github.com/spicelang/spice/issues/1908): an
  unterminated block comment ended at the end of the input without an error. The port first reproduced them (D1). They are fixed in
  **both** compilers, in the same change, so the parity holds and the deviations log has no `-next` variants for them: the legacy
  lexer gets the fix with new LexerTests cases (port log entry), and `syntax/lexer` the same code. `..` that no third `.` follows, a
  string that ends in a `\` and a comment that is not closed are lexer errors (`token recognition error at: '..'`, `'"abc\'`,
  and `'/*'` or `'/**'` at the start of the comment). No file of the corpus changes its tokens. The lexer accepts `\` followed
  by a line break inside a string, but the parser then rejects it (`Line breaks must not be escaped`), so that case is no bug.
- A NUL byte in the source changes the legacy message, because legacy built it with `String` concatenations that read their
  right operand as a C string, and passed it on with `getRaw()`. The content of a string, char or number error ends at the NUL
  and the closing quote is kept (`'\"ab'`), and the message of an unknown NUL byte ends behind the opening quote. The port
  reproduces both (found by the review and the fuzz run with NUL fragments).
- Tests that read files of the repository (`lexer-test`: the `exception.out` files of the five cases, and the tiling of
  `std` and `src-next` sources) need the repository root as working directory, like the golden test of `diag`. The cases of
  `test/test-files/lexer` stay in place at the cutover, only `src/` is replaced.
- The dead branch for a leading `-` in `consumeNumberLiteral` is not ported (the lexer never starts a number at a `-`).
- Verification. The builtin tests (`lexer-test`: keywords, operators, numbers, literals, comments, quirks, stream, errors, the five
  LexerTests cases rendered in-process, and the tiling of real source files) pass, also under ASan. The differential check ran the
  legacy lexer and the new one over the 1,486 `.spice` files of the repository (std, compiler sources, test cases, docs examples): all
  1,481 token streams are identical in kind, offsets and text, and the 5 files with a lexer error give the same message and
  location. 9,000 random inputs built from the nasty fragments (odd comments, suffixes, escapes, UTF-8, stray bytes) agree in 3,799
  streams, 4,870 errors and 331 crashes of both lexers, and so do 12,000 more that also contain NUL bytes (4,993 streams, 6,598
  errors, 409 crashes). This was done with scratch programs (a token dump per lexer), which are not in the repository: the
  lexer has no CLI yet, and the AST dump of WP 2.5 takes over the corpus check.
- The five LexerTests cases are **not in the ratchet yet.** The runner drives the binary with `build`, and `spice-next` has no command
  that lexes a file until `--dump-ast` (WP 2.5). The exit gate of phase 2 puts LexerTests into the ratchet.
- Performance. Lexing `src/typechecker/type-checker.spice` (414 KB, 52,000 tokens) 200 times, release build, with the file read in
  every iteration: 1.2 s for the new lexer against 3.0 s for the legacy one (about 2.4x). The 1.3x gate of phase 2 is measured on the parse
  as a whole in WP 2.5.

**Results (WP 2.3).**

- `syntax/parser` has `parser-state` (`ParserState`: the cursor with the splitting of `>>` and `<<`, `expect`, `consumeIf`, the identifier checks,
  the error and the spans), `lookahead` (the probes, ported unchanged), `type-parser`, `expr-parser`, `stmt-parser`, `attr-parser`,
  `decl-parser`, `literal-checker`, `parser` (`parse()`) and `parser-test`. The parsers are one struct per file. They hold pointers to the shared
  `ParserState` and to each other (mutual imports, spike 5), and `parse()` wires them. `parse(sourceManager, stream, interner, store, sink,
  checkReservedTypeNames)` returns the id of the `ENTRY` node, or no node if the lexer or the parser reported an error. The 14 binary precedence
  functions are one loop (`ExprParser.parseBinaryLevel`) over the ten levels, with the same node kinds, operand lists and operator queues.
- **Split of the WP.** The WP is not split. It adds about 3,400 lines without the tests, which is more than the 1,500 lines of 10.2. The decision
  was made for this WP, because the parser is one cycle of mutually recursive rules that cannot be reviewed in parts.
- **Errors.** The first error is reported to the sink and sets `failed`; the cursor then moves to the EOF token, and all later errors are
  dropped. The loops check `failed`, and `parseAssignExpr`, `parseTernaryExpr`, `parseDataType` and `parseStmtLst` return no node once it is set, because a rule
  that sees EOF would otherwise recurse (`new::foo();` found that). The messages end at the first NUL byte of the source, because legacy passed
  them on as C strings.
- **Nodes.** Nodes are built bottom-up. A rule reserves its id when it starts, so a node has a smaller id than its descendants, and a node
  that wraps its first operand (binary levels, ternary, assignment, postfix operators, calls on an expression) reserves its id after that operand,
  like `createNodeWrappingLastChild`. Sema can order declarations by id, as it does today. The parent links are set by one pass after the parse (`linkParents`),
  because a node does not know its parent when it is built. `Span.stop` is exclusive, so the legacy `endOffset - 1` is gone. A statement ends before
  its `;`, except `assert` and `do ... while`, whose `;` is part of the node.
- **Decisions.** (1) `FCT_NAME` keeps the mangled operator names of legacy (`op.plus`, ..., `op.less` for `operator<<T>`), so the AST dump stays identical
  and sema reads the same names. (2) The literal checks stay in the parser (`LiteralChecker`, the code of `parseNumeric`, `parseChar`, `parseString` and
  `parseEscapeSequence`), but their values are dropped: `CONSTANT` keeps the type, `isUnsigned` and `isNegative`, `ENUM_ITEM` the span of its value.
  WP 2.4 moves the decoders to `syntax/literal` and the parser calls them to validate. (3) The type ids and the attribute `core.compiler.fixedTypeId` are not
  handled. `sema/collect` has to number the structs, interfaces, unions, enums and aliases of a file in the order of the source, and the files in the order of the collection (decision of 4.3a: dependencies first, where legacy numbers the importer first).
  (4) `attr.target`, `ALIAS_DEF.dataTypeString`, `ASSERT_STMT.expressionString` and the `switchStmts` list are not kept (the first three come from the kind of the
  owner and from the spans, sema builds the list itself).
- **Legacy quirks that the port reproduces** (each has a test): `operator foo` swallows `foo` and gives an empty name; `a == b == c` and `a < b < c` fail at the second
  operator; the branches of a ternary are logical-or expressions; `&&x` and `-cast<int>(x)` are errors; the array size is read with a plain `toInt`, so `[0x10]` is 0; an enum
  item value is checked as a number before it is checked to be an `INT_LIT`; a struct or union body without `}` reports the error of the next field, an interface body
  `Unexpected token 'EOF'`; `inline f<int> main()` is dispatched as `main` and then fails at `inline`; an attribute that is not closed gives the offset -1 to the
  probe, which wraps around like the unsigned arithmetic of legacy; `type X<T> enum` and `type X<T> alias` fail at the `<`.
- **Four legacy bugs, fixed in both parsers.** The port found four bugs of the legacy parser and reproduced each of them first (D1). They are filed as issues and fixed in the
  legacy parser and in `syntax/parser` in one change after the WP, like the lexer bugs of WP 2.2, so the parity holds and the deviations log has no `-next` variants for them.
  [#1911](https://github.com/spicelang/spice/issues/1911): `parseQualifier` failed an assertion when `parseQualifierLst` was called on a token that is no qualifier (a stray token in
  an interface body, an attribute in front of an enum or alias, which do not parse the attribute that the dispatch skipped); it is the error `Unexpected token '<token>'` now.
  [#1912](https://github.com/spicelang/spice/issues/1912): a comma behind a `>>` that closes two nested type lists went to the inner list (`Pair<Outer<Inner<int>>, bool>` gave `bool` to
  `Outer`); `parseTypeLst` stops its comma loop while the second `>` is pending. [#1913](https://github.com/spicelang/spice/issues/1913): `matchAngleGroup` accepted a `>>` that closes
  more brackets than are open, so `a < B >> (c)` was the call `a<B>(c)`; it returns -1 then. [#1914](https://github.com/spicelang/spice/issues/1914): a node that ends in a split `>>`
  (or the `<<` of `operator<<T>`) ended behind the whole token, so the inner type of `Outer<Inner<int>>` covered `Inner<int>>` and the diagnostics marked one char too many; it ends after the first
  `>` now, and the outer type after the second. The cases `ParserTests.parser_errorInterfaceSignatureStart`, `parser_errorEnumWithAttribute`, `parser_errorAliasWithAttribute`,
  `parser_successGenericListCommaAfterShift`, `parser_successLessThanShiftExpression` and `TypeCheckerTests.generics_errorUnknownNestedGenericType` fail with the legacy parser before the fix
  and pass with both after it. No reference file of the suites changed.
- **Verification.** (a) The 24 ParserTests cases give the legacy message and location, in-process (`parser-test`) and compared with the legacy binary. (b) The 1,479 `.spice`
  files of the repository (std, compiler sources, test cases, docs examples): the dot output of 1,473 is identical to `--dump-ast` of legacy, or the error is. The 6 other files
  are the lexer cases that #1906 to #1908 changed in both lexers; the legacy binary of this container was built before that fix and cannot be rebuilt here (the LLVM headers are missing), so
  these 6 were not compared. (c) About 17,000 mutants of corpus files (one to four edits: delete, duplicate, insert, replace, swap or truncate a token, with fragments like
  `<`, `>>`, `#[`, `new`, `operator`) gave no difference apart from the unterminated comments of the old lexer. (d) The 24 tests of `parser-test` pass, also under ASan (the leaks that it reports
  are in the manifest tests of WP 1.2c). Every expectation of these tests about a message or a tree was run through the legacy binary. (b) and (c) used scratch programs
  (a dumper of the new parser and a comparison script), which are not in the repository: the new binary has no command that parses a file until `--dump-ast` (WP 2.5), which takes over.
- **Verification of the fixes.** The legacy test suite with the fixed parser passes all cases (the six new cases fail with the parser before the fix). The 1,486 `.spice` files of the repository
  (std, compiler sources, test cases, docs examples) give the same dot output or the same error in the fixed legacy parser and in `syntax/parser`, including the six files of the lexer fix of #1909 that
  could not be compared before. The same holds for about 9,000 mutants of corpus files and 12,000 generated nested generic types, calls and comparisons (`<`, `>>`, `,` in lists of types and
  arguments); the generated cases differ in 400 of 3,000 trees from the legacy parser before the fix, so they do reach the fixed code.
- The ParserTests cases (24 then, 29 with the fixes) were not in the ratchet at the time of 2.3. They are since WP 2.5. The parse throughput (1.3x) is not measured yet: it needs `--dump-stats` (WP 3.2).

**Results (WP 2.4).**

- `syntax/literal/literal` has the decoders `decodeInt(text, isNegative, bitWidth)`, `decodeChar(text)` and `decodeString(text)`, plus `isUnsignedLiteral`. They are pure functions of the token text,
  with no parser state: a malformed literal is returned as a `LiteralError` (`failed`, the `ParserErrorType` code and the text after the prefix, byte for byte like legacy). The order of checks,
  the messages and the bail-outs are the ones of `parseNumeric`, `parseChar`, `parseString` and `parseEscapeSequence` (`parser/parser.spice:2720-2939`). `decodeInt` returns the sign-applied `long`; the caller narrows it with a truncating cast like legacy (`4294967295u` is the int -1).
- `LiteralChecker` is a thin wrapper now: it decodes, reports the first error at the start of the token with `ParserState.fail`, and drops the value. Sema calls the same decoders with the text of a span (`ConstValue`, phase 4/5),
  so the parser and sema cannot disagree. Strings may contain NUL bytes. Double literals are not decoded (`toDouble` of the text plus the sign is all legacy does; sema does it).
- Enum item values are decoded by sema from `ENUM_ITEM.valueSpan` with bit width 32, no minus sign, and the `u` flag. The order of legacy (decode before `expect(INT_LIT)`) is kept in the parser.
- 10 builtin tests in `literal-test` (bases, limits for 16/32/64 bit, the quirks above, escapes, every message). No ratchet change: the decoders have no suite of their own, the parser cases join the ratchet at the exit gate of phase 2.

**Results (WP 3.1a).**

- `driver/options` has `options-types` (the enums with the parsers of their flag values, `DumpSettings`, `InstrumentationSettings`, `ResolvedOptions` = legacy `CliOptions`, and `RawOptions` = what the command line says),
  `host-queries` (`ITargetQueries`: default triple, TPDE availability; `IHostEnvironment`: clock, temp dir, `isDirectory`, `makeRelative`, bin dir) and `option-resolver` (`OptionResolver`, `getOutputFileExtension`).
  **The target triple is the `Triple` of the `llvm` package**, like in legacy (decision of the review of WP 3.1a: the compiler needs the package from phase 6 anyway, so the string predicates are not ported a second time). `src-next/spice.toml` and `spice.lock` depend on `llvm`,
  and the `next-ratchet` job of `ci.yml` sets up LLVM like the Linux job (shared cache). Only the host triple and the TPDE availability are behind `ITargetQueries`, so that tests give the same result on every machine; the normalization is the real one.
  The only host fact the resolver reads itself is the OS of the compiler, for the extension of a build without a target.
- **The resolver is pure.** The first incompatible option stops it and sets `OptionFailure` (`CliErrorType` and the text, to be printed as `[Error|CLI] <prefix>: <message>`). The checks run in the order of legacy. What legacy does as a side effect is
  recorded in the `ResolvePlan` and applied by the driver: the directories to create, the file to delete for `uninstall`, passing `llvmArgs` to LLVM, and the warning that TPDE ignores `-O`.
- **Two phases, for the cli of 3.1b.** Legacy runs `finalizeOptions` at the end of `Driver.parse` (after the check that the main file exists), where it also creates the directories, and `enrich` later from `main`, after the dispatch of `format` and only if the command compiles.
  So the cli calls `finalizeOptions`, applies the directories and the uninstall of the plan, handles `format`, and calls `enrich` only if `shouldCompile`. A directory is created even if `enrich` fails afterwards (checked with `spice build --code-model tiny -o newdir/x`).
  `resolve` runs both phases for tests and does not apply the plan. It skips `enrich` for a command that does not compile.
- The "set explicitly" booleans (`optLevelSetExplicitly`, `debugInfoLevelSetExplicitly`) are `Optional<T>` in `RawOptions`. If one is present, `enrich` copies it into the options, so the cli may set either or both. The value checks of the flags (`--build-mode`, ...) are the `parse*` functions, which the cli
  of 3.1b calls in its callbacks, so the error texts and the abort at parse time stay as they are. `parseBackend` does not check `tpde::isAvailable()` like the legacy callback does: the cli has to (`ITargetQueries.isTpdeAvailable`). The `TARGET_UNKNOWN` fragments are set by the constructor of `ResolvedOptions`.
- **Kept legacy behavior** (tested in `testResolveKeepsLegacyQuirks`, `testResolveChecksOrder` and `testResolveRelocAndCodeModels`): the reloc and code model checks look at the triple as given and not at the normalized one; the output extension is derived before the target is
  resolved, so `--target-arch` with `--target-os` gets the host extension; `install` creates the bin directory (not in a dry run).
- **Not in 3.1a:** the `disableVerifier` default (`!spice.is_debug` of the compiler build, set by the cli), `FormatOptions`, `ENV_VAR_DOCKERIZED` and `ensureNotDockerized`, the flags, `runBinary`, `getTerminationMessage`, `--version`. `triple` has no `isX86`, `isX86_64`, `isAArch64`, `isPPC`, `isWasm`
  (`llvm.spice:1133-1156`): the linker and backend WPs add them. The fake of the tests fixes the host triple to `x86_64-unknown-linux-gnu`.
- **Observed in legacy, not filed yet:** a two-part triple like `wasm32-wasi`, `x86_64-windows` or `x86_64-linux` panics with `Access index out of bounds` (`std/data/vector.spice:182`) in any linking `spice build --target ...` (`ExternalLinkerInterface.prepare()`), and in `Driver.enrich()` with
  `--code-model`, `--freestanding` or `--relocation-model static` (the raw-triple predicates of `resolveRelocAndCodeModel` index fragment 2). `--output-container obj` builds without a panic. The resolver uses the triple of the package, so it panics in the same places until this is fixed in the package (a change in `spicelang/packages`, 8.8). It is filed as [spicelang/packages#21](https://github.com/spicelang/packages/issues/21) and has a `planned` row in the deviations log; the new compiler panics like legacy until the package is fixed (3.1b did not wait for it).
- 13 builtin tests in `option-resolver-test`. They port the driver tests that need no parser, under new names: `testBuildAndRunSubcommands` (defaults, output paths) = `testResolveDefaults`, `testResolveOutputPaths`; `testDefaultOptLevel` = `testResolveDefaultOptLevel`; `testInstrumentation` (the resolver part) = `testResolveInstrumentation`;
  `testBuildVarsAndTarget` = `testResolveBuildVars`, `testResolveTargetFromParts`; `testOutputFileExtensions` keeps its name; `testRelocAndCodeModels` = `testResolveRelocAndCodeModels`; `testFreestanding` = `testResolveFreestanding`. Tests of the parser (`testFormatSubcommand`, `testRejectedArguments`,
  `testEqualsSyntaxOptionValues`, `testDumpStats`, the subcommands of `testTestLintInstallSubcommands`) and `testTerminationMessage` come with 3.1b. The messages come from the legacy code, the reviewer ran about 12 of them through the legacy binary; the tests themselves were not run against it.
  The resolver is not in the ratchet: the `error-cli-*` cases need the command line.

**Results (WP 3.1b).**

- `driver/cli` has `cli-declaration` (`CliDeclaration`: the seven subcommands `build`, `run`, `test`, `lint`, `format`, `install` and `uninstall` with their aliases, and all flags, with the names, aliases, texts and the order of registration of legacy, built on `std/io/cli-parser`;
  `FormatOptions`, `buildVersionInfo`) and `command-line` (`parseCommandLine` = `Driver.parse`: the parser, the check that the main file exists, `finalizeOptions`). The declaration is filled in place (`init`), because the callbacks of the parser refer to it.
  The flags fill `RawOptions`, so the options resolver of 3.1a takes it from there. `driver/host/real-environment` is the host (clock, file system, LLVM); `driver/options/test-environment` is the fake host of the tests (`IHostEnvironment` has `fileExists` now).
- **Value errors.** A flag value that is not accepted is fatal in legacy (printed as `[Error|CLI] <prefix>: <message>`, exit 1, while the arguments are parsed). `CliDeclaration.raiseError` does the same (this is the one deliberate `exit()` outside of `driver/main`, because legacy exits in the middle of the parse); a test sets `abortOnError` to false and reads `failure`. `--backend tpde` asks `ITargetQueries.isTpdeAvailable()`, which is false
  in the real host until the `tpde` package is in `src-next`.
- **`main.spice`** parses the command line, creates the directories of the plan, resolves the options and prints `[Error|CLI]` for the first incompatible option (exit 1). `format` and `uninstall` (exit 2) and a command that would compile after valid options (exit 2) print that they are not implemented yet, so no
  such case can pass by accident. A help or version request is handled by the parser as in legacy (exit 0). `disableVerifier` defaults to `!spice.is_debug` of the compiler build, like legacy.
- **Help gate.** `tools/check_cli_help.py` runs `--help` and `-h` of the root command and of the seven subcommands and their aliases with the legacy compiler and the new one (24 invocations) and compares the output, with the year of the footer and the path of the executable normalized. All 24 are identical, and so are 11 more invocations with rejected arguments, `-v` and `--version` (35 in all, identical in output and exit code). It is not
  part of CI yet: the legacy and the next binary would both have to be built there.
- **Ratchet.** The 17 `CommonTests.common_errorCli*` cases (22 minus 5 TPDE cases, which are skipped without TPDE) and `TypeCheckerTests.freestanding_errorSanitizer` (the resolver and the cli produce its `[Error|CLI]` line) pass with `build/spice-next` and are in `test/next-ratchet.txt`. The `next-ratchet` job runs the unit tests of `src-next` too now.
- **Tests.** 10 builtin tests in `cli-test` (the build, run, test, lint, install and uninstall subcommands, the instrumentation flags, build vars and targets, `format`, rejected arguments, `=` syntax, `--dump-stats`, invalid flag values, CPU features) port the parser tests of `Driver`; with the 13 of 3.1a, `testBuildAndRunSubcommands`,
  `testTestLintInstallSubcommands`, `testInstrumentation`, `testBuildVarsAndTarget`, `testFormatSubcommand`, `testRejectedArguments`, `testEqualsSyntaxOptionValues` and `testDumpStats` of legacy are covered. `testTerminationMessage` comes with `runBinary` in the pipeline. The unit tests were run locally with
  the LLVM 23.1.6 release (headers and static libraries, two empty stub libraries for `LLVMIREmbUtils` and `LLVMMIREmbUtils`, which the release does not ship); all 218 builtin tests of `src-next` pass, including the 13 of 3.1a, which had not run since the switch to the `llvm` package.
- **Not in 3.1b:** `runBinary`, `ensureNotDockerized` is tested through `install`/`uninstall` with `SPICE_DOCKERIZED`, `format` and `uninstall` as commands, the LLVM arguments (`llvmArgs` is not passed to LLVM), and the TPDE warning.

**Results (WP 3.3a).**

- `modules/fs/file-system` has `IFileSystem` (`exists`, `canonical`), and `modules/fs/fake-file-system` an in-memory one for tests (files, directories above them, symlinks followed component by component). The real implementation (`FilePath.exists()` and `canonical()`) goes to `driver/host` with the loader (3.3c).
  `IFileSystem` lives in `modules` and not in `base`, because only `modules` and the layers above use it (decision of 3.3a). `modules` imports only std, `diag` and `base`; the roots and the target come in as `ImportRoots` (std dir, main source dir, the OS and arch parts of the file suffix, `comparableOutput`).
- `modules/resolve/import-resolver` has `getPackageDir`, `resolvePlatformSpecificCandidate` and `resolveImport(importPath, importer, roots, fs)`. The checks run in the order of `ImportCollector.visitImportDef`: rooted path, `..` component, root choice (`std/`, `@/`, importer dir), candidates in the order
  `<stem>_<os>_<arch>`, `<stem>_<os>`, `<stem>_<arch>`, `<stem>` (a variant is never the importing file), not found, containment (symlinks resolved, the dir of the package for `spice_packages`). It returns the file as spelled, the key of the module (canonical path, or the lexically normalized path), `isStd`, `isMainRelative` and
  `importsIntoPackagesDir`, or the error with the code and the message of legacy. The duplicate check of the import name stays with the loader, because it needs the names of the module; it comes after the resolver, like in legacy. `base/system` keeps `resolvePlatformSpecificSourceFile` for the runtime library lookups, which
  use the real file system; the modules version takes the file system as a parameter, and both build the candidates with `buildPlatformCandidates` of `base/system` (decision of 3.3a). The result is `ImportResolution` (`ok`, the file or the error), not `Result<ResolvedImport>`, because the error carries a code. `ResolvedImport.importsIntoPackagesDir` is never set for `std/`; the loader marks a
  module as a package file if it is set, or if the importer is a package file and the import is neither `std/` nor `@/`, like legacy.
- **Findings of the legacy analysis that the next parts follow** (for 3.3b to 3.3d): (1) `SourceFile.dependencies` is a map ordered by the **import name** (bytes), so every traversal of the dependencies (front end, PRE, POST, back end, warnings, the dependency graph) runs in sorted name order and not in source order; the plan wording "in import order" (8.4) has
  to be read that way, and `ModuleGraph` sorts by name. The import collection, the symbol table builder and the freestanding OS check walk the imports in source order. That decides which import error comes first, the order in which the source files are created, and the order of their `dependants`. (2) The front end of a module in a cycle runs the symbol table builder of the cycle root inside the import collection of its dependency, so the order is not plain post-order. (3) The name registry merge is pre-order, not "dependencies
  first". (4) The same file can sit in the dependencies under two names (the runtime module `error_trace_rt` was imported by `error_rt` and requested; the explicit import is gone, so the duplicate edge is no longer in `success-valid-import2/dependency-graph.dot`, but the rule holds for any file that is imported and requested), and `dependants` keeps duplicates; the dependency graph refs show the edge twice. (5) `isStd`, `isPackageFile` and `isMainFile` are set by whichever importer comes first or reaches the file (`isStd` is the spelling of the first import, so a std file reached with
  a relative import counts as a user file; to reproduce first, then fix as a deviation). (6) The module attributes are read as bool before they are validated (`core.compiler.requiresOs = "x"`), to reproduce first. (7) The attributes are `core.compiler.alwaysKeepOnNameCollision`, `core.compiler.warnings.ignore` and `core.compiler.requiresOs`; section 5.5 names the first two wrongly (`alwaysKeepSymbolsOnNameCollision`, `ignoreWarnings` are the names of the fields).
- 9 builtin tests in `import-resolver-test` (`testGetPackageDir` of the import collector, the candidates and their order, the roots, rejected paths, not existing files with the exact messages (compared with the reference files: comparable output and freestanding; the variant with the full paths has no reference file and was compared with a run of the legacy compiler), containment with symlinks, links inside the project and the package exception).
  The messages were compared with the reference files of `typechecker/imports` and `typechecker/freestanding`. The case corpus runs through the loader in 3.3c.

**Results (WP 3.3b).**

- `modules/graph/module-graph` has `Module` (name, path, canonical key, parent, `isStd`, `isPackageFile`, `isMainFile`, the three attributes, `dependencies` as a std `Map<String, ModuleId>`, so the order is the byte order of the import name like legacy, and `dependants`), `ModuleGraph` (`addRoot`, `addModule`, `addDependency`, `imports`, `getDependencies` as a snapshot, `getRoot`, `dependsOn`, `findOsRequiringModule`) and the Tarjan components (`isInSameComponent`, `getComponentCount`). `ModuleId` is `Id<Module>`, with `makeModuleId` and `noModuleId`, like `FileId`.
  `addDependency` keeps the legacy semantics: an existing name is not overwritten, the importer is always appended to the dependants (duplicates stay), a module with a parent is demoted from `isMainFile`, a cycle or a self-import is not rejected.
- `modules/graph/module-graph-orders` has the orders as free functions over `ModuleGraph&`, because Spice methods have to sit in the file of their struct. `getPostOrder(root, skipStd)` is the one dependencies-first walk of legacy: type checker PRE, the back end list (the order of `concludeCompilation` and the linker inputs), the exported symbol collisions and, with `skipStd`, the warnings and lint findings (std modules are not entered). `getRegistryMergeOrder` lists the merge steps in the pre-order of `mergeNameRegistriesRecursive`. `getDependencyGraphWalk` lists the nodes and edges of `--dump-dependency-graph` in print order (3.4 formats them). The front end order is the loader's (3.3c), because it interleaves the import collection, the recursion and the symbol table builder. The POST order (round loop, the dependants gate, the sweep in creation order) stays with the scheduler (3.2). It asks `isInSameComponent(module, dependant)` instead of `dependsOn`, which is the same answer for a dependant that imports the module.
- **Components are cached** and computed again only after an edge or a module was added (a runtime module is added after the front end).
- `Module.setAttribute` sets an attribute by its name, the names of the legacy constants. The reading of the `#![...]` lines and the freestanding error are the loader's.
- 12 builtin tests in `module-graph-test`, among them the walk of `typechecker/imports/success-valid-import1` against its `dependency-graph.dot`. They ran against stage0 0.30.2 from a scratch copy of `base/id`, `base/id-vec` and `modules/graph`, because the container has no LLVM headers for the full build of `src-next`.

**Results (WP 3.3c).**

- `modules/loader/module-loader` has `ModuleLoader`, which owns the `ModuleGraph` and one `ModuleSyntax` per module (the `AstStore`, the id of the ENTRY node, the file in the `SourceManager`). `load(mainPath)` is `main.spice:50-60`; it also registers the main file as the root source file of the `SourceManager` (`createSourceFile`). The root is named `root` (`MAIN_FILE_NAME`). The loader reads the file through `IFileSystem.readFile`, lexes and parses it (reserved type names are only checked outside of std files), collects its imports, and recurses into the dependencies. `IFileSystem` has `readFile` since 3.3c, `FakeFileSystem.addFile(path, content)` fills it, and `driver/host/real-file-system` is the real one.
- **Decisions of 3.3c** (the plan did not settle them). (1) The loader calls `IFrontEndHooks.afterFrontEnd(module)` where legacy runs the symbol table builder, so the loader does not depend on `sema`. The scheduler (3.2) passes the hook. (2) The syntax of the modules lives in the loader (`syntax`, by the index of the module id), not in the `Module` of the graph: the graph stays plain data. The vector of `ModuleSyntax` copies the stores when it grows, which is no problem for the tests; the arenas of section 4.5 replace it. (3) Errors go to an `IDiagnosticSink`. The loader keeps only the first hard error of a stage, like `ErrorManager.addHardError`, and the front end ends after the stage that raised it (legacy exits in `checkForHardError`). (4) The registration of the runtime modules in `createSourceFile` is part of 3.3d.
- **Order, as in legacy** (`runFrontEnd`): parse; collect the imports (module attributes first, then the imports in source order); set the stage; run the front ends of the dependencies in the order of their names; check for imports that need an OS; call the hook. A stage a module reached is skipped, so in a cycle the module reached first gets its hook inside the front end of its dependency, before that dependency (`testCycleCallsTheHookOfTheFirstModuleInsideTheSecondOne`). A parse error of a dependency comes after all imports of its importer were collected.
- **Import checks:** the resolver (3.3a) first, then the duplicate import name (after the resolution), the module (created once per canonical key, the first creator decides name, parent and `isStd`), the package mark (also set on a file that exists already, never reset) and the edge. In freestanding mode a module with `core.compiler.requiresOs` collects no imports, and the main file gets the error `Unsupported in freestanding mode` at its attribute.
- **Module attributes** are read as legacy does: the last attribute of a name in a `#![...]` line counts (`getAttrValueByName`), a later line overwrites an earlier one, a missing value is `true`, and a bool is its value. **Known gap:** legacy reads the low byte of the storage of any other value (`= 1`, `= 2` and `= 'a'` are true, `= 0` and `= 1.0` are false, a string reads its index in a global list), the loader reads them as `false`. It differs only for an invalid program, e.g. `#![core.compiler.requiresOs = 1]` in a freestanding main file: legacy reports the main file, the loader goes on, and the attribute checker of a later phase rejects the value. It is not worth the global string list; decide it when the attribute checker is ported (4.3).
- **`checkForOsRequiringImports`** is a method of the loader (the first import in source order that needs an OS, with the message about the module itself or about the module behind it, shown by `getDisplayPath`). Std and package files are not checked.
- 15 builtin tests in `module-loader-test` and 1 in `real-file-system-test` (the real file system, in `driver/host`, as `modules` must not import `driver`): the order of `success-valid-import1`, the cycle, one module for several names and spellings, the duplicate names and the own file with the texts of their `exception.out`, the freestanding cases of the corpus (socket, file, transitive, user module, package, main file) with their texts, the module attributes, the port of `testPackageFilesAreMarked`, the behavior without hooks, the fake file system. The test texts replace `/proj/` by `./`, because the pretty file path asks the real file system. They ran with stage0 0.30.2 from a scratch copy, together with the 10 tests of the resolver and the 14 of the graph, because the container has no LLVM headers.
- **Not in 3.3c:** the AST dump between the parse and the collection of the imports (`runASTVisualizer`, WP 2.5 adds a hook for it), the progress counter of `createSourceFile`, and a way to abort from the hook (legacy checks `abortCompilation` after each stage, but its symbol table builder exits through `checkForHardError`). The loader is not in the binary yet (the AST dump of 2.5 and the dependency graph of 3.4 are the first commands that load files), so the ratchet does not change. The corpus cases of `typechecker/imports` and `typechecker/freestanding` run through the binary with them.

**Results (WP 3.3d).**

- `modules/runtime/runtime-catalog` is the data: `RuntimeModule` (the bits of legacy, 1 to 128), `getRuntimeModuleInfo` (import name `__rt_*` and file name in `std/runtime`), `getRuntimeModuleAt` (the order of the registration of legacy), and `RuntimeCatalog`, which interns the names once and maps a type name (`String`, `Result`, `Error`) or a function name (the 11 memory functions, `ok`, `err`, the three error trace and the two stack trace functions) to its runtime module by `Symbol`. A lookup compares ids, so the type checker can ask for every name that it meets. The lists of names of `getRuntimeModuleForTypeName` and `getRuntimeModuleForFunctionName` are the same as in legacy.
- `modules/runtime/runtime-module-manager` is `RuntimeModuleManager` and `SourceFile.requestRuntimeModule`. `requestRuntimeModule(parent, module)` returns the module if the parent imported it (the bit in `Module.importedRuntimeModules`), and otherwise calls `requestModule`: take the module that was requested before, or load it; add the edge from the parent under the import name (always, so a second parent adds a dependant; the module that holds the name counts if it is taken); remember the module; set the bit. `loadModule` resolves `std/runtime/<file>` like an import (the platform variants win, e.g. `error_rt_freestanding.spice`), calls `ModuleLoader.loadRuntimeModule` (the module is created as a std file that is no main file, its front end runs) and then the hook.
- **Decisions of 3.3d.** (1) The steps of sema that legacy does in `loadModule` (merging the registries of the dependencies of the new module, the first type checker run) and in `requestModule` (merging the registry of the runtime module into the one of the parent) are the two methods of `IRuntimeModuleHooks`: `afterLoad(module)` runs after the front end and before the edge is added, as in legacy, and `afterRequest(parent, module)` after the edge was added and the module was remembered, before the parent is marked, for every request (also for a second parent; the module is the loaded runtime module, as in `mergeNameRegistries(*rtFile, ...)`). A runtime file whose front end fails is reported to the sink, and the request gives `noModuleId()` without hooks, edge or mark: the scheduler stops at its next checkpoint, where legacy exits in `checkForHardError`. `afterLoad` also runs for a runtime file that was imported explicitly before, as in legacy, so the steps must be idempotent. This is the part of a request that plan section 5.5 describes as running the loader, the parser, `collect` and `names`. (2) `registerIfRuntimeModule` is not done when a std file is created: whether a file is a runtime module depends only on its path (a std file directly in `std/runtime` that is the variant that resolves for a runtime module), so `isRuntimeModule`/`getRuntimeModuleOf` compute it when asked and keep it. A file that was imported explicitly counts as the runtime module, and `requestModule` finds that module instead of creating one (the first creator decides its name). (3) The manager is not in `ModuleLoader`, because the loader needs no runtime modules to load a program. It uses one method of the loader, `loadRuntimeModule`.
- 12 builtin tests in `runtime-module-manager-test`: the names and bits, all names of the catalog, the request (the module and what it imports, the edge under `__rt_string`, the order of the front ends), the two hooks, a second request, a second parent, several runtime modules of one parent, a name that the user took, the explicit import, a user file with the name of a runtime file and a runtime file that a std file imports relatively (no std file, so no runtime module), a runtime file that fails to load, and the freestanding variants. They ran with stage0 0.30.2 from a scratch copy together with the 39 tests of the loader, graph and resolver.
- **Not in 3.3d:** the calls of the type checker (`ensureLoadedRuntimeForTypeName` and `...ForFunctionName`, which ask the catalog and `isRuntimeModule` and request) come with sema (5g and the milestones that request them), and the merge of the name registries with the hook.

**Results (WP 2.5).**

- `driver/commands/front-end-command` is the command: `runFrontEndCommand(options)` builds the `ImportRoots` (the std dir of `findStdDir`, the dir of the main file, the OS suffix of the target triple, `freestanding` for freestanding builds, and `comparableOutput`), runs `ModuleLoader.load` with the real file system and dumps the AST of every file after its parse. A front end error is printed like `abortWithError` of legacy (the rendered message as the last output) and ends with exit code 1. `main.spice` calls it after the options were resolved.
- `IFrontEndHooks.afterParse(module)` is the new hook of the loader, at the place of `runASTVisualizer` (after the parse, before the imports are collected). It returns `ParseHookResult`: `CONTINUE`, `ABORT` (`--abort-after-dump`: the front end ends without an error, like legacy, which sets `abortCompilation`) or `FAILED` (a dump that cannot be written: the error is reported to the sink and the front end ends at once, like legacy that exits in `abortWithError`). `AstDumpHooks` is in `driver/observers/ast-dump`, with the functions that build the dot code and the file name. A missing std dir is the error of legacy (`Std lib not found`) when the loader meets the first import of the std, after the checks of its path.
- **Output as legacy:** the dot code is the preamble (`digraph {` with `rankdir` for the main file, `subgraph {` for the others, and the `label` with the generic path) and the dot printer of 2.1; to the console as `\nSerialized AST:\n\n<dot>\n`, or with `--dump-to-files` into `<outputdir>/<basename>-ast.dot` and, with Graphviz, an SVG (the same messages, the same Graphviz error for a `subgraph`, byte-identical files).
- **Decision (what a command does when the stages behind the front end are missing).** A compile command ends with exit code 0 after the front end if it asked for the AST dump and nothing that needs a later stage, or if the dump ended the compilation (`--abort-after-dump`, whatever else was asked, as in legacy where every stage checks the flag). What needs a later stage: the other dumps, the statistics file, `run`, and `lint`. Any other compile command prints that the pipeline is not implemented and ends with exit code 2, as before. So the cases of the corpus that only check the dump or an error of the front end pass for good reasons, and a case that needs a compiled program fails, as it has to. The two ratcheted `parser_success...` cases that exit 0 check the AST only: they say nothing about whether the program compiles. The rule goes away when the stages behind the front end exist.
- **The corpus check.** `tools/diff_compilers.py` has a stage `ast` (the default stages include it): it compares what the front end does and ignores what legacy does behind it. If the front end of the new compiler stops with an error (exit code 1), the whole output has to be the one of legacy. Otherwise it has to dump the ASTs of legacy in the same order, nothing else besides the message about the missing pipeline (exit code 2), and legacy may dump more ASTs only from its first runtime module on (the type checker loads them when the front end is over, with what they import), and must not have stopped with an error of its front end that the new compiler did not raise. With the current `src/` built as the oracle, **0 differences in all 1,208 cases** (the test cases with their flags, every std module, the compiler sources and the docs examples), also for the error cases; the 6 files of the lexer fix of #1909, which earlier results could not compare, are covered. Legacy against legacy gives 0 as well, and with the two compilers swapped the check finds the differences. 10 unit tests of the comparison are in `tools/test_diff_tools.py`, among them a new compiler that dumps too few ASTs or none, one that prints more than its ASTs, and an error of the front end that it misses. **What the gate cannot see:** the corpus runs `--test-mode ... --dump-ast` only, so `--dump-to-files`, `--abort-after-dump`, `-d` and a missing std dir are not in it (they were compared by hand with legacy: identical dot files, SVG files, output and exit codes); and a file of `std/runtime` that the front end should dump because it is imported explicitly, and that is missing, would be taken for a runtime module of the type checker.
- **Ratchet:** the 29 `ParserTests` and 10 of the 11 `LexerTests` (the 11th, `lexer_successBlockCommentEnds`, runs the program), and the cases of the loader that the plan lists for 3.4: `imports_errorDuplicateImport1/2`, `imports_errorImportOwnFile`, `...MainRelative`, `...PathTraversal`, `...PathTraversalSymlink`, `...ImportedFileNotExisting`, `...ImportedStdNotExisting`, `...MainRelativeImportNotExisting`, `...SymlinkedPackageEscape`, the seven `freestanding_error...` cases about imports and `requiresOs`, and `CommonTests.common_errorNonExistingSourceFile`. 75 cases in all, 57 new. They check the messages of the loader against the corpus, with the real file system, links and platform variants included.
- **Correction of earlier results.** `src-next/main.spice` has to import a file to put its builtin tests into the test build, and it did not import `modules/graph`, `modules/loader`, `modules/runtime` and `driver/host/real-file-system`. The CI job `next-ratchet` therefore never compiled or ran the tests of 3.3b to 3.3d; they ran in scratch copies only. 2.5 adds the imports. The real build runs 279 builtin tests now, and all pass.
- **Building here.** The container has the LLVM 23.1.6 of the pinned version installed (`llvm-23-dev`), but `build.py` finds LLVM 18 first. `LLVM_DIR=/usr/lib/llvm-23/lib/cmake/llvm python build.py --sources src-next --output-name spice-next` builds the new binary in about 30 s, and `python build.py -b Debug --output build/spice-legacy` the legacy compiler with the current sources. The statements of earlier results that the container has no LLVM headers are not true for this path.
- **Not in 2.5:** the parse throughput gate of the phase (1.3x legacy, measured with `--dump-stats`, which comes with the scheduler of 3.2), the status messages of `-d`/`--debug-output` (`[Parser] for a.spice: Code --> CST (0 ms)`, `[AST Visualizer] ...`, `[Import Collector] ...` and the ones of the later stages), the build products of a compile command (it writes no object file and no executable), and the formatter (2.6).

**Results (WP 2.6a).**

- WP 2.6 is split in two PRs (10.2). **2.6a** is `tools/format` as a library with its builtin tests, **2.6b** is the `format` command (`tools/format/format-command`, the `FormatterTests` ratchet cases, the `format --check` corpus diff and `main.spice`).
- `tools/format/format-config` has `FormatConfig`, the limits and `readFormatConfig(manifestPath, displayBaseDir, error)` on top of the `ManifestReader` (no abort: the first error comes back as `<display path>: <message>`, which the command wraps into the INVALID_MANIFEST diagnostic). `format-token` has `FmtToken` and the token predicates, `needsSpace`, `mustSeparateTexts`, `isAlignable`. `formatter` has `SourceFormatter` (the analysis of the syntax tree, the line breaks, the indentation frames, the comments). `format-source` has `formatSourceCode(sourceManager, file, config, sink, formatted)` and `haveSameTokens`.
- **Decisions.** (1) The formatter reads the tokens of the new stream with their `span` (the whole consumed range of legacy), not `textStart/textStop`. (2) The span stop is behind the last byte, so the token range of a node ends at `span.stop - 1`, and a node without a token (`stop == start`) is skipped like the legacy check `stop >= start`. (3) The parent kind of the unit rule comes from `header.parent` and `store.getKind`. (4) `formatSourceCode` returns a `FormatStatus` (`OK`, `NUL_CHAR`, `SYNTAX_ERROR`, `TOKENS_CHANGED`): lexer and parser errors go to the sink, the other two are compiler errors (IO_ERROR, INTERNAL_ERROR) that the command reports with `getNulCharMessage` and `getTokensChangedMessage`. (5) The verification re-lexes the output in a throw-away `SourceManager`. (6) The parser runs with `checkReservedTypeNames = false`, like the nil source file of legacy.
- **Test counts.** The legacy formatter has 6 builtin tests (the plan said 7: the 7th hit of the search is a string in a comment), `format-command` has 3 (2.6b). 9 builtin tests in `format-test`: the 6 legacy tests, the statuses, the reserved type names and the config of the manifest (`testManifestConfig`, format part).
- **Not in 2.6a:** the command (stdin, directory walk, `--check`, `--stdout`, the backup file, the exit codes), the `FormatterTests` cases and the corpus diff.

**Results (WP 2.6b).**

- `tools/format/format-command` is `runFormatCommand(FormatCommandOptions)`: stdin (`-`, display name `<stdin>`, the config of the working dir, `--check` wins over `--stdout`, no write-back), a directory (`--stdout` is the CLI error `INCOMPATIBLE_OPTIONS`) or a single file, one config per manifest (re-read only if the manifest changes), one `SourceManager` and one `AstStore` per file (so a file is released before the next one is formatted), and the exit code (1 only for `--check` with unformatted files). `format-files` has the directory walk (`collectSourceFiles`, `isExcludedPath`, the sort of `isStringLess`) and the write-back with the owner-only exclusive backup (`writeSourceFile`, `writeBackupFile`).
- **Decision.** The tools layer cannot import `driver`, so the command takes a `FormatCommandOptions` (path, `check`, `toStdout`) that `main.spice` fills from `FormatOptions`. Legacy aborted the process at the first error (`abortWithError`: the message and exit code 1, earlier files stay written). The command returns the exit code 1 after it printed the same message, rendered by `renderDiagnostic` (`[Error|Compiler]:\n<prefix>: <message>`, `[Error|CLI] ...`, the lexer and parser errors by the engine).
- **Corpus check (the exit gate of 2.6).** Run by hand against a legacy build of the same commit, `format --check` over `src/`, `std/`, `test/`, `src-next/` and `docs/` gives the same stdout and exit code (28 unformatted `test/` files, as in legacy). Identical as well: stdin with and without `--check`, `--stdout` on a directory, a missing path, `--stdout --check`, and the write-back of a directory (same files, same output, error of an unparsable file at the same place). The differential harness skips the `formatter` suite, so it has no stage for this yet.
- **Ratchet:** the 9 `FormatterTests` cases. 5 builtin tests in `format-command-test` (the 3 of legacy, one for the write-back without a backup left behind and one for the exit codes of `formatFile`), 293 builtin tests in all.
- **Not done:** a `format` stage in `tools/diff_compilers.py` (the corpus check above was done by hand, in the scratchpad).

**Results (WP 3.2a).**

- WP 3.2 is split in three PRs (10.2): **3.2a** `driver/progress` (the compile progress bar), **3.2b** `driver/stats` (stage timers, `--dump-stats` format v1, line count, job count), **3.2c** `driver/context` and `driver/pipeline` (`CompileContext` with `reserveObjectFileStem`, the `Scheduler` skeleton for the front end, the wiring in `main.spice`, `--dump-stats` for the front end run).
- `driver/progress/compile-progress` ports `CompileProgress` with the step arithmetic, the phase labels, the heartbeat thread and `shouldShowCompileProgress`. The std `ProgressBar` draws the bar unchanged. Modules replace source files in the names (`addModule`, `moduleCount`).
- **Decisions.** (1) No global `ACTIVE_COMPILE_PROGRESS` (principle P4). Legacy needs it so that `abortWithError` and the linker can reach the bar. The scheduler owns the bar and clears it before it renders an error (`renderStop`), and the linker (phase 7) gets the bar passed for `printAboveBar`. `isCompileProgressActive`, `printAboveActiveCompileProgress` and `clearActiveCompileProgress` are therefore not ported. `enable` no longer registers the bar. (2) `shouldShowCompileProgress(options, stdoutIsTerminal)` takes the terminal check as a parameter, so the test does not depend on the machine. The scheduler passes `isStdoutTerminal()`.
- 8 builtin tests in `compile-progress-test`: the 7 of legacy that need no global state, and `testPrintAboveAndClear` for the facts of `testActiveCompileProgress` that remain (a bar is disabled before `enable`, printing above it keeps it enabled, clearing disables it for good, both are no-ops on a disabled bar). The terminal part of the options test is checked for both values of the parameter.
- **Not in 3.2a:** the calls of the scheduler (`addModule` at the creation of a module, `finishFrontEnd` after the declaration collection of a module and so on, 3.2c), the stats (3.2b).

**Results (WP 3.2b).**

- `driver/stats/stage-timers` has `StageTimers` (the exclusive, nested timers of the front end and the middle end, `startStageTimer`/`stopStageTimer` of legacy; the times of all modules in one flat `Vector`, `module * STAGE_COUNT + stage`), `setStageTime` for the back end (a slot per module, reserved before the threads start), `WallTimer` for the wall times, and the `IMicroClock` interface with `SystemClock`, so the tests use a fake clock.
- `driver/stats/compile-stats` has `buildCompileStats` (format v1, same keys and order as legacy), `serializeCompileStats` (pretty, trailing newline), `writeCompileStats` (returns the message `Failed to write compile statistics: <path>`, which the scheduler reports as the IO_ERROR diagnostic), `getCompileJobCount(options, coreCount)` and `getTotalLineCount(sourceManager)`. The builder takes plain values (`CompileWallTimes`, `CompileStatsCounters`, the job count, the peak memory) instead of the resource manager, so it does not depend on `sema` or `codegen`; the scheduler fills them (3.2c).
- **Decisions.** (1) `counters.lines` reads the texts of the `SourceManager` instead of reading the files from disk a second time as legacy does. The numbers are the same unless a file changes during the compilation. Virtual sources (`addString`) count too, which legacy has no equivalent for. (2) The reservation of the object file stems (`reserveObjectFileStem`, `testReserveObjectFileStemIsUniquePerCompilation`) moves to 3.2c, where `CompileContext` owns it.
- 9 builtin tests in `compile-stats-test`: the 2 of `compile-stats` (the opt level names, and the build of the stats with a fake clock and fixed counters instead of a run of the front end), `testGetTotalLineCount` of the resource manager, and the nesting, accumulation, back end, wall timer, serialization, write and job count cases.
- **Not in 3.2b:** the scheduler calls (start/stop around the stages, `--dump-stats` in `main.spice`), the status messages of `-d`, and the printed summary of `dumpCompilationStats` (3.2c).

**Results (WP 3.2c).**

- `driver/context/compile-context` is `CompileContext`: the options, the `SourceManager`, the `Interner`, the `DiagnosticEngine`, the `StageTimers` and wall timers, the `CompileProgress` and the `ObjectFileStems`. It must not move while a compilation runs, because the loader and the observers hold pointers into it. The module graph stays in the `ModuleLoader` until the later phases need it elsewhere. `object-file-stems` ports `reserveObjectFileStem` with its test.
- `driver/pipeline/scheduler` is `Scheduler`. `runFrontEnd` does what `compileProject` does up to the front end: the wall timers, the progress bar (`shouldShowCompileProgress`, `enable`), the loader with the AST dump hook, the checkpoint (the error that stopped the front end is the last output, after the bar was cleared), and the statistics. It replaces the body of `runFrontEndCommand`. The stages behind the front end join it with their phases.
- **Decision: the observer of the loader.** The timers and the progress need the stage boundaries inside the front end, which the loader owns (the front end of the dependencies runs inside the import collector). `ModuleLoader.observer` (`IFrontEndObserver`: `onModuleCreated`, `onStageStart`, `onStageStop` for the parser, the AST visualizer, the import collector and the symbol table builder) reports them. It is an extra field, so the existing hooks and the constructor stay. Every start is followed by its stop, also if the stage fails. `runFrontEnd` of the loader got a helper, `runImportCollector`, to keep the stop on every path. The scheduler maps `onStageStop(SYMBOL_TABLE_BUILDER)` to `finishFrontEnd` like `SourceFile.runSymbolTableBuilder` does.
- **`--dump-stats` works for the front end.** The file is written when the front end went through and no abort was requested (legacy writes it after the whole pipeline, and not for an aborted compilation). The stages behind the front end have no numbers, so they are 0, and `sourceFiles` counts the modules of the front end (legacy counts the runtime modules that the type checker loads as well). A command that asks for nothing but the statistics writes the file and then ends with the message that the pipeline is missing (exit code 2), so `needsLaterStages` does not count the statistics any more.
- **Parse throughput (the gate of phase 2).** `build src/main.spice --dump-stats` with the legacy compiler (built from this commit) and the new one: `lexerAndParser` 196 ms for 73,481 lines against 90 ms for 70,915 lines, which is about 2.1 times the throughput of legacy (the gate is 1.3). The line counts differ because legacy loads the runtime modules in the type checker. Measured once, on the development machine.
- 4 builtin tests: `testSchedulerTimesTheStagesAndCountsTheModules` (`scheduler-test`), `testObserverSeesTheStagesOfTheFrontEnd` and `testObserverStopsTheParserAlsoIfItFails` (loader tests), and the port of `testReserveObjectFileStemIsUniquePerCompilation`. The AST visualizer is timed only with `--dump-ast` or `--test-mode`, like legacy. `Scheduler.runFrontEnd` itself has no unit test (it needs the real std dir): the statistics file after a successful front end, no file after `--abort-after-dump` or an error, the exit code 2 after the file, and the I/O error of an unwritable file were checked by hand against the binary. The ratchet is unchanged (86 cases pass); `--dump-stats` has no corpus case, as in legacy.
- **Not in 3.2c:** the status messages of `-d` and `dumpCompilationStats`, the middle end and later checkpoints, the parallel back end decision, and the linker timer (all need their stages).

**Results (WP 3.4).**

- `tools/viz/dependency-graph` has `buildDependencyGraphDotCode(graph, root)`: the preamble of the main file, a node per module (path relative to the main file, label with the file name), an edge per import, in the order of `getDependencyGraphWalk` (3.3b). The scheduler dumps it behind the front end, where legacy runs the visualizer at the end of the middle end: to the console as `\nSerialized Dependency Graph:\n\n<dot>\n`, or with `--dump-to-files` to `<outputdir>/<main>-dependency graph.dot` and an SVG. `--abort-after-dump` ends the compilation after it.
- `driver/observers/dot-dump` is the Graphviz check, the write and the SVG step that the AST dump had inline (`writeDotDump`, `reportIoError`). The AST dump uses it now, with the same output.
- **Legacy quirk reproduced.** The file of `--dump-to-files` is named after the caption in lower case, with the space: `source-dependency graph.dot` and `.svg`. A run of both compilers gives the same file name and byte-identical dot code. It is not a deviation, and no issue is filed.
- **`success-valid-import2` is not in the ratchet.** Its reference lists the runtime modules (`rtti_rt`, `string_rt`, `error_rt`, `error_trace_rt`, `analysis`) that the type checker requests when it meets a std type, and the case runs the program (`exit-code.out`). Both need the stages behind the front end, so the case joins the ratchet with the type checker (phase 5, where `requestRuntimeModule` is called) and the back end. The gate of 3.4 holds for `success-valid-import1`; the import error cases of the phase were ratcheted with 2.5.
- **Ratchet:** `TypeCheckerTests.imports_successValidImport1` (87 cases). 1 builtin test in `dependency-graph-test`, the graph of that case against its reference.
- **Check against legacy** by hand (the corpus has no other case with `--dump-dependency-graph`): console and file output of `success-valid-import1` and the file name are identical. The differential harness has no stage for it (open, like the `format` stage of 2.6). The dump runs right after the front end, so a case that legacy stops on in the type checker prints the graph here and not there: re-check the error cases that use `--dump-dependency-graph` when the type checker lands.

**Results (WP 4.1a).**

- `sema/types/type-kind` has `TypeKind` with the **ordinals of the legacy `SuperType`** (the ordinal feeds the type hash of legacy, a new kind goes to the end) and the kind predicates. `qualifiers` has `Qualifiers`, one bit set with the bit indices of legacy: `getDefaultQualifiers`, `merge` (asymmetric: a side with neither sign takes the sign of the other), `equals` (const, signed, unsigned and heap only), `matches` with constify, `eraseWithMask` (with the quirk that both signs in the mask end as unsigned), and `getKeyBits` (the bits that the hash of legacy folds in, public left out).
- `type-store` has `TypeId`, `QualType { id, quals }`, `TypeNode` and `TypeStore`. A wrapper holds the type it wraps (`int*&` is `Ref(Ptr(Int))`, not a chain). `intern` finds or adds a node under a hash bucket, behind the `ConditionalLock` of the base layer. A nominal type (struct, interface, union, enum) is keyed by **kind, name, legacy custom type id and the template types**, as agreed for 4.1 (instead of the opaque instance ids of the plan, which 4.2 maps onto it). The name is a `Symbol`, so the printer of 4.1b needs no model.
- **What is part of the key.** The types and the qualifier key bits of the template types and of the parameter and return types, because the hash of legacy folds them in (so `Box<const int>` and `Box<int>` are two types, although `==` of legacy ignores the qualifiers: the bucket never meets). `hasCaptures` is part of the key of a function (legacy hashes it, and its `==` ignores it). The interface key includes the template types too (the `==` of legacy leaves them out, its hash does not). `hasGenericParts` is computed once when a type is created. The slot 0 of the parameters of a procedure holds `dyn`, like the type checker of legacy fills it. The nodes live in a vector, so the store has to be complete before the parallel back end starts (it only reads then): the lock stops two threads from interning at once, but does not make a read safe against an insert. The array size is an `unsigned long`, legacy has an `unsigned int`.
- `type-ops` has the operations as free functions over the store (legacy methods need the store, and a method must sit in the file of its struct): the predicates, `getContained`, `getBase`, `replaceBase` (with the quirk of legacy that the innermost wrapper is dropped if both types end in a reference), `getWithLambdaCaptures`, `getWithBaseTemplateTypes`, `getWithFunctionParamAndReturnTypes`, `toPtr`/`toRef`/`toArr`/`toLValueRef`/`toConstRef`, `unwrapBoth`, `unwrapBothWithReferenceWrappers`. The derivations that raise a semantic error in legacy return a `DerivationError`, the caller reports `getDerivationErrorMessage` (the texts of legacy).
- **Not ported from the legacy files:** `getWithBodyScope` and the body scope in the identity of a nominal type (legacy keeps a struct apart from the substantiation of the same `typeId` by its scope; here 4.2 and 4.3 have to guarantee that a custom type id is unique per manifestation), `toLLVMType`, size, alignment and offsets (`ITargetLayout`, 4.1c), `getStruct`/`getInterface`/`getUnion` and the triviality queries (`sema/instantiate`, `sema/members`), the std type predicates (`isStringObj` and so on, `sema/model/well-known`), `isSelfReferencingStructType`, `isCoveredByGenericTypeList`, `getAliased`, and the global `TypeRegistry` pointer (the store is passed).
- **Differences that the plan allows.** The hash values differ from legacy (`combineHashes` of the std over the new key), so the `typeid` and type hash metadata of the IR differ: the IR work package (phase 7) has to reproduce them or use `-next` refs. The set of types of a dump differs, because legacy interns the intermediate chain prefixes that a wrapper type needs no entry for.
- **Spice constraints met.** A global constant needs a literal (no `|` or `<<` of other constants). `type` is a keyword, so a field or parameter cannot be named `type` (`QualType.id`). An id alias needs its tag to be declared first, so `TypeId` is `Id<TypeTag>`.
- 21 builtin tests in `types-test` (the legacy files have none): the qualifiers, interning, nominal and function identity, generic parts, base and depth, the derivation errors, reference kinds, the `isConst` quirk, predicates, `replaceBase` and the unwrap helpers. They check the facts of the reading of the legacy files; the corpus diagnostics compare them from 4.1b on.

**Results (WP 4.1b).**

- `sema/types/type-printer` has `TypePrinter` (pointers to the store, the interner and the disambiguator) with `getTypeName` (a type without qualifiers: the wrappers print behind their base, then the element names of legacy), `getName` (with the qualifier prefixes `public`, `compose`, `const`, `heap`, `signed`, `unsigned`, in this order and only where they differ from the defaults of the base type; a `const` only on a type with wrappers), `getTemplateArgName` (prints the `const` of a type without wrappers too) and `dumpTypes`. The flags are the ones of legacy: `withSize`, `ignorePublic`, `withAliases`. The text of every kind is the one of legacy, e.g. `f<int>(int,int)`, `f()`, `f[]<int>()`, `p(bool,int)`, `Pair<int,long*>`, `enum(Color)`, `int*[3]`.
- `NameDisambiguator` is the deterministic version of the type name disambiguator (5.6). The names are claimed with `claim(name, typeId)` when the declarations are collected (4.3), `finalize()` ranks the claims of each name by type id, and `getSuffix` gives `""` for the lowest id and `.1`, `.2`, ... for the others. A name that is printed without a claim is claimed on the spot, behind the others: legacy claimed everything this way, in the order of the output. So the suffix does not depend on the order of the output as soon as the collection claims the names. The claims are locked like in legacy, because names are printed on several threads in the back end. The instance lives in the compilation context (3.2c's `CompileContext` gets it with the first user in 4.3).
- `dumpTypes` is `TypeRegistry.dump`: the name of each type of the store, without qualifiers and without `public`, sorted by name, one line per type. The set of types is the one of the store, so a dump differs from legacy by the intermediate chain prefixes that legacy interned (`-next` refs, 8.6).
- **Quirk of stage0.** A function that declares the implicit `result` of the type `String` and assigns to it crashed (the string is not constructed before the assignment, `realloc` of a garbage pointer, only visible in a debug build). A recursive function with the implicit `result` returned an empty string through the default arguments. The printer uses local strings only.
- 12 builtin tests in `type-printer-test` (the legacy has none; the texts come from the code and the `type-registry.out` references of the corpus): the names of all kinds, the wrappers and array sizes, the qualifier prefixes in order, structs with template types, enum/generic/alias, functions and procedures with captures, the suffix claimed by print order and ranked by type id, and the dump, and the flags that reach nested types (the template types and the parameters print with the default `withAliases`, `withSize` and `ignorePublic` reach them).
- **Not in 4.1b:** the claims of the collector (4.3), the diagnostics that print types (from 4.4 on), where the printer is compared with the `exception.out` files of the corpus.

**Results (WP 4.1c).**

- `sema/types/type-relations` has the relations of legacy in one place, as free functions over the store. **Identity** stays the equality of ids. `matchesType` is `Type.matches`, which is looser than the identity and compares structurally: the qualifiers of the template types and the captures of a function do not count (`Box<const int>` and `Box<int>` are two ids that match), an interface ignores its template types, an alias matches any alias, and `ignoreArraySize` skips only the arrays on the way down. `matchesQual` is `QualType.matches` with its flags. Its special case for a string and `const char*` is dead in legacy (`isConst` is false for a pointer) and is ported as it is, with a test that pins it.
- **What the relations ask the model.** `IRelationsEnv` (interface types of a struct, the first field of a struct, a generic parameter of the candidate by name, same declaration scope) keeps the layer free of `sema/model`. 4.2 implements it. `isDeclaredInSameScope` replaces the `getBodyScope().parent` check of the type matcher.
- **`getCommonConversion` instead of one `convertible(from, to, mode)`.** The conversions are spread over the assignment, cast and argument rules of legacy, and several of them raise hard errors in the middle of the order (`ensureNoConstAssign`, the rvalue reference checks, `performStructAssign`). Only the rules without a rule table (`getAssignResultTypeCommon`) are pure type relations: the reference binding, `char* = string`, array to pointer, `Interface* = Struct*` and `T* = heap T*`. They return a `CommonConversion` and a `ConversionError` with the legacy message, and the checker reports it. The ones with a table (casts, the operator rules) belong to 5a, the penalty scoring of the arguments to 5b.
- **Unification.** `unify` is `matchRequestedToCandidateType` in the order of legacy, including the early out for a const value behind a reference or pointer candidate and the fix-ups of reference and const in the known and the unknown generic branch. `TypeMapping` is two parallel vectors (small, deterministic). `checkTypeConditionOf` is `GenericType.checkConditionsOf`. `substituteType` is the pure part of `substantiateTypeWithTypeMapping`: a struct keeps its custom type id, and the lookup of the concrete manifestation (`getStruct`, the unknown-struct error) is up to the instantiation (5d). The `==` of legacy for the enum compares the body scope. Here the enum compares its custom type id only, which 4.2 and 4.3 have to make unique per declaration (as agreed for nominal types in 4.1a).
- **Not in 4.1c:** `isCoveredByGenericTypeList` (a use check of generic parameters, 4.4), `isSelfReferencingStructType`, the casts, the operator rule tables and `ensureNoConstAssign` (5a), the argument matching and the penalty scoring (5b), `performStructAssign` (5c).
- **`sema/types/target-layout`.** Design decision (the plan asked for a data layout string without a module): sema needs no LLVM at all. `ITargetLayout` gives the size and alignment of the **scalars** (`DOUBLE`, `INT`, `SHORT`, `LONG`, `BYTE`, `CHAR`, `BOOL` and `PTR` for pointers, references, strings and arrays of an unknown size). The layout of the aggregates (`layoutStruct` with the packed flag, `layoutUnion` as `{ i32, [0 x MaxAlign], [maxSize x i8] }`, arrays, functions as `{ ptr, ptr, i64 }`, interfaces as `{ ptr }`) is computed here with the rules of the LLVM data layout, on the same shapes that `toLLVMType` builds. `IAggregateShapes` gives the element lists of structs (with the synthesized vtable pointer and the implicit interface fields) and unions, and the packed flag. `codegen/target` implements `ITargetLayout` from the data layout string of the target (a table of eight scalars, no module), and `sema/model` implements `IAggregateShapes`. `getTypeLayout`, `getAggregateLayout` and `getFieldOffset` serve `sizeof`, `alignof` and `offsetof`. Legacy asks LLVM for every query (`createDataLayout` per call). A type without a layout (dyn, generic, unresolved, alias) returns false where legacy asserts.
- **Checked against known numbers, not against LLVM.** The tests use the x86-64 Linux numbers (`bool` is `i1` with the alloc size 1, `long` is 64 bits). A cross-check with `sizeof`/`offsetof` of the corpus (`success-sizeof`, `success-alignof`, `success-offsetof`, `success-packed-struct`) needs the type checker (phase 5).
- **Spice constraints met.** `type` is a keyword (parameter names), `result` cannot be declared as a local, `Vector.get` returns a reference but cannot be assigned (use `v[i] = x`), and a struct that implements an interface is passed as `IFoo*`.
- 20 builtin tests (14 and 6): `type-relations-test` (matching quirks, `canBind`, the interface and composition helpers, the common conversions with their errors, unify with known and unknown generic types, the const early out, template and function types, type conditions, substitution) and `target-layout-test` (scalars, arrays, functions, interfaces, padded, packed and vtable structs, unions, the offset path and its invalid cases). The ratchet is unchanged (87 cases), no corpus case depends on the relations before the type checker.

**Results (WP 4.2a).**

- `sema/model/decl-id` has `DeclId` (an `Id<DeclTag>`), `DeclKind` and `isTypeDefinition`: the layer of the names needs only the ids. The declaration and instance tables are 4.2b.
- `sema/names/module-scope` has `ModuleScope` (a table sorted by symbol: `insert` returns false for a duplicate, the collector of 4.3 reports it, legacy asserts) and `MemberTable` (fields, enum items; `orderIndex` is the number of members before, implicit interface fields first). **Functions are not in the module scope:** legacy inserts them as `name:codeLoc`, so they never collide with another name. Overloads and methods are found through the candidate index (5.8) and the owner. Imports are in the module scope under the import name and share the namespace with the declarations.
- `sema/names/import-table` has `ImportTable`: a record per import (importer, import name, path as written, `used`). It replaces the symbol of the import in the global scope of legacy, that the registry entries point to. The runtime modules have no record (`noImportId()`).
- `sema/names/name-registry` has `NameRegistry` (a sorted flat table plus the ambiguity records) with `add` as the exact port of `addNameRegistryEntry`: with `keepNewOnCollision` or a free name the new entry replaces the old one and clears the ambiguity, otherwise the colliding imports are recorded and the name is **removed**. `NameEntry` has the declaration, its kind, the owner module (the `targetScope.sourceFile` of legacy) and the import.
- `sema/names/name-tables` has `NameTables` and the merge. `merge` is `mergeNameRegistries`: only the **own** names of the imported module are taken (nothing is exported transitively, so the order of the merge steps does not change the result), as `import::name` (first wins) and as `name` (never over an own name, `keepNewOnCollision` is the flag of the **imported** module). `mergeRecursive` keeps the order and the guard of legacy (own `merged` flag per module, direct dependencies first, then the recursion) and gives the steps of `getRegistryMergeOrder` for a fresh graph. `NameMergeHooks` implements `IRuntimeModuleHooks` for the names (`afterLoad` is idempotent through the flag, `afterRequest` merges directly without an import record). The first type checker run of `afterLoad` joins in phase 5.
- **The registry is not frozen after the merge.** The plan says 'built once', but legacy adds names later (the type checker registers struct names it meets, type-checker.spice:395, 444, with `keepNewOnCollision=false`), so `addLateName` stays.
- **There is no separate export table.** Legacy exports every top-level name (`public` is checked later, `INSUFFICIENT_VISIBILITY`), so the export table is the own entries of the registry (`owner` is the module). The merge reads them from there.
- `getAmbiguousNameMessage` and `isQualifiableImportName` are ported with the texts of legacy (`'X' is exposed by both 'a' and 'b'. Please qualify it, e.g. 's1::X'`, the list form for more imports, the alias hint if no import name can be written in source). The raise sites (soft `AMBIGUOUS_SYMBOL`) are 4.4 and phase 5.
- **The third exposer (#1939).** Legacy registered a name again after a collision had removed it, so a name that three imports expose resolved to the third one. Legacy got the fix (PR #1940), and `NameRegistry.add` has it: an import that exposes a collided name joins the colliding imports. An entry without an import (a late name) keeps the old behavior. Not a deviation: both compilers agree. `testThreeExposersAreAmbiguous` and `testLateNameOfAnAmbiguousNameKeepsTheLegacyBehavior` pin it.
- **`IRuntimeModuleHooks.afterRequest` got the import name** (`__rt_...`): legacy merges under it, also if the requester holds the name for another module or imports the runtime file under another name, so the hook cannot find the name through the edge.
- **`NameEntry` is smaller than `NameRegistryEntry`:** `typeId` and `targetScope` are derived from the `DeclId` (the declaration has the custom type id, 4.2b, and the module). `hasNameRegistryTarget` is `NameTables.hasNameTarget` (without the `used` mark). `nameRegistryTargetEntryCounts` and `isStructKnownByNameRegistry` (a cache and a query of the type checker) come with the instantiation (5d). Functions, procedures and methods are in the registry (under `name` and `Struct.method`), but not in the module scope. `MemberTable` has no anonymous symbols: the collector inserts none.
- **Not in 4.2a:** the duplicate checks and their errors (`DUPLICATE_SYMBOL`, `VARIABLE_DECLARED_TWICE`, `FUNCTION_DECLARED_TWICE`, 4.3), the shadow warning of `SymbolTable.insert` (a member or top-level name that a parent scope has, 4.3 asks `ModuleScope.contains`), the lexical scopes of the bodies and the captures (phase 5).
- 21 builtin tests in `names-test` (the legacy files have none): the module scope, the member table, the merge with qualified and bare names, the `used` mark, own names winning, no transitive export, two, three and four exposers, the keep flag, the alias hint, the guard and order, a circular import, the runtime hook and late names. The ratchet is unchanged (87 cases).

**Results (WP 4.2b).**

- `sema/model/decls` has the declarations, immutable after collection (4.3): `FunctionDecl` (owner, template parameters, `ParamDecl`s with the optional flag and the default value, the return type expression, `FunctionFlags`), `StructDecl`, `InterfaceDecl`, `UnionDecl`, `EnumDecl`, `AliasDecl`, `GlobalVarDecl`, `ExtDecl` and `GenericParamDecl`. They hold names, flags and `NodeId`s of the syntax, no types (4.4 resolves them). **One `DeclId` space:** `DeclHeader` has the common part (kind, name, module, node, visibility) and the slot in the table of the kind, `DeclTable` has one vector per kind and `getStruct(id)` and the like, which assert the kind. A generic parameter lives only in the `templateParams` of the declaration that lists it, `DeclKind::GENERIC_PARAM` is the kind of its name in a scope. An enum item has no declaration (`DeclKind::ENUM_ITEM` is the name `Enum::item` of the registry). A function is `FUNCTION` or `PROCEDURE` by its return type expression. `addFunction` puts a method into the method list of its owner, so the order of the methods is the order of the declaration, and for an interface the position is the vtable slot (legacy: the signature index, `visitInterfaceDefPrepare`).
- **The custom type id is unique per declaration** (the open point of 4.1a and 4.1c): `StructDecl`, `InterfaceDecl`, `UnionDecl` and `EnumDecl` carry `customTypeId`, the collector (4.3) assigns it in the legacy parser order. The type store keys a nominal type by (kind, name, custom type id, template types), so the manifestations of one declaration differ by their template types, and no two instances have an equal key. The body scope of legacy is no part of the identity.
- `sema/model/instances` has `FunctionInstance` (decl, concrete template types, the **arity**, the resolved `thisType`, return type and parameter types, `isVirtual`, `vtableIndex`, `implicitDefault`, the inherited default method, the `SirBodyId`), `StructInstance`, `InterfaceInstance` and `UnionInstance`. `InstanceTable` keeps the instances of each declaration in **creation order** and finds the instance of a nominal type by its `TypeId` (`findStruct`, `findInterface`, `findUnion`). The instance of a type exists once (asserted), and the lookup checks the kind, because one map serves the three tables. **Not yet:** the lookup of a function instance by its signature is `FunctionInstantiator.findInstance` (5d.3b), and the link of an instance to its preset (`genericPreset` of legacy) is `OverloadMatch.preset` of the call that made it, with `FunctionInstance.isSubstantiation` as the flag (the `isPreset` flag is all there is for structs). `FunctionFlags` holds the flags of legacy that the collector reads, but not yet the kind of an allocator function and `core.compiler.redZone`, which join with 4.3.
- **An optional-parameter arity is an instance of the same declaration** (plan 4.4): `getParamArities` is `substantiateOptionalParams` as a list of parameter counts, `addFunctionArities` creates the instances in the order of increasing arity, without a copied scope. The function is ported as it is, including a case that real input cannot reach: a mandatory parameter behind the first optional one counts in the later arities, but no arity ends at it (`(a, b?, c)` has the arities 1 and 2). The type checker of legacy reports the soft error `INVALID_PARAM_ORDER` for such a parameter and **drops it** before the arities are made (`visitParamLst`, type-checker.spice:2362-2368), so the signature resolver of 4.4 has to report the same error and drop the parameter. `ParamDecl.isOptional` means that the parameter has a default value.
- `SirBodyId` (with `noSirBodyId`) is declared here, because the instance has to refer to its body and `sema/sir` may import `sema/model`, not the other way round.
- **Not in 4.2b (4.2c):** the signature texts (`getSignature`, `getScopeName`, `getMangledName` inputs), the side tables for `used`, `isNewlyInserted`, `implicitDefaultMembersDecided`, lifecycle states and capture access types, and the implementations of `IRelationsEnv` (interface types, first field, generic parameter by name, same declaration scope) and `IAggregateShapes` (struct elements with the vtable pointer and the implicit interface fields first, packed, union fields). **Not in 4.2 at all:** `matchStruct`, `matchFunction`, the instantiation order (5d), the default members (5c), the checks of the declarations (4.4).
- **Legacy quirks to reproduce later, found while reading** (the attributes only on the first arity, `areAllFieldsInState` indexing the explicit count over all fields, the one `vtableIndex` counter across the interfaces of a struct, the shared interface method pointers that are substituted in place): the model has the room for the correct form (per-instance substituted signatures, an index per interface segment), the legacy behavior is reproduced first where the type checker (phase 5) uses it, and the deviations are recorded then.
- 9 builtin tests in `model-test` (the legacy files have none): the declarations of every kind, the vtable pointer rule, the method lists of the owners, the flag defaults, the arities (none, all mandatory, mixed, only optional, the quirk), the instances in creation order across declarations, and the lookup of nominal instances by type. The ratchet is unchanged (87 cases).

**Results (WP 4.2c).**

- `sema/model/signatures` has the texts of legacy as free functions over the printer: `getFunctionSignature` (`f<string> Vector<double>.setData<double>(double)`, `p run(int,int?)`: the return type or `p`, the type of `this` with its template types and the member access token, the name, the template types, the parameters with `?` for an optional one), `getFunctionInstanceSignature`, `getFunctionInstanceScopeName` (`getSignature(false, true, false, true)`), `getStructSignature` (`Pair<int,double>`, the last fragment of the name), the scope names of structs, interfaces and unions, and `getNominalScopeName` (a manifestation by its signature, a preset by its full name). Legacy substitutes a template type through the type mapping, here the instance holds the concrete types, so no mapping is needed. `getMangledName` stays with the IR (phase 7), the instance holds its inputs. `SCOPE_ACCESS_TOKEN` and `MEMBER_ACCESS_TOKEN` moved to `sema/model/decl-id`, because `sema/names` imports the model. The scope prefixes are public.
- `sema/model/analysis` has the side tables (plan 4.4): `AnalysisTables` with a state per function instance (`used`, `alreadyTypeChecked`, `isNewlyInserted`) and per struct, interface and union instance (`used`, `isNewlyInserted`, `implicitDefaultMembersDecided`). A state is created with the defaults when it is first written, the readers return a copy and never grow the table, and `freeze` forbids further writes (the back end only reads). The `Lifecycle` keeps the **current state only**: legacy keeps the history of events, but only the last state is ever read. A variable without an event is dead, so `update` reports the two internal errors of `SymbolTableEntry.updateState` (`DESTROY_UNINITIALIZED`, `DESTROY_DESTROYED`) as a `LifecycleError` with the legacy message, and the state stays. `Capture` has the pass mode and the access type: the mode is decided when the capture is made (structs, interfaces and unions by reference), a write makes it a reference and it never goes back. The lambda checker records captures explicitly (5f), no lookup creates them. **Open until phase 5:** `Lifecycle` and `Capture` are value types, and no table owns them yet. They belong to the locals of a body (the local ids of the SIR, where `Capture` then replaces its `Symbol name`, which is ambiguous under shadowing), and the owner of the lifecycle states of the fields of a struct instance (legacy: `Struct.areAllFieldsInState`, `resetFieldSymbolsToDeclared`, 5c) is not decided.
- `sema/model/model-env` has `ModelEnv`, the implementation of `IRelationsEnv` and `IAggregateShapes` over the declarations and the instances. `getInterfaceTypes` and `getFirstFieldType` read the struct instance (the **explicit** first field, not the first LLVM element). `isDeclaredInSameScope` compares the **modules** of the two declarations, because every struct, interface and union is declared at the top level of its module (the `getBodyScope().parent` of legacy). Both types need an instance (the instances are created when the signatures are resolved, 4.4: legacy registers the type of a struct in `visitStructDefPrepare`, and creating them earlier would change the order of the types in the store), and a type without one has no scope. `getFirstFieldType` answers false for a type without an instance, as legacy does for no struct (the two interface questions assert there and here). `findGenericParam` (the `resolveGenericTypeByName` of type-matcher.spice:32-42) searches the generic parameters of the candidate, that the instantiation sets with `setCandidateParams` (a pointer: the instantiation owns the list and keeps it alive while it matches, 5d): a template type that was replaced by a concrete type is only found if `genericOnly` is off. `getStructElements` has the elements of `toLLVMType` behind the vtable pointer: one element per interface in the order of declaration, then the explicit fields. **The vtable pointer is no element of that list:** `IAggregateShapes` of 4.1c got `hasVTablePtr` (a struct without interfaces that emits a vtable, legacy `hasSynthesizedVTablePtr`), and `getAggregateLayout` adds the pointer layout itself, because legacy asks LLVM for a pointer type and registers no type. So no layout query interns a type in the shared store (the store has to be complete before the parallel back end), and `ModelEnv` holds a `const TypeStore*`. The index path of `getFieldOffset` counts the LLVM elements, so the vtable pointer is element 0 and nothing can follow it. `isPacked` and `getUnionFields` read the declaration and the instance. A test computes the size of a struct through `getTypeLayout` and `getFieldOffset` with the environment.
- **Not in 4.2:** the instantiation (`matchStruct`, `matchFunction`, 5d, which fills the candidate parameters and the states), the decision about the default members (5c), the checks of the declarations and the resolution of the types of the instances (4.4), the lifecycle and the captures of the locals of a body (phase 5, the types are here).
- 17 builtin tests (6 + 4 + 7 new, `signatures-test`, `analysis-test`, `model-env-test`; the legacy files have none): the texts of the doc comments of legacy, the optional marker, the sizes and aliases (`f<int> f(int[3],const char*)` as a scope name), scope names, the defaults and growth rules of the tables, the frozen tables, the lifecycle transitions and messages, the capture modes, and the environment questions with the relations and the layout (also: no query adds a type). The ratchet is unchanged (87 cases).

**Results (WP 4.3a).**

- `sema/collect/collector` has `DeclCollector`, the part of legacy's `SymbolTableBuilder` that is about declarations. It runs in the `afterFrontEnd` hook of the loader, so once per module, after its dependencies, like legacy. The steps per declaration are the ones of legacy: the duplicate check against the module scope (which also holds the imports, the names of which the collector inserts first), the members, the qualifier check, then the declaration, the scope entry and the name registry entry. Struct, interface, union, enum, alias, global, external function, generic type, main function and functions (with methods and signatures) are covered. The collector goes on after an error like legacy (the sink keeps the first), and the stage fails if it reported one.
- **`IFrontEndHooks.afterFrontEnd` returns a bool** now (a test of the loader covers it): a collector error ends the front end with that error, where legacy calls `checkForHardError` behind the symbol table builder. `PipelineHooks` (driver) composes the AST dump and the collector, `CompileContext` holds the `SemaContext` (type store, declarations, instances, names, side tables, the counter of the type ids), and the scheduler finalizes the name disambiguation behind the front end.
- **Decision: the custom type ids are assigned at collect time**, not at parse time like legacy. Legacy numbers the declarations while it parses a module, so the importer comes before its dependencies. Collect runs behind the dependencies, so a dependency gets the lower ids here. The ids are unique per declaration, their order within a file is the source order, the counter starts at 256 and an alias consumes a number as well. The type hash of the IR differs from legacy anyway (4.1a), what changes is which of two same-named types of different modules gets the bare name and which the suffix of the disambiguation. If a corpus case shows a difference, the assignment moves to the parse hook (a small change).
- **Where the plan and legacy differ in what a name is:** a function, procedure or method is **no name of the module scope** (legacy inserts it as `name:codeLoc`), but it is a name of the registry, where the **last overload wins** (legacy: the guard `hasNameRegistryTarget` is dead, because every overload has its own entry). The main function is a name of the scope without a registry entry (an external function cannot collide with it: `main` is a reserved word). A method needs its struct or interface **before it in the same module**, otherwise `REFERENCED_UNDEFINED_STRUCT`. The same interface twice in the list of a struct is a panic in legacy (a failed assertion), here the second implicit field is ignored. The enum has its items in the registry as `Enum::ITEM`, the alias has the second scope name `Alias.container`.
- `FunctionDecl.isMain` marks the main function, `AliasDecl.customTypeId` keeps the number of an alias, and `NameTables` keeps the member tables of the structs, unions and enums.
- **The walk over the bodies has to be interleaved** (4.3b, 4.3c): legacy visits the attributes and the bodies in place, between the top-level definitions, so the first error of the compilation is the first one in that order (`f<int> main() { int a = 1; int a = 2; }` before a duplicate struct reports the variable). The collector marks the places: the attributes come first in every `collectX`, and the parameters and the body come behind the declaration is inserted. They must not become a second pass.
- **The numbers of the type ids** are taken right after the duplicate check, also if a qualifier error follows, which is uniform and harmless. Alias consume one too.
- **The ratchet has 18 more cases** (105): the `SymbolTableBuilderTests` that the collector decides (aliases, enums, ext decls, functions: main twice, method before struct, missing main, generics, globals, interfaces, structs, unions). Not in 4.3a: the five attribute cases (4.3b), the five local-variable cases (4.3c) and the five that the type checker decides (see the table row).
- **The name disambiguation is claimed for structs, interfaces and unions only**, like legacy (`type-chain.spice:177`, `name-mangling.spice:300`): an enum never prints a suffix, so claiming it would give a later struct of the same name in another module the suffix `.1`. A module whose collector stage failed stays failed in the loader (`STAGE_FAILED`), so a later request for it fails as well and its half-collected declarations are never used.
- 12 builtin tests in `collector-test` (the legacy files have none): every kind of declaration and its names, the implicit interface fields, the numbering of the type ids, duplicates (also an import and the first error that stays), duplicate fields and items, illegal qualifiers, methods and their owners, the last overload in the registry, the main function rules, the names of external parameters, and the claims of the type names.

**Results (WP 4.3b).**

- `sema/collect/attributes` has the attribute table of legacy (`getAttrConfig`: name, accepted targets, value type). The targets are the enum `AttrTarget` with the bit values of legacy (`INVALID = 0`, `MODULE = 1`, `STRUCT = 2`, ...), and an attribute accepts the OR of their masks (`getTargetMask`) and `AttrReader`, which reads the values of an `ATTR_LST`: no value is `true`, the last attribute of a name counts, and a value is read as the type that is asked for. **The type of a value is never checked**, like in legacy (`core.compiler.noReturn = "yes"` is accepted). The value is read from the constant of the source with the decoders of `syntax/literal`: a string has its escape sequences resolved, a number has its base and is narrowed to an int like legacy. **Known gap:** legacy reads a bool from the low byte of whatever value is there. A number is read that way here (`= 1` is true, `= 0` is false), but a string, a char and a double read as false (legacy: an index or the bits of the value). The parser takes no sign for the value of an attribute, so a negative `fixedTypeId` cannot occur.
- **The target comes from the owner node**, not from the attribute: the attribute nodes of the new parser have no target field. The main function has no valid target, so every attribute on it is the error `Invalid attribute target`. Module attributes, structs, interfaces, unions, functions and procedures (one target), external functions and lambdas are the others.
- **Details that follow legacy:** an external function is **not mangled** unless `core.compiler.mangle = true` (a function is, unless `= false`), `#[test]` counts for a function only, `ignoreUnusedReturnValue` counts if it is present, whatever its value, and each of the three allocator attributes is read on its own (the last of alloc, realloc and dealloc is the kind here, where legacy registers all that are set).
- `DeclCollector.checkAttrs` is `visitAttr`: unknown name, wrong target, missing value (for an attribute that is no bool), in this order, one error per attribute, the first error of the compilation counts. It runs **first in every `collectX`**, before the duplicate check, and the collector goes on after an error, like legacy. The module attributes are visited before the imports.
- **Values go into the declarations:** `FunctionFlags` got the allocator kind (`ALLOC`, `REALLOC`, `DEALLOC`), `redZone` (true unless it is switched off), `noBuiltins`, `ignoreUnusedReturnValue`, `testSkip`, `testName` and `isDll`, `ExtDecl` has its flags, `StructDecl` gets `emitVTable` (`alwaysEmitVTable`) and `isPacked`. `core.compiler.fixedTypeId` replaces the custom type id of a struct, interface or union, and the number is taken all the same (legacy: the parser takes the next number and overrides it).
- **Module attributes** (`collectModAttr`, `visitModAttr`): the linker flags go to `SemaContext.linkInputs`, in the order of legacy. On Linux the `core.linker.flag` values of **one line** are wrapped in `-Wl,--start-group` and `-Wl,--end-group` (every `#![...]` line is a module attribute of its own and gets its own group), the flags of the platform follow (`linux`, `darwin` or `windows` by the target triple, the others are left out). A line does nothing if the compilation has an error. The additional source files are relative to the directory of the file and must exist: **a missing file is an I/O error without a location that ends the compilation at once** (legacy: `abortWithError`), so a later line is never visited. `LinkInputs` drops a flag that it has already (not the markers of the group) and a source file that it has already, and keeps the canonical path of a file, like `ExternalLinkerInterface` does. The platform is three booleans (`isOSLinux`, `isOSDarwin`, `isOSWindows` of the triple: all Apple systems are Darwin). The back end hands `linkInputs` to the linker (phase 7).
- **Not in 4.3b:** the lambda attributes (4.3c, they need the walk over the bodies: `error-unknown-lambda-attribute`), the checks of the values that legacy does later (the test function signature, `redZone = false` with the TPDE backend: both in the type checker, 4.4/5), and the use of the flags.
- **The ratchet has 4 more cases** (109): the attribute cases of `SymbolTableBuilderTests` except the lambda one.
- 12 builtin tests in `collector-test`: the decoding of strings and numbers, the values of bool attributes (last value, numbers), the flags of tests and ignored return values, the fixed ids of interfaces and unions, the flags of the other platforms and the duplicates, the three errors and the main function, the values of function attributes and the defaults, struct attributes with the fixed type id, external functions, the linker flags (group, platform, lines) and the additional source (relative path, missing file, order of the lines).

**Results (WP 4.3c).**

- `sema/collect/body-walker` has `BodyWalker`, the part of legacy's `SymbolTableBuilder` that visits the statements of a function, procedure, method and the main function (`visitFctOrProcDef`, `visitMainFctDef`, `visitDeclStmt`, the scopes of the statements, `visitLambda`). The `DeclCollector` calls it **in place**, behind the declaration of the function (`walkBody`), so the first error of the compilation is the first one in the order of the source (4.3a). The `sema/collect/attr-check` function `checkAttrLst` is `visitAttr` and serves the collector and the walker (the lambda attributes: `[[async]]` is `Unknown attribute`, a known name that no lambda accepts is `Invalid attribute target`, only `ignoreUnusedReturnValue` fits).
- **No scope tree:** the lexical scopes with their symbols are a matter of the type checker (phase 5). The walker keeps a stack of frames with the names of each scope, created at the places where legacy creates its scopes (function, unsafe block, anonymous block, case, default, for and foreach head and body, while, do-while and if, ternary branches, the operands of `||` and `&&` behind the first, lambda). That is exactly what the checks need: a name is new in its **own** scope (`VARIABLE_DECLARED_TWICE`, also for parameters, with the text of a variable), the implicit `result` of a function and a lambda function cannot be declared in the scope of the function (`RESULT_VARIABLE_DECLARED`, also as parameter; a procedure has none, a nested scope may declare it), and the body of a loop may not redeclare a name of its head.
- **Quirks of legacy kept:** the loop head rule asks for the type of the **parent scope**, so it also hits a lambda that sits directly in the head (its parameters and its own variables are checked against the head, a block in the body is not). The initializer of a declaration is walked **before** the name is inserted, and a declaration that bails out does not walk it. The foreach iterator, the initializers of globals and fields and the types are **not walked** (a lambda there is never checked). A second main function does not walk its body, and a function that fails its qualifier or owner check neither.
- **The shadow warning** of `SymbolTable.insert` is given here (`Variable '<name>' shadows a variable in a parent scope`, `SHADOWED_VARIABLE`): the name is in an enclosing frame, a field of the struct of the method or the module scope, and the declaration is no parameter and not `result`. A field of a struct or union and an enum item warn the same way when the module scope has the name (the collector, `warnIfShadowing`). It goes to the sink as a warning. The test `warnings_warningShadowedVariable` stays with the type checker cases (4.4/5), because the pipeline ends in the front end.
- `hasMainFunction` is set behind the walk of the main body, also if the walk reported errors, like legacy.
- **The ratchet has 6 more cases** (115): the five local-variable cases and `attributes_errorUnknownLambdaAttribute`. The remaining five cases of `SymbolTableBuilderTests` (the duplicate function and procedure, `unions_successBasic`, the two variable cases of the type checker) join with 4.4 and phase 5, as the table says.
- 11 builtin tests in `collector-test`: names in one scope, nested and sibling scopes, the loop head rule (for, foreach, a block in the body), the result variable (local, parameter, procedure, nested scope, lambdas), methods, the interleaving with the top-level definitions (a duplicate struct behind or before a body, a second main, a failed qualifier), the order of the initializer, the lambda attributes, the shadow warning, the scopes of the other statements, the main function with a failing body, and the warning for fields and enum items. **Untested:** the loop head rule for a lambda directly in a head, and an interface method as owner.

**Results (WP 4.4a).**

- `sema/resolve/type-resolver` has `TypeResolver`, `visitDataType`, `visitBaseDataType`, `visitCustomDataType` and `visitFunctionDataType` of legacy in the order of its checks and with its texts. Every error of the resolution is soft and gives the unresolved type, the three derivation errors of legacy (`toPtr`, `toRef`, `toArr`: dyn pointer, pointer to reference, dyn reference, reference to reference, dyn array) are `immediate` like `abortWithSemanticError`. `sema/resolve/qualifier-check` holds the rules of the qualifiers (signed and unsigned on the signable kinds, heap on pointers, arrays and strings, compose on struct fields, public on fields and globals, the message by context), `resolve-util` the decoding of an int literal (`parseNumeric`).
- **The results are side tables** (`sema/model/resolved`, a field `resolved` of `SemaContext`): the type of every resolved data type node (`setEvaluatedSymbolType`), the type of an alias, a global variable and an external function (`declTypes`), the item values of an enum, and the generic types of a module with their conditions. `DeclTable.findByNode` finds the declaration of a definition node.
- **No deferred opaque type.** A struct, interface or union is a nominal type of the store from the start (its custom type id is on the declaration), so `assignDeferredOpaqueType` is only needed for an alias, that is prepared on demand (`getAliasedType`, with a guard for a cycle). `matchStruct`, `matchInterface` and `matchUnion` have nothing to deliver, because the body scope is no part of a type. The required template type count comes from the `templateParams` of the declaration. `used` flags of declarations come with the instances (4.4b); the one of a generic type is in the table.
- **Generic types are names of the file**, as in legacy: they are registered when their `GENERIC_TYPE_DEF` is visited (source order), come before the registry in a lookup, and a use before the definition is `Unknown datatype`.
- **`DeclPreparer`** (`sema/resolve/decl-prepare`) is `runTypeCheckerPre` for the generic types, enums (the next free value skips the explicit ones, a duplicate is the soft `DUPLICATE_ENUM_ITEM_VALUE` and the item keeps the value), aliases, global variables (the checks in the order of legacy: the constant is typed by `visitConstant`, `matchesQual(.., false, true, true)`, dyn, primitive or pointer, the inferred type takes const and public from the declaration, const without value last) and external functions (a dyn argument is reported and dropped). The other definitions are skipped until 4.4b and 4.4c. `PipelineHooks.afterFrontEnd` runs it behind the collector, and the scheduler flushes the soft errors once the load went through (`checkForSoftErrors`). The stage runs when the hook of a module is called, so the dependencies come first, as the loader orders the modules.
- **Moved to 4.4c:** `visitMainFctDefPrepare` (it needs the function declaration).
- **Known gaps.** (1) The runtime modules for `String`, `Result` and `Error` are requested through `ITypeRuntimeHooks`; the pipeline sets none yet, so a module without an explicit import of them gets `Unknown datatype 'String'` until the driver wires the `RuntimeModuleManager` (probably 4.4c or the driver). (2) An alias of **another module** that is not prepared yet (a cycle of imports) is `Used type before declared`, where legacy prepares it with a type checker of the other file; this needs the syntax of the other module (an `ISyntaxProvider`). (3) The array size of a global is read from the literal of its `CONSTANT` node (a global has no other initializer), where legacy reads the compile time value, so `consteval` (5.8) replaces it. (4) A global variable name has to be upper case to parse, so the tests use such names. (5) A name that is a function, procedure or enum item and no type is `Used type before declared`, where legacy prints `Expected type, but got <type>` once the entry has a type (dead until 4.4c prepares functions). 4.4b needs the rule of the generic aggregates behind their use as well, once the aggregates are prepared.
- **The ratchet has 5 more cases** (120): `aliases_errorAliasedTypeUnknown`, `enums_errorDuplicateItemValue`, `variables_errorGlobalOfStructType`, `variables_errorGlobalConstNotInitialized` and `variables_errorGlobalVarDyn`. The other cases that the explorer listed for 4.4a (`arrays_*`, `aliases_errorAliasWithTemplateList*`, `extDecl_*`, the generic warnings) use the type in a body or have a second error from a body (`Referenced undefined function`), so they join with phase 5. 16 builtin tests in `resolve-test` cover the resolver and every kind of declaration. **Untested:** a function type with a function type parameter, the `heap` check on a reference to a pointer, an alias cycle, and the alias on demand across a module.
- **Legacy quirks seen, not ported as bugs:** `allTemplateTypesConcrete` is never false (TC:2690, dead branch), so the resolver does the lookup the legacy does and nothing changes; reproduce it with the body scopes in 4.4b if it matters. `currentScope` is not restored on soft early exits of `prepareFctOrProcDef`, and `addUsedTemplateType` marks the last generic type as used (4.4c, to be reproduced first).

**Results (WP 4.4b).**

- `sema/resolve/aggregate-prepare` has `AggregatePreparer`: `visitStructDefPrepare`, `visitInterfaceDefPrepare`, `visitUnionDefPrepare`, `visitSignature`, `visitField`, `collectTemplateTypes` (three variants: hard error, soft error that skips, soft error that ends), `isCoveredByGenericTypeList` (marks the generic type as used), `fieldContainsAggregateByValue` and `addUsedTemplateType` in the order of checks and with the texts of legacy. `DeclPreparer` dispatches the three kinds to it. `getConstantType` moved to `sema/resolve/constant-type` (shared with the global variables).
- **The result is the preset instance** (`addStruct`, `addInterface`, `addUnion` with `isPreset`), added once every field or signature succeeded: a failing declaration has no instance, which the resolver and the by-value check treat as "not manifested". A struct has `fieldTypes` (explicit fields only) and `interfaceTypes`. A union has `fieldTypes` and `defaultFieldIndex`. An interface has one `FunctionInstance` per signature (`isVirtual`, `vtableIndex` = position of the signature, `thisType`, the own template types, then those of the interface), marked used, with the function type of the signature in `ResolvedTables.declTypes`.
- **The by-value check compares nominal types** (`TypeId`), where legacy compares body scopes. A generic aggregate that holds itself by value with other template types is not found until the instances are made (5d); legacy has the same blind spot for a type that is not manifested yet.
- **An unresolved field sets `DeclPreparer.aborted`** (legacy `checkForSoftErrors`, the stage ends and the soft errors are reported). Only the rest of the module is skipped: the loader still prepares later modules, so their errors can join the report, where legacy stops at once.
- **The duplicate signature** is the hard `FUNCTION_DECLARED_TWICE`/`PROCEDURE_DECLARED_TWICE`, compared as legacy does when it inserts the signature: by the text without `this` and the interface's template types, aliases off, array sizes on. `addUsedTemplateType` reproduces the legacy quirk (it marks the last generic type of the method, also if nothing was added).
- `ITypeRuntimeHooks` has `requestRuntimeModule`: a struct with a vtable or interfaces and every interface request `RTTI_RT`. The hooks decide not to load it for the RTTI file itself (legacy `isRttiRT`). The driver sets no hooks yet.
- **Known gaps.** (1) **Cross-module names:** the name registries are merged after the load, but `PipelineHooks.afterFrontEnd` prepares behind the collector of each module, so a type of an import is `Unknown datatype` in a real multi-module program (legacy runs `runTypeCheckerPre` behind `mergeNameRegistries`). The 4.4a tests are single-module, and so are the 4.4b ones. The prepare stage has to move behind the merge, in the order of the dependencies (driver work before phase 5); `interfaces_errorPrivateVisibility` (the visibility check is written: module differs and the interface is not public) and `imports_errorCircularInfiniteSize` wait for it. (2) A default value is typed only if it is a constant; other expressions need the expression checker (5a). (3) The triviality of a struct for a union field reads the declared methods that come before the union (any `ctor` or `dtor`, a vtable, a default value, a non-trivial field), where legacy reads the prepared ones and tells the copy and move constructors apart (4.4c). (4) The visibility check does not look at transitive imports (`isImportedBy`). (5) The `used` mark of a generic type is one flag per module and name, where legacy marks a copy per declaration (nothing reads it). (6) The type of a signature has the default qualifiers, `SignatureNode.qualifierLst` is not applied; the interface type takes `public` from its declaration.
- **The ratchet has 14 more cases** (134): `structs_errorInfiniteSizeArray`, `structs_errorWrongDefaultValueType`, `unions_errorInfiniteSize`, `unions_errorInfiniteSizeArray`, `unions_errorDuplicateDefaultValue`, `unions_errorFieldMustNotBeReference`, `unions_errorFieldTypeNotTrivial`, `generics_errorNotInTemplate3` and `interfaces_errorExpectedInterfaceType`, `...Primitive`, `errorInterfaceMethodNotInTemplate1`, `...2`, `errorTemplateNonGenericType` and `errorReferencedUndefinedInterface`. 8 builtin tests in `resolve-test` cover the instances, every error of the three prepares, the generic marks and the slots. **Untested:** the RTTI request (no hooks implementation), an interface of another module.

**Results (WP 4.4c).**

- `sema/resolve/function-prepare` has `FunctionPreparer`: `visitMainFctDefPrepare`, `prepareFctOrProcDef`, `visitParamLst`, `checkDefaultMethod`, the duplicate check (`insertSubstantiation`) and the checks of the attributes (`registerPanicHandler`, `registerAllocatorFunction`, the red zone and the test function) in the order of checks and with the texts of legacy. `DeclPreparer` dispatches `FCT_DEF`, `PROC_DEF` and `MAIN_FCT_DEF` to it and gets the options through `setFunctionOptions` (`FunctionPrepareOptions`: freestanding, TPDE, x86_64, test main), which `PipelineHooks` fills.
- **The result** is one `FunctionInstance` per arity of the optional parameters (`this` type, return type, parameter types) and the function type of the declaration (all parameters) in `ResolvedTables.declTypes`. A method is added to `StructInstance.methods` and marks the struct used; a method of an interface (a default method) is checked and not added to the signatures. The main function gets only the function type (`int` and the parameters), like legacy. A parameter of type dyn (soft `FCT_PARAM_IS_TYPE_DYN` at the list) and a mandatory one behind an optional one (soft `INVALID_PARAM_ORDER`) are dropped before the arities are made.
- **`SemaContext.special`** (`sema/model/special-functions`) has the panic handler, the three allocator functions (with the span of their definition, for the `defined at` text) and the list of the test functions (`SourceFile.testFunctions`). An allocator function sets `predefinedMangledName` to `malloc`, `realloc` or `free` on its declaration.
- **Hard errors** (`DTOR_WITH_PARAMS`, `EXPECTED_GENERIC_TYPE`, the generic parameter type, the default method checks, the duplicate, the red zone, the test function) are `abortWithError` like in 4.4b. The `errorManager.hasHardError` check of legacy after `insertFunction` is covered by `resolver.fatal`, which ends the stage.
- **Known gaps.** (1) A default value of a parameter is typed only if it is a constant (5a); the check is an approximation of `getAssignResultType` (same type, a reference to the contained type, `char*` from a string) with its hard error and text. (7) `SemaContext.special.testFunctions` is one list for all modules, where legacy keeps one per source file; group it by the module of the declaration in phase 5/7. (2) The non-trivial type warning for a parameter passed by value, `checkDefaultMethodImplementsInterfaceMethod`, `checkParamNamesMatchSignature` and `MISSING_RETURN_STMT` are check-stage work (phase 5; the first two are closed in 5e.4a). (3) Closed in 5c.1: the triviality of a union field is answered by `sema/model/triviality` on the methods that the struct has by then. (4) The qualifiers of the function type are `public` and `inline`, the other qualifiers of the list are checked by the collector. (5) `currentScope` is no part of the model, so the leak on the early exits of legacy has no counterpart. (6) The names of the attributes are read by the collector, so the spans of the attribute errors are those of the `TOP_LEVEL_DEF_ATTR` node.
- **The ratchet has 26 more cases** (160): `methods_errorDestructorIsFunction`, `methods_errorDestructorWithArgs`, `functions_errorFunctionArgDeclTypeDyn`, `functions_errorMandatoryAfterOptionalArg`, `procedures_errorMandatoryAfterOptionalArg`, `functions_errorNonGenericTemplateType`, `procedures_errorNonGenericTemplateType`, `generics_errorNotInTemplate1`, `...2`, `...4`, `interfaces_errorDefaultMethodCtor`, `...GenericInterface`, `...OptionalParam`, `testing_errorTestFctWithParams`, `testing_errorTestFctReturnNonBool`, the nine panic handler and allocator cases of `freestanding_*` and `SymbolTableBuilderTests.functions_errorDuplicateFunctionDef` and `procedures_errorDuplicateProcedureDef`. **Not in it:** `generics_errorNotInTemplate5` (a second error from a call, 5), `functions_errorRedZoneAttrTpde` (the compiler build has no TPDE) and the `freestanding_error{AllocatorMissing,Printf,Stderr,SyscallWithoutOs}` cases (they need the check stage). 10 builtin tests in `resolve-test` cover the arities, the method instance, the main function, the dropped parameters, the errors, the test function list and the default method checks. **Untested:** the red zone check (the options need TPDE), the `realloc` signature and a method of a generic struct.

**Results (WP 4.5).**

- The JSON text is made by the `JsonSerializer` of the std, like in legacy (pretty, two spaces, no newline at the end). The dumper builds a `JsonValue` tree, which keeps the order of the fields, so the fields are added in alphabetical order, which is what legacy gets from `setJsonField`.
- `sema/dump/symbol-table-dump` has `SymbolTableDumper.dump(module, store)`: `{"functions": [...], "symbols": [...]}` per module. `symbols` is the module scope sorted by the bytes of the names (`kind`, `name`, `public`, `codeLoc` and, where the model has them, `instances`, `members`, `type`), `functions` lists the functions, procedures and methods of the module in declaration order with their instances (signature, `used`) and the `owner` of a method. **There are no lexical scopes of bodies yet**: the model has none before phase 5 (SIR), so the dump grows with the body scopes then (new keys only). The format is documented in the header of the file.
- `driver/observers/sema-dump` writes the dumps like legacy's `dumpOutput`: to the console as `\n<caption>:\n<text>`, or with `--dump-to-files` to `<basename>-symbol-table.json` (one per module, like legacy) and `<main basename>-type-registry.out`. `Scheduler.runFrontEnd` runs it behind the front end, after the dependency graph, and `--abort-after-dump` ends the compilation. `main.spice` treats `--dump-symtab` and `--dump-types` as commands that need no later stage.
- **Differences from legacy** (white-box, D2): the format of the symbol table, the type registry without the intermediate chain prefixes (4.1b), and the time of the dumps (legacy: the symbol table at the end of the type checker post stage of each file, the type registry after the code generation). Legacy writes the symbol table of a module with the same base name over another one: so do we (same file name rule).
- **Ratchet unchanged (160).** The sixteen corpus cases need a full compilation (`--output-container obj`), which phase 7 delivers; their `-next` refs are written then. 3 builtin tests in `dump-test` cover the dump of a small module (exact text), of every kind of entry, and the names, and 3 in `sema-dump-test` the file names, the write to a file and the I/O error.

**Results (WP 1.1).** The spike programs are in `test/spikes/` (see its README). They ran against stage0 0.30.2, the
timings with `-O2` on a 4 vCPU Xeon at 2.1 GHz, so only the ratios count.

| Spike                                                | Result                                                                                                                                                                                                                                                                                                                    | Consequence                                                                                                                         |
|------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------|
| Phantom-typed generic ids                            | Works. `Id<T>` with an unused `T` is a 4-byte struct, and `Id<Sym>` is rejected where `Id<Decl>` is expected (`Referenced undefined function: 'declIndex(Id<Sym>)'`).                                                                                                                                                      | Use `Id<T>` as planned. The type errors catch mixed-up ids at compile time.                                                         |
| Generic `IdVec<T>` with `heap` fields                | Works, with one rule: the element struct and its ctors have to be `public`. Otherwise `Vector<Node>::pushBack`, which is instantiated in the std module, references `Node::ctor(const Node&)`, and linking fails with an undefined symbol. With `public`, copies, reallocation and the dtors work.                         | Types stored in a generic container get `public` ctors, dtors and members, also inside `impl/` directories (see section 3.2).     |
| Interface with default methods, generic implementer  | Works for `Counter<int>` and `Counter<long>` through `IVisitor*`. Default methods, overridden methods and a constrained template (`type T int\|long`) combine. This is the non-generic interface case of section 3.2, so it is supported.                                                                                  | `IAstVisitor` and the other interfaces use default methods as planned.                                                              |
| Tagged union with eight members, hot loop            | The tag check costs nothing, if the compiler sees the write before the read (400 M iterations: 206-267 ms union, 199-242 ms struct). With tags set earlier, and unknown to the compiler, a read costs about 0.4-0.7 ns more (400 M reads: 558-673 ms union, 304-457 ms struct, so 1.3 to 2.2 times slower, three runs).   | `ConstValue` is a kind and its bits, since the legacy reads are bit masks (WP 5a.2). It is cold in any case. No tagged unions in the hot loops of the checker and codegen.  |
| One struct per file, mutual imports                  | Works. Two files import each other, and each struct holds a pointer to the other and calls its methods.                                                                                                                                                                                                                  | The `sema/check` file layout works as planned.                                                                                       |
| `switch` vs. interface dispatch on 78 kinds          | No measurable difference: 3.9 s vs. 3.9 s for 410 M evaluations with random kinds (three runs: 3.9/4.1/3.9 s and 3.9/4.2/3.6 s). Both are bound by branch misses, not by the dispatch mechanism.                                                                                                                | Keep the plan: `switch` over kinds on hot paths (no pointer chase, inlinable), interfaces where pluggability is needed.             |

No idiom of the plan is unsupported, so no design change is needed before phase 2.

## 8. Keeping the tests green

### 8.1 The oracle and the differential harness

The legacy compiler stays buildable and is the **oracle** until cutover. A new script, `tools/diff_compilers.py`,
runs both compilers on a corpus and compares everything that is observable:

- **Corpus:**
  - every `source*.spice` of `test/test-files` with its `// TEST:` flags (1,029 cases, plus the extra source files);
  - every std module, compiled through small driver programs that import it;
  - the compiler sources (`src/main.spice` and `src-next/main.spice`, about 100k lines with std);
  - all complete programs in `docs/` (through `tools/check_doc_examples.py`).
- **Compared:**
  - exit code and the full stdout of the compiler: errors, warnings and lint output;
  - the white-box dumps (`--dump-ast`, `--dump-symtab`, `--dump-types`, `--dump-dependency-graph`), as long as both
    compilers use the same format. They are reported, but do not gate (D2). The AST dump stays a valuable parser
    check, because the node kinds stay the same;
  - the IR of **every** module, not only the main file (`--dump-ir --dump-to-files`), at `-O0` and `-O2`;
  - the assembly at `-O0`;
  - the output and exit code of the compiled program.
- **Classification.** Each difference is classified with `tools/ir_normalize.py` into one of these classes:
  - identical;
  - only function or declaration order;
  - only value names;
  - only metadata or attribute group numbering;
  - structural.

  The normalizer is for triage only. The gate stays byte-identical (see [8.3](#83-byte-identical-ir)).
- **Output.** A summary per suite and per class, and a list of the first differing lines per case. This lets an agent
  work through differences class by class.

The corpus is much larger than the reference files. For example, the 9 `syntax-tree.dot` refs become an AST
comparison over every parsed file, and the 211 O0 IR refs become an IR comparison over every module of every case.
Differences are found long before the tests that pin them would fail.

### 8.2 The ratchet

`test/next-ratchet.txt` lists every test case (`Suite.Case`) that already passes with `build/spice-next`. A CI job runs
the test suite against `spice-next` with the ratchet as filter. A ratcheted case that fails blocks the PR. A new
passing case is added with `--update-ratchet`. Progress is visible per suite, and no phase can silently break the work
of an earlier one. The ratchet job runs `run-tests.py --variant next`, which prefers the `-next` ref variants and also runs
the `next-only` cases (see [8.8](#88-fixing-the-open-issues-in-the-new-compiler)). At cutover the ratchet contains all
1,029 cases, the `next-only` cases and the builtin tests.

### 8.3 Byte-identical IR

The new codegen reproduces the legacy IR text. To do that, it applies these rules:

1. **Recipe port.** Each legacy `IRGenerator.visit…` method becomes an emitter function. That function issues the same
   builder calls in the same order, with the same value and block names: `cond.true.L<l>C<c>`, `assert.exit.L<l>`,
   `land.exit…`, `arg.copy`, `field.copy`, `vtable.addr`, …. The difference is that it reads its decisions from SIR.
   The order of operand emission is kept: the rhs is emitted before the lhs where the legacy code does so (IRG:104).
   So is the alloca hoisting point.
2. **Function emission order.**
   - Back-end modules come in the legacy order: a depth-first walk with dependencies first.
   - Within a module, top-level declarations come in source order. Within a declaration, instances come in creation
     order. Instances that are not fully substantiated, or that are neither public nor used, are skipped.
   - Deferred vtable initializations come at the same point as in legacy.
   - Declarations (`declare`) are created at first use, so they appear in the same position.
3. **Instance creation order.** The round-based worklist (5.8) reproduces the legacy manifestation order, which is
   visible through rule 2. The differential harness has a dedicated check for it: it compares the order of `define`
   lines per module. That check runs from phase 5 on, before codegen exists, through a `--dump-instances` debug flag of
   both compilers. In legacy this flag is a small read-only addition to the dump code.
4. **Globals and constants.** `anon.string.N` and `printf.str.N` are counted per unit in emission order. Constant
   folding produces the same constant forms. For example, the legacy compiler emits `store %struct.Vec { i32 11, i1 false }`
   for constant struct literals.
5. **Attributes and metadata.** These are created in the same order through the same calls: function attribute sets,
   sret and parameter attributes, TBAA, branch weights, module flags and debug info. LLVM's numbering then follows.
6. **Target-specific variants.** The `-windows`, `-macos` and `-linux-<arch>` IR variants are produced by the same code
   paths with `TargetInfo`. They are tested on the CI matrix.

**Bugs found during the port.** If a difference turns out to come from a *bug* in the legacy compiler, the new compiler
first reproduces it, so that its component reaches parity. The bug is then filed as a GitHub issue and fixed in the new
compiler like the open issues, as a recorded deviation (see [8.8](#88-fixing-the-open-issues-in-the-new-compiler) and
decision [D1](#13-decisions)).

### 8.4 Diagnostic and warning order

The scheduler reproduces the legacy checkpoints, which are the points where the pipeline stops or flushes. A
checkpoint becomes fatal as soon as a fatal or hard error exists.

1. **Front end, per module.** The modules are processed depth-first, starting at the root, in import order. Each
   module goes through these steps:
   1. Lex and parse. An error here is fatal immediately.
   2. Collect the imports, then checkpoint.
   3. Recurse into the imported modules.
   4. Collect the declarations, then checkpoint. This is the work of the legacy `SymbolTableBuilder`, which runs after
      the dependencies' front ends.
2. **Merge the name registries.** Dependencies first.
3. **Resolve signatures, PRE order.** Dependencies first, then checkpoint per module.
4. **Check bodies, POST order.** The root comes first. Dependencies are processed inside the round loop, as in
   `runTypeCheckerPost`. There is a checkpoint after each module round, and a soft-error flush when a module completes. The flush covers the soft errors of
   all modules so far, not only those of the completed one.
5. **Exported symbol collisions, allocator checks, the inference check.** Then checkpoint.
6. **Warnings.** Printed at the end, dependencies first, deduplicated per module. The runner only compares those of the
   main file.

Within a body, the checker preserves the legacy visit order and bail-outs (5.10). The 417 `exception.out` cases and 24
`warning.out` cases are the gate. The differential harness additionally compares the complete error output on every
corpus file, including the generated negative cases (see [9](#9-migration-plan), phase 5).

### 8.5 Builtin unit tests

The 67 `#[test]` functions test legacy internals. Each one is ported to the component that takes over its subject.
The ported test keeps its name and asserts the same facts through the new API.

| Legacy file (tests)                                  | New home                                              |
|------------------------------------------------------|--------------------------------------------------------|
| `driver.spice` (13)                                  | `driver/cli`, `driver/options`                         |
| `util/compile-progress.spice` (8)                    | `driver/progress`                                      |
| `util/system-util.spice` (7)                         | `base/system`                                          |
| `formatter/formatter.spice` (6)                      | `tools/format`                                         |
| `util/block-allocator.spice` (4)                     | `base/arena`                                           |
| `linker/external-linker-interface.spice` (4)         | `link/commands`                                        |
| `typechecker/inline-asm.spice` (3)                   | `sema/check/asm-checker`, `sema/sir/asm-constraints`                               |
| `formatter/format-command.spice` (3)                 | `tools/format/format-command`                          |
| `util/concurrency.spice` (2)                         | `base/concurrency`                                     |
| `util/common-util.spice` (2)                         | `base/strings`                                         |
| `source-file.spice` (2)                              | `driver/pipeline` (object file paths), `modules` (package files) |
| `reader/reader.spice` (2), `reader/code-loc.spice` (2) | `source`                                             |
| `global/global-resource-manager.spice` (2)           | `driver/context`                                       |
| `global/compile-stats.spice` (2)                     | `driver/stats`                                         |
| `util/test-util.spice` (1), `util/manifest.spice` (1) | `base/test-util`, `base/manifest`                    |
| `importcollector/import-collector.spice` (1)         | `modules/resolve/import-resolver`                              |
| `exception/cli-error.spice` (1)                      | `diag`                                                 |

### 8.6 White-box dumps

These refs serialize compiler internals rather than behavior, so they are allowed to change (decision D2). The new
compiler dumps its own data model. The format is documented in the dump module and stays deterministic, so the refs
keep catching regressions.

| Dump                                               | Cases | New compiler                                                                                                                                  |
|----------------------------------------------------|------:|-------------------------------------------------------------------------------------------------------------------------------------------------|
| `syntax-tree.dot` (`--dump-ast`)                   | 9     | The node kinds stay, so the output is expected to stay the same.                                                                              |
| `dependency-graph.dot` (`--dump-dependency-graph`) | 2     | Printed from `ModuleGraph`. Expected to stay the same.                                                                                        |
| `symbol-table.json` (`--dump-symtab`)              | 9     | Dumps the new model: module scopes, member tables and the lexical scopes of instance bodies. There is no reconstruction of the legacy scope tree. |
| `type-registry.out` (`--dump-types`)               | 7     | Dumps the `TypeStore`. The set of types may differ from legacy, which interns some intermediate types.                                         |
| `cache-stats.out` (`--dump-cache-stats`)           | 1     | Dumps the counters of the new caches.                                                                                                         |

A dump that differs from legacy gets `-next` ref variants (for example `symbol-table-next.json`), as soon as the dump
exists in the new compiler. They are written with `run-tests.py --variant next --update-refs` and reviewed in that PR.
Until cutover, the legacy compiler keeps using the original refs. At cutover, the `-next` variants replace them.

### 8.7 The moving target

The legacy compiler keeps getting fixes and features during the migration:

- Every legacy PR that adds or changes a test automatically extends the new compiler's backlog: the ratchet job shows
  the case as failing for `spice-next`.
- `media/specs/compiler-reimplementation-port-log.md` lists every legacy commit after the fork point that changes
  compiler behavior, with the new component it affects. A work package is not done until its port-log entries are
  ported.
- Decision D4: during phases 5 and 6, new language features go into legacy only if they are small, or
  if they are implemented in both compilers in the same PR. Bug fixes are always welcome. They come with a test, which
  the ratchet then enforces for the new compiler.

### 8.8 Fixing the open issues in the new compiler

The open GitHub issues are fixed in the new compiler, not in the legacy one (decision D7). That avoids fixing the same
bug twice. Several of the bugs are hard to fix in the legacy architecture, but follow from the new one. These rules
apply:

1. **Parity first.** A fix lands in its own WP, after the milestone of the owning component has passed its parity gate.
   The differential harness first proves that the port is equivalent, so every remaining difference has a known cause.
2. **Deviations log.** `media/specs/compiler-reimplementation-deviations.md` lists each fix with its issue, the changed
   behavior, and the affected test cases and corpus modules. The differential harness groups its differences by these
   entries. A difference without an entry is a porting bug.
3. **New tests.** Each fix adds reference tests for its issue. The legacy compiler fails them, so they carry a
   `next-only` control file. `run-tests.py` runs them only with `--variant next`.
4. **Changed refs.** Existing refs that a fix changes get `-next` variants (for example `ir-code-next.ll` or
   `cout-next.out`), which `run-tests.py --variant next` prefers. The legacy compiler keeps using the original refs.
5. **Cutover.** The cutover PR renames the `-next` variants to the base refs, removes the `next-only` markers and closes
   the issues (`Fixes #…`). The user docs of new behavior land with it.
6. **New bugs.** Legacy bugs found during the port are filed as issues and handled the same way.

| Issue    | Problem                                                                                     | Owner in the new compiler                                                                                                      | Fixed in                      | Expected ref changes                                                                                                   |
|----------|----------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------|-------------------------------|---------------------------------------------------------------------------------------------------------------------------|
| [#1835](https://github.com/spicelang/spice/issues/1835) | A keyword used as a variable name gets "unexpected token" instead of the reserved-keyword error | `syntax/parser`: report a keyword token where a declaration expects the name                                                  | WP 2.7, after 2.3             | New parser tests. An existing `exception.out` changes only if a case uses a keyword as a name.                           |
| [#1827](https://github.com/spicelang/spice/issues/1827) | `const` is not enforced for method calls                                                    | `sema/overload` (constness of the receiver in `matchThisType`), `sema/check` (`this` is const in a `const` method)              | 5j, after 5b                  | New diagnostics. As the issue suggests, a warning while the std or the compiler sources still violate it, then an error. [#1878](https://github.com/spicelang/spice/pull/1878) already marked the read-only std methods `const`. |
| [#1825](https://github.com/spicelang/spice/issues/1825) | Assigning `result` twice leaks the first value                                               | `sema/lifetime` (init state of `result`), SIR `Assign` kind `DtorThenCopy`                                                      | 5j, after 5c                  | IR and output of cases that assign `result` twice.                                                                       |
| [#1812](https://github.com/spicelang/spice/issues/1812) | `Result` and `Optional` destruct and copy their uninitialized payload                        | `sema/members`, `sema/lower`: fields with manual lifetime, which the implicit members neither construct, copy nor destruct (D8) | 5j, after 5c | IR of the implicit members of structs with such fields. `Result` and `Optional` adopt the mechanism after cutover, once stage0 supports it. The issue is closed then (phase 9). |
| [#1868](https://github.com/spicelang/spice/issues/1868) | Returned locals are copied instead of handed over in generic functions and methods          | `sema/lifetime`. The cause disappears by design: instance bodies get their own lexical scopes, so no copied entry points to the scopes of the generic declaration. | 5j, after 5d | IR of generic functions that return a local, output of cases that count copies.                                       |
| [#1832](https://github.com/spicelang/spice/issues/1832) | Find the linker toolchain on `PATH` and allow overriding it                                   | `link` (program lookup, command builders), `driver/cli` (options)                                                              | 7.7, after 7.1                | None. New unit tests for the lookup.                                                                                     |
| [#1833](https://github.com/spicelang/spice/issues/1833) | Pass the arguments after `--` to the program in `spice run`                                  | `driver/cli`, `driver/commands/run`                                                                                            | 7.7, after 7.3                | None. New tests.                                                                                                         |
| [#1830](https://github.com/spicelang/spice/issues/1830) | Signed integer overflow: document it and trap in debug builds                                | `sema/ops` (a `LoweringKind` with overflow check), `codegen/llvm/op-emitter` (the `llvm.sadd.with.overflow` family)            | Phase 9, the first change after cutover | The IR of every debug-build case with signed arithmetic: 66 of the O0 IR refs today. Done before cutover, it would need 66 `-next` IR variants and blur the IR oracle while codegen is ported. The docs part does not depend on the compiler and can be done any time. |

Not part of the migration:

- [#1828](https://github.com/spicelang/spice/issues/1828) (make moves from named values explicit) is resolved on `main`: named values are copied, and only temporaries
  and `move(x)` bind to `T&&` move ctors ([#1881](https://github.com/spicelang/spice/pull/1881), documented in `constructors-destructors.md`). [#1887](https://github.com/spicelang/spice/pull/1887) gives the
  std containers their `T&&` move ctors. The issue can be closed once [#1887](https://github.com/spicelang/spice/pull/1887) is merged.
- [#1820](https://github.com/spicelang/spice/issues/1820) (heap fields and `sAlloc` in `OffsetAllocator`) is a std change. It does not depend on the compiler and can be
  done any time.

## 9. Migration plan

### 9.1 Strategy

- **Where.** The new compiler is developed on `main` (trunk-based) in `src-next/`, a self-contained source root next to
  `src/`, with its own `main.spice` and `spice.toml` (decision D6). Spice Shaker installs its packages into
  `src-next/spice_packages`. Imports use the `@/` prefix, which resolves relative to `src-next/main.spice`, so no import
  changes are needed when `src-next/` replaces `src/` at cutover.
- **Builds.** `build.py --sources src-next` builds `build/spice-next`. The legacy `build/spice` stays the default and
  the production compiler.
- **Phases.** Every phase ends with an **exit gate**, made of test suites in the ratchet, differential harness results
  and performance numbers. Phases overlap where the dependencies allow it.

```mermaid
graph LR;
    P0["P0 safety net"] --> P1["P1 foundations"];
    P1 --> P2["P2 syntax + format"];
    P1 --> P3["P3 modules, CC, driver"];
    P2 --> P3;
    P3 --> P4["P4 sema I: declarations, names, signatures"];
    P4 --> P5["P5 sema II: bodies → SIR"];
    P5 --> P6["P6 codegen"];
    P5 -.->|non-generic subset first| P6;
    P6 --> P7["P7 back end, link, full parity"];
    P7 --> P8["P8 cutover"];
    P8 --> P9["P9 improvements"];
```

Sizes are relative: S < 2k lines, M 2-6k, L 6-12k, XL > 12k of new code, including tests.

### 9.2 Phase 0: safety net (S)

| WP   | Content                                                                                                                                                                                                                                                                                            |
|------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 0.1  | Merge the stage0 bump to 0.30.2 ([#1887](https://github.com/spicelang/spice/pull/1887), decision [D3](#13-decisions)). The decisions D1, D2 and D4-D8 are taken (section 13).                                                                                                                                                                                                                                                                |
| 0.2  | Build tooling:<br>• `build.py --sources <dir> --output-name <name>`<br>• `run-tests.py --compiler build/spice-next`, which already works because the runner treats the compiler as a black box<br>• `--build-compiler` with `--sources`<br>• the CI job `next-ratchet`, with an initially empty `test/next-ratchet.txt`<br>• `run-tests.py --variant next`: prefers `<ref>-next.<ext>` variants and runs the `next-only` cases (8.8)<br>• `src-next/main.spice` printing the version<br>• `src-next/` in `.gitignore` (`/src-next/spice_packages/`), `.github/labeler.yml` and `.coderabbit.yaml` |
| 0.3  | The differential harness `tools/diff_compilers.py` and the IR normalizer `tools/ir_normalize.py` (8.1). Sanity check: legacy vs. legacy shows zero differences on the full corpus.                                                                                                                  |
| 0.4  | `tools/check_layering.py`, with the allowed-dependency table of 4.3 and the file and function size budgets as warnings. It runs only on `src-next/`.                                                                                                                                                |
| 0.5  | The generator skeleton `tools/gen/generate.py` with `--check` in CI.                                                                                                                                                                                                                              |
| 0.6  | Performance baseline. Record `benchmark/run-benchmarks.py run --compiler legacy=build/spice --suite full` with the legacy release build as reference numbers. Stored in `benchmark/baselines/` (README: how it was recorded and compared). |
| 0.7  | Create the port log and the deviations log (8.7, 8.8). Record the fork point commit.                                                                                                                                                                                                                  |

**Exit gate.** The harness is green for legacy vs. legacy. The CI jobs exist. The baseline is stored.

### 9.3 Phase 1: foundations (M)

| WP   | Content                                                                                                                                                                                                 |
|------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 1.1  | Language spikes (7.3). Record the results in this document.                                                                                                                                              |
| 1.2  | `base`: arena, interner, ids, `IdVec`, `SmallVec`, hashing, concurrency, timer, system helpers, manifest reader. Port the builtin tests of `block-allocator`, `system-util`, `concurrency`, `common-util`, `test-util` and `manifest`. |
| 1.3  | `source`: `SourceManager`, `Span`, location formatting, snippets. Port the `reader` and `code-loc` tests.                                                                                                |
| 1.4  | `diag`: `diagnostics.def` generated from the legacy enums and prefixes, the engine with legacy policies, the renderers. Golden tests: render the snippets of 50 sampled `exception.out` files from their recorded spans and compare. |

**Exit gate.** All unit tests pass. The interner and arena micro-benchmarks are at least as fast as `UnorderedMap<String, …>`
and `BlockAllocator`.

### 9.4 Phase 2: syntax and formatter (L)

| WP   | Content                                                                                                                                                                                                    |
|------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 2.1  | `ast.def` with the 78 node kinds. Generate the nodes, the visitor and the dot printer.                                                                                                                       |
| 2.2  | Lexer (port `consumeToken` and the literal scanning). The lexer tests (5 at the time, 11 by now) pass. They only need the stages up to the failing one.                                                                 |
| 2.3  | Parser, split into decl, stmt, expr, type, attr and lookahead parsers, with the precedence-table loop for binary levels. The parser tests (24 at the time, 29 by now) pass.                                                         |
| 2.4  | `syntax/literal` (number, char and string decoding with the legacy range checks).                                                                                                                           |
| 2.5  | `--dump-ast` on the new binary, **after WP 3.1 and 3.3** (see the order below). The AST dot output is identical to legacy for the **whole corpus**. This is the parser check of the phase. The dump format may change later (D2). Done, except the parse throughput gate of the phase, which is measured with `--dump-stats` (WP 3.2). |
| 2.6  | `tools/format` on `syntax`, and the `spice-next format` command. Formatter tests (9) pass. `format --check` over `src/`, `std/` and `test/` gives identical results to legacy. Port the 9 formatter builtin tests (6 + 3). **Split in two PRs: 2.6a `tools/format` library, 2.6b the command. Both done, the corpus check of 2.6b was run by hand (a `format` stage of `diff_compilers.py` is open).** |
| 2.7  | Fix [#1835](https://github.com/spicelang/spice/issues/1835) (keywords used as variable names) after 2.3 (8.8). Done. |

**Order of the work packages (decision of WP 2.5).** The AST dump needs a command line, an option resolver, and a loader that finds and dedups the imports of a file, and the legacy
dump runs once per loaded file. Building a throwaway dump-only driver would be reworked in phase 3, so **WP 3.1 (`driver/cli`, `driver/options`) and WP 3.3 (`modules`: import
resolver, loader, `ModuleGraph`) are done before WP 2.5**, and 2.5 then only adds the dump command on top of them. The numbers stay, so the references in this document hold. WP 3.2
(`CompileContext`, `Scheduler`) and WP 3.4 stay in phase 3. The sequence is 2.4, 3.1, 3.3, 2.5, 2.6, 2.7, 3.2, 3.4. WP 3.1 and 3.3 reach their exit-gate checks (help output, dependency graph,
import error cases) only as far as the commands they need exist, and the gate of phase 3 is met after 3.4. The 24 ParserTests and the lexer cases that need a command join the ratchet with WP 2.5.

**Exit gate.** LexerTests, ParserTests and FormatterTests are in the ratchet. The AST corpus diff is zero. Parse
throughput is at least 1.3× legacy (measured with `--dump-stats` on the compiler sources).

### 9.5 Phase 3: modules, compile context, driver skeleton (M)

| WP   | Content                                                                                                                                                                                                                                                                                         |
|------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 3.1  | **Split in two PRs (10.2).** **3.1a** `driver/options` (`OptionResolver`, the option types, `ITargetQueries`, `IHostEnvironment`, the triple predicates), done. 3.1b needs the legacy panic on two-part triples filed and in the deviations log first. **3.1b** `driver/cli` with **all** legacy subcommands and flags, so the help output is identical, done. Port the 13 driver tests (3.1a ports the ones that need no parser).                                                                                                                                         |
| 3.2  | **Split in three PRs (10.2).** **3.2a** `driver/progress`, done. **3.2b** `driver/stats`, done. **3.2c** `driver/context` and `driver/pipeline`, done. `CompileContext`, the `Scheduler` skeleton with checkpoints and observers (timers, `--dump-stats` format v1, progress bar). Port the `compile-progress`, `compile-stats` and `global-resource-manager` tests.                                                                                     |
| 3.3  | **Split in four PRs (10.2).** **3.3a** `modules/fs` (`IFileSystem`, a fake file system) and `modules/resolve` (`resolveImport`, the candidates of the platform variants, the containment check), done. **3.3b** `ModuleGraph` (modules, dependency lists in the order of legacy, dependants, the traversal orders, Tarjan SCCs) and the module attributes, done. **3.3c** the loader (import collection, dedup by canonical path, the front end order, `checkForOsRequiringImports`) and the port of `testPackageFilesAreMarked`, done. **3.3d** the runtime module catalog and `requestModule`, done. The import-collector and source-file tests are ported with the part that owns the code. |
| 3.4  | `tools/viz` dependency graph, done except `success-valid-import2` and a `diff_compilers.py` stage. Both `dependency-graph.dot` cases pass (`success-valid-import2` joins with the type checker, see the results of 3.4). The import error cases pass: the `symboltablebuilder` and `typechecker` cases whose `exception.out` comes from import resolution.                                                                                           |

**Exit gate.** The driver unit tests pass. CLI help, the `--dump-dependency-graph` corpus diff and the import error
cases are identical.

### 9.6 Phase 4: sema I: declarations, names, signatures (L)

| WP   | Content                                                                                                                                                                                                                          |
|------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 4.1  | **Split in three PRs (10.2).** **4.1a** `sema/types`: `TypeStore`, `QualType`, the qualifiers and the operations on types, done. **4.1b** the type printer with the legacy spelling (incl. disambiguation) and the dump, done. **4.1c** `TypeRelations` and `ITargetLayout`, done.                                                                                       |
| 4.2  | **Split in three PRs (10.2).** **4.2a** `sema/names` (module scope, member tables, the name registry with the merge and the ambiguity tracking, the runtime hooks) and the ids of `sema/model` (`decl-id`), done. **4.2b** `sema/model`: the declarations and the instance tables with the optional-parameter arities, done. **4.2c** the signature texts (`getSignature`, scope names), the side tables for the mutable analysis results, and the implementations of `IRelationsEnv` and `IAggregateShapes`, done. |
| 4.3  | **Split in three PRs (10.2).** **4.3a** `sema/collect`: the collector for the top-level declarations (names, member tables, declarations, custom type ids, duplicate and qualifier checks, the main function), the hook of the front end and 18 cases of the ratchet, done. **4.3b** the attributes (table, validation, module attributes, additional sources), done. **4.3c** the walk over the bodies for local variables, parameters and lambda attributes, done. The cases that legacy reports in the type checker (`error-duplicate-function-def`, `error-duplicate-procedure-def`, `error-variable-ambiguity`, `error-variable-declared-before-referenced`, `success-basic`) join with 4.4 and phase 5. |
| 4.4  | **Split in three PRs (10.2).** `sema/resolve`. **4.4a** the type expression resolver, the preparation of generic types, enums, aliases, global variables and external functions, the PRE hook of the front end, done. **4.4b** struct, interface and union preparation (`visitSignature`, the by-value recursion check, the instances, vtable slots), done. **4.4c** function, procedure, method and main function preparation (`visitParamLst`, default method checks, the duplicate function check, the use of the attributes, dtor checks), done. |
| 4.5  | `sema/dump`: the symbol table dump of the new model (`--dump-symtab`), wired with the type registry dump of 4.1b (`--dump-types`) behind the front end of the command, done. The `-next` ref variants of the nine symbol table and seven type registry cases come with the phases that let those cases compile (phase 7): the runner needs a full compilation for them. |

**Exit gate.** SymbolTableBuilderTests and all TypeCheckerTests whose error comes from a declaration or signature are in
the ratchet.

### 9.7 Phase 5: sema II: bodies to SIR (XL)

This is the largest phase. It is split into milestones that follow the legacy test sub-directories, so that every
milestone has its own gate.

| Milestone | Content                                                                                                                                                                                                                 |
|-----------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 5a        | **Split in five PRs (10.2).** **5a.1** `sema/sir`: `sir.def` with the full catalog of appendix B, its generator (`SirStore`, builders, child traversal, text printer), done. **5a.2** `sema/consteval`: `ConstValue` (a kind and the raw bits, so that the cross-member reads of legacy are masks and truncations), `ConstPool` (folded values and non-interned strings), and the operator folding as pure functions that port `getCompileTimeValue` including its bugs (negative narrow values compare as unsigned, doubles fold as bit patterns, strings as offsets, casts do not convert), done. The structural walks, the consumers (`if` pruning, array size and index, syscall number, builtins) and the division by zero diagnostics are checker work in 5a.4 and 5a.5. **5a.3** `sema/ops`: `ops.def` (the rows of every operator of `op-rule-manager.spice` and the lowering of `op-rule-conversion-manager.spice`, with the legacy row counts as a test), its generator (`gen_ops.py`: enums, `OpRuleTable` and the key lookup, a round-trip test), and the pure part of `OpRuleManager` (`lookupOpRule`, `computeOpResult`, `applyIntegerSignedness`, the messages, `checkCast`), done. The checks with side effects stay checker work: the operator overload lookup, `ensureNoConstAssign`, `ensureUnsafeAllowed`, the lifecycle marking and `performStructAssign`. **5a.4** `sema/check`: `FnCheckContext` (scope stack, locals, unsafe, loop and case state), `TypedExpr` with the `IExprChecker` seam, `StmtChecker` (declarations, return, break, continue, fallthrough, assert, unsafe, if, while, do-while, for, unreachable statements) and `check/control-flow` (`ControlFlowAnalyzer` on SIR, also for the missing return), done in one PR of about 1,900 lines with the tests, over the budget of 10.2. The dependent parts and foreach, switch are left to the later packages (5.10). **5a.5** `ExprChecker` for primitives and the body driver hook, done in one PR of about 1,850 lines of sources and 350 lines of tests (over the budget of 10.2, by decision of the work package): `ExprChecker` (dispatch and the seam), `BinaryChecker` (chains, comparisons, ternary, assignment), `UnaryChecker` (cast, prefix, postfix, subscript), `AtomicChecker` (literals, locals, globals, typed nil), `OpChecker` (the checks with side effects of `OpRuleManager`), `AssignRules` (`getAssignResultType` for primitives, pointers, references, arrays and function types), `BodyChecker` (the driver of one module, wired into `PipelineHooks` for the user modules) and `sema/sir/SirBodyTable`. Constructs of later packages mark the body as incomplete instead of stopping (5.10). Content of 5a: `sir.def` and builder, `FnCheckContext`, `StmtChecker` and `ExprChecker` for primitives: declarations, assignments, operators through `ops.def`, control flow, `consteval`, unsafe, asserts |
| 5b        | **Split in four PRs (10.2).** **5b.1** `sema/overload`: `CandidateIndex` (`(scope, name) → [DeclId]`, the scope is the module of a free function or the owner of a method, sorted by the text of the `L<line>C<col>` location like the function ids of legacy, which the index gets through `IDeclLocations`; the call checker wires it to the syntax of the modules), `matchThisType`, `matchArgTypes` and the binding rejections on top of `unify`, `scoreSpecificity` and `breakOverloadTie`, and `FunctionMatcher` with a cache keyed by the complete request, done. The matcher reports nothing: it returns an `OverloadResult` (`matches` after the tie-break, `considered` before it for the `used` marks of legacy, the `BindingRejection` if nothing matches), and the call checker raises the hard errors in the legacy order. It matches the instances of non-generic functions and methods and the external functions (which have no instance, so they are matched by the function type of the declaration). Generic instances, `lookupFunction` (5c) and the instance that a vararg call or a capturing lambda needs (`forceSubstantiation`, created by the call checker) are left to later packages. The result says with `skippedGeneric` that a generic candidate was not looked at, so the call checker marks the expression unresolved instead of reporting a function that is not found, and an instance that a call made for itself is marked with `FunctionInstance.isSubstantiation` and is no candidate of the next call. The cache key has no template type hints until 5d. **5b.2** `CallChecker` for the call of a function or procedure by its name, done: the order of `visitFctCall` (arguments, template types, builtin, kind of the call, name registry, overload resolution), the hard errors of a rejected binding and an ambiguity and the soft error that a function is not found, the visibility of an imported function, the `used` marks of all matching candidates, the SIR `Call` with an `Arg` per argument (`calleeDecl` names the callee, because an external function has no instance and `calleeDecl` also feeds `ICallTargets.isNoReturn`), and the warning for a returned value that is not used (`hasReturnValueReceiver` ported on the parents of the AST). `CallServices` owns what all bodies share (the candidate index, the matcher with its cache, the table of the builtins `check/builtin-table`, whose names and counts are generated from `check/builtins.def`, the runtime catalog), and the driver hands the locations of the declarations to the index (`driver/pipeline/decl-locations`). Left to later packages, as an unresolved expression and an incomplete body: the builtins (5b.3, 5b.4), the calls through a receiver, a method or a struct, an alias (5c), the generic calls (any call whose name also has a generic function, 5d), the calls through a function pointer (5f), the names that a runtime module declares (`String`, `Error`, `ok`, ... until the hooks load the module, 5g), and a struct as argument, parameter or result (5c). **Decisions of 5b.2:** (1) the front end of a module only collects it. The scheduler calls `PipelineHooks.runMiddleEnd` when `ModuleLoader.load` has returned, and that does what legacy does behind the front end: merge the name registries of all modules once (so a cycle of imports sees all names), prepare every module in the order of the front end, then check the bodies of the user modules in that order. `DeclTable.findByNode` takes the module for this, because node ids repeat between modules and the table used to be read only right behind the collection of its module. The order of the bodies is still the one of the front end, where legacy checks the main file first and then its dependencies, so the first of several hard errors can differ (superseded by 5d.5a: the bodies follow the rounds of the modules); (2) a hard error of a body ends the front end behind the module (`BodyChecker.hardErrorReported`), where legacy checks for it behind the visit and before the soft errors are flushed (since 5d.5a it ends behind the visit, as in legacy); (3) `ITypeRuntimeHooks` has the request for the runtime module of a function name next to the one of a type name, nobody implements them yet. **5b.3** `BuiltinChecker` for the builtins that need neither structs nor generics, done: the counts that all builtins share (`buildBuiltinCountErrorMessage`, the unlimited maximum prints `4294967295` like legacy) and the checks of `printf`, `sizeof`, `alignof`, `typeid`, `typename`, `len`, `move`, `panic` (only the error of an argument that is no `Error`), `syscall`, `__is_same`, `__is_heap`, `__get_build_var`, `__source_file`, `__source_line`, `__source_column`, `__stderr`, `__frame_address`, `__volatile_load` and `__volatile_store`, in `check/builtin-checker` (counts and dispatch), `builtin-printf`, `builtin-meta` (the builtins that fold), `builtin-runtime` and `builtin-env` (`BuiltinOptions`, `BuiltinCall`, `BuiltinEnv` and the builders of the result). **Decisions of 5b.3:** (1) a builtin that folds is a SIR `Const` and its value is on the `TypedExpr`, so that the operators and the compile-time `if` fold it further, like `setCompileTimeValue` of legacy, and the code generation needs no code per builtin for it (`IRG:5518`). The arguments of a folded builtin are not in the SIR. A builtin that runs is a `Builtin` node with its arguments (`printf`, `len` of a string, `move`, `syscall`, the volatile accesses, `__stderr`, `__frame_address`); (2) the options that builtins ask about (`freestanding`, `targetHasOs`, the TPDE backend, `printsStackTraceOnAbort`, the target triple, the build variables) are handed over in `BuiltinOptions` (`CallServices.options`, set by `PipelineHooks.runMiddleEnd`), because `sema` may not import `driver`; (3) the layout of the target for `sizeof` and `alignof` is an `ITargetLayout*` of `BuiltinOptions`, nil until the code generation provides it (phase 6): the two builtins report the error of a `dyn` type and leave everything else to a later package while it is nil. A type that has a struct, interface, union or function in its layout is left as well; (4) `typeid` is `getTypeHash` of the type store, structural for primitives, pointers, references and arrays, which differs from the hash of legacy (deviations log), and only for types made of primitives: the hash of a name depends on the order in which the types were made. `typename` is likewise left for a struct, enum or function; (5) the template types of every call are collected by the call checker before the lookup of the builtin (legacy order: arguments, template types, builtin), and a call with template types that is no builtin is a generic call (5d); (6) the first argument of `printf` has to be a string with a value, otherwise it is an assertion, as in legacy. Left to later packages, as an unresolved expression and an incomplete body (the counts are checked first, for a call without a struct as argument): `asm` (5b.4), `__offsetof`, `__implements_interface`, `__is_trivially_*`, `__new`, `__placement_new`, `__err_trace_buffer` and every call with a struct as argument (5c, 5d). The package fixed `getQuotedText` of 5a.5, which kept the closing quote in the value of a string literal and so broke a trailing `%` of `printf`. **5b.4** `AsmChecker`, with the port of `inline-asm.spice` and its 3 unit tests, done: `sema/sir/asm-constraints` has the parser of the constraints and the verification of the template (`parseAsmConstraints`, `verifyAsmTemplate`, std only, so that the code generation of phase 6 may import it: `codegen` may import `sema/sir` but not `sema/check`), and `check/asm-checker` has `checkAsm`, the port of `visitBuiltinAsmCall` in the order of legacy (unsafe, template and constraints, constraints, template, result type, operands, TPDE). `BuiltinChecker` dispatches `asm` to it. **Decisions of 5b.4:** (1) the result is a SIR `InlineAsm` with the operands of the indirect outputs and the inputs, and the `StringId`s of the template and of the constraints are the ones of the two constant arguments, so the pool gets no new entry; (2) legacy accepts a direct reference to a const global with a constant value as template or constraints (`getCompileTimeValueOrConstRef`). The checker does not evaluate globals yet, so every reference to a const global is left to a later package as an incomplete body, and so are all later errors of that call (the second string argument is still checked). A const global without a constant value, that legacy reports, is deferred as well. A local, a mutable global or an expression without a value is reported like in legacy. The package that evaluates globals closes this gap; (3) a struct as operand is left to 5c, as the call checker does for every call. The 5 cases `builtins_errorAsm*` of the type checker that pass are in the ratchet, `errorAsmOperands` waits for the struct operand and `errorAsmTpde` needs the TPDE libraries. Content of 5b: `CallChecker` and `sema/overload` for non-generic functions, procedures and methods, `BuiltinChecker`, `AsmChecker` (port the 3 tests)                                                                                   |
| 5c        | **Split in eight PRs (10.2).** **5c.1** `sema/members`, done: the decisions about the implicit members (default constructor, copy constructor, move constructor and destructor) of non-generic structs and of the presets of generic ones, with the timing of legacy (a queue for the structs that wait for the structs of their fields), the triviality queries (`isTriviallyConstructible`, `isTriviallyCopyable`, `isTriviallyDestructible`, `isOwnedByValueParam`), the scans over the methods of a struct (`hasCopyCtor`, `findMoveCtor`, `hasDtor`, ...), the lookup of a method of a struct for the decisions, the `__is_trivially_*` builtins, the check that the callees of the implicit members are visible (the hard `INSUFFICIENT_VISIBILITY` of `ensureImplicitCallVisibility` at the field, from the struct definition check), and the rewrite of the union triviality check on top of the queries (closes known gap 3 of 4.4b). **5c.2** is split in six PRs after the reading of legacy (the sizes are lines of sources and tests): **5c.2a** field access, done: `sema/members/field-lookup` (`lookupInComposedFields` on the member tables and the instances), `check/member-checker` (the member access on structs and unions) and the `used` marks of fields. **5c.2b** the names with a scope in the `AtomicChecker` (`Enum::ITEM`, `alias::GLOBAL`, the ambiguity message of `sema/names`) and `__offsetof`, done: `checkIdentifier` skips the locals for a name with several fragments, like legacy (no special branch: the name goes to the registry under its qualified text), `checkGlobal` reports the ambiguity of an import with `getAmbiguousNameMessage` and prints the name of the declaration (the last fragment) in the messages for a symbol that is used before it is declared and for a private global, and `check/builtin-offsetof` is the port of `visitBuiltinOffsetOfCall`. **The missing `this.` prefix moves to 5c.2d**: it needs the struct that owns the body, and the bodies of methods are checked from 5c.2d on, so in 5c.2b the check could not run. **5c.2c** the struct rules of the assignment (`performStructAssign` with the lookup of the copy and move constructor and its hard visibility error) and `InitChecker` for the struct instantiation, done: `check/struct-assign` (`StructAssign`: the lookup of the copy, move and destructor, `ensureImplicitCallVisibility`, `performStructAssign`, the return value optimization, the destructor of the overwritten value), the struct branches of `AssignRules` (and `getFieldAssignResultType`), the `ASSIGN`, `DECL` and `RETURN` decisions of `BinaryChecker` and `StmtChecker`, and `check/init-checker` (`visitStructInstantiation`). **5c.2d** method calls (receiver, `this`, the path through composed fields) and the bodies of methods, done: the method path of `check/call-checker` (`visitMethodCall`, the receiver of an expression-based call, the "could not be found" message with the type of `this`, the visibility of a method of an imported struct), the bodies of the methods of non-generic structs in `check/body-checker` (with `this` and the preamble of a constructor), and the missing `this.` prefix of a field in `check/atomic-checker` and `check/call-checker`. **5c.2e** constructor calls (a struct as target, delegation), structs as arguments, parameters and results with the copy decisions of `buildCall`, and the upcast to a composed base (about 800 lines), done: the constructor calls `S(1)`, `s.ctor(1)` and the delegation `this.ctor(1)` in `check/call-checker` (`checkCtorDelegation`, the struct and the alias as target of `visitOrdinaryFctCall`), the struct arguments with the copy, move and take-over decisions of the `Arg` nodes, the struct results, the constructor without arguments of a declaration (`check/stmt-checker`) and the prefix operators on a struct operand (`check/unary-checker`). **5c.2f** `__new` and `__placement_new`, done: `check/builtin-new` (the rules that need no constructor lookup) and `CallChecker.checkNewCall`, `checkNewCtor` and `buildNewArgs` (the constructor lookup and the arguments). **5c.3** `LifetimeTracker` (`sema/lifetime`: init and move state, temporaries) with the insertion of the implicit copies, moves and destructor calls, split in four PRs in dependency order: **5c.3a** the state of the locals (`LifetimeTracker` owns the lifecycle of every local, `FnCheckContext.lifetime`, the MOVED rule of the heap pointers, `SirBody.resultInitialized`), done; **5c.3b** the temporaries (anonymous entries and their take-over), done; **5c.3c** the data of the scope end cleanup (`doScopeCleanup`, `doExprScopeCleanup`), done; **5c.3d** the field state in constructors (`isDecl`, `isFieldInit`, the preambles), which removes the two `markUnsupported` of the field assignment, done (one PR, the user decided against a split). **Decisions of 5c.1:** (1) an implicit member is a procedure declaration without syntax node (public, owner is the struct) and a function instance with `implicitDefault`, appended to `StructInstance.methods` behind the methods of the source, so the scans of legacy over the scope of the struct are scans over that list, and the candidate index finds them like any method (`decl-locations` gives them the location of the struct, like legacy's `default_ctor:<codeLoc>` keys). `StructDecl.methods` lists them too, and the answer of legacy's name registry (a declared `ctor` or `dtor` that is not prepared yet) is `MemberQueries.declaresMethod`, which looks at the declarations that have a node; (2) the decisions of a module are taken behind its preparation in `PipelineHooks.prepareModule`, in the order of the declarations, because legacy sweeps behind `visitChildren` of the entry and before any body is checked. The queue is per compilation (`DefaultMembers`), a struct is decided when the structs of its fields are, and a queued struct keeps the move constructor request of either call. A field struct without an instance is one of a module that is not prepared yet (a circular import), so the struct waits for it. The struct definition check decides a struct that is still undecided, without a move constructor, like the fallback of `visitStructDefCheck`; (3) the queries live in `sema/model` (`member-queries`, `triviality`), because `sema/resolve` needs them for the union fields and `sema/members` is above it. They are not cached, like in legacy, so the answer for a struct depends on whether its members are decided yet; (4) the decisions look into the field structs with their own lookup (`members/member-lookup`), because the candidate index is built after all modules are prepared. The lookup matches like `FunctionMatcher` (this type, arguments, tie-break by the specificity) and marks every candidate as used, like `matchFunction`; (5) only the preset instance of a generic struct is decided, and a field of a generic type (`Box<T>`) is looked at through the preset instance of its declaration: a concrete instantiation has no instance before 5d, which decides the manifestations (`matchStruct` of legacy, without a move constructor); (6) the checks of the interfaces of `visitStructDefCheck` are 5e. Not in 5c.1: the SIR of the implicit bodies (the code generation calls the field members itself from the decisions), `inheritDefaultMethods` (5e), the instantiated manifestations (5d). **Decisions of 5c.2a:** (1) `FieldLookup` answers `lookupInComposedFields` from the member table of the declaration (the members in the order of the declaration, the implicit interface fields first) and from the instance (the types of the explicit fields and the interfaces). It needs the instance of the type itself: a manifestation of a generic struct or union has none before 5d, and the preset has the generic parameters in its field types, so the access is left to 5d (`FieldLookupResult::NO_INSTANCE`: an unresolved expression and an incomplete body, no message); (2) `FieldAccess.fieldPath` holds the element indices of the `indexPath` of legacy, which are the positions among the elements of the LLVM struct (a synthesized vtable pointer shifts the fields by one, the implicit interface fields count), because `getFieldOffset` of `sema/types/target-layout` takes them. `UnionFieldAccess.fieldIndex` is the order index. `tagCheck` is false only for the node that is the left-hand side of a plain `=`, where the access sets the tag (IR:4167-4175), and true for every other access; (3) the result is a place (not a temporary, no local) with the qualifiers of the field type (`public` and `compose` included, like legacy) and `const` added for a field of a const struct that is no pointer or reference (TC:4672-4674); (4) the visibility of a field is `ModuleGraph.imports` of the module of the type that was asked, so only direct imports count and only the leaf field is checked, like `isImportedBy`. The graph reaches the checkers through `CallServices.graph`, which `PipelineHooks.runMiddleEnd` sets (nil in the unit tests, where a module imports nothing); (5) the `used` mark of a field is `AnalysisTables.markFieldUsed(decl, orderIndex)`, per struct or union type, because legacy copies the symbol table of a generic struct for each manifestation, so every manifestation has its own field entries (`copyContentsFrom`), for the warning of 5h. The field entry that legacy returns next to the result (the lifecycle of a field in a constructor) belongs to 5c.3, the request of the stack trace runtime module by a union access to 5g (`// 5g` in the code); (6) the struct rule of `AssignRules` ignores the qualifiers, like `matches(rhsType, false, true, true)` of OR:698. The port of 5a.5 compared them, which a `public` field or a field of a const struct showed as soon as it could be read. **Decisions of 5c.2b:** (1) an enum item is a SIR `Const` of type `int` with the value of the item (`ResolvedTables.getEnumValues`, read through `EnumItemDecl.position`, the index among the item nodes: the collector skips a duplicate name, so it is not the index into `EnumDecl.items`). The `TypedExpr` has **no** `isConstant`, because legacy sets no compile-time value on an enum item in the checker (the code generation emits the constant), so `Color::A == Color::B` and an `if` on it must not fold, or the IR would differ. The visibility check does not apply to an item; (2) the `used` marks of globals and enum items are left to the unused warnings (5h), no table exists yet; (3) `__offsetof` reads the chain `s.a.b` from the AST (the shape checks, in the order of legacy: struct as first argument, member access as second, plain member accesses only) and the types from the SIR of the second argument: it is a nest of `FieldAccess` nodes and `getSirHeader(...).valueType` of the `base` of each node is the type of the operand of that access, so no table of types per AST node is needed. The offsets of the accesses are added up (`getFieldOffset` per struct on the way). A union on the way is left to a later package (legacy fails an assertion). All diagnostics come before the layout is needed, so the error cases are checked without a layout, and the result stays unresolved while `BuiltinOptions.layout` is nil (phase 6); (4) `CallChecker.checkArgs` lets a struct argument pass for `__offsetof` only, where it used to leave every call with a struct argument to 5c.2e; (5) `BuiltinEnv` holds the `FieldLookup`, a `ModelEnv` (its `IAggregateShapes` is taken where it is used, because the environment is copied) and the interner; (6) `getAmbiguousNameMessage` takes the interner as `const`. The corpus cases `builtins/error-offsetof` (needs the struct initializer of 5c.2c), the import cases that load several modules and `methods/error-field-without-this` (5c.2d) wait for their packages. `error-offsetof-member-chain`, `error-ambiguous-global-var` and `error-insufficient-global-var-visibility` join the ratchet. **Decisions of 5c.2c:** (1) the struct rules return their decision next to the type, as `StructAssignment { isStruct, ctor, isMove, stealsTemporary, isReturnOptimized }` (in `check/typed-expr`, so `IExprChecker.checkAssignment` can return it). `DECL` takes `InitKind::COPY` or `MOVE` with `ctorFn` for a constructor, and `DIRECT` for a temporary that it takes over, for a trivial struct and for a `dyn` target that copies a struct lvalue (legacy records no constructor there either); `RETURN` gets a new field `ctorFn` and `ReturnMode::COPY_TO_SRET` when a constructor copies the value, `DIRECT` for the return value optimization (a local of the body itself, `isReturnValueOptimizable`), a temporary and a bit copy. The mode `SRET` is the one of the calling convention and stays with the lowering (phase 6); (2) `ASSIGN`: `AssignKind::STEAL_TEMPORARY` (the target takes a temporary), `COPY_ASSIGN` or `MOVE_ASSIGN` with the constructor in `fnInstance`, `MEMCPY` for a struct that needs no call, `STORE` for every other type. `dtorFn` is the destructor of the overwritten value (TC:3895-3918): only for a variable that holds a value (the lifecycle state of the local), outside an unsafe block, if the struct is not trivially destructible and the assignment calls a constructor or takes a temporary over (`result` is not constructed before it is assigned). The lowering guards the call with the check of the assignment of a variable to itself when the value is no temporary, so `DTOR_THEN_COPY` and `SELF_ASSIGN_GUARDED` stay unused. A place that is no variable (a field, an element, a dereference) needs the state of its lifetime to tell whether it holds a value: the body is incomplete if the assignment could call a destructor on it (5c.3). `isDecl` and `isFieldInit` of an assignment need the constructor bodies (`this.x = ...`), which are checked from 5c.2d on, so they are false for now; (3) the lookups of the constructors and the destructor are `lookupMethod` of 5c.1 with `strict` and `markUsed` (`matchFunction`), the move lookup takes `T&&` as a temporary and finds the copy constructor if the struct has no move constructor. The visibility of the callee is a hard error at the node of the assignment, the declaration, the return or the value of the field, and the check goes on. The module that declares the callee must be one that the current module imports directly; (4) a struct that has no instance (a manifestation of a generic struct, 5d), an alias, a template list and a generic type name in an instantiation leave the body incomplete. A compilation that declares a function `op.assign` anywhere (legacy looks into all source files, OR:1350-1441; the scan of the declarations is cached) leaves the assignment of structs to 5b (the lookup of the overloaded operator), a declaration and a return never look for it; (5) the struct instantiation passes no constructor for the struct itself: `STRUCT_LIT` holds a `FIELD_INIT` per value with the copy or move constructor of the field (`getFieldAssignResultType`: a reference is moved if it is an rvalue reference and copied if it is no temporary, so a call that returns a reference is not copied), and `Struct{}` is a `STRUCT_LIT` without fields, whose defaults the lowering knows. The count of the values is checked before they are visited, an unresolved value ends the check without a message, a value of the wrong type is a hard error that names the field type (`Given type of the field value does not match declaration`). The `isConstRef() && imm` rule of legacy uses `TypedExpr.isConstant` for `imm` (legacy's `hasCompileTimeValue` also counts a single operand that has a compile-time value, which only matters for the type that legacy discards). The anonymous temporary of the instantiation and of the values that a field takes over (`insertAnonymous`, `deleteAnonymous`) and the MOVED state of a heap pointer belong to 5c.3 (`// 5c.3` in the code); (6) `CallChecker.checkArgs` lets a struct argument pass for `move` too, because the builtin only retypes its argument; (7) the value of a field that is no struct runs the conversions of legacy only (`getCommonConversion`, then the rule of `=`, OR:794-802), not the full assignment rules, so a function pointer or a reference to a reference field is no match, like in legacy. `StructAssignment.isReturnOptimized` is not stored in the SIR (legacy's `returnedLocals`): 5c.3 and 5i derive the skipped destructor of a returned local from `ReturnMode::DIRECT` with a local as the value, and the same holds for `deleteAnonymous` (the value of a `DIRECT` declaration or field is a temporary that the target takes over); (8) `E{1}` with a name that is no struct (an enum, a union) is the soft error `Cannot find struct 'E'`, where legacy fails an assertion (deviations log). Corpus: `typechecker/structs/error-*` (the instantiation and the assignment), `builtins/error-offsetof`, `error-ambiguous-struct`, `error-insufficient-struct-visibility` and `references/error-rvalue-to-non-const-ref-variable` join the ratchet; the cases with a constructor call (`error-private-imported-copy-ctor`), with the std (`String`) or with a success run wait for their packages **Decisions of 5c.2d:** (1) `this` is the first local of the body of a method (`FnCheckContext.declareThis`, found again with `lookupThisVar`), with the type `S*` of the instance and the state `DECLARED` that legacy never changes, in front of `result` and the parameters. It is read through a `LocalRef` like any local, the SIR node `This` stays unused. The struct of the method is `FnCheckContext.ownerType`, the scope of the struct of legacy: a name without a scope that is no local and names a field of the struct itself (not of a composed one, `FieldLookup.lookupOwnField`) is the error `Missing 'this.' prefix?`, in the identifier (with the checks of `visitAtomicExpr` before it: used before declared, a symbol of a type that cannot be accessed) and in the first fragment of a call (before the field is marked as used, at the call). The bodies of the methods are checked in the order of the declarations, like the functions; the methods of generic structs and interfaces stay with 5d and 5e; (2) `Call` has an optional child `receiver`, evaluated before the arguments: a `LocalRef` of the first fragment, a `FieldAccess` per fragment on the way (`lookupInComposedFields`, so the path of a composed field has several indices, marked as used, without a visibility check, like legacy) or the receiver expression of `getS().method()`. The receiver is a place of the struct or a pointer or reference to it, which the code generation dereferences, like the base of a `FieldAccess`. A `FCT_CALL` node is an expression of its own: the parser puts the call on the result of an expression into the postfix chain, not into a `Value`; (3) the overload request of a method has the struct declaration as owner and the dereferenced type of the receiver as `thisType`. No match is the error with the signature of legacy (`Function/procedure 'S.name(int)' could not be found`), unless the struct has a field of the name with a function type (5f). The visibility of a method is that of `isImportedBy`: the module of the struct is a direct import of the module of the body (`ModuleGraph.imports`, so `CallChecker` gets the graph) and the method is not public; (4) `buildCall` leaves a call to 5c.2e only for a struct value as result or parameter (`is` instead of `isBase`), because a reference or pointer to a struct has no copy and no destructor: a method that returns `S&` can be called and is the receiver of the next call. A discarded reference to a `Result` leaves the body incomplete, because the error of a discarded `Result` is 5g. `checkArgs` keeps leaving every struct argument to 5c.2e; (5) left to later packages, with an incomplete body and no message: a call through an interface (the virtual call and `INTERFACE_RETURNED_BY_VALUE`, 5e; an interface by value is the error of legacy), a method with template types and a struct without an instance (5d), a function pointer field (5f), a constructor called as a method and the delegation `this.ctor()` in a constructor (5c.2e), and the assignment of a reference or struct field of `this` in a constructor, which is the initialization of the field (`isDecl`, `isFieldInit`) and needs the lifecycle of the fields (5c.3). The preamble of a constructor (`createCtorBodyPreamble`: the constructor without arguments of every struct field and its hard visibility error at the field) runs before its body (`StructChecker.checkCtorPreamble`). An interface on the way of a method path (legacy fails an assertion) is left to 5e as well. Corpus: `methods/error-chained-method-not-existing`, `error-method-not-existing`, `error-method-on-field-without-this`, `error-method-on-non-callable-field`, `error-method-on-non-struct-expr`, `error-this-field-not-existing` and `error-this-type-no-struct` join the ratchet; `error-field-without-this` (a generic struct) waits for 5d, `interfaces/error-interface-returned-by-value*` for 5e. The checked method bodies reach the failed assertion of `ModelEnv.getStructInstance` for a struct without an instance (a struct whose preparation stopped, or a manifestation) in the relations of the interfaces, which a function body could reach before (`std/iterators/generic-interface-ref`): the check has to leave such a struct to its package instead (5d) **Decisions of 5c.2e:** (1) `CTOR_CALL` gets an optional child `targetPlace`. `S(1)` has none and constructs a temporary of the struct, which is the value of the node (without the public qualifier). `s.ctor(1)` and the delegation `this.ctor(1)` construct the struct of the receiver (a place of the struct, or a pointer or reference to it, like the receiver of a `Call`), and their type is `dyn`, because a constructor is a procedure. A constructor that is called by the name of its struct is matched among the methods of the struct (the struct declaration as owner, the struct with its default qualifiers as `thisType`, not strict). Its visibility is that of a method (`isImportedBy`), and no match is the error with the type of `this` (`Function/procedure 'S.ctor(int)' could not be found`); (2) an alias of the module as target (`lookupStrict` in the module scope, like `lookupWithAliasResolution` of the root scope) is replaced by the name of the struct that it names, before the runtime modules are loaded and the registry is asked. A template list on it is `ALIAS_WITH_TEMPLATE_LIST` at the list. An alias of another module is looked up as a function and is not found, like in legacy. Left incomplete: an alias of a type that is no struct and an interface as target (legacy fails assertions), an alias that failed, the alias and the construction of a generic struct, a struct without an instance (5d). Template types on a struct that is not generic are `UNKNOWN_DATATYPE` (`Could not find struct candidate for struct 'S<int>'. Do the template types match?`), a call with template types whose target is no struct is left to 5d; (3) the delegation is checked first in the body of a constructor: it has to be the first statement of the enclosing `PROC_DEF` (parentheses unwrapped, `getLeadingCtorCall`), and its arguments must not access `this` (`argsAccessThis`), both `INVALID_CTOR_DELEGATION`. The preamble of the constructor runs before it, like in legacy. `FnCheckContext.isCtorBody` holds for the whole body, like `isInCtorBody` for the nested blocks of legacy, which stops at a lambda body: the lambdas of 5f have to reset it, or `getEnclosingProcDef` reaches the constructor around the lambda; (4) the arguments of a call may be structs, except for the builtins other than `__offsetof` and `move`, which `BuiltinChecker` leaves to later packages. A struct without an instance as argument, parameter or result is left to 5d. The mapping of the types to the module of the callee and back (`mapLocalTypeToImportedScopeType`, `mapImportedScopeTypeToLocalType`) is not ported: a type of the `TypeStore` is the same in every module; (5) the `Arg` of a struct that is passed by value to a parameter that owns it (`isOwnedByValueParam`) is `BY_COPY` with the copy constructor, or `BY_MOVE` with the move constructor for an rvalue reference (`StructAssign.implicitCopyCtor` and `implicitMoveCtor`, with the hard visibility error at the call), and `BY_VALUE` without a constructor if the struct has none. A temporary with an anonymous entry (`TypedExpr.hasAnonymousEntry`: a struct instantiation, a constructor call or a call that returns a struct, if the struct is not trivially destructible) is `BY_VALUE`: the callee takes it over. An external callee takes no temporary over. The destructor of the copy that the caller passes to an external function (`insertAnonymous`) and the `deleteAnonymous` of a temporary that is taken over are 5c.3. The variadic arguments of an external function have no parameter and are `BY_VALUE`; (6) a declaration of a struct without a value looks up the constructor without arguments (`IExprChecker.checkDefaultCtor`, not strict, without a visibility check): `InitKind::DEFAULT` with `ctorFn`, `ZERO` if the struct has none and is trivially constructible, otherwise `NO_MATCHING_CTOR_FOUND` at the declaration. The variable is then declared with the invalid type and stays `DECLARED`, so a use of it is `USED_BEFORE_DECLARED` in the `AtomicChecker`, like the entry of legacy that keeps the type of the symbol table builder. The `Unknown struct type 'S'. Forgot to import?` of a declaration is not checked: legacy reports it only for a struct type without a body scope, and every struct type of the `TypeStore` names its declaration; (7) the prefix operators other than `~` (5b) take a struct operand with the rules of any other type: `&s` is the pointer to the struct, so the upcast to a composed base is the error of the assignment rules (`structs/error-no-implicit-composed-base-upcast`), and `-s` is `Cannot apply '-' operator on type S`. The struct rules of the ternary (the copies of the sides and their temporaries) move to 5c.3; (8) the triviality queries answer for a field of a generic struct without an instance as for a trivial one (5c.1), so until 5d a struct with such a field may miss the `NO_MATCHING_CTOR_FOUND` and the copy of an argument. Corpus: `structs/error-constructor-not-found`, `error-constructor-wrong-args`, `error-ctor-delegation-*`, `error-missing-no-args-ctor-*` (without `generic-signature-instantiation`, 5d), `error-no-implicit-composed-base-upcast`, `error-private-imported-copy-ctor`, `error-private-imported-copy-ctor-arg`, `aliases/error-alias-with-template-list-ctor-call`, `error-alias-with-template-list-non-generic-ctor-call`, `references/error-lvalue-to-rvalue-ref-param`, `error-moved-value-to-non-const-ref-param`, `error-named-rvalue-ref-param-is-lvalue`, `interfaces/error-assign-struct-to-interface` and the four `interfaces/error-indirect-conversion-to-second-interface*` cases join the ratchet. Found on the way, not part of 5c.2e: a field whose type is a public struct, or a pointer to one, counts as public in legacy (the qualifiers of the struct entry), but the field access of 5c.2a reports it as private (`imports/success-circular-struct` and `success-circular-three-structs`, which reach it through `&s` now), and a function whose signature names `Result` is not found before the runtime modules are loaded (5g) **Decisions of 5c.2f:** (1) a new SIR node `NewCall(placement?, args: [Arg], ctorFn)` (appendix B) models both builtins. The value type is `T*`, a heap pointer for `__new` (`T` is its contained type: no field for the allocated type), `placement` is the pointer of `__placement_new`, `ctorFn` is none for a type that needs no constructor, whose single `Arg` (or none: the default value) is stored. The allocation, its size and the order of the allocation before the arguments (IRG:5906-5994) are the lowering's; (2) the checks sit in `CallChecker` (`checkNewCall`), because the lookup of the constructor needs the matcher and the struct rules; `BuiltinChecker.checkCounts` runs first (it is public for this, like the `env` of the checker), and `builtin-new` holds the rules without the lookup (`isCopyCtorCall`, the value and pointer checks, the result type). `CallChecker.checkArgs` lets struct arguments pass for both builtins; (3) the constructor is matched among the methods of the struct like in `matchFunction` (`thisType` is the template type, not strict) with **no visibility check**, like legacy, which matches the function directly. A rejected binding and an ambiguity are hard errors as in a call. Without a match a struct that is trivially constructible (or, for a single argument of the struct's own type, trivially copyable) is constructed bit by bit, otherwise `NO_MATCHING_CTOR_FOUND` at the call; (4) the arguments of the constructor do not use the decisions of `buildArgs`: legacy looks the copy constructor up for every parameter that owns a struct (`matchCopyCtorsForOwnedParams`, the hard visibility error of `ensureImplicitCallVisibility`) and its IR copies such an argument always, also a temporary or the result of `move`. So a reference parameter is `BY_REF`, an owning one `BY_COPY` with the copy constructor, any other `BY_VALUE`; (5) the first argument of `__placement_new` is checked at its own node, `T*` means a pointer whose contained type is the template type, the qualifiers not compared (`QualType ==` of legacy compares the type only), the error count of the placement counts the pointer; (6) neither builtin requests a runtime module (legacy requests MEMORY_RT only through the `heap` variable and the generated destructors) and neither checks the target of the result. A struct without an instance (5d) is left incomplete. Corpus: `builtins/error-new` and `error-placement-new` join the ratchet; the `irgenerator/builtins/success-*new*` cases wait for phase 6. Found on the way, reproduced and not fixed: a struct that is trivially constructible passes any arguments that no constructor takes (`__new<Empty>(5)` stores the `int` into the struct, the other arguments are not evaluated by the IR), and `__new<S>(move(s))` is a plain copy if no constructor matches, because `isCopyCtorCall` looks at the type only **Decisions of 5c.3a:** (1) the tracker owns the state: `LocalInfo.lifecycle` is gone, the update and read sites (declaration, parameter, `++`/`--` and compound assignment targets, assignment through a reference, the struct assignment's overwrite test, the return without value) go through `FnCheckContext.lifetime`; (2) the states and the transitions are the ones of legacy (DECLARED, INITIALIZED, MOVED), flow-insensitive: no join at `if`, loops or `switch`; (3) MOVED is set only for the assignment of a heap pointer to a heap pointer whose value is a local (OR:670-678, 745-753), through `moveHeapPointer` in `AssignRules.getAssignResultType` and the field path; the field-entry value of a move is left to 5c.3d; (4) the only diagnostic that depends on the state stays `RETURN_WITHOUT_VALUE_RESULT`; (5) `SirBody.resultInitialized` records whether `result` was INITIALIZED at the end of the check, which the code generation needs to allocate it (legacy IR: `return x` never initializes it, `result++` does, and a `result` that is moved from, a heap pointer assigned to a heap pointer, is not). Legacy quirks kept for now: `heap string` and `heap function` are never MOVED, `returnedLocal` is set even for an unresolved assignment, and `deleteAnonymous` is a silent no-op for a different scope **Decisions of 5c.3b:** (1) `LifetimeTracker` tracks the anonymous entries as `TempInfo` (`sema/model/temps`: node, suffix, type, scope, producer, taken) by `TempId`, `TypedExpr.temp` replaces `hasAnonymousEntry`, and `SirBody.temps` hands the table on to 5c.3c and 5i; (2) the scopes of a body are numbered in the order they are opened (`FnCheckContext.getScopeId`), a temporary lives in the scope that is current when it is made, and `checkConditionExpr` opens an `EXPR_BODY` scope (legacy `visitInExprScope`: the conditions of `if`, `while`, `do-while` and `for`, the `for` step, the `||` and `&&` operands after the first, the branches of a ternary), so a condition's temporaries do not live in the statement's scope; (3) the entries are made by a call that returns a struct that is not trivially destructible, a constructor call, a struct instantiation and the copy of an argument of an external function (suffix `argCopySuffix()`), which are the sites of legacy that the checker reaches. The operators on structs, the ternary on structs and the foreach iterator bail out before they would make one (5b, 5e), so the sites of the operator overload results (OR:1433-1437), the ternary result (TC:4077-4082) and the foreach iterator (TC:3222-3226) are still open; (4) a take-over is `takeOverTemp(temp, scope)`: the struct assignment that steals a temporary (OR:873), the declaration (not for a reference), the return (also for a reference and a failed assignment), the field of an instantiation and a by-value argument that the callee owns (in the scope of the entry, like legacy); the quirk that a take-over in another scope does nothing is kept; (5) there is no `returnedLocal` field: the code generation reads the skipped destructor of a returned local off `ReturnMode::DIRECT` with a local as the value (decision of 5c.2c), and the failed assignment that legacy still records makes the body incomplete here; (6) every insert makes a new temporary. Legacy returns the entry of the same node and suffix if one exists, because it checks a body more than once. That is the cause of the foreach quirk below, to be decided with 5e. Found on the way, read in legacy and not reproduced: the foreach iterator reuses the entry of the iterable if both are made by the same node (TC:3222-3226), so the destructor of the iterator is not registered; the dtor visibility of a temporary in an expression scope is not checked (`doExprScopeCleanup` skips `ensureImplicitCallVisibility`) **Decisions of 5c.3c:** (1) the checker records a plan per scope, as the user decided: at each scope end `CleanupPlanner` (`sema/check/scope-cleanup`) computes the ordered destructor and free lists and stores a `ScopeCleanup` (`sema/model/temps`: scope id, SIR node as an opaque index, `CleanupEntry` list of locals or temporaries with their destructor instance, and the locals to free) in `SirBody.cleanups`. Only a scope with something to clean up gets an entry. 5i maps the scope ids to exits and builds the DROP and FREE nodes and the lifetime markers, and makes no decision any more; (2) the sites: the end of a statement list (`checkStmtLst`), the head of a `for` loop (before `leaveScope`, so after the body), the expression scope of a condition (`checkConditionExpr`) and the branches of a ternary (unless the result is a reference: they leak then, legacy's `doTernaryBranchCleanup`); (3) the locals of the innermost scope are cleaned up in the reverse order of their declaration (stable sort by the start of the declaration and then the node id, the temporaries sorted with them), without `this`, the implicit `result` and the parameters that are not owned by value (they now carry their DECL_STMT of the parameter list as declaration node, like legacy); (4) a heap pointer, string or function is freed if it is in an owning state (DECLARED or INITIALIZED), a struct is destructed only if it is INITIALIZED, and the destructor of a statement scope goes through `implicitDtor`, which reports the hard `INSUFFICIENT_VISIBILITY` error at the declaration at the moment of legacy, while an expression scope uses `lookupDtor` and reports nothing (legacy quirk kept); (5) left to later: the memory and string runtime exemption and the runtime module request (5g, marked `// 5g`), the cleanup of the foreach head (5g), the dtor scope fields (5c.3d); the visibility error is not unit tested because `BuiltinRun` has a single module, so it waits for a multi-module test. Gaps to note for 5i: the `FALLTHROUGH` node has no `cleanups` list in `sir.def`; legacy emits the destructors before the frees and does not sort the lifetime markers. To verify with the differential harness once 5c.4 consumes the plans: the order of temporaries with the same span start (chained calls, argument lists) against legacy's `codeLoc` and node id order; `getTrackedTemps` scans all temporaries per scope end, which is quadratic in a large body (an index per scope if it shows up in profiles). `ScopeCleanup.node` stays an opaque index because `sema/model` may not import `sema/sir`. Legacy quirks kept for now: the name order breaks ties of equal keys, `isAfter` ignores the file (suspected bug, to be reproduced and then fixed as a deviation), the scope cleanup of a revisited scope does not clear its resources **Decisions of 5c.3d:** (1) the state of a field lives in `AnalysisTables.fieldStates`, keyed like the `usedFields` marks (type that declares the field and the position among its members, the implicit interface fields first; absent means DECLARED). Legacy keeps it in the field entry of the struct manifestation, so it outlives the body that changed it and every body sees what the bodies before it left. The bodies are checked in source order, like legacy, and `StructChecker.checkStructDef` resets the members of the struct (`resetFieldStates`, legacy `resetFieldSymbolsToDeclared`). `LifetimeTracker` gets the analysis tables through `bindFields` and offers the field variants of its queries; `moveHeapPointer` takes a `PlaceEntry`; (2) `PlaceEntry` (`sema/model/place-entry`: local or field) is `TypedExpr.entry`, legacy's `ExprResult.entry`: the identifier gives the local, the member access the field (struct and union), and the subscript and the dereference pass the entry of the operand on. `TypedExpr.local` keeps its meaning. Globals, calls and ternaries have no entry, so `decideTargetDtor` still leaves the body incomplete if the assignment could call a destructor on them; (3) the preamble of a constructor that the source declares (`StructChecker.checkCtorPreamble`, also copy and move constructors) initializes the fields except references and structs that no callee builds and that are not trivially constructible. The preambles of the implicit members and the default values are not reproduced: legacy resets their effect at the end of the struct check; (4) the assignment: `isFieldDecl` is a field entry that is not INITIALIZED (not the `isDecl` of a declaration), `isFieldInit` a direct field of `this` in a constructor, and both together are the `isDecl` that `getAssignResultType` gets (no const check, a reference is bound). Every assignment, `++` and `--` initializes the entry of its operand, also one that is reached through an index or a dereference; (5) `decideTargetDtor` is the legacy condition: the entry holds a value, or the field is not initialized, always constructed and no field init of `this`; a taken-over temporary also needs the target to be always constructed. `TypedExpr.alwaysConstructed` is built bottom-up like the AST walk of legacy (every atomic expression of legacy, that is a name, a global, a literal, a call, an instantiation or a parenthesis, that is not `result` and whose type is a reference or a struct, or that is `this`; a field of an always constructed value that is a reference or a struct with a constructor without arguments; a subscript, a dereference and every other expression are not). The entry goes on through the same expressions as in legacy: member access (replaced), subscript, dereference, the prefix operators but `~`, the postfix `++` and `--` and a cast that keeps the type or the container; (6) the scope end of the body of a destructor that the source declares (`FnCheckContext.isDtorBody`) cleans up the fields too: a struct field is destructed whatever its state, a heap field is freed unless it is MOVED, fields of a function or procedure type are left out. `CleanupEntry.place` and `ScopeCleanup.frees` are `PlaceEntry` now. Legacy quirks kept (suspected bugs, to reproduce and then fix as deviations): the state is per struct and body order, so a second constructor sees a reference field of the first as initialized and reports the const bind as an assignment to an immutable variable (`testStateOutlivesTheBody`), `this.p = other.p` marks the field MOVED for all instances, the state of union fields is never reset, a delegating constructor still marks the preamble, the type checker and the IR generator decide `isInCtorBody` differently for lambdas. Left to later: the soft error `LAMBDA_CAPTURE_ESCAPE` of the assignment to a field (5f), the default-field state of unions, `isInCtorBody` for lambdas (5f), a field struct without an instance counts as not constructible (5d), and the entry of a ternary (legacy returns an anonymous entry for it, the port none) **Exit gate of 5c** (a scan of the checker against the corpus, no new construct): the checker ran over all 1,055 cases of the test corpus, the docs examples and the compiler sources, and every error output, every crash and every case that reports an error where legacy accepts the program was traced to its cause. Fixed: (1) the visibility of a field is decided by the type of the field with the `public` of its declaration, as legacy copies it into the qualifiers of a type that names a struct, union or interface (`MemberChecker.isFieldPublic`; a pointer to a public struct, union or interface is accessible, also to a manifestation of a generic struct, which the preset instance of its declaration answers for; an enum field and a field of an alias of a non-aggregate type is not; new cases `imports/error-public-struct-pointer-field-visibility` and `imports/error-public-generic-struct-pointer-field-visibility`; for a manifestation of a generic union or interface the visibility is left to 5d); (2) a struct that holds a field of a generic struct has no decided default constructor before 5d, so the declaration of a variable of it is deferred to 5d instead of reporting `No matching ctor found` (`CallChecker.hasGenericField`). Legacy reports that error for `Holder { Box<int> b }` when `Box` has no default constructor, so 5d has to decide it again once the field is instantiated (the deferral also fires when the default constructor is required for another field, and runs before the checks of the argument conversions); (3) the conversion to an interface (assignment, declaration, field initialization) and the cast of a struct without an instance (a generic manifestation) assert in legacy, which has instantiated the struct by then. They leave it to 5d (`IRelationsEnv.hasStructInstance`, `needsMissingStructInstance`; the guard runs before the rejection of a temporary bound to a non-const reference, of a returned temporary and of an unsafe cast) instead of failing the assertion, which crashed the check of the compiler sources. The ratchet gets 4 cases (349): the new case above, and `common_errorEmptySourceFile` and `structs_errorPrivateImportedDtor`, which passed already and were merely missing from it. The compiler sources and the docs examples no longer crash in the checker; every remaining difference of the scan has one of the owners below, or is a gap of the guards (3) and (2) that 5d closes. **What still differs, by owner:** 5b: the struct assignment in a compilation that declares `operator=` and the operators on structs (`StructAssign.perform`, `BinaryChecker.hasStructOperand`: `operators/error-lvalue-to-move-assign-only`, `error-temporary-to-non-const-ref-assign-op`, `references/error-return-ref-to-local`); 5d: generic structs and functions (all `generics_*`, `Vector<T>` fields, calls with template types, `structs/error-declaration-after-usage`, optional-parameter arities of `Vector.ctor`); 5e: interface default methods, interface checks, switch, foreach; 5f: lambdas, function pointers, functions as values; 5g: the std runtime modules (`String`, `Result`, `Error`, the operators of `string`), the builtins with struct arguments, `freestanding/error-allocator-missing`; 5h: the dangling return checks (`references/error-return-ref-to-moved-local`, `error-return-ref-to-local`) and the missing error `Unexpected dyn type` of a declaration without value (`variables/error-uninitialized-dyn-var`, of 5a, found on the way); module order: a cycle of mutually importing files reports the infinite size of the struct at the other file (`imports/error-circular-infinite-size`: not traced yet: the order of the preparation of the two files in a cycle differs from legacy, whose check finds the cycle at the file that comes first); 5a: legacy aborts with a hard error when the compile-time value of a condition with a division by zero is asked (`while 1 / 0 == 0`), the port reports the soft error of the check (`operators/error-compile-time-div-by-zero`, `error-compile-time-rem-by-zero`). |
| 5d        | **Split in six PRs (10.2).** generics: `sema/instantiate` with the round-based worklist, generic inference and constraints, optional-parameter arities. Add `--dump-instances` to both compilers, and the corpus diff of instance order is zero. **5d.1** `--dump-instances`: the legacy flag (`visualizer/instance-dumper`, a read-only visitor behind the middle end of the main file, ref `instances.out`, `irgenerator/instances/*`), done, and the same flag in spice-next (`sema/dump/instance-dump`, runs behind the front end with the other white-box dumps, done). The spice-next dump cannot run the `instances.out` test cases before the pipeline exists, so the harness compares the two compilers instead: the stage `whitebox-instances` of `tools/diff_compilers.py` (non-gating until 5d is done; at the start of 5d, 143 of the 279 `IRGeneratorTests` cases have the same dump, the others wait for the instantiation and the `used` marks of 5d.2 to 5d.3). The dump lists per module, in the order of the back end (dependencies first), the definitions that the IR generator emits in its order: functions, procedures and methods in the order of their manifestations, structs by manifestation index followed by the implicit members that the IR generator adds, interfaces and unions, and the line `function main` of the main file at the place of its definition (unless the options ask for no entry function); implicit members that nobody uses, and instances that are not fully substantiated, or private and unused, are left out, and so are the modules of the standard library (their instances would change the references with every change of the library). **5d.2** instantiation of structs, interfaces and unions (`Name<args>` in types, memoization, substitution of the fields, creation order and the count errors; removes the deferrals below), done (the ambiguity errors `STRUCT_AMBIGUITY`, `INTERFACE_AMBIGUITY` and `UNION_AMBIGUITY` are not ported: legacy stops at the first matching manifestation and a second declaration of the name is a `DUPLICATE_SYMBOL`, see the deviations log): `sema/instantiate/aggregate-instantiator` (`matchStruct`, `matchInterface`, `matchUnion`, `getStruct`, `getUnion` in the order of legacy: substitute the fields innermost first, insert, then the struct-based fields, then the interfaces) and `sema/instantiate/template-match`. The type resolver reaches it through the seam `IAggregateInstantiator` (`sema/resolve/aggregate-hooks`), as `resolve` cannot import `instantiate`; `check/init-checker` calls it directly for `Name<int>{...}`. A manifestation that is found again under another spelling gets an alias entry in the `InstanceTable`. A manifestation of an interface gets function instances of its own with substituted signatures. A request that fails the conditions of its parameters makes no instance, like legacy, and so does a request with a generic part (`Box<T>` inside a generic body), which legacy matches against the preset but never uses (deviations log). The hard error `Could not find struct '<sig>'` of a nested type that cannot be made is recorded like `throwSemanticError`: the type stays, the stage goes on, the compilation ends at the next checkpoint. A self-referencing struct is skipped by the customTypeId of the manifestation on the way. On the 279 `IRGeneratorTests`, the `whitebox-instances` stage differs in 107 cases (133 on main); the rest waits for 5d.3 (methods), 5d.5 (the creation order across modules) and 5d.6 (implicit constructors and destructors). Kept for later packages, with updated comments: `NO_INSTANCE` (now only a type without instance), `needsMissingStructInstance*`, `MemberChecker.isFieldPublic`, and `CallChecker.hasGenericField` (until 5d.6 builds the implicit members of manifestations); the decision about `No matching ctor found` of a struct with a generic field of the 5c hand-over stays open until 5d.6; the constructor call `Name<int>(...)` of `CallChecker.checkCtorCall` needs the method lookup (5d.3). **5d.3** instantiation of functions and methods (inference through `TypeRelations`, hints, arities, the caches, tie-break, generic methods of manifestations), split in five PRs after the reading of legacy (`FunctionManager.matchFunction`, `matchManifestation`, `insertSubstantiation`): **5d.3a** the generic matching in `sema/overload`, done: `OverloadRequest` has `templateHints` and `matchGenerics` (both in the cache key; without the flag the generic candidates are skipped as before and the answer says `skippedGeneric`, so the call checker is unchanged), `matchThisType` and `matchArgTypes` take the type mapping (the old signatures wrap them), and a generic preset (an instance with a generic template slot) is matched in the order of legacy: the hints seed the mapping (surplus hints dropped, not checked against the conditions), then `this` and the arguments extend it (substituting each parameter before the binding check, vararg extras and lambda captures become parameters of the instance), then the unresolved-generics check (`mapping.size < number of generic slots`) and the substituted return type. The match carries `isGeneric`, `concrete`, `thisType`, `paramTypes` and `returnType` of the instance that the call needs, and the tie-break scores the substituted parameters. `IRelationsEnv` has `setCandidateParams`. The tie-break treats a generic match like a vararg or capture match: an ordinary function of the same score wins (the secondary rule of legacy, which `breakOverloadTie` ports for the instances that need a substantiation; what 5d.3c adds is the erase of the dead generic instances). A call on a manifestation of a generic interface is matched through the preset and mapped back to the signature of the manifestation by 5d.3b, where legacy matches in the scope of the manifestation. **5d.3b** the creation of the instance, done: the matcher calls the hooks `IGenericHooks` (`sema/overload/generic-hooks`, an interface of its own, as the matcher must not import `sema/instantiate`; the plan said `IAggregateInstantiator`, which only knows `instantiate`) at the places where legacy makes the structs and the instance: `substitute` for the type of `this`, each parameter (after its unification, before the binding check) and the return type, which is `substantiateTypeWithTypeMapping` with the struct manifestations of the substituted types, the hard error `Could not find struct` included (the candidate still matches, and a candidate that fails behind it leaves the structs it made, like legacy), `materialize` for each matching candidate before the next one (the order of the instances is the order of the candidates), `release` for the winner of the tie-break (`isNewlyInserted` is cleared). `sema/instantiate/function-instantiator` implements them: a function that needs nothing of its own is marked used, a generic preset or a call with extra arguments or lambda captures gets an instance, found by its declaration and signature or inserted as a copy of the preset with the concrete template types, `thisType`, parameters and return type of the call, flagged `isSubstantiation` (legacy `genericPreset`), used and newly inserted. `OverloadMatch.instance` is the instance of the call, `preset` the candidate, `OverloadRequest.span` the call for the errors (not part of the cache key; the answers stay cached over the instances that the hooks make). The matcher without hooks is unchanged, so the call checker is too. A call on a manifestation of a generic interface finds the signature that 5d.2 made. **5d.3c** the erase of the dead generic instances, done: `breakOverloadTie` gives back the matches that the secondary rule removes (a generic or forced match against an ordinary function; a match that the penalty removes is not given back, like legacy), the matcher passes them to the new hook `IGenericHooks.erase`, and `FunctionInstantiator` takes an instance that is still flagged `isNewlyInserted` (and `isSubstantiation`) out of the list of its declaration (`InstanceTable.removeFromList`; the instance stays in its table, so ids stay valid). An instance of an earlier call that won stays, as the winner is released; one that lost on the penalty stays flagged, like legacy. 5d.3d and 5h read the number of instances of a declaration from this list (legacy: `REFERENCED_OVERLOADED_FCT` and the unused-function warning read `getFctManifestations`). Deviation: the erased instance is not found by a later request either (deviations log). **5d.3d** the wiring in the call checker, done: `BodyChecker.checkBody` makes a `FunctionInstantiator` on the `AggregateInstantiator` of the body (the errors go to the file of the body) and hands it to the shared matcher until the body is checked, then takes it back (`setHooks` voids the cache each time). Every request of the call checker (functions, methods, constructors, `__new`, the default constructor) asks for generics (`matchGenerics`) and carries the call as `span`; the explicit template types of a function or method call are its hints (a non-generic candidate drops them, like legacy), and the `skippedGeneric` deferrals of the call checker are gone (the flag stays a matcher feature without hooks). `Name<int>(...)` makes the manifestation with `AggregateInstantiator.matchStruct` and matches the constructor on it (`UNKNOWN_DATATYPE` for a count that does not fit, also without template types for a generic struct), an alias of a generic struct brings its template types. The matcher skips the implicit members of a generic preset (their `this` has generic parts, and legacy has them in the preset scope only). **What waits for 5d.6:** the implicit members of a manifestation. The triviality queries answer for the preset with its generic fields, so they cannot decide it (`Box<Foo>` needs a default constructor when `Foo` has one, `Box<T>` does not). An argument by value, a result or a temporary of a manifestation therefore leaves the body incomplete too, unless all its concrete fields are plain values (`CallChecker.isDecided`: no struct, pointer, reference, heap or generic part), where the preset answers right. A manifestation written in a signature has no instance yet, so an argument of it bails in `checkArgs` (5d.4). A constructor call, `__new` or declaration on a manifestation that no declared constructor matches leaves the body incomplete when an implicit one could answer it (no arguments, or one argument of the struct, which is the copy constructor), also a declaration without a value; any other arguments are reported. So are a method that is not found on a manifestation that implements an interface (it may be an inherited default method) and an explicit `ctor` or `dtor` call that is not found. **5d.3e** the bodies of the instances, done: `BodyChecker.checkModule` checks the instances that the calls made, in passes like the re-visits of legacy (`checkPass`: the definitions in the order of the declarations, the instances of a declaration in the order of its list, with the count taken before the pass, so an instance that a body adds to its own declaration is for the next pass; passes follow until one checks nothing, and stop after a hard error; the structs and the main function are checked in the first pass only). A generic function or a method of a generic struct is checked per instance that is a substitution with concrete template types, never the preset (legacy `isFullySubstantiated`); the methods of a generic struct are no longer skipped, the default methods of interfaces still are (5e). The generic type names of the body stand for the template types through a `TemplateBinding` (`sema/resolve/template-binding`) that the body checker gives the `TypeResolver`: the names are the generic slots of the preset of the arity, the concrete types the ones of the instance. This replaces the `typeMapping` that legacy mounts in the type checker, and the substitution that `FnCheckContext` was to hold (decision of 5d.3e: the resolver is the only place that sees a generic name). `T()` takes the struct that `T` stands for (`TypeResolver.substituteStructName`, name only, like legacy), the struct instantiation `T{}` stays a bail. The preamble of a constructor of a manifestation is checked on its own instance (`StructChecker.checkCtorPreamble` takes the type), and bails with the other undecided manifestations (`sema/check/manifestation`: `isManifestation` and `isDecided`, moved out of the call checker). **Not here:** the instances in other modules that the calls of a module make (they wait for the sweep of 5d.5: legacy checks them when their file runs, behind the dependants gate), and the methods of a manifestation in `StructInstance.methods` (5d.6). **5d.4** constraints and the diagnostics of generics, done. After the reading of legacy, nearly all of it was there: the one place that checks the type conditions (`checkTypeConditionOf`, reached from the unknown-generic branch of the matcher), the hints that are not checked against the conditions, the surplus hints that are dropped, the count error, `EXPECTED_NON_GENERIC_TYPE`, `GENERIC_TYPE_NOT_IN_TEMPLATE`, the alias errors and the two warnings of the conditions came with 5a to 5d.3 (a failed condition has no diagnostic of its own in legacy: the candidate does not match). New in 5d.4 (recorded as deviations): **A struct that fails its conditions** (`Box<string>` for `type T int|double;`) gets no instance, as before; legacy keeps the type and asserts where the instance is needed. `sema/check/manifestation` has `isUnmadeManifestation` and `reportUnmadeManifestation`, which report the soft error `UNKNOWN_DATATYPE` (the text of the constructor call in legacy) at the declaration of a variable without a value (`CallChecker.checkDefaultCtor`), a parameter by value (`BodyChecker.declareParams`, which then declares it unresolved), the access to a field (`MemberChecker.checkStructField`, the member path of `CallChecker`), a method call and `__new` (`CallChecker.checkNewCtor`); a pointer or reference and the declaration of a field of a struct are accepted like in legacy. The report asks the instantiation first, so a manifestation that fits but was not made yet is made and nothing is reported. Three `next-only` cases (`generics/error-failing-type-condition-struct-decl`, `-param`, `-field-access`) are in the ratchet. A method that is declared after a manifestation was made is found (unit test; no change was needed, as the methods are looked up through the declaration), and the second manifestation of a generic interface has its own signatures (5d.2). **Also:** an omitted optional parameter with a generic type inside another one (`Box<T>*`) gets the substituted type through `AggregateInstantiator.substituteNested`, which makes the manifestation, where 5d.3e left the body incomplete. The substitution is silent there (`AggregateInstantiator.silent`): a manifestation that cannot be made stays as it is, like in legacy, which visits the parameter list again without the substitution of the instantiation. **Not here, left to later packages:** `Generic functions cannot be referenced` and `Overloaded functions / functions with optional params cannot be referenced` (`REFERENCED_OVERLOADED_FCT`) and the error of a function pointer field that is called with template types (`INVALID_TEMPLATE_TYPES`) belong to the checks of the references to functions and the function pointers (5f); the use of a struct that holds an unmade manifestation by value (`Holder` with a field `Box<string>`) is decided by the implicit members (5d.6). The note of 5d.3d that an argument of a manifestation in a signature bails in `checkArgs` is outdated: the preparation makes the manifestations of the signatures, and only a type without an instance (the failed conditions) bails there. **5d.5** the round-based worklist, split in two. **5d.5a** the rounds of the post stage, done: `sema/check/module-rounds` (`ModuleRounds`) ports `runTypeCheckerPost` and the global sweep of `runMiddleEnd`. The root module is visited first, then the modules that it imports in the order of their names, then the module again as long as it is asked for another visit; a module waits until every module that imports it had its first visit, except the ones in its import cycle (the dependants gate); a sweep over all modules in the order of their creation visits the ones that were asked after they were done. The request for another visit (`AnalysisTables.requestRevisit`, `reVisitRequested` of legacy, without its initial true) is made by the winner of a match whose body is not checked yet (`FunctionInstantiator.release`, `requestRevisitIfRequired` of legacy) for the module of its declaration, so the instances that a call creates for a declaration of another module are checked, which `PipelineHooks.runMiddleEnd` did not do before (the bodies were checked once per module, dependencies first). `BodyChecker.visitModule` is one pass of a visit, the pipeline drives it through `BodyVisitor`. Two `TypeCheckerTests.imports_errorInstanceBody*` cases (an error in the body of an instance of a generic function of another module, also through a third module) are in the ratchet, and `IRGeneratorTests.imports_sucessStructBackwardsDependency` and `instances_successModules` have the same instance dump as legacy now. **Not in 5d.5a:** the runtime module requests (5d.5b: the loader loads a module in the middle of the check, with its first runs, the edge and the dependants entry for the gate), the flush of the soft errors when a module completes, which cuts the output off at the first completed module in legacy (it needs a flush behind the sink), the struct-level revisit and the implicit members of manifestations (5d.6), the requests for a visit at the other places where legacy makes them (the callees of operators, the destructor lookup of a field, the creation of implicit members: here they bypass the hooked matcher, to be revisited with 5b and 5d.6), and the bodies of std modules, which stay unchecked. **5d.5b** the runtime module requests, done. The request hooks of the checkers (`ITypeRuntimeHooks`: the names of `String`, `Result` and `Error` and of the functions of the memory, result, error trace and stack trace runtimes, the vtable of a struct, `len` of a string) were there and called nothing in the pipeline. `driver/pipeline/runtime-requests` (`RuntimeRequests`) implements them on top of the `RuntimeModuleManager`: the module is loaded in the middle of the check (the front end of the loader, the merge of the names), its declarations are prepared at once, dependencies first (`PipelineHooks.prepareRecursive`, the first type checker run that legacy does in `createSourceFile`), the edge and the dependants entry are added, so the gate of the rounds holds the runtime module until its requesters started, and a runtime module does not request itself. The modules that a request adds are visited by the rounds (`ModuleRounds` follows the size of the graph). The preparer, the body checkers and `PipelineHooks` get the hooks, a main module of a freestanding build requests `libc_rt` before its declarations are prepared, and the candidates of the calls are built again for a module that is loaded behind the start of the bodies. `ModuleLoader.syntax` is a `ModuleSyntaxTable` now (a map by module index) so that the AST store that a body checker holds stays where it is when a runtime module is loaded during the check. Two cases (`typechecker/imports/error-runtime-module-string-type`, `-string-two-modules`) are in the ratchet, plus five unit tests of the requests. **Not in 5d.5b:** the request sites of constructs that the checkers do not check yet (the stack trace runtime of an assert, a union read and `panic`, the string runtime of a string comparison, the memory runtime of the implicit destructor and `implicitlyCallDeallocate`: 5c, 5d.6 and 5g), the soft-error flush at module completion, and the failure of `Vector<unsigned int>` (`Could not find struct 'Pair<unsigned long,unsigned int&>'`, a struct with a reference as template type, which already fails without runtime modules), which keeps the std containers out of the instance dumps. **5d.6** the default members and the vtable of manifestations (the queue of the structs that wait for their field structs, `inheritDefaultMethod`, the check of the interface methods). Handed over from the 5c exit gate: remove the deferrals that wait for the instances (`CallChecker.hasGenericField`, `needsMissingStructInstance`, the `NO_INSTANCE` results of the field lookups, `MemberChecker.isFieldPublic` for a generic union or interface) and decide the `No matching ctor found` of a struct with a generic field. **5d.6a** (done) the decisions about the implicit members of the manifestations of structs: `IManifestationHooks` (`sema/model`, the interface, as `instantiate` cannot import `members`; `SemaContext.manifestations` holds the pointer) is told by `AggregateInstantiator` when a manifestation is made, `DefaultMembers.afterStructManifested` decides it at once if its module is swept (without a move constructor, like the hook of legacy), otherwise the sweep at the end of the first run of the module decides it (with the move constructor). A struct waits in a queue until the structs of its fields are decided (`structFullyManifested`). The decision order is the one of legacy (set decided, constructor, copy constructor, move constructor, destructor). `MemberQueries.getMethods` (the methods of the preset and the implicit members of the manifestation) is the base of the scans of the queries, so the triviality answers for the concrete fields. `lookupMethod` no longer skips the methods of a generic struct, only those with template parameters of their own, and the candidate index is built again when the implicit members of the manifestation are added (`ICandidateSource.ensureFresh`, `CallServices.locations`). The deferrals of the checkers for the undecided manifestations are removed (`call-checker`, `body-checker`, the builtin `__new`). Also here: the fix of the 5d.5b table references (`aggregate-prepare`, `function-prepare` copy the declarations before a runtime module can be loaded). **Not in 5d.6b** (done) the callees of the implicit members of the manifestations: `lookupMethod` takes the hooks of the instantiator (`IGenericHooks`) and makes the instance of the method of a manifestation behind the match of each candidate, in the order of the candidates, like `matchFunction` does (the instance counts as used if the candidate was marked). A manifestation that is made after its preset was decided has the implicit members of the preset (legacy copies the scope of the preset): `NominalInstanceState.inheritsPresetMembers` makes the decisions add them without looking the callees up, a manifestation that is made before decides on its own. `StructChecker` checks the manifestations of a generic struct in every pass of the module (`checkManifestations`, with `NominalInstanceState.alreadyTypeChecked`: legacy runs the check for every fully substantiated manifestation in every visit, the port once per manifestation, so the revisit of the default values and the reset of the field states are not repeated; see the deviations log): the fallback decision, then the preambles of the constructor, copy constructor, move constructor and destructor, which make the callee instances and mark them used. The copy constructor that a manifestation inherited from its preset (`NominalInstanceState.inheritedCopyCtor`) takes the struct of the preset in its parameter, so legacy's strict lookup does not find it and its preamble is not checked; one that the manifestation decided on its own is checked. Not in 5d.6b: the memory runtime request of the destructor preamble, and the removal of the `NO_INSTANCE` bail-outs of the field accesses and the assignments (they stay reachable for a manifestation that was not made, and legacy asserts there); **5d.6c** the interfaces and the vtable (with 5e), with `inheritDefaultMethods`, the last step of `decideDefaultMembers`. |
| 5e        | **Split proposal (10.2).** **5e.1** switch statements with enum case constants, done: `StmtChecker.checkSwitchStmt` (the expression must be of int, short, long, byte, char or bool; the branches in `CASE_BODY` scopes, the default branch in a `DEFAULT_BODY` scope; the constants are compared with the type of the expression after the bodies, the first mismatch ends the check), `ExprChecker.checkCaseConstant` (literal, local, global or enum item) and `coversAllEnumItems` (a pure registry lookup, consumed by `switchReturns`). Not in 5e.1: the `used` marks of the case constants and the enum type registration (5h), the code generation of the switch (5i). **5e.2** enums, done: nothing was left to port after 4.x (the declaration, the duplicate checks, `prepareEnumDef` with the item values), 5c.2b (`Enum::ITEM`, `checkEnumItem`) and 5e.1 (case constants), the legacy reading found one path: an item of an enum that is not prepared yet is the soft error `USED_BEFORE_DECLARED` (`Symbol 'ITEM' was used before declared.`), not an unsupported body. It can only be reached from a default value that is no constant, so the case `typechecker/enums/error-item-before-enum` waits for the check of non-constant default values (known gap 2 of 4.4b, with `InitChecker`) and is not in the ratchet. The `used` marks of items and the unused enum item warning are 5h, the constant of an item in the IR is 5i, the type registration of the enum (`TY_ENUM`) has no reader: an enum is `int` everywhere in legacy; **5e.3** unions, done: nothing was left to port after 4.x and 5c.2a. The reading of legacy found one item, `visitUnionDefCheck` (per manifestation: mount the type mapping, visit the default value again, mark the field as initialized), which is the counterpart of the default value revisit of structs (`visitStructDefCheck`, 1062-1070) and waits with it for the check of non-constant default values (known gap 2 of 4.4b, `InitChecker`). The error cases of the unions pass and are in the ratchet, the success cases need the code generation; the `STACK_TRACE_RT` request of the field access is 5g and the unused union warning 5h; **5e.4** interfaces, split in three after the reading of legacy: **5e.4a** the default methods, done: `BodyChecker` checks the bodies of the default methods of an interface (`this` is a pointer to the interface, which has no fields) behind `InterfaceMethodChecker` (`check/interface-checks`): `checkDefaultMethod` is the hard error `INVALID_DEFAULT_METHOD` (`The default method '<sig>' does not implement any method of the interface '<name>'`) if no signature of the interface has the name, the parameter types and the return type, and `checkParamNamesMatchSignature` is the soft error `PARAM_NAME_MISMATCH` for the first parameter whose name is neither the one of the signature nor that with a leading `_` (a signature without names matches all); the cases `error-default-method-without-signature` and `error-default-method-param-name-mismatch` pass. **5e.4b** the conformance loop of `visitStructDefCheck`, done: `InterfaceConformanceChecker` (`check/interface-conformance`, called by `StructChecker.checkInstance` before the preambles, once per instance) looks up every signature of every interface with the strict `lookupMethod`, falls back to `inheritDefaultMethod` and reports, per method and on the node of the struct, `INTERFACE_METHOD_NOT_IMPLEMENTED` with its four texts (missing, the method comes from another interface with a default implementation, the return type, the parameter types through `paramTypesMatchInterfaceMethod`); a method that passes gets the name check of 5e.4a, is virtual and gets the next slot of the one `vtableIndex` counter of the struct, and goes into `StructInstance.interfaceMethods` (one list per interface). `DefaultMethods` (`members/default-methods`) holds `lookupDefaultMethod`, `hasUserMethodWithName`, `inheritDefaultMethod` and `inheritDefaultMethods`, which `DefaultMembers.decide` calls last, like legacy. An inherited method is a declaration of its own (owner: the struct, no syntax node, no `isInterfaceDefaultMethod`) with an instance whose `defaultMethod` is the default method and whose `thisType` is the struct, like an implicit member; `lookupMethod` takes it as a method of the manifestation, not as one of the preset. Known gaps: a generic method (`p Sq.scale<T>(T factor)`) does not implement a signature, because `lookupMethod` skips methods with template parameters, where legacy `matchFunction` infers and instantiates them (it comes with the generic lookup of 5d.6c); the errors that the decide-time lookups raise while they make callee instances point at an empty span, like those of `lookupInField` (legacy: the node of the struct). It closes `error-default-method-field-access`, which needs the default method that the struct inherits, and `error-struct-interface-method-not-found1..3`, `-default-method-signature-mismatch`, `-default-method-multiple-interfaces`, `-interface-param-expects-interface`, `-param-name-mismatch`. **5e.4c** the call of a method through an interface, done: `CallChecker.checkInterfaceCall` (the receiver of kind interface, behind `autoDereference`) matches the signatures of the interface with the ordinary matcher (owner: the interface, `thisType`: the dereferenced interface, also for a generic one, where the generic path of the matcher finds the signature of the manifestation), reports not found, ambiguity and visibility like the struct path, and then `INTERFACE_RETURNED_BY_VALUE` (soft, on the call node; the result of the matched signature is an interface by value, a pointer or reference to one is fine, the visibility error wins) before the call is built; the cases `error-interface-returned-by-value` and `-ptr` pass, and so does `StdTests.iterators_genericInterfaceRef`. The virtual marking of the call is derived from the receiver type by the code generation (5i). It needed one fix of 5d: `DeclTable.findByCustomTypeId` takes the name besides the id, because a fixed type id (`IIterable` has 256) can be the id that the counter gave to another declaration (`Pair`), as it does in legacy, whose type registry keys the nominal types by name too; before, `Vector<int>` failed with `Could not find struct 'Pair<unsigned long,int&>'` as soon as `std/iterator/iterable` was imported. |
| 5f        | **Split proposal (10.2), after the reading of legacy (the legacy sections are in the `legacy:` comments of the code).** The IR parts (the fat function pointer, the thunk of a function, the captures struct, `visitLambda` of the generator) belong to 6e. **5f.1** a function or procedure as a value, done: `AtomicChecker.checkFunctionReference` (TC:4841-4855, 4870-4876): the name of a function or procedure in the registry is a `GlobalRef` of its declaration with the function type of its only instance (the return type or `dyn`, the parameter types, the qualifiers of the declaration); a decision of this document, the plan had no node for it, the code generation makes the function pointer from the declaration. The name registry picks one definition of an overloaded free function (the last one, like legacy), so a reference to an overload is not an error; several instances of the picked definition (the optional parameters make an instance per arity) are the soft error `REFERENCED_OVERLOADED_FCT` `Overloaded functions / functions with optional params cannot be referenced`, a generic one `Generic functions cannot be referenced`; the instance counts as used. The reference of an extern function is not ported yet (it has no instance). The assign rule of the function types (`=` ignores the capture flag) and the function types themselves existed since 5c.3 and 4.x, the cases `error-type-mismatch1..3` pass with it. Cases: `function-pointers/error-overloaded-fct`, `error-generic-param-types`, `error-type-mismatch1..3`. **5f.2** calls through a function pointer, done: `FnPtrCallChecker` (`fn-ptr-call.spice`, `visitFctPtrCall` TC:5468-5499) checks the arguments of a call against the parameter types of the function type (the count, then every argument with `unify` without generics, and the binding to a rvalue reference parameter; the first error ends the check, a mismatch is `REFERENCED_UNDEFINED_FUNCTION` at the argument) and builds the `FnPtrCall` with the `Arg` nodes (`buildArgNodes` of `call-args.spice`, shared with the call by name, like the discarded result check). `CallChecker` finds the callee in the three forms of legacy: a local or a parameter of a function type (`getCallKind`, now `FCT_PTR`), the value of an expression (`checkExprCall`, evaluated before the arguments, `OPERATOR_WRONG_DATA_TYPE` if it is no function or procedure), and a field that no method of the name shadows (`checkFctPtrFieldCall` from `reportMethodNotFound`, `visitFctPtrFieldCall`: the field of a composed struct too, `INSUFFICIENT_VISIBILITY` by the scope of the struct that declares it, `INVALID_TEMPLATE_TYPES`). A global variable of a function type is no pointer call: it is looked up as a function, like in legacy. Reproduced and recorded in the deviations log: a procedure pointer call has the type `bool` and no discarded result, and a temporary is accepted for a non-const lvalue reference parameter. Cases: `function-pointers/error-call-expr-arg-mismatch`, `error-call-non-callable-expr`, `error-fct-ptr-field-call-arg-mismatch`, `-private`, `-private-composed`, `-template-types`. `references/error-lvalue-to-rvalue-ref-fct-ptr` initializes its pointer with a lambda, so it waits for 5f.3. Not in 5f.2: the `used` mark of the local that is called (5h), a struct as result without an instance (5d) and a discarded `Result` (5g), which leave the body incomplete. **5f.3** the lambda core without captures, done: `LambdaChecker` (`lambda-checker.spice`: `visitLambdaFunc` TC:5807-5858, `-Proc` 5860-5893, `-Expr` 5895-5933, the parameter list of `visitParamLst` 2352-2388 with `visitLambdaParams` 5943-5955: the dyn return type `UNEXPECTED_DYN_TYPE`, the `result` variable, the parameters as declarations, a dyn parameter, the order of optional parameters, `LAMBDA_WITH_OPTIONAL_PARAMS` once per optional parameter at the lambda, the missing return of a lambda function, which ends the check without a type). **Decisions of this document:** (1) a lambda is a body of its own: `LambdaFactory` (`lambda-factory.spice`, behind the seam `ILambdaBodies` of `lambda-bodies.spice`, which the `ExprChecker` asks) builds a `FnCheckContext` with the new field `parent`, an `ExprChecker` and a `StmtChecker` per lambda, shares the services of the body around it (resolver with its template binding, printer, relations, matcher) and puts the finished `SirBody` into the `SirBodyTable`; the lambda of a lambda goes through the same factory. (2) The node `LAMBDA` refers to the body with `body: SirBodyId` instead of the `fnInstance: FunctionInstanceId` of appendix B: a lambda has no declaration, and an instance without one in the instance table would meet every reader of that table (the matcher looks at all instances, the instance dump and the table of the arities read the declaration). The signature of the lambda is the type of the node (`FUNCTION` or `PROCEDURE` with the capture flag false until 5f.4). The generator knows `SirBodyId` since this change. (3) The scope queries of the context go on in the parent: `getLoopNestingDepth`, `isInCaseBranch` and `doesAllowUnsafeOperations` cross the lambda boundary like the scopes of legacy, so a `break`, `continue` or `fallthrough` in a lambda inside a loop or case and unsafe operations in a lambda inside an unsafe block are accepted (reproduced, deviations log); `result`, `this` and the constructor and destructor flags stop at the lambda, as they do there (a lambda does not see the `result` of the function around it). The lambda sees the owner type of the method around it, so a field that is named without `this.` gets the error of a method. (4) The flags `errored` and `hardErrored` of a lambda body are passed to the body around it (the compilation fails, a hard error stops it behind the module); `unsupported` is not, the body of the lambda has it in its `hasErrors`. (5) A lambda expression has no `result` variable, no check for a missing return and no cleanup of its scope; its root is a block with one `Return` of the expression, whose type is the return type (`dyn` is `UNEXPECTED_DYN_TYPE`). **Not in 5f.3:** the use of a variable of a body around the lambda (the captures, 5f.4): `FnCheckContext.isOuterLocal` (replaced by `captureOuter` in 5f.4) finds the name in the parent chain (never the name `result`, which the search of legacy skips at a lambda) and leaves the body of the lambda incomplete (`markUnsupported`, which is not passed to the body around it, so its checks like the missing return still run) in `checkIdentifier` and `getCallKind` instead of reporting a name that is not found; legacy captures no local of a function or procedure type, but finds it through the scopes, so 5f.4 decides how the lambda body refers to it; a struct as value of a lambda expression (the ownership of the temporary and the return mode, 5i and 6e); the dangling reference check of the value of a lambda expression (`checkReturnValueOutlivesFunction`, 5h), the warning for a parameter that is passed by value and not trivially copyable (5h), the `used` mark of `result` (5h). Cases: `lambdas/error-dyn-return-type`, `error-function-no-return-value`, `error-function-wrong-return-type`, `error-not-all-paths-return`, `error-optional-params`, `error-procedure-return-value` and `references/error-lvalue-to-rvalue-ref-fct-ptr`. **5f.4** the captures, done: `FnCheckContext.captures` (`LambdaCapture`, `lambda-capture.spice`) records a variable of an enclosing body at its first use in the lambda body (`captureOuter`, `captureGlobal`; legacy: `SymbolTable.lookup` with `capturingRequired`, symbol-table.spice:181-210), `checkIdentifier` and `getCallKind` read it through a `CaptureRef` (`CallTarget`, `call-kind.spice`: a method call on a captured struct has the capture as receiver, a call of any other captured name is an ordinary call that has captured the name, like in legacy), the lambda type has the capture flag, and `Lambda.captures` holds one `CaptureInit` per capture. **Decisions of this document:** (1) The captures are in the order of their first use, not in the name order of the capture struct of legacy (a `Map` by name, which the code generation sorts by the name of the source, 6e); `CaptureRef.index` is the position in the list. (2) `CaptureRef` has no `mode` any more: a write after the first use makes the capture by reference, so the mode of the lambda body is only known when its check is done, and `CaptureInit.mode` holds it (`CaptureRef(index)`, `CaptureInit { source; mode }`). `source` is the place that initializes the capture in the body that creates the lambda: a `LocalRef`, the `CaptureRef` of that body if it is a lambda too (legacy: the lambda around captures the variable too, `lookup` records it in the symbol table of every lambda body on the way), or a `GlobalRef`. (3) The mode is by reference for a struct, interface or union and for every capture that an assignment, `++` or `--` writes (`FnCheckContext.markWritten`, legacy: `lookupCapture(entry.name)` then `setAccessType(READ_WRITE)`: by the name of the entry, so a write through `*ptr` or `ptr[i]` writes `ptr`, and only the first lambda body that has a capture of the name is written), by value for the rest; the entry of a captured place is `PlaceEntry` of the new kind `CAPTURE`, which `LifetimeTracker` ignores (the state of the variable stays in its own body). **Reproduced from legacy:** a global variable of the file is captured like a local (it is found in the global scope behind the bodies), so a lambda that uses one has captures; a variable of a function or procedure type is no capture and is found through the scopes of the enclosing functions, which makes legacy generate invalid IR ("Referring to an instruction in another function"): the port leaves the lambda incomplete (`OuterLookup::NOT_CAPTURED`, `markUnsupported`) instead. Both are in the deviations log. **Not in 5f.4:** the capture of a field name that a method finds through the struct scope (legacy captures it and then reports the missing `this.`), the lifecycle state of a variable that the lambda writes (legacy updates the entry of the enclosing function; the assignment of a captured struct, through a reference to it, and of a captured `dyn` variable leave the lambda incomplete), the escape checks of 5f.5. Unit tests in `lambda-checker-test.spice`; the reference cases `lambdas/error-capturing-lambda-return` and `-field` need 5f.5. **5f.5** the escape checks of the capturing lambda, done: `LambdaEscape` (`lambda-escape.spice`, TC:3006-3015 and 3858-3872) reports the soft error `LAMBDA_CAPTURE_ESCAPE` (`Lambda may outlive its captures`) for a value whose type has the capture flag (a lambda expression, or a variable that was initialized with one: the flag stays on the type of the variable) when it is returned (`ExprChecker.checkAssignment` for `AssignmentMode::RETURN`, before the assign rules, at the node of the value, like legacy checks it behind the unresolved value and before `getAssignResultType`) or when `=` stores it into a field (`BinaryChecker.checkAssign`, behind both operands and before the assignment: any entry of kind field, in a constructor or elsewhere, no compound operator, at the node of the right hand side). The text names `Lambda<...>` of `std/type/lambda` with the type of the lambda without the flag. The files of the std are exempt (`FnCheckContext.isStdFile`, set from `BodyChecker.isStdFile` and inherited by the lambdas; `BodyVisitor` sets it from `ModuleGraph.isStd` since 5g.5, which checks the bodies of the std too). Nothing else is checked, as in legacy: `Container{ lambda }`, constructor arguments, `result`, locals, and a call that passes a lambda are accepted. The cases `lambdas/error-capturing-lambda-return` and `-field` pass and are in the ratchet. **5f.6** the capturing lambda as argument, done: a call whose argument is a lambda with captures needs an instance of its own, like a generic call. The matcher marks it (`ArgMatch.forceSubstantiation`, the parameter of the instance gets the capture flag: `matchArgTypes`, legacy `FunctionManager.matchArgTypes` 636-701 and `matchManifestation` 558-572) and `FunctionInstantiator.materialize` finds the instance by its signature, which includes the flag, or inserts it (legacy 441-464), so a second call with the same flag shares it and a lambda without captures uses the function of the declaration. Both were there since 5d.3b; 5f.6 lifts the restriction of the call checker (`CallChecker.finishCall` and the four sibling sites, `hasVarargInstance`). The body of the instance is checked by the module rounds like the one of a generic instance, with the parameter types of the instance: `BodyChecker.declareParams` takes `instance.paramTypes`, so the parameter has the type with the flag, which is what `annotateLambdaCaptureParams` of legacy (TC:917-938) does by updating the symbol of the parameter. Legacy tests the outermost type of the parameter only, so `BodyChecker.getParamTypeOfBody` takes the flag off a parameter that is a reference or a pointer to the function type (the matcher puts it on the base of every parameter type): `const f<int>()&` keeps the plain type in the body, and returning it is no escape. The consequence is the one of legacy: a callee that returns or stores such a parameter reports the escape error of 5f.5 in that instance only (`testParameterOfTheInstanceCarriesTheCaptureFlag`). The instance dump of both compilers lists `call(p())` and `call(p[]())` in the same order. **Still deferred:** the instance for the extra arguments of a vararg function (`hasVarargInstance`: the instance has more parameter types than its arity) leaves the body incomplete, because its body would need the extra parameters of legacy. |
| 5g        | **Split proposal (10.2), after the reading of legacy (the legacy sections are in the `legacy:` comments of the code).** `Result` and `!`, error trace origins, foreach and iterators, runtime module requests at legacy points. **5g.1** the discarded `Result`, done: `reportDiscardedResult` (TC:5334-5342) reports the soft error `DISCARDED_RESULT_VALUE` for a call whose value is a `Result` of the runtime (`ResultObjQuery.isResultObj`: a struct named `Result` that a file of the std declares, asked of the type without the reference, the module of the declaration through `ModuleGraph.isStd`), before the attribute `ignoreUnusedReturnValue` is looked at, so the attribute does not weaken it (the comment of legacy says hard, the code reports a soft error). Cases: `errorHandling/error-mandatory-handling-discarded-result`, `-discarded-chained-result`, `-ignore-attr-does-not-suppress`; the success and warning cases of the directory need the IR (6x). **Known gap of the harness:** the three cases pass the ratchet, but the stage `ast` of `tools/diff_compilers.py` still reports a difference for them. The new compiler stops with exit code 1 now, so the whole output has to be the one of legacy, and legacy type checks the bodies of the runtime modules it loads (`result_rt`, `error_rt`), which request `stack_trace_rt` (with `pair`, `vector`, `iterable`, `iterator`, the stack trace implementation and `demangle`), `rtti_rt`, `string_rt` and `error_trace_rt`: the new compiler dumps three ASTs, legacy sixteen. It was closed by 5g.5 (the requests of the runtime modules, and the check of their bodies) and was never a difference in the diagnostics: the error output of the three cases is identical. **5g.2** the operator `!`, done: `ErrPropagationChecker` (`err-propagation.spice`, called by `UnaryChecker.checkPostfix`; `visitPostfixUnaryExpr` `OP_ERR_PROPAGATION`, TC:4707-4762) checks in the order of legacy, each one a soft error that ends the check: the operand without its reference is a `Result` of the std (`ERR_PROPAGATION_INVALID_OPERAND`, the message has the type of the operand with its reference), the `result` variable of the function around is a `Result` (`ERR_PROPAGATION_INVALID_CONTEXT`; a procedure, a function of another type, and a local that is only named `result` have none), then `isErr`, `unwrap` and `getErr` of the operand are matched on its manifestation and `err<U>(const Error&)` in the module that declares `Result`, with the template types of the `Result` that the function around returns (one error each for the three methods and for `err`). Every candidate that matched is marked as used, like `matchFunction` does. The node `ERR_PROPAGATE` holds the operand and the `Result` type, not the four functions: the code generation (6x) derives them from the type, so no table entry like `errPropData` exists. The type of the expression is the return type of the matched `unwrap` instance, a temporary without a place entry. **Decisions of this document:** `traceOrigin` of the node stays empty until 5g.3; an operand whose manifestation is not made yet leaves the body incomplete (legacy asserts); an ambiguity of the helpers is not reported (the `Result` of the std has one overload of each). Cases: `operators/error-err-propagation-invalid-operand`, `-invalid-context`, `-local-named-result` (in the ratchet). The stage `ast` of the harness differed for them for the same reason as in 5g.1 (the runtime modules, closed by 5g.5). **5g.3** error trace origins, done: `TraceOriginQuery` (`trace-origin.spice`, TC:5236-5246 and `isResultErrorCtor` 5368-5382) decides for the callee of a call, after the visibility checks, whether it starts an error trace: the error return tracing is on (`BuiltinOptions.errorReturnTracing`, from `ResolvedOptions.errorReturnTracing()`: not a release build and not freestanding, `SourceFile.errorReturnTracing`), the callee has a body (no `ext`), the body is not in the runtime of `Result` itself, and the callee is declared in the runtime of `Result` and is `err` or the error constructor `Result<T>(const Error&)` (`StdStructQuery` for `Result` and `Error`, the generalization of the query of 5g.1). **Decision of this document (asked, answered by the user):** the result is the new field `traceOrigin: bool` of the nodes `CALL` and `CTOR_CALL` (legacy: `isErrorTraceOrigin` of the call node; the constructor call is a node of its own here, so both have it), and the lowering (5i) reads it to insert the reset instead of deciding again. `ITypeRuntimeHooks` has the new question `isRuntimeModule(module, kind)` (`RuntimeRequests` answers it with the manager, `TypeResolver.isRuntimeModule`), because the body module and the module of the callee have to be asked for. `__err_trace_buffer` (TC:6906-6921) is a `Builtin` node with the lvalue reference to the struct `ErrorTraceBuffer` of the module of the body (`TypeResolver.lookupStructReference`); a module without that struct leaves the body incomplete (legacy asserts). Legacy marks the node of the AST and never clears the mark, so the generic manifestations of a function share it once one of them selects the callee; the port decides per call and differs only when the callee depends on the template types (deviations log). No reference case turns green: the cases that show it (`std/runtime/result-err-trace-*`) need the IR (6x), and the checker has unit tests with a scripted answer about the runtime modules (`call-checker-test.spice`, `builtin-checker-test.spice`). **5g.4** foreach and iterators, done: `IteratorChecker` (`iterator-checker.spice`, `visitForeachLoop`, TC:3173-3306) in four steps that `StmtChecker.checkForeachLoop` drives, because the statement checker owns the scopes and the body. (1) In the scope around the loop the iterator expression is checked. An iterable (an array, or a struct that implements `IIterable`; legacy compares an interface by its type id only, the fixed ids 255 for `IIterator` and 256 for `IIterable`) is turned into its iterator by `getIterator()` of its struct, or by `iterate(array, size)` in the module that the name `ArrayIterator` resolves to (no such name is the soft error `UNKNOWN_DATATYPE` `Forgot to import "std/iterator/array-iterator"?`; no match is the hard error `INVALID_ITERATOR`, `No getIterator() function found for the given iterable type`). The anonymous iterator local is declared in this scope, where legacy inserts the anonymous entry that destructs it. (2) In the `LOOP_HEAD` scope the iterator has to be a struct that implements `IIterator` (soft `OPERATOR_WRONG_DATA_TYPE`) with template types (soft `INVALID_ITERATOR`), the index is declared like any declaration without initializer (`StmtChecker.checkDeclStmt`: legacy visits it as one, so a reference or a struct without default constructor is reported there), has to be a `long` (soft `FOREACH_IDX_NOT_LONG`), and `get` (or `getIdx`), `isValid` and `next` are matched on the struct of the iterator. The first one that is not found ends the check without an error: legacy quirk, reproduced and filed for 8.8 (deviations log). (4) In the `FOREACH_BODY` scope, which is the scope of the statement list of the body, the type of the item (a `dyn` item takes the item type of the iterator: the return type of `get`, or the last template type of the pair of `getIdx`), the assignment from that item, which is always a temporary (`AssignmentMode::FOREACH_ITEM`, prefix `Passed wrong data type to foreach item`) and decides the copy constructor of the item, and the item local. **Decision of this document (asked, answered by the user):** the node `FOREACH` has the new child `idxDecl` (the index local of the head scope, zero initialized) and the new field `itemCtor` (the copy constructor of the item, none for an assignment). `iteratorInit` is the `DECL` of the anonymous iterator local: for an iterable its init is an explicit `CALL` (`getIterator`, or `iterate` with the size of the array as a `CONST` argument, so the lowering needs no field for it), for an iterator the local is a reference to the expression, because legacy iterates the object itself and not a copy. The head cleanups are planned at the end of the head scope like the ones of `for`. Cases: five of the six `foreach-loops/error-*` are in the ratchet. `error-array-iterator-not-imported` needs array initialization (`[1, 2, 3]`, `InitChecker`), which is not ported yet; the success cases need the IR (6x), and `references/error-return-ref-to-foreach-item` waits for 5h. The stage `ast` of the harness differed for the two cases that import std iterators, for the same reason as in 5g.1 (the runtime modules, closed by 5g.5). An ambiguous protocol function leaves the body incomplete (legacy prints the signatures, as `CallChecker` does). The checker has unit tests in `iterator-checker-test.spice` and `stmt-checker-test.spice`. **5g.5** the runtime module requests at the legacy points, done, and the bodies of the std modules are checked now. `RuntimeNeeds` (`runtime-needs.spice`) makes the requests that a construct needs besides the names it uses, each at the point of legacy: `assert` (the stack trace runtime if the target prints stack traces and the build is no release build, `visitAssertStmt` TC:3124-3126), the equality of two strings (the string runtime, only if both types are `string` as they are, a reference to a string does not ask: TC:4257-4260), the access of a union field (the stack trace runtime if the target prints stack traces, for a write and in a release build too: TC:4626-4629), the free of a heap variable at the end of its scope (the memory runtime, unless the module is the memory or the string runtime, which free nothing: TC:8100-8109, 8032-8033) and the destructor that the compiler adds for a struct with fields that own memory (the memory runtime, asked for in the name of the module that declares the struct, unless it is the string runtime: TC:7905-7916, in `StructChecker`). The builtin `panic` is checked (TC:6403-6423: the argument has to be an `Error`, `EXPECTED_ERROR_TYPE` `The panic builtin can only work with errors`, the stack trace runtime if the target prints stack traces), a generic type name that the instance binds to a struct asks for the runtime of the struct name (TC:2672-2675), and a call of a name that a runtime module declares asks before the lookup (TC:5393-5394; the stub that left such a call incomplete applies only without hooks, `TypeResolver.hasRuntimeHooks`). The ask of the type name does not check that the name exists, and a name with several fragments never asks, like legacy (deviations log). **Decision of this document (asked, answered by the user):** the visit of a module no longer skips the std, and the checker bugs that this showed are fixed in this work package, so the stage `ast` of the harness has no difference for the 155 modules of the std any more (the scope `std`: 0 of 155; before: 0, because both compilers dumped the same three ASTs, but legacy loaded the runtime modules of the bodies behind them). The fixes: the result of a cast keeps the entry of its operand, so it is no temporary (`outExpr.isTemporary`: `vector.spice:421` passes the cast of a field to a reference parameter); the rule for a pointer or an array field compares the type chains only, `QualType ==` does not look at the qualifiers (`StackTraceEntry{address, ...}` with a `const byte*` for a `byte*` field); the result of a ternary is const by `isConst`, which is false for a reference (`Result.unwrapOr` returns `c ? this.data : alternativeValue` as `T&`), and it is a reference only if neither side has a temporary; the lookup of an implicit method (the destructor at the end of a scope, the copy and the move constructor) gets the hooks of the instantiation, so the method that the source declares for a manifestation of a generic struct has an instance of its own and its body is checked (`StructAssign.lookupImplicit`: legacy `matchFunction` manifests it; `Deque<int>.dtor` was never checked); `BodyVisitor` sets `isStdFile` from `ModuleGraph.isStd`, which exempts the std from the escape check of the capturing lambdas (`Lambda.ctor`); an operator that has no row of the rule table is no error if a function of its overload name (`op.plus` ...) is declared anywhere (legacy looks in all source files, OR:1350-1441): the body is left incomplete, because the lookup of an overloaded operator is not ported (`string + string` is the operator of `string_rt`); a call whose argument a later work package checks (`sizeof` waits for the layout of the target, phase 6) still asks for the runtime module of its name, as legacy has resolved the argument by then (`hash(double)` calls `sCopyUnsafe`); and `ModuleRounds` ends the compilation at the first module whose loop is done if soft errors were reported by then, in any module (`checkForSoftErrors` behind `runTypeCheckerPost`, SF:466), so the modules behind it are not visited and do not load runtime modules that legacy never loads (the scheduler reports the soft errors then, if no hard error stopped it first). **Harness, all scopes, stage `ast`:** 57 cases differed before this package, 29 differ now: 38 are fixed and 10 are new, none of them a difference in a diagnostic. The new ones are the order in which the runtime modules appear in the dump, for bodies of the test program or of the std that this compiler leaves incomplete or checks in another order than legacy: a block that declares an array with `[1, 2, 3]` (array initialization, `InitChecker`, is not ported) checks none of its calls, so legacy loads `error_rt` while it checks the iterators of the array and this compiler later (`arrays-success-arrays-single-item`, `foreach-loops-success-*`, `generics-success-const-template-args`, `iterators-array-iterators`, `-negative-offset-out-of-bounds`, and `references/error-return-ref-to-foreach-item`, which also waits for 5h for its two errors), and the order of the struct checks and of the bodies of the instances that legacy makes at once differs for `doubly-linked-list-smoke`, `-stress` and `priority-queue-owning-elements` (a manifestation that the check of a body creates is checked in the next pass here). The other 19 cases differed before (the two `compiler` cases, the three `docs` examples of the CLI parser, seven `StdTests` of the sets, the CLI parser and the regex) or are the seven of `TypeCheckerTests`, which are still open and not a result of this package: `builtins/error-asm-operands`, `-printf`, `-volatile-load-store` (a struct as operand of a builtin: a second error that legacy reports), `operators/error-compile-time-div-by-zero` and `-rem-by-zero` (a soft error that legacy does not report on this path), `imports/error-circular-infinite-size` (which module reports it) and `structs/error-declaration-after-usage` (the text of the error). The ratchet stays at 424 cases (no case turns green: the cases that the harness shows are stage `ast`, which the test runner does not compare). Unit tests in `runtime-needs-test.spice`, `module-rounds-test.spice`, `expr-checker-test.spice` and `init-checker-test.spice`. |
| 5h        | **Split in two (10.2).** **5h** (done, one PR): escaping references (`ReturnEscape` on the SIR), array initialization, the freestanding allocator check, the compile-time division by zero as a fatal at the condition of a statement, `ensureSuccessfulTypeInference`, bare blocks, and `tools/mutate_corpus.py` with its triage (the gaps it finds are in the deviations log). **5h-b** (done, one PR, except the exported-symbol collisions, which wait for the mangler of phase 6): the used marks (locals, globals, enum items, aliases, fields, ext functions), `sema/warnings` (`Scope.collectWarnings` in a simplified order, recorded in the deviations log, printed behind the front end, dependencies first), `NON_TRIVIAL_TYPE_PASSED_BY_VALUE`, and the lexical scopes of the function instances in the symbol table dump. The cases of the warnings cannot pass the runner before the exit code 0 exists (phase 6), so 5h-b is verified by unit tests and by the mutation harness |
| 5i        | **One PR (decision of the owner).** `sema/lower`, done: **drop elaboration** (`DropElaborator`: the plans of the checker (`SirBody.cleanups`) become `Drop`, `Free` and `LifetimeEnd` nodes in `Block.exitCleanups`, `For/Foreach.headCleanups`, `ExprScope.cleanups` (a condition or operand with temporaries is wrapped in an `ExprScope`, new `replaceSirChild` of the generator) and the `cleanups` of `Break`, `Continue`, `Fallthrough`, `Return` and `ErrPropagate`, with the legacy order of `generateScopeCleanupUpTo`: the scopes from the inside out, the head of the loop that a `break`/`continue` targets is not left, the returned local is not destructed on the path of its `return`, the temporaries of an expression scope that an `!` leaves are the ones produced before it; the `target` of the jumps is set; a switch counts as a `break` target), **implicit member bodies** (`ImplicitMemberLowering`: default ctor, copy ctor, move ctor and dtor as `SirBody` of the instance, and the preamble in front of the constructors of the source unless they start with a constructor call; new nodes `VtableStore`, `ZeroInit`, `DefaultValueInit` and `HeapTransfer`), **desugar** (decision: nothing to lower: the foreach protocol is explicit since 5g, `traceOrigin` on `Call`/`CtorCall` and `ErrPropagate` tells the code generation where to reset and push the error trace), `SirVerifier` (a work-stack walk over the nodes: required children, types, callees, drops, temporaries and locals in range, jump targets; run in debug builds after the lowering, generated `collectSirMissingChildren`) and `--dump-sir` (`SirDumper`, one text per module). The whole corpus (1,070 programs) lowers and verifies without a problem. Left to later work packages: the expression of the default value of a field (`DefaultValueInit` only names the field, the checker makes no SIR for the expression), the lifetime end of temporaries and of the by-value parameters that the function owns (`LifetimeEnd` names locals only), the callees of the implicit members of a manifestation of a generic struct that nothing substantiated (they name the substantiation if the checker made one, else the declared constructor or destructor of the preset, because the lookups of the member decisions do not record what they found, 5d.6b), and the std function that the trace calls (the code generation resolves it). Unit tests in `drop-elaboration-test.spice`, `implicit-members-test.spice`, `sir-verifier-test.spice` and `sir-dump-test.spice`. |
| 5j        | Issue fixes, each after the parity gate of its milestone (8.8): [#1827](https://github.com/spicelang/spice/issues/1827) after 5b, [#1825](https://github.com/spicelang/spice/issues/1825) and [#1812](https://github.com/spicelang/spice/issues/1812) after 5c, [#1868](https://github.com/spicelang/spice/issues/1868) after 5d. **Split into five PRs (decision of the owner)**: 5j.1 #1827 (done, as a warning first: `const` qualifier in `FunctionFlags.isConstMethod`, `FnCheckContext.isConstMethod`, `TypedExpr.constAccess`, `CallChecker.warnConstReceiver`, `OpChecker.warnConstObjectWrite`, new `CompilerWarningType::CONST_VIOLATION`; the check is at the call and the write sites, the matcher stays lenient; unit tests in `const-method-test.spice`, `next-only` cases `typechecker/warnings/warning-const-method-write` and `-call`; the interface methods and the flip to an error come later), 5j.2 #1825 (done: `FnCheckContext.resultConstructed` and `StructAssign.decideTargetDtor` destruct the overwritten `result`, only where an assignment is on every path, so a branch or a loop does not count; `next-only` case `typechecker/structs/success-result-assigned-twice`; the SIR dump of the corpus is unchanged), 5j.3 #1868 (done, tests and docs only, the cause is gone by design: the `next-only` case `typechecker/structs/success-generic-return-local` and `testReturnHandsOverTheLocalInGenericInstances` pin it down), 5j.4 the design note of #1812 (merged, `media/specs/manual-field-lifetime.md`, a field attribute `core.compiler.manualLifetime`), 5j.5 the implementation of #1812 (done with the proposed defaults, the open questions of the note were not answered: `FieldNode.attrs`, `FieldDecl.isManual`, new diagnostics `MANUAL_LIFETIME_FIELD_TYPE`, `MANUAL_LIFETIME_DEFAULT_VALUE`, `DTOR_REQUIRED`, `MemberQueries.hasManualField`/`isManualField`, `TypedExpr.manualField`; no implicit copy and move constructor for such a struct, its preamble, implicit destructor and the cleanup of a declared destructor skip the field; `next-only` cases `typechecker/structs/success-manual-field-lifetime` and `error-manual-field-*`; the adoption in `Result` and `Optional` waits for the cutover) |

**Differential negative testing** (5h). `tools/mutate_corpus.py` derives erroneous variants of the passing test
programs with simple mutations:

- remove a statement or an argument;
- rename a symbol;
- change a type;
- add `const`;
- swap two arguments;
- duplicate a declaration.

The script compares the error output of both compilers. This tests diagnostic parity far beyond the 417 refs.

**Exit gate.**

- All `exception.out` (417) and `warning.out` (24) cases pass. Only the cases affected by an issue fix use `-next`
  variants.
- All `symbol-table.json` (9) and `type-registry.out` (7) cases pass with their reviewed `-next` variants (D2).
- The `next-only` cases of the issue fixes of 5j pass.
- The error output of the corpus and the mutations is identical, apart from the recorded deviations.
- `SirVerifier` is clean on the corpus.
- The sema stage costs no more instructions than legacy PRE + POST on the compiler sources.

### 9.8 Phase 6: codegen (XL)

Codegen can start with milestone 6a on the non-generic subset once 5c is done.

| Milestone | Content                                                                                                                                                                                                                       |
|-----------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 6a, 6b    | **Merged milestone, split in seven PRs (10.2; decision of the owner: no irgenerator case passes with 6a alone, because nearly every `ir-code.ll` needs the `printf` declaration, so 6a and 6b have one gate).** **6a.0** moves the operator rule table and the constant pool to `sema/model`, done. **6a.1** `codegen/target` (`TargetSettings`, `TargetInfo` implementing `ITargetLayout` from the target machine), `TypeLowering` (`TypeId` to LLVM type, cached per id, the naming of structs, interfaces and unions of legacy), `CodegenUnit` (context, module, builder, the module header and flags of legacy, string globals, `printIR`), done. **6a.2a** `FnEmitContext` (alloca hoisting, blocks, the addresses of the variables), `ExprResult` (the lazy loads of legacy), `FunctionEmitter` (signature, attributes, prologue and epilogue, `main` wrapper), the straight-line statements (block, expression statement, declaration, `return`), constants, default values, string literals and assignment, done. **6a.2b** `OpEmitter` from `LoweringKind` and the operator expressions (binary, unary, inc/dec, logical, ternary, casts, dereference, address-of, index, assignment), done. **6a.3** `StmtEmitter` (if with folded branch, while, do-while, for, switch with fallthrough, break/continue, assert with the `!prof` weights and the message of legacy), global variables (sema records the literal of the initial value in `ResolvedTables.globalInits`, `GlobalEmitter` creates them), `StdFunctions` (`fprintf`, `exit`, `stderr`), the driver hook for `--dump-ir` and `--dump-to-files` (global variables and `main` of the main file, `<name>-ir-code.ll` and `<name>-ir-code-O0.ll`), done. Decision of the owner: **no ratchet entries in 6a.3**, because the runner of the IRGeneratorTests builds objects and links them (phase 7) and nearly every case calls `printf`; the gate of 6a.3 is the unit tests plus the byte-identical `-O0` IR of call-free programs against legacy, run by hand with `--test-mode --dump-ir --dump-to-files`. The first ratchet entries come with 6b. **6b.1** `mangle` (names of functions and types), the return ABI (direct, coerced, sret), `CallEmitter` (direct calls, constructor and destructor calls, argument passing, temporaries), `ModuleEmitter` (the functions and the implicit members of a module in the order of legacy, the driver dumps them), done; the calls of function pointers, virtual calls, `new`, lambdas, error propagation and the bit copy of a struct declaration (`llvm.memcpy`) wait for 6b.2 and 6c. **6b.2** done, in four commits of one PR (decision of the owner). **6b.2a** `RuntimeDecls` (the former `StdFunctions`: `printf`, `fprintf`, `exit`, the `llvm.memcpy`, `llvm.trap` and `llvm.frameaddress` intrinsics, the panic handler, `getRawLength`, the dumps of the error trace and of the stack trace, `stderr` and the Windows accessor), `BuiltinEmitter` and `ExprEmitter.emitBuiltin` (`printf`, `len`, `move`, `panic`, `__volatile_load/store`, `__stderr`, `__frame_address`, `__err_trace_buffer`) and the bit copy of a struct declaration with `llvm.memcpy`. **6b.2b** `AsmEmitter` (`INLINE_ASM`, `__syscall`: the implicit x86 clobbers, `elementtype`, the registers of the syscall ABI of x86-64, i386 and aarch64). **6b.2c** the IR gate: `tools/check_ir_gate.py` compares the `-O0` dump of spice-next (`--dump-ir --abort-after-dump`) with the `ir-code.ll` of each case of `test/next-ir-gate.txt` byte for byte (no legacy build, no object emitter); 71 cases of the IRGeneratorTests are in the list, `--scan irgenerator` finds new ones. Decision of the owner: the gate is reference IR plus a list file, and the runner of the test cases (ratchet) comes with the object emitter of phase 7. **What 6c needs:** the aggregates and what hangs on them (`StructLit`, `FieldInit`, `ArrayLit`, `DefaultValueInit`, `Free`, the heap builtins `new` and `placement new`, `FnPtrCall`, the cleanup of the open scopes before the `exit()` of a `panic`), the declarations of `ext` functions at the position of the definition, and for the remaining diffs of the scan (21 cases): `sizeof` and `alignof` (the layout of the target in the checker), the `typeid` hash, the calls evaluated at compile time with `alwaysinline`, the sanitizer, TBAA and debug info options, the test main and the copy of a temporary in a ternary. |
| 6c        | **Done, in three parts of one PR (decision of the owner).** **6c.1** aggregates and assignments: `StructLit`/`FieldInit`, `ArrayLit`, the statements `DefaultValueInit`, `HeapTransfer` and `Unreachable`, the assign kinds (`COPY_ASSIGN`, `MOVE_ASSIGN`, `DTOR_THEN_COPY`, `SELF_ASSIGN_GUARDED`, `STEAL_TEMPORARY`, `MEMCPY`), the comparison of strings and of function pointers, the decay of a sized array to a pointer, the implicit members with the shared `this` of legacy (the generated copy/move constructors take the raw `other` pointer), and the sema addition for default values: an omitted optional argument is a `Decl` with the default expression (`checkOmittedParamDefault`), and the folded default of a field is recorded at the field (`FieldDecl.defaultConst`). **6c.2** heap: `heap-emitter` (`sAllocUnsafe`, `sDealloc` by the address of the variable, `new` and `placement new`, copy and move of a heap field), `Free`/`Drop`/`LifetimeEnd` in the cleanup lists, and the cleanup list of `panic` (`Builtin(PANIC).cleanups`, set by the drop elaboration: the innermost statement list, emitted before `exit()`). **6c.3** external functions and function pointers: `ext` declarations at the position of their definition with `nounwind`/`noundef`/extension attributes and the calls of them (also the variadic part), a function used as a value as a fat pointer `{ ptr, ptr, i64 }` with the `.fatthunk` of legacy, `FnPtrCall` with the captures pointer as the last argument, the declaration of the global of another module on its first use, `printf` of a `String` object. The IR gate list grew from 71 to 133 cases, 134 of the 206 cases of `irgenerator/` with a reference are identical. **What 6d needs:** `VtableStore`, the vtables, typeinfo and the thunks of the interfaces (a method that is inherited from an interface default method: `defaultMethod`/`isVirtual`, the cast of the receiver), `UnionFieldAccess` and the tag checks of the unions, `implements-interface`, and the generics in the order of legacy (`generic-type-ctor-call2`). **What 6e needs:** `Lambda`, `CaptureInit`/`CaptureRef`, `Foreach`, `ErrPropagate` and the start of an error trace at a `traceOrigin` call. **Not a code generation matter, found by the scan:** overloaded unary and binary operators on structs, `offsetof`, a ternary with constant operands and `string[i]` leave an unresolved type in the checker (`Decl : unresolved`, no message), `printf("%s", stringObject)` is not accepted by the checker, the `-O0` dump of legacy has the `alwaysinline` pass applied (`inline` functions, `success-explicit-inlining`), `sizeof`, `alignof`, `typeid` and `typename` come from the layout and the hash of the checker, and the options of the sanitizers and of the debug info (6f, 6g). Known gap: a field default that is no constant is stored as a folded constant, legacy emits the expression code (`structs/success-field-default-value-folding`); the emitter stops with a message for a default that folded to nothing (`int a = getValue()`), because the SIR of the expression has no home yet (the constructor body is lowered without the checker), a design decision for the owner. One more sema gap of the same kind: the omitted optional parameters of a manifestation are all declared before the first default is checked, so a default can read a later or its own parameter (legacy reports it as an unknown variable). |
| 6d        | **Done, in three parts of one PR (assumed as in 6b and 6c).** **6d.1** vtables: `codegen/llvm/vtable-emitter` (typeinfo name, typeinfo and vtable globals at the definition of a struct or an interface, the initializers at the end of the module, `weak_odr` + comdat for a public type, `private` otherwise, no comdat on MachO), `vtable-layout` (segment sizes, `getVTableType`, address point), the this-adjusting thunks `_ZThn<offset>_<encoding>` for the interface subobjects behind offset 0, `VtableStore` (address point, or the pointer of the original in a copy/move constructor) and the synthesized vtable pointer in struct literals and default values. **6d.2** interfaces: `interface-emitter` (`upcastStructPtr`, `convertToInterfacePtrIfRequired`, `convertToInterfaceRefIfRequired`; sema never creates `CONVERT` nodes, so the emitter compares types at the legacy sites: call arguments, declarations, assignments, returns, struct literal fields, explicit `cast<>`, the receiver of an inherited default method), the virtual call (`vtable.addr`/`vfct.addr`/`fct`, only if the `thisType` of the callee is an interface), the receiver of a name chain (unnamed field GEPs, elided for index 0) and the stack slot of a pointer that a call returned. **6d.3** unions: `union-emitter` (`UnionFieldAccess`: tag store on a direct assignment, tag check with `union.tag.ok`/`union.tag.panic`, hosted and freestanding panic), the default value of a union (tag and payload bytes), the sema addition that checks and folds the default value of a union field (`BodyChecker.checkUnionFieldDefaults`), the freestanding `assert` and the stack trace of a failed `assert`. 146 cases are in the IR gate. Not 6d (stay red in the scan): foreach/lambda/error propagation (6e), debug info and sanitizers (6f, 6g), the operators of `success-multiple-interfaces-advanced`, `__offsetof` and a few sema gaps; see the deviations log for the vtable quirks of legacy. |
| 6e        | **Done, in four parts of one PR (assumed as in 6b to 6d).** **6e.1** foreach: `foreach-emitter` (`foreach.head/body/tail/exit.L<line>`, the iterator, the index, `isValid`/`get`/`getIdx`/`next`, the item constructor, `headCleanups`), `ForeachNode.iterableCall`, the preset interface types of `ModelEnv.getStructElements`. **6e.2** error propagation: `err-emitter` (`err.prop.then/exit.L<line>` with the unlikely weight, `getErr`, `err<U>` built in the sret slot, `sErrTracePush` if the error return tracing is on, the cleanups, unwrap) and the reset of the trace after a call that is the origin of an error; sema addition: `ErrPropagate` holds the four functions (`isErr`, `getErr`, `unwrap`, `err<U>`). **6e.3** lambdas: `lambda-emitter` (capture layout sorted by the name of the captured variable like legacy's `Map`, captures struct or the plain pointer for a single pointer or by-reference capture, the fat pointer `fat.ptr`, unpacking in the lambda), `FunctionEmitter` implements `ILambdaEmitter` (the lambda function is emitted in the middle of the one that holds it, `lambda.L<line>C<col>.<manifestation index><params>`, `internal`, trailing `captures` parameter), `ExprEmitter` `LAMBDA`/`CAPTURE_REF`; sema fixes found on the way: `printf` accepts `String` arguments (the call was dropped from the body), the parameters of a lambda are constructed when its body starts (drop elaboration). **6e.4** the IR gate list has 162 cases (7 lambdas, 6 foreach, the cases that the fixes enable); the scan of `irgenerator` is 163 of 206, the rest is debug info and sanitizers (6f, 6g), operators, `offsetof`, `sizeof`/`typeid`, `alwaysinline` and the known 6d gaps. |
| 6f        | **Done, in four parts of one PR (assumed as in 6b to 6e).** **6f.1** `metadata-emitter` (the branch weights, `!type` on the allocas of the stack slots, `!tbaa` on the typed loads and stores at the sites where legacy uses the `QualType` overloads, gated by `useTBAAMetadata`) and the function attribute `noredzone` (`--no-red-zone`, `core.compiler.redZone`). **6f.2** `test-main-emitter` (the `main` of a test build: the start and end messages, per source file the file message, per test `[ RUN ]`, the call or `[ SKIPPED ]` and `[ PASSED ]`/`[ FAILED ]`, the exit code; a test of another source file is declared; `collectTestSuites` groups the tests by source file in creation order). **6f.3** debug info: `debug-info-emitter` (the compile unit, the module flags, the subprograms with the arguments of the subroutine type, the lexical blocks, the variables, the global variables and the global strings), `debug-type-emitter` (`DebugTypes`: the debug types of primitives, pointers, references, arrays, structs, interfaces, unions, function pointers and the capture class of a lambda), `FnEmitContext.setLocation/declareLocal`, locations at the places where legacy calls `setSourceLocation`; sema additions: the spans that legacy takes from the AST (`DeclHeader.span`, `LocalRecord.declSpan`, `FieldDecl.span/defaultSpan`, `GlobalInit.span`, `BlockNode.closingBrace`, `BlockNode.scopeSpan`). **6f.4** the IR gate list has 174 cases (the debug info cases `success-dbg-info-line-only`, `-jumps`, `-simple`, `-union`, `-lambda`, the 4 `testing/*` cases, `success-no-red-zone`, `success-red-zone-attr-enable`); `success-dbg-info-complex` stays red because of its operator overloads (`it -= 3`, `it++` are not emitted yet), the sanitizer cases (10) belong to 6g; `success-tbaa-metadata` has an `ir-code-next.ll` (the `!type` hash, deviation log). The 4 `debug.out` cases cannot run before 6g (the object emission): for `lambda` and `union` the IR is byte-identical to the reference, and the IR of `spice-next` was compiled with `clang` and run with `gdb` against the `debug.gdb` of the case, with the transcript of the reference IR (only the source path of the breakpoints differs). Hand corpus: `-g` and `--debug-info=line-only` against legacy over all 206 cases of `irgenerator` (no difference that the build without debug info does not have as well), `--test -g` of the 4 test cases. |
| 6g        | **Done, in four parts of one PR (assumed as in 6b to 6f).** **6g.1** `codegen/opt`: `IrOptimizer` runs the textual pass pipelines of legacy through the `PassBuilder` (`default<O0..O3>`, `Os` and `Oz` run `O2` and differ by the `optsize`/`minsize` attributes, then `asan<use-after-scope>`, `tsan-module` + `function(tsan)`, `msan<eager-checks>`, `tysan` and `insert-gcov-profiling`; the LTO stages `lto-pre-link<..>` and `lto<..>` exist as pipelines and are unit-tested, the bitcode linking and the stage order across modules belong to 7.1/7.2), `--dump-ir` writes the optimized module as `ir-code-O<ordinal>.ll` (`O4` for `-Os`, `O5` for `-Oz`, like the harness reads it; `--abort-after-dump` ends behind it, at `-O0` behind the unoptimized dump like legacy), the IR gate takes `case@O<level>` entries. **6g.2** instrumentation: the `sanitize_address\|thread\|memory\|type` function attribute (main, functions of the source and lambdas, not the implicit members and thunks), lifetime markers (`useLifetimeMarkers`, implied by asan and msan): `llvm.lifetime.start` where the alloca is made, `llvm.lifetime.end` for the `LIFETIME_END` cleanups, ordered by the name of the local within one scope like the symbol table of legacy. **6g.3** `codegen/emit`: `IObjectEmitter` with `LlvmObjectEmitter` (the diagnostics of the back end as `BACKEND_WARNING`/`BACKEND_ERROR`, "File could not be opened") and `TpdeObjectEmitter` (the `tpde` package is in `spice.toml`; the container has no TPDE libraries, so only the unavailable path runs here), the driver emits the object file of the main module behind the optimizer (`--output` or the default name), `--dump-assembly` (`assembly-code.s`), and a build with `--output-container obj` ends with exit 0 (an executable or library still ends with "not implemented", link is 7.1). The objects of `spice` and `spice-next` are byte-identical (`benchmark/success-fibonacci` at `-O2`). The IR gate list has 229 cases (the `-O1`..`-Oz` references, 9 sanitizer cases at `@O0`, the explicit-inlining cases at `@O0`). **6g.4** hand corpus against `spice` over the 178 unoptimized gate cases: the IR at `-O1`, `-O2`, `-O3`, `-Os`, `-Oz` is identical (the one exception is a case that legacy cannot compile alone), `--coverage` identical, `--sanitizer=thread` and `--sanitizer=type` identical, the assembly text of `--dump-assembly` at `-O0` and `-O2` identical. **Known gaps (lifetime markers, reached by `--sanitizer=address\|memory` and `--use-lifetime-markers`):** the lifetime end of a temporary (the discarded return value of a call) and of a by-value parameter is not emitted (the drop elaboration leaves them to the code generation, 5i), `sizeof(local)` in an `assert` makes the drop elaboration skip the body (no `LifetimeEnd`, no drops), the `_arg` locals of default arguments get an end that legacy does not emit, and a few lambda cases. The gate list does not contain them. `success-dbg-info-complex` stays red because of its operators, the `!type` hash differs by design (the gate replaces the number). The cases that stay red in the scan (operators, `offsetof`, `sizeof`/`typeid`, the constant ternary, `string[i]`) are sema gaps, not code generation. |

**Exit gate.**

- All IR refs pass: O0 to Oz and the OS and arch variants, with `-next` variants only where an issue fix changes them.
- All `cout.out`, `exit-code.out` and assembly cases pass.
- The corpus IR diff at `-O0` and `-O2` is zero for every module, including the std and the compiler sources, apart
  from the recorded deviations.
- IR generation costs no more instructions than legacy.

### 9.9 Phase 7: back end, link, full parity (M)

| WP   | Content                                                                                                                                                                                                              |
|------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 7.1  | **Done, in four parts of one PR (assumed as in 6b to 6g).** `link`: command builders, runner, archiver, the C-source compile threads. Port the 4 linker tests. Output containers (`--output-container`). **7.1.a** `link/link-settings` (`LinkSettings`, `LinkRequest`, `LinkFailure`: plain data, the link layer imports no driver type), `link/tool-finder` (`ToolLocator` with injectable directories, `findLinkerInvoker`, `findLinker`, `findArchiver`; legacy directories and messages), `link/command-builders` (pure functions: `prepareLinkerFlags`, `getInvokerTargetTriple`, `getInvokerArgs`, `getTrailingArgs`, `buildLinkCommand`, `buildArchiveCommand`, `buildAdditionalSourceCompileArgs`, `getAdditionalSourceObjectFilePath`) and the 4 linker tests of legacy plus golden command lines. **7.1.b** `link/linker-runner` (finds the tools, expands the flags once, runs the commands through `IToolRunner`, reports through `ILinkConsole`, never prints), `link/additional-sources` (the compile jobs and their threads, started before the back end, redone if the arguments changed), the archiver (`rcs` / `/OUT:`), tests with a fake toolchain and one link with the real tools. **7.1.c** `link/bitcode-linker` (`linkBitcodeModules`, a tested function; the LTO orchestration across modules is 7.2), the libm request is a flag of the code generation unit (`CodegenUnit.requestsLibMath`, set at the double `FREM` on Linux; deviation from the wording of 5.13 "a flag in the SIR": sema does not know which functions are emitted), `driver/pipeline/link-step` (settings from the resolved options, the inputs of the modules, the progress bar and the linker timer) and the call in the `Scheduler` behind the back end. **7.1.d** the command lines of `spice` and `spice-next` are identical for 26 option combinations, 23 of which reach the link (`--debug-output`, also cross targets, sanitizers, coverage, static, shared and static library; the files left behind are the same too), the failing link prints the same error, the ratchet grew from 444 to 690 cases (the cases that build an executable and the IR cases of 6c to 6g, which only passed once the build no longer ended with "not implemented"). **Scope (decided with the owner):** only the main module is emitted, so a program with a call into another module (`println`) fails to link with undefined symbols until 7.2. `spice-next run` still ends with "not implemented" (7.3). A static library of legacy archives the additional C sources raw (not their object files), which is reproduced. |
| 7.2  | **Done, in four parts of one PR (assumed as in 6b to 7.1).** The back end for all modules, serial, parallel and with LTO. **7.2.a** `driver/pipeline/back-end` (`runBackEnd`), `back-end-job` (`runModuleBackEnd`, `generateModuleIr`, `emitObject`, `BackEndResult`: the job of one module writes only into its own result, never prints and never reports to the sink), `back-end-merge` (`mergeResult`, `mergeResults`: warnings, the first error, counters, timers, the object file and `linkLibMath`, always on the main thread in the order of the worklist), `object-paths` (**decision of the owner, asked:** the main module keeps `<outputDir>/<name>.o` or the `--output` of `--output-container obj`, every other module gets `<outputDir>/<path below its root>.o`, std modules below `std/`, a leading `..` becomes `__`, case-insensitive collisions get `-2`, `-3`; the directories are made on the main thread before the first job and removed by the cleanup of the link step if they are empty; legacy has `reserveObjectFileStem`, so there was no race, only numbers that depend on the creation order; `ObjectFileStems` is gone). The worklist is `getPostOrder` of the graph (dependencies first, also the order of the linker inputs); the serial run stops at the first failing module or the first dump with `--abort-after-dump`. Emitting every std module for the first time needed small faithful ports (**decision of the owner, asked:** port small gaps in place, ask on sema-sized ones): the lookup of overloaded operators (`OpOverloads`, `OP_OVERLOAD_CALL`, `visitsFirst`, `omittedParamDecls`), `sizeof`/`alignof` from the layout of the target (`LazyTargetLayout`, `IAggregateShapes`, also for a struct value), a function-pointer constant, the ternary with struct sides (`trueCopies`, `falseCopies`, `copyCtor`, the result type from the side without its reference), the copy of a returned reference into a struct local, the assignment of a struct through a reference (`throughRef`), a field default that names a global (`FieldDecl.defaultGlobal`), the field copy preamble of a copy constructor that is inherited, unnamed field GEPs of source destructors, the order of the lifetime ends of anonymous locals, and the body of a function that stays incomplete is reported by name (`incompleteBodies`). A scan of the whole std (132 modules, `-O0`, per module against legacy): 124 identical, 8 cosmetic or intended differences (the instance set or order of `memory_rt`, `lambda`, the typeinfo of an unused `IIterator<Pair<...>>`, the position of a global of `filesystem`, 4 lines of `vector`, the type names of `stack_trace_rt`, `http`, and the extra `Optional<Vector<long>>.dtor` of `regex-matcher`, deviation #1825) and the returned locals of functions with default arguments (deviations log, #1868). **7.2.b** the parallel run (`runJobsInParallel`: `ThreadPool` and `ParallelSection`, one task per module in worklist order, a failing `start()` falls back to the serial run, a fake job in the unit tests): `jobs = min(getCompileJobCount, modules)` and `shouldRunBackEndInParallel` keep the legacy rules (not with LTO, not with `--dump-ir`, `--dump-assembly`, `--dump-object-files`, `--test-mode` stays `-j 1`). Each job has a `CodegenUnit` (own context) and a `TargetInfo` of its own (legacy: a target machine per source file); the semantic state is read only. **Determinism, better than legacy:** all jobs run, the merge takes the first failing module of the worklist (legacy aborts the process on the worker that fails first, so the reported error depended on the scheduling), the warnings of the object emitter come out in the order of the modules. The objects of `-j 1` and `-j 8` are byte-identical (std scan of 132 modules, 132 objects; a program with `Vector` and `FilePath`: the executables are identical); 132 modules take 6.0 s at `-j 1` and 2.0 s at `-j 8` on four cores. A build with `--sanitizer=thread` (`-O1`) compiled the 132-module project 8 times at `-j 8` (`-O1` and `-O2`) without a report. **7.2.c** LTO (`back-end-lto`: `UnitPool` allocates the units on the heap, because a unit must not move; `CodegenUnit.context` is a pointer to its own context or to the shared LTO context; the units are generated in one context, run through the pre-link pipeline, linked into the module `lto-module` by `linkBitcodeModules` in the order of the creation of the modules, then the post-link pipeline and the object file of the whole program for the main module, progress stages `IR_OPTIMIZER`, `LTO_IR_OPTIMIZER` and `LTO_OBJECT_EMITTER`, the dumps `ir-code-lto-pre-link.ll` and `ir-code-lto-post-link.ll`). The list of the functions of the post-link dump of a program with 26 modules is the one of legacy; the remaining differences are the ones of the modules above and the numbering of the struct type names of the shared context. **7.2.d** `spice-next build` builds and runs programs that call the std (`--output-container exec|lib|dylib|obj`, `-j`, `-lto`, `--dump-stats`, `--debug-output` with the new object paths). `test/next-ratchet.txt` grew from 690 to 1010 cases (the full suite: 1010 of 1085 pass, 64 fail, 11 are skipped; the failing ones are 5 `LinterTests` (7.3), 7 `BenchmarkTests` (white-box dumps), 20 `TypeCheckerTests` (diagnostics and dumps of earlier packages), 1 `SymbolTableBuilderTests`, `CompilerTests.BuiltinTests` (spice-next cannot build itself yet), and 19 `IRGeneratorTests` and 11 `StdTests` that stop at a gap: a body that the checker leaves incomplete (an owned by-value parameter, `typeid`, `typename`, `implements`, `asm` with constants, `move()` in a ternary, `Any.set<T>`, a function pointer that is declared on demand), the unary operator overloads, `tysan`, a field default that is no constant, unresolved soft errors in the regex and the CLI parser, and `data/vector-pop-back` (assigning the subscript of a pointer to `result` is a bit copy in legacy, a copy in the new compiler)). `tools/check_ir_gate.py` no longer passes `--abort-after-dump`: the first dump of the worklist is a dependency, not the main module (229 of 229 identical). **Not ported:** the status messages of the back end stages (`printStatusMessage`) and the compilation statistics of `--debug-output`; operators with by-value owned parameters, `requestRevisitIfRequired` and the order of `ensureNoConstAssign` in the lookup of the overloads. |
| 7.3  | The `run`, `test`, `install`, `uninstall` and `lint` commands. LinterTests (5) pass.                                                                                                                                    |
| 7.4  | The full test suite on all CI platforms (Linux x86_64 and aarch64, Windows, macOS), with TPDE on Linux, the ASAN run (`--instrument asan` against `spice-next`) and the docs examples (`check_doc_examples.py --compiler build/spice-next`). |
| 7.5  | Self-hosting: `spice-next` built by stage0 compiles `src-next/` to a **bootstrap fixed point** (`bootstrap.py --sources src-next`).                                                                                     |
| 7.6  | Performance: the full benchmark suite `legacy` vs. `next` within the budget of 6.5.                                                                                                                                      |
| 7.7  | Fix [#1832](https://github.com/spicelang/spice/issues/1832) (linker toolchain on `PATH`) after 7.1, and [#1833](https://github.com/spicelang/spice/issues/1833) (program arguments in `spice run`) after 7.3 (8.8). |

**Exit gate.** The ratchet holds all 1,029 cases, all `next-only` cases and at least 67 builtin tests. Bootstrap, ASAN, docs examples and the
performance budget are green.

### 9.10 Phase 8: cutover (S)

1. Freeze legacy for one release cycle. Fixes now land in `src-next/`.
2. Do the swap in one PR: `git rm -r src`, `git mv src-next src`, and reset the defaults in `build.py`, `bootstrap.py`,
   `run-tests.py` and CI. Rename the `-next` ref variants to the base refs, remove the `next-only` markers, and delete
   `test/next-ratchet.txt`, `--variant next` and the legacy-only harness options. The PR closes the issues fixed in the
   new compiler (`Fixes #…`, 8.8).
3. Update the documentation:
   - `media/specs/compile-stages.md` and `parallel-backend.md`;
   - `AGENTS.md` (repository map, build and test commands) and `STYLE_GUIDE.md` (visitor and memory sections);
   - the agent skills `spice-architecture`, `spice-language-feature`, `spice-diagnostics`, `spice-dump`,
     `spice-debugging` and `spice-profiling`;
   - `docs/` for CLI behavior, which should be unchanged apart from the issue fixes ([#1832](https://github.com/spicelang/spice/issues/1832), [#1833](https://github.com/spicelang/spice/issues/1833)).
4. Release. Then bump stage0 to that release, so that the compiler is built by a compiler with the same architecture.

### 9.11 Phase 9: improvements enabled by the architecture (after cutover, optional)

- Fix [#1830](https://github.com/spicelang/spice/issues/1830) (trap on signed overflow in debug builds) as the first change after cutover (8.8).
- Let `Result` and `Optional` manage their payload with the manual field lifetime (D8) once stage0 supports it, and
  close [#1812](https://github.com/spicelang/spice/issues/1812).
- Parallel front end (6.3). Error recovery and a collect-all diagnostic policy behind a flag.
- A language server package built on `syntax`, `modules` and `sema` with a collect-all policy.
- Incremental compilation: the stage artifacts are keyed by id and immutable, so they can be cached per module.
- A CFG-based MIR below the SIR for optimizations, borrow-style analyses or a non-LLVM back end. This is deliberately
  not part of the migration, because it would change the IR shape.

## 10. Work packages for AI agents

The migration is meant to be executed largely by AI coding agents, one work package (WP) at a time. To keep their
output consistent, phase 0 adds a skill `.claude/skills/spice-next-migration`. It summarizes this plan (layers, rules,
the WP workflow) and points to this document.

### 10.1 WP description template

```markdown
## WP <phase>.<n>: <title>

Goal: <one sentence>
Legacy sources: <file:line ranges to read first, e.g. src/typechecker/type-checker.spice:5010-5359>
New files: <paths under src-next/>
Behavior to preserve: <test filters, e.g. 'TypeCheckerTests.FunctionCalls*', corpus classes>
Acceptance:
  - python build.py --sources src-next --output-name spice-next
  - python test/run-tests.py --compiler build/spice-next --filter '<filter>'
  - python tools/diff_compilers.py --legacy build/spice --next build/spice-next --scope <scope>
  - python tools/check_layering.py src-next
Performance check: <stage + measure, if the WP touches a hot path>
Port-log entries: <legacy commits to include>
```

### 10.2 Rules for agents

- Read the legacy code of the construct before writing new code. Port the order of checks and emitted instructions.
  Re-home the structure.
- Mark each ported function with a reference comment such as `// legacy: TC:5010-5359`. These comments are removed at
  cutover.
- Never update the base reference files (`--update-refs`) to make a case pass. A difference is either fixed in the new
  code or, for a white-box dump (8.6) or an issue fix (8.8), written as a `-next` ref variant, with a reviewer's
  approval.
- Do not modify the legacy compiler, except for read-only debug dump flags agreed in this plan (`--dump-instances`).
- No global state, no `Any` on hot paths, no string keys on hot paths, no cross-layer pointers. A function that grows
  beyond ~150 lines is split.
- One WP is one PR. It changes at most ~1,500 lines, excluding generated code. It adds the newly passing cases to the
  ratchet, and it keeps the branch naming and commit conventions of the `spice-contribute` skill.
- A WP that needs a design decision not covered here stops and asks. The decision is then added to this document.

### 10.3 Definition of done for a WP

- [ ] The acceptance commands pass, the ratchet is updated, and no ratcheted case regresses.
- [ ] The differential harness shows no new differences in the WP's scope.
- [ ] There are unit tests for new logic, and the layering check and size budgets are green.
- [ ] Its port-log entries are ported.
- [ ] The performance check is within the phase budget (if applicable).
- [ ] This document is updated if the implementation deviates from it.

### 10.4 Parallel streams

After phase 3, two or three streams can work in parallel with little conflict:

- **Sema:** milestones 5a to 5i, in order.
- **Codegen:** 6a onwards, as soon as 5c is done.
- **Platform:** 7.1 and 7.3, mostly independent of sema.

Within phase 5, the milestones after 5c (5d to 5h) touch mostly disjoint files. They can overlap if the shared SIR
definitions are agreed first.

## 11. Risks and mitigations

| # | Risk                                                                                                     | Likelihood | Impact | Mitigation                                                                                                                                                                       |
|---|----------------------------------------------------------------------------------------------------------|-----------|--------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 1 | Byte-identical IR is unreachable in corner cases (instance order, names, constant forms)                  | medium    | high   | The recipe port (8.3). The instance-order diff from 5d onwards, before codegen exists. Legacy bugs are reproduced first and fixed as recorded deviations (8.8). Decision D1.                                                            |
| 2 | Diagnostic order diverges (which error is "first")                                                       | medium    | high   | Ported visit order and bail-outs. Diagnostic-producing analyses run inline (5.9). The legacy checkpoint schedule (8.4). Mutation-based differential testing (5h).               |
| 3 | The legacy compiler keeps changing (moving target)                                                       | high      | medium | The port log, the ratchet, decision D4.                                                                                                                                          |
| 4 | Stage0 cannot compile an idiom or has a bug in it                                                        | medium    | medium | Spikes in phase 1. Stay close to the idioms legacy already uses. Stage0 0.30.2 (D3), bumped again if needed.                                                                                              |
| 5 | Performance regression from SIR construction and side tables                                            | low       | medium | Per-phase budgets measured against legacy. Arenas per module, SIR freed after emission, compact nodes.                                                                            |
| 6 | The migration stalls halfway                                                                             | medium    | high   | Legacy stays production until cutover, so stopping at any gate is safe. Phase 0-1 tooling (harness, ratchet, layering checker) is useful on its own. Phase gates make progress measurable. |
| 7 | Behavior that no test covers changes unnoticed                                                          | medium    | medium | The corpus diff over the std, the compiler sources, the docs examples and the mutations. The bootstrap fixed point.                                                              |
| 8 | Determinism regressions break the bootstrap                                                              | low       | high   | Ids and ordered containers only. The bootstrap in phase 7. Type name disambiguation once, after collection.                                                                       |
| 9 | Double maintenance load during the migration                                                             | high      | medium | Keep phases short. D4 limits new features in legacy during phases 5-6.                                                                                                          |
| 10 | Generated code makes debugging harder                                                                   | low       | low    | Readable, committed output with source markers. The generators are small and tested.                                                                                             |
| 11 | Issue fixes hide unintended differences in the oracle                                                 | medium    | medium | A fix lands only after its component passed the parity gate, in its own WP. Every deviation is listed with its issue and affected cases (8.8). |

## 12. Alternatives considered

| Alternative                                                                                 | Why not (or not now)                                                                                                                                                                                                                                                                  |
|---------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **Refactor the legacy compiler in place** (strangler inside `src/`)                         | The root causes R1-R4 are entangled across the type checker *and* the IR generator. Removing per-manifestation AST state, or the re-derivation in the back end, means replacing both at once. Every intermediate step would need adapters that are thrown away later, and the IR refs allow no intermediate shape anyway. Small isolated cleanups in legacy stay possible. |
| **Clean-room rewrite** with new semantics and regenerated refs                              | It breaks the guardrail "all existing tests still pass" and discards the strongest safety net, the 1,029 cases with exact outputs.                                                                                                                                                    |
| **CFG-based MIR as the only IR below the AST**                                              | It changes the block structure, names and order of the IR, so about 260 IR refs would break. It is planned on top of the SIR in phase 9 instead.                                                                                                                                      |
| **Single uniform AST node struct** (kind + payload slots)                                   | It is compact and removes the boilerplate, but it loses type safety and readability. The boilerplate problem is solved by generation instead (6.6).                                                                                                                                  |
| **Query-based incremental compiler from day one** (salsa-style)                             | Much more infrastructure, and hard to express without capturing closures. Immutable, id-keyed artifacts keep this option open (phase 9).                                                                                                                                               |
| **Long-lived branch or separate repository**                                                | Merge pain with the legacy fixes that keep coming. Trunk-based development in `src-next/` keeps both compilers in one CI.                                                                                                                                                            |

## 13. Decisions

D1-D6 were open in the first version of the plan. On 2026-11-26 the maintainer accepted all recommendations, then
revised D2 (white-box dumps may change) and D6 (`src-next/`), and added D7 (issue fixes in the new compiler) and D8
(a general mechanism for [#1812](https://github.com/spicelang/spice/issues/1812)). D1 was adjusted to match.

| #  | Question                                                                                                                                                         | Decision                                                                                                                                                                                                                                  |
|----|------------------------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| D1 | **Fidelity policy for refs.** Must every ref stay byte-identical during the migration, including legacy bugs?                                                    | **Yes, for all observable outputs.** Program output and exit codes, diagnostics, warnings, IR, assembly, formatter and linter output stay byte-identical to legacy until cutover. The exceptions are the white-box dumps (D2) and the recorded deviations of issue fixes (D7). Legacy bugs found during the port are reproduced first and then fixed like an issue (8.8). |
| D2 | **White-box dumps.** `syntax-tree.dot`, `symbol-table.json`, `type-registry.out`, `dependency-graph.dot` and `cache-stats.out` serialize compiler internals. Must they stay identical? | **No, they may change.** The new compiler dumps its own data model in a documented, deterministic format. Until cutover the new refs are `-next` variants, and at cutover they replace the legacy refs (8.6). |
| D3 | **Bump stage0** to a release that contains [#1864](https://github.com/spicelang/spice/pull/1864) (parameter names in interface signatures) and [#1881](https://github.com/spicelang/spice/pull/1881) (`T&&`, `move`) before phase 1? | **Yes.** 0.30.2 contains both. The bump is [#1887](https://github.com/spicelang/spice/pull/1887), which also re-enables the move ctors of the std linked lists and trees. The new code can use move semantics from the start. |
| D4 | **Legacy feature policy** during phases 5 and 6.                                                                                                                 | Bug fixes always. New language features only if small, or if implemented in both compilers in the same PR. Larger features wait for cutover.                                                                                            |
| D5 | **Boilerplate generators** in Python (`tools/gen/`).                                                                                                             | **Yes**, for the AST, SIR, diagnostics and operator tables, with the output committed (6.6).                                                                                                                                              |
| D6 | **Location of the new tree.**                                                                                                                                    | `src-next/`, a top-level directory next to `src/`, on `main`, with its own `spice.toml`, built as `build/spice-next`. At cutover it replaces `src/`. |
| D7 | **Open GitHub issues.** Fix them in the legacy compiler or in the new one?                                                                                        | **In the new compiler**, each after the parity gate of the component that owns it, as a recorded deviation (8.8). The legacy compiler gets no fixes for them. |
| D8 | **Approach for [#1812](https://github.com/spicelang/spice/issues/1812)** (payload of `Result` and `Optional` in the error or empty state): special-case the two std types in the compiler, or add a general way to opt a field out of automatic construction, copying and destruction? | **The general mechanism.** A struct can mark a field as having a manual lifetime, comparable to a member of a C++ union: the implicit members and the preambles neither construct, copy nor destruct it, and the struct manages it itself. It lives in `sema/members` and `sema/lower`, so the compiler hard-codes no std types. The syntax and the exact rules are specified in a design note (`media/specs/manual-field-lifetime.md`) in WP 5j and reviewed before the implementation. `Result` and `Optional` adopt it once a stage0 compiler supports it, i.e. after cutover (phase 9). |

## Appendix A: legacy to new mapping

Every legacy file has exactly one primary destination, so nothing is forgotten. Parts that move elsewhere are listed in
the third column.

| Legacy file                                         | Primary destination                         | Parts that move elsewhere                                                                                                   |
|-----------------------------------------------------|---------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------|
| `main.spice`                                        | `driver/main`, `driver/commands`             |                                                                                                                               |
| `driver.spice`                                      | `driver/cli`, `driver/options`               | run-binary → `driver/commands/run`                                                                                          |
| `source-file.spice`                                 | `driver/pipeline` (scheduler)                | graph → `modules`; name registry → `sema/names`; LLVM state → `codegen/llvm/codegen-unit`; dumps → observers; semantic checks (allocator, OS imports, export collisions) → `sema` |
| `compiler-pass.spice`                               | removed                                      | scope tracking → `FnCheckContext`, `FnEmitContext`                                                                          |
| `global/global-resource-manager.spice`              | `driver/context`                             | arenas → owners; caches → `sema`; freestanding hooks → `sema/model` (program-level declarations)                            |
| `global/compile-stats.spice`                        | `driver/stats`                               |                                                                                                                               |
| `global/runtime-module-manager.spice`               | `modules/runtime`                    |                                                                                                                               |
| `global/type-registry.spice`                        | `sema/types/type-store`                      |                                                                                                                               |
| `global/type-name-disambiguator.spice`              | `sema/types/type-printer`                    |                                                                                                                               |
| `reader/*`                                          | `source`                                     |                                                                                                                               |
| `lexer/*`                                           | `syntax/lexer`                               | error type → `diag`                                                                                                         |
| `parser/parser.spice`                               | `syntax/parser/*`                            | literal values → `syntax/literal`, `sema/consteval`; type ids → `sema/collect`                                              |
| `ast/ast-nodes.spice`                               | `syntax/ast` (generated)                     | `getCompileTimeValue`, `hasCompileTimeValue` → `sema/consteval`; `returnsOnAllControlPaths` → `sema/check/control-flow`; `customItemsInitialization`, `resizeToNumberOfManifestations` → removed; `getErrorMessage` → `source`; per-manifestation data → SIR |
| `ast/abstract-ast-visitor-intf.spice`               | `syntax/ast/visitor` (generated)             |                                                                                                                               |
| `ast/attributes.spice`                              | `sema/collect/attributes` (names, table, reading; decision of 4.3b: the parser needs no names) |                                                                                                                 |
| `importcollector/import-collector.spice`            | `modules/resolve/import-resolver`, `modules/loader`  | module attributes → `modules/attributes`                                                                                    |
| `symboltablebuilder/symbol-table-builder.spice`     | `sema/collect`                               | local scopes → `sema/check` (built during checking)                                                                         |
| `symboltablebuilder/scope*.spice`, `symbol-table*.spice` | `sema/names`                            | `collectWarnings` → `sema/warnings`; `getVarsGoingOutOfScope` → `sema/lower/drop-elaboration`; `deepCopyScope` → removed      |
| `symboltablebuilder/capture.spice`                  | `sema/check/lambda-checker`                  |                                                                                                                               |
| `symboltablebuilder/lifecycle.spice`                | `sema/lifetime`                              |                                                                                                                               |
| `symboltablebuilder/{type, type-chain, qual-type, type-qualifiers, super-type}.spice` | `sema/types`  | `toLLVMType` → `codegen/llvm/type-lowering`; size, align, offset → `codegen/target` behind `ITargetLayout`; `getStruct` etc. → `sema/instantiate`; `isTrivially*` → `sema/members`; std type predicates → `sema/model/well-known` |
| `model/*`                                           | `sema/model`                                 | `vTableData` → `codegen/llvm/vtable-emitter`; `getMangledName` → `codegen/mangle`                                           |
| `typechecker/type-checker.spice`                    | `sema/check/*`                               | declaration preparation → `sema/collect`, `sema/resolve`; default members → `sema/members`; lifetime → `sema/lifetime`; desugaring → `sema/lower` |
| `typechecker/function-manager.spice`, `type-matcher.spice` | `sema/overload`                       | instantiation → `sema/instantiate`                                                                                          |
| `typechecker/{struct,interface,union}-manager.spice` | `sema/overload/nominal-type-matcher`        | instantiation → `sema/instantiate`                                                                                          |
| `typechecker/op-rule-manager.spice`                 | `sema/model` (generated from `ops.def`)      | ownership side effects → `sema/lifetime`                                                                                    |
| `typechecker/builtin-functions.spice`               | `sema/check/builtin-checker`                 | builtin names → `syntax` (`BuiltinKind`)                                                                                    |
| `typechecker/inline-asm.spice`                      | `sema/check/asm-checker`, `sema/sir/asm-constraints`                     |                                                                                                                               |
| `typechecker/expr-result.spice`                     | `sema/check/typed-expr`                      |                                                                                                                               |
| `typechecker/post-type-checking-verifier.spice`     | `sema/sir/verifier`                          |                                                                                                                               |
| `irgenerator/ir-generator.spice`                    | `codegen/llvm/*` emitters                    | semantic decisions → `sema` (see R4)                                                                                        |
| `irgenerator/op-rule-conversion-manager.spice`      | `codegen/llvm/op-emitter`                    | rule selection → `sema/model` (`OpRuleTable`)                                                                                    |
| `irgenerator/abi-info.spice`                        | `codegen/abi`                                |                                                                                                                               |
| `irgenerator/name-mangling.spice`                   | `codegen/mangle`                             |                                                                                                                               |
| `irgenerator/debug-info-generator.spice`, `metadata-generator.spice` | `codegen/llvm/debug-info-emitter`, `metadata-emitter` |                                                                                        |
| `irgenerator/std-function-manager.spice`            | `codegen/llvm/runtime-decls`                 |                                                                                                                               |
| `irgenerator/llvm-expr-result.spice`                | `codegen/llvm/emitted-value`                 |                                                                                                                               |
| `iroptimizer/*`                                     | `codegen/opt`                                |                                                                                                                               |
| `objectemitter/*`                                   | `codegen/emit`                               |                                                                                                                               |
| `linker/*`                                          | `link`                                       |                                                                                                                               |
| `formatter/*`                                       | `tools/format`                               |                                                                                                                               |
| `linter/**`                                         | `tools/lint`                                 |                                                                                                                               |
| `visualizer/ast-visualizer.spice`                   | `syntax/ast/dot-printer`                     |                                                                                                                               |
| `visualizer/dependency-graph-visualizer.spice`      | `tools/viz`                                  |                                                                                                                               |
| `exception/*`                                       | `diag`                                       |                                                                                                                               |
| `util/compiler-warning.spice`                       | `diag`                                       |                                                                                                                               |
| `util/compile-progress.spice`                       | `driver/progress`                            |                                                                                                                               |
| `util/*` (others)                                   | `base`                                       |                                                                                                                               |

## Appendix B: SIR node catalog

Every node has a header `{SirKind kind; SirId id; QualType valueType; Span span; flags}`. The children are SIR ids. The complete
definition lives in `sema/sir/sir.def`.

Differences of the implemented definition (WP 5a.1) from the list below:

- The header has the node `id`, and `type` is called `valueType`, because `type` is a keyword.
- `Const` holds a `ConstId` into the constant table that `sema/consteval` fills, and `ErrPropagate` holds the `resultType`.
- `Arg`, `FieldInit` and `CaptureInit` are nodes of their own, and a `Case` node holds the values and the body of a switch case.
- `Foreach` carries the protocol as the fields `isValid`, `get`, `getIdx`, `next`, `itemBinding` and `itemCtor` (the copy constructor of the item), and the index as the child `idxDecl` (5g.4).
- `Break`, `Continue` and `Fallthrough` refer to their target through a field that is no child, so the traversal has no cycle.
- `Break` and `Continue` have the field `times` (the count of `break 2`), because the loop that is meant does not exist when the statement is checked. The target is set by `sema/lower`.
- The ids of the entities of a body (`LocalId`, `TempId`, `FieldIndex`, `ConstId`, `StringId`, `OpRuleId`) live in `sema/model/body-ids`, because the
  tiers below `sema/sir` have to name them.
- The first member of an enum is the default of its field. The `SirVerifier` of 5i reports a required child or enum field that is unset.

**Places and values**

- `LocalRef(local)`, `GlobalRef(global)` (a global variable, or the declaration of a function or procedure that is used as a value, 5f.1), `CaptureRef(index)`, `This`
- `FieldAccess(base, fieldPath)`, where the field path includes composed fields
- `UnionFieldAccess(base, field, tagCheck)`
- `Deref(ptr)`, `AddrOf(place)`, `Index(base, index, boundsCheck)`

**Constants and literals**

- `Const(ConstValue)`, `StringLit(stringId)`, `Nil`
- `ArrayLit(elements, actualSize)`
- `StructLit(structInstance, fieldInits: [Init])`

**Operators and conversions**

- `PrimBinary(OpRuleId, lhs, rhs, rhsFirst)`, `PrimUnary(OpRuleId, operand)`, `IncDec(OpRuleId, place, prefix)`
- `LogicalAnd(lhs, rhs)` and `LogicalOr(lhs, rhs)`, short-circuiting with a per-operand cleanup scope
- `Ternary(cond, then, else, mode: select | branch, perSideCopies)`
- `Cast(ConvKind, expr)` (explicit) and `Convert(ConvKind, expr)` (implicit). The conversion kinds are int resize and
  sign, int↔FP, ptr↔ptr, array decay, struct to interface reference, interface up-conversion, constify and
  string↔`const char*`.

**Assignment and initialization**

- `Assign(kind, lhs, rhs)` with these kinds: `Store`, `CopyAssign(fn)`, `MoveAssign(fn)`, `DtorThenCopy(dtor, copy)`,
  `SelfAssignGuarded(...)`, `StealTemporary`, `Memcpy`.
- `Decl(local, init)` with these init kinds: `Default(ctor?)`, `Zero`, `Direct(expr)`, `Copy(expr, copyCtor)`,
  `Move(expr, moveCtor)`, `Ctor(ctor, args)`.

**Calls**

- `Call(callee: InstanceId, args: [Arg { expr; passing: ByValue | ByRef | ByCopy(ctor) | ByMove(ctor) }], sretTemp?)`
- `VirtualCall(interfaceInstance, slot, receiver, args)`, `FnPtrCall(expr, args)`
- `CtorCall(ctor, targetPlace?, args)`, `NewCall(placement?, args, ctor)`, `OpOverloadCall(fn, operands)`
- `Builtin(BuiltinKind, args)`, `InlineAsm(template, constraints, operands)`

**Temporaries and lifetimes**

- `Temp(tempId, init)`, `ExprScope(expr, cleanups)`
- `Drop(place, dtorInstance)`, `Free(heapPlace)`
- `LifetimeStart(local)`, `LifetimeEnd(local)`

**Errors and lambdas**

- `ErrPropagate(expr, resultInfo, traceOrigin)`
- `Lambda(body, captures: [CaptureInit { source; mode }])` (the body is an id in the table of the bodies, a lambda has no function instance, decision of 5f.3)

**Statements**

- `Block(locals, statements, exitCleanups, unsafe)`, `ExprStmt(expr)`
- `If(cond, then, else, foldedBranch)`
- `While(cond, body)`, `DoWhile(body, cond)`, `For(init, cond, step, body, headCleanups)`
- `Foreach(iteratorInit, idxDecl, protocol: { isValid, get or getIdx, next }, itemBinding, itemCtor, body, headCleanups)`
- `Switch(expr, cases, default, coversAllEnumItems)`
- `Break(target, cleanups)`, `Continue(target, cleanups)`, `Fallthrough(target)`
- `Return(value, mode: Direct | Sret | CopyToSret, cleanups)`
- `Assert(cond, messageStringId)`, `Unreachable`

## Appendix C: glossary

| Term                | Meaning                                                                                                                                         |
|---------------------|---------------------------------------------------------------------------------------------------------------------------------------------------|
| Manifestation       | The legacy term for a concrete substantiation of a generic or optional-parameter declaration. It is called **instance** in the new design.       |
| Instance            | `(DeclId, [TypeId])` → `FunctionInstance`, `StructInstance`, `InterfaceInstance` or `UnionInstance`, created on demand and memoized.             |
| SIR                 | Spice IR, the typed intermediate representation of the new compiler: a structured, fully explicit body per function instance. It is the only input of codegen besides the model. |
| Round               | One iteration of the instance worklist. It mirrors one legacy re-visit, without re-checking anything.                                            |
| Checkpoint          | A point in the scheduler where pending fatal or hard diagnostics stop the pipeline, or where soft errors are flushed. It is placed where the legacy compiler aborted. |
| Recipe              | The exact sequence of LLVM builder calls the legacy compiler emits for a construct. It is ported to keep the IR byte-identical.                  |
| Oracle              | The legacy compiler, used by the differential harness as the reference until cutover.                                                           |
| Ratchet             | `test/next-ratchet.txt`: the test cases that pass with `spice-next` and must not regress.                                                       |
| Deviation           | An intended difference from the legacy output, caused by fixing a GitHub issue in the new compiler. It is listed with its issue and the affected cases in `compiler-reimplementation-deviations.md`, and its changed refs are `-next` variants until cutover. |
| White-box dump      | A dump of compiler internals (`--dump-ast`, `--dump-symtab`, `--dump-types`, `--dump-dependency-graph`, `--dump-cache-stats`). Its refs may change (D2). |
| `-next` variant     | A ref file such as `ir-code-next.ll`, that `run-tests.py --variant next` prefers over the base ref. It holds the expected output of the new compiler where it intentionally differs. |
| `next-only`         | A control file that marks a test case, which only the new compiler passes. `run-tests.py` runs it only with `--variant next`. |
| Façade              | The public entry file of a component. It is the only file other components may import.                                                          |

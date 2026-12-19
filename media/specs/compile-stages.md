# Compile stages design document

The compiler is organized in stages with one artifact each. A stage reads the artifacts of the earlier stages and produces
its own. It never writes into an earlier artifact. Every semantic decision is made once, in the semantic analysis, and
the later stages consume it. The layering rules are checked by `tools/check_layering.py`.

## Overview

```mermaid
graph TD;
    CLI-->
    Loader["Loader (lexer, parser, import discovery)"]-->
    ModuleGraph-->
    Collect["Declaration collector"]-->
    Names["Name merge"]-->
    Prepare["Declaration preparer (signatures, layouts)"]-->
    Check["Body checker (SIR)"]-->
    Finalize["Warnings, export check"]-->
    Lower["Lowering (drop elaboration, implicit members)"]-->
    Verify["SIR verifier (debug builds)"]-->
    Codegen["Code generator (SIR to LLVM IR)"]-->
    Optimizer["IR optimizer"]-->
    Emitter["Object emitter"]-->
    Linker;

    Codegen-->
    PreLink["Pre-link optimizer"]-->
    BitcodeLinker["Bitcode linker"]-->
    PostLink["Post-link optimizer"]-->
    Emitter;

    Check-->Runtime{"Runtime module needed?"}
    Runtime-- yes -->Loader
```

The AST dump, the symbol table, type registry, instance and SIR dumps, the dependency graph and the stage timers are
**observers** of the artifacts. They are not part of the stages.

## Compile stages in detail

1.  **Lexer** <br>
    Input/Output: Source text -> Tokens <br>
    Note: Splits the source input into tokens (hand-written, `src/syntax/lexer/`). Positions are `Span`s (file id plus
    byte offsets). Line and column are computed on demand from the line table of the `SourceManager`.

2.  **Parser** <br>
    Input/Output: Tokens -> AST <br>
    Note: Hand-written recursive descent parser (`src/syntax/parser/`). It creates the nodes of the module in an
    `AstStore` (`src/syntax/ast/`, generated from `ast.def`) and keeps only syntactic facts. Literal values, types and
    scopes are not part of the AST.

3.  **Module loader** <br>
    Input/Output: Root file -> modules (AST per module) and the `ModuleGraph` <br>
    Note: Resolves the imports of every module (`src/modules/resolve/`), loads the imported modules from a worklist and
    processes module attributes. Cyclic imports are allowed. The `ModuleGraph` knows the strongly connected components and
    provides the orders (post-order for the back end). Runtime modules, which the body checker requests on demand, enter the
    loader in the same way.

4.  **Declaration collector** <br>
    Input/Output: AST -> declarations <br>
    Note: Per module, once its AST exists. Creates the declarations (functions, structs, interfaces, enums, aliases,
    globals, generic parameters) and the module scope (`src/sema/collect/`), without types.

5.  **Name merge** <br>
    Input/Output: Module scopes -> export tables merged into the scopes <br>
    Note: Once every reachable module is collected, the exported names of the imports are merged into each module, so a file
    in an import cycle sees the names of its cycle peers. A file's own names take precedence over imported names of the
    same name. See [imports design](./better-imports.md).

6.  **Declaration preparer** <br>
    Input/Output: Declarations -> signatures, struct layouts, implicit members <br>
    Note: Resolves type expressions, function signatures and struct layouts in the order of the strongly connected
    components (`src/sema/resolve/`, `src/sema/members/`). A struct that is referenced across a cycle before it was prepared
    is given its type on demand.

7.  **Body checker** <br>
    Input/Output: AST + declarations -> SIR per function instance <br>
    Note: Checks the bodies (`src/sema/check/`) in rounds over a worklist of function and struct instances (generics are
    monomorphized here, `src/sema/instantiate/`). It does overload resolution (`src/sema/overload/`), constant
    evaluation (`src/sema/consteval/`) and the lifetime checks (`src/sema/lifetime/`). The result is the typed,
    explicit SIR (`src/sema/sir/`): conversions, copies, moves and the chosen callee are nodes of the SIR, so the code
    generator makes no decisions. A strongly connected component is iterated to a fixpoint.

8.  **Finalization** <br>
    Input/Output: Declarations + SIR -> warnings, export check <br>
    Note: Reports the soft errors and the unused-symbol warnings (`src/sema/warnings/`) and checks that no two definitions
    of the program are exported under one linker name.

9.  **Lowering** <br>
    Input/Output: SIR -> SIR <br>
    Note: Elaborates the drops (destructor calls for the end of scopes and temporaries) and generates the bodies of the
    implicit members (`src/sema/lower/`).

10. **SIR Verifier** *(debug builds only)* <br>
    Input/Output: SIR -> SIR <br>
    Note: Asserts that the lowered SIR is complete before the code generation begins: no gaps in the child nodes and a
    resolved callee for every call. A problem is reported as an internal compiler error. Compiled out in release builds.

11. **Code generator** <br>
    Input/Output: SIR -> LLVM IR (one module per source module) <br>
    Note: Emits the IR of a module (`src/codegen/llvm/`) from the SIR, the type store and the declarations. It does no
    lookups: it only reads what the semantic analysis decided. References to symbols of other modules are emitted as
    declarations.

12. **IR Optimizer** <br>
    Input/Output: IR -> IR <br>
    Note: Uses the stated optimization level to call the LLVM optimizer (`src/codegen/opt/`). In case of -O0, the IR
    Optimizer is not invoked. With LTO, the pre-link optimizer, the bitcode linker and the post-link optimizer run
    instead. With ThinLTO (`-lto=thin`), every module runs the thin pre-link optimizer and is serialized to bitcode, and the
    ThinLTO code generator imports, optimizes and emits all modules at once (`src/driver/pipeline/back-end-thin-lto.spice`).

13. **Object Emitter** <br>
    Input/Output: IR -> Object file <br>
    Note: Calls LLVM or TPDE to emit an object file from the generated IR (`src/codegen/emit/`).

14. **Linker** <br>
    Input/Output: Object files -> executable, library or archive <br>
    Note: Builds the command line of the external linker or archiver per platform and runs it (`src/link/`).

The `Scheduler` (`src/driver/pipeline/scheduler.spice`) runs these stages for a compilation and owns the checkpoints
where the diagnostics stop the pipeline. The `DiagnosticEngine` (`src/diag/`) collects the diagnostics of all stages and
decides when the compilation has to stop: lexer, parser and fatal semantic errors stop at once, hard semantic errors stop
at the next checkpoint, and soft errors are collected and reported together at the end of the preparation of the
declarations and of the body checks. A stage never prints or exits.

## Order of execution for multiple source files

Source file A imports B and C.

1. Lexer and parser for A
2. Import discovery for A. B and C are loaded from the worklist:
   1. Lexer and parser for B
   2. Lexer and parser for C
3. The declaration collector runs for every module once its AST exists (A, B and C)
4. Once all modules are collected, the name merge runs over the module graph
5. The declaration preparer runs for B, C and A, in the order of the strongly connected components
6. The body checker runs the rounds over the instances of all modules, B and C before A. A request for a runtime module
   loads and prepares it in the middle of this stage
7. Finalization (warnings, export check), lowering and the SIR verifier (debug only) run for all modules
8. The code generator, the IR optimizer and the object emitter run for B, then C, then A (post-order of the module
   graph, dependencies first). The jobs can run on a thread pool, see [parallel-backend.md](./parallel-backend.md)
9. The linker runs once for the object files of all modules, in the order of the post-order

The dumps hook in behind the stage that produces their data: `--dump-ast` behind the parser, `--dump-dependency-graph`,
`--dump-symtab`, `--dump-types`, `--dump-instances` and `--dump-sir` behind the semantic analysis, `--dump-ir`,
`--dump-assembly` and `--dump-object-file` in the back end. `--abort-after-dump` ends the compilation after the first dump.

## Circular imports

The module graph may contain cycles, because two source files are allowed to import each other (directly or
transitively). The stages are built for that:

- The loader loads every module once, from a worklist, so a cycle needs no special handling there.
- The names of the imports are merged in a dedicated pass after every module is collected, so a file in a cycle sees the
  fully built exports of its cycle peers. A file's own symbols still take precedence over imported symbols of the same name.
- A struct or interface that is referenced across a cycle before it has been prepared is given its type on demand (an
  implicit forward declaration). The full definition, the fields and the instances are filled in when it is prepared.
- The preparer and the body checker treat a strongly connected component of the module graph as a unit: a file does not
  wait for its cycle peers, and the component is iterated to a fixpoint instead of relying on a strict topological order.

## Note for parallelization

The last three steps (code generator, IR optimizer, object emitter) are executed for every module individually and
independently of the other modules, so they run in parallel. See [parallel-backend.md](./parallel-backend.md) for the
details.

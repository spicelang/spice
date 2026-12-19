# Parallel back end design document

The back end runs one job per module, spread over a thread pool sized by the `--jobs`/`-j` cli option. This document
describes that design and the synchronization it relies on.

## Why the back end

The compiler pipeline (see [compile-stages.md](compile-stages.md)) has two phases:

- **Front end and semantic analysis** — loader (lexer, parser, imports), declaration collector, name merge, declaration
  preparer, body checker, lowering
- **Back end** — code generator, IR optimizer, object emitter

Only the back end is embarrassingly parallel across modules:

- Every back end job owns its `llvm::LLVMContext`, `llvm::Module` and builders (`CodegenUnit`, `src/codegen/llvm/`). Two
  modules therefore never touch the same LLVM data structure.
- References to symbols of other modules are emitted as *declarations* into the local module. No job reads the IR of
  another one.
- The code generator performs no lookups and makes no decisions: it reads the SIR, the declarations and the type store,
  which are all complete and read-only once the semantic analysis is done.

The front end and the semantic analysis are not parallelized: the loader discovers modules while it runs, and the body
checking is a fixpoint iteration over a module graph that may contain cycles. The architecture enables parallelizing them
later, but the parallelization stops at
the back end today.

## Design

```
runBackEnd()                                          [main thread]  src/driver/pipeline/back-end.spice
 ├─ getPostOrder(graph, root)                         the worklist: every module after the modules it imports
 ├─ planObjectFiles(...)                              the object file path of every module, decided up front
 ├─ createObjectDirectories(...)                      before the first job starts
 ├─ for each module: runModuleBackEnd(i)              [worker threads, via the std ThreadPool]
 │    ├─ code generator   (SIR -> LLVM module)
 │    ├─ IR optimizer
 │    └─ object emitter
 └─ for each module: mergeResult(i)                   [main thread, in the order of the worklist]
      └─ timers, warnings, error, linkRequest.addObjectFile(...)
```

The worklist is a post-order walk of the module graph, dependencies before dependants. A cyclic import is visited once.
It is the unit of scheduling, and the order it defines is the order in which the results are merged.

A job writes only into the `BackEndResult` slot of its own index (`IBackEndJobs.run(index)`). It prints nothing and
reports nothing to the diagnostic engine. Everything it produced — stage times, warnings, the failure — is merged by the
main thread afterwards.

### Utilities

- `std/os/thread-pool` — the jobs are enqueued, the pool is started and `join()` returns once the queue is drained and
  all workers have exited. The pool is created per back-end run, so a `-j 1` build never spawns a thread. If the worker
  threads cannot be started, no job ran, and the back end runs the jobs one after the other.
- `src/base/concurrency.spice` — `ParallelSection` and `ConditionalLock`. `ConditionalLock` only takes its mutex while a
  `ParallelSection` is active. The type store sits on the hottest paths of the single-threaded semantic analysis, where
  an unconditional lock would be pure overhead. Outside of a parallel section the lock degrades to a load of a global
  plus a well-predicted branch. The mutexes are the `RecursiveMutex` of the std (`std/os/recursive-mutex`). The
  `ParallelSection` is entered before the worker threads start and left after all of them were joined.

Spice has no exceptions. A failing job does not stop the others: it records its failure in its result slot, and the main
thread reports the failure of the first failing module in worklist order, so the reported error does not depend on the
scheduling.

### Job count

`getCompileJobCount` (`src/driver/stats/compile-stats.spice`) resolves the cli option:

| `-j` value    | Result                                                   |
|---------------|----------------------------------------------------------|
| `0` (default) | the number of CPU cores, or 1 if it cannot be determined |
| `1`           | serial back end, no threads are spawned                  |
| `n > 1`       | `n` workers                                              |

The job count is additionally capped at the number of modules.

### When the back end stays serial

`shouldRunBackEndInParallel` decides:

- **Full LTO** (`-lto`). All modules share one LTO context and module, and the bitcode linker merges the modules of all
  files (`src/driver/pipeline/back-end-lto.spice`). Parallelizing this requires every module to get its own context,
  with the modules moved into the LTO context explicitly. ThinLTO (`-lto=thin`) does not stay serial, see below.
- **Dump modes** (`-ir`, `-s`, `--dump-object-file`). Their output goes to the console/output dir and its ordering is
  part of what the user reads. `--abort-after-dump` also expects to stop the pipeline at a well-defined point.
- **Single module**, since there is nothing to overlap.

### ThinLTO

`-lto=thin` has its own back end (`src/driver/pipeline/back-end-thin-lto.spice`), which is parallel because every module
keeps a context of its own. The job of a module generates the IR, runs the `thinlto-pre-link<Ox>` pipeline (and the
sanitizer passes, which cannot run later), and serializes the module to bitcode with its module summary into the slot of
its index. The jobs share nothing else. Then the main thread hands the bitcode of all modules, in the order of the
worklist, to `llvm::ThinLTOCodeGenerator` of the `llvm` package. The generator builds the combined index, imports the
called functions into every module, optimizes the modules with the post-link pipeline on its own thread pool (its size
cannot be limited, `--jobs` applies to the jobs of the modules only) and emits one object file per module, which
the back end writes to the planned object paths. The symbols that a module defines with external linkage are preserved,
so the objects stay compatible with what the linker and the C code expect; ThinLTO gains the cross-module inlining, but
does not internalize the symbols of the modules. The dump modes run the jobs serially, like without LTO, and
`--dump-assembly` is rejected, because the generator emits the objects.

## Shared state

Everything the back end touches outside its own job:

### Read-only during the back end

| State                                                 | Written by                    |
|-------------------------------------------------------|-------------------------------|
| AST and SIR stores, declarations, instances, scopes   | front end, semantic analysis  |
| `TypeStore` (the types that exist after the checking) | semantic analysis             |
| `ConstPool`                                           | semantic analysis             |
| The operator rule table                               | generated constant data       |

### Synchronized

| State                                    | Why it is reachable concurrently                                                 | Synchronization                         |
|------------------------------------------|----------------------------------------------------------------------------------|-----------------------------------------|
| `TypeStore.intern`                       | Lowering a type can derive a pointer or reference type and insert it into the store | `ConditionalLock` on a dedicated mutex  |
| `NameDisambiguator.claim` (`typeNames`)  | Mangling can claim the name of a type                                            | `ConditionalLock` on a dedicated mutex  |

The type names are ranked by their type ids once, after the declarations are collected (`typeNames.finalize()`), so the
suffix of a name does not depend on the order in which the back end claims names. The lookup caches of the legacy
managers do not exist in the new compiler.

### Kept off the worker threads

The order of the object files on the link command line must not depend on the scheduling. A job therefore only records
its object file path in its result slot, and the main thread adds it to the `LinkRequest` in worklist order.

## Determinism

A parallel build produces byte-identical output to a serial one:

- The **linker input order** follows the worklist, because the results are merged on the main thread in that order.
- **Per-module output** (warnings, stage times, the failure) lives in the result slot of the module, so the scheduling
  cannot affect it.
- **Object file paths** are decided before the first job starts (`src/driver/pipeline/object-paths.spice`). Every module
  other than the main module gets the path of its source file below its root as the object file name
  (`<outputDir>/a/util.o`, `<outputDir>/b/util.o`, `<outputDir>/std/text/print.o`), so two source files with the same file
  name in different directories do not collide, and no job takes part in the decision. The directories are created on the
  main thread before the jobs start. (The legacy compiler numbered the second `util.o` as `util-2.o` under a mutex,
  depending on the order in which the files were created.)

## Testing

- `--test-mode`, which the test runner uses, compiles with `-j 1`. The test cases are already spread over processes by
  `test/run-tests.py`, so an additional intra-process parallel back end would only oversubscribe the machine, and the
  reference outputs stay strictly deterministic this way. Test cases can still opt into the parallel back end with a
  `// TEST: -j <n>` header (e.g. `irgenerator/imports/success-parallel-backend`).
- The races are best flushed out with a compiler built with `--sanitizer=thread`, on a project with many imports.

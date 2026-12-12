# Parallel back end design document

The back end runs one pipeline per source file, spread over a thread pool sized by the `--jobs`/`-j` cli option. This
document describes that design and the synchronization it relies on.

## Why the back end

The compiler pipeline (see [compile-stages.md](compile-stages.md)) has three phases per source file:

- **Front end** — lexer, parser, import collector, symbol table builder
- **Middle end** — type checker (pre + post)
- **Back end** — IR generator, IR optimizer, object emitter

Only the back end is embarrassingly parallel across source files:

- Every `SourceFile` owns its own `llvm::LLVMContext`, `llvm::IRBuilder`, `llvm::TargetMachine` and `llvm::Module`. Two
  source files therefore never touch the same LLVM data structure.
- References to symbols of other source files are emitted as *declarations* into the local module. No source file reads
  the IR of another one.
- The AST, the symbol tables and the type registry are inputs to the back end, and are fully populated once the middle
  end is done.

The front end is not parallelized as easily, because the import collector discovers dependencies while it runs and files
feed symbols into each other. The middle end is a fixpoint iteration over a dependency graph that may contain cycles.
Both are worth a separate look; the parallelization stops at the back end.

## Design

```
runBackEnd()                                          [main thread]
 ├─ collectBackEndSourceFiles()                       flatten the dependency graph, dependencies first
 ├─ for each source file: runBackEndForThisFile()     [worker threads, via the std ThreadPool]
 │    ├─ runIRGenerator()
 │    ├─ runDefaultIROptimizer()
 │    └─ runObjectEmitter()
 └─ for each source file: concludeCompilation()       [main thread, deterministic order]
      └─ linker.addEmittedObjectFile(objectFilePath)
```

`collectBackEndSourceFiles` walks the dependency graph depth-first, dependencies before dependants, and marks every file
it visits so that a cyclic import (which resolves to the same `SourceFile` instance) is only collected once. The
resulting worklist is the unit of scheduling; the order it defines is what the serial phases replay.

### Utilities

- `std/os/thread-pool` — the back-end tasks are enqueued, the pool is started and `join()` returns once the queue is
  drained and all workers have exited. The pool is created per back-end run, since its workers do not outlive a batch
  anyway, so a `-j 1` build never spawns a thread.
- `src/util/concurrency.spice` — `ParallelSection` and `ConditionalLock`. `ConditionalLock` only takes its mutex while a
  `ParallelSection` is active. The process-wide caches it protects sit on the hottest paths of the (single-threaded) front
  end and middle end, where an unconditional lock would be pure overhead; outside of a parallel section the lock degrades
  to a load of a global plus a well-predicted branch. The type registry, the type name disambiguator and the symbol
  registry all use the `RecursiveMutex` of the std (`std/os/recursive-mutex`), which is a superset of the plain mutex
  semantics. Spice only supports globals of primitive type, so the mutexes are owned by the `GlobalResourceManager` (or
  the type registry / type name disambiguator it owns), and the symbol registry mutex is registered via its address, like
  the other process-wide components.

Spice has no exceptions. A failing back-end pass aborts the compilation on its worker thread, which ends the process. If
several source files fail concurrently, the first failure is reported, so the reported error can depend on the
scheduling.

### Job count

`GlobalResourceManager.getCompileJobCount()` resolves the cli option:

| `-j` value | Result |
| --- | --- |
| `0` (default) | the number of CPU cores, or 1 if it cannot be determined |
| `1` | serial back end, no threads are spawned |
| `n > 1` | `n` workers |

The job count is additionally capped at the number of source files.

### When the back end stays serial

- **LTO** (`--lto`). All source files share `GlobalResourceManager.ltoContext` and `ltoModule`, and `BitcodeLinker`
  merges the modules of all files. Parallelizing this requires every file to get its own context, with the modules
  moved into the LTO context explicitly.
- **Dump modes** (`-ir`, `-s`, `--dump-obj`). Their output goes to the console/output dir and its ordering is part of
  what the user reads. `--abort-after-dump` also expects to stop the pipeline at a well-defined point.
- **Single source file**, since there is nothing to overlap.

## Shared state

Everything the back end touches outside its own `SourceFile`:

### Read-only during the back end

| State | Written by |
| --- | --- |
| `astNodeAlloc`, `nodeToNodeId` | parser |
| `compileTimeStringValues` | parser, type checker |
| `nextCustomTypeId` | parser |
| `sourceFiles`, ASTs, symbol tables, scopes | front end, middle end |

### Synchronized

| State | Why it is reachable concurrently | Synchronization |
| --- | --- | --- |
| `TypeRegistry.types` | Deriving a type (`QualType.toPtr`, ...) can insert into the registry and invalidate concurrent lookups | `ConditionalLock` on a dedicated mutex |
| `FunctionManager` lookup cache (+ counters) | `FunctionManager` lookups are called by the IR generator (copy ctor lookup) | `ConditionalLock` on `symbolRegistryMutex` |
| `StructManager` / `InterfaceManager` matchers | `Type.toLLVMType` lowers struct/interface types through `QualType.getStruct`/`getInterface`, which mutate lookup caches, manifestation lists and `used` flags | `ConditionalLock` on `symbolRegistryMutex` (recursive, because struct matching recurses into struct and interface matching) |
| `TypeNameDisambiguator.claimedTypeIds` | Reached from the name mangling of types | `ConditionalLock` on a dedicated mutex |
| `ExternalLinkerInterface.linkLibMath` | `OpRuleConversionManager` requests libm linkage while emitting operators | a dedicated mutex |

`GlobalResourceManager.abortCompilation` is only written by the dump logic, which never runs on the worker threads, since
dump modes keep the back end serial.

Lock ordering is always `symbolRegistryMutex` → `TypeRegistry.typesMutex` / the mutex of the `TypeNameDisambiguator`;
the inner locks never acquire the outer one, so there is no cycle.

### Kept off the worker threads

`ExternalLinkerInterface.linkedFiles` defines the order in which object files are passed to the linker, so appending to
it from a worker would make the link command depend on the scheduling. The object emitter therefore only records the
path on the `SourceFile` (`SourceFile.objectFilePath`), and `concludeCompilation` registers it.

## Determinism

A parallel build produces byte-identical output to a serial one:

- The **linker input order** follows the worklist, because object files are registered in `concludeCompilation`, which
  the main thread drives over that list.
- **Per-file compiler output** (`compilerOutput.irString`, `asmString`, timings, warnings) lives on the `SourceFile`, so
  the scheduling cannot affect it.

### Known limitations

`TypeNameDisambiguator` hands out a suffix based on the order in which type names are *claimed*. In practice every
struct/interface name is claimed while the type checker builds signatures and diagnostics, so the back end only reads
back existing claims. A name claimed for the very first time during back-end name mangling gets a scheduling-dependent
index — consistent within one compilation, but possibly different between runs. Ranking claimants by type id over the
complete, front-end-known set of types would remove this residual nondeterminism.

Two source files with the same file name in different directories would map to the same object file path
(`outputDir / filePath.filename()`). Legacy avoids the collision with `GlobalResourceManager.reserveObjectFileStem`, which
numbers the second file (`util.o`, `util-2.o`) under a mutex; the number depends on the order in which the files are
created. The new compiler gives each module the path of its source file below its root as the object file name
(`<outputDir>/a/util.o`, `<outputDir>/b/util.o`, `<outputDir>/std/text/print.o`), plans all paths before the back end
starts and creates the directories on the main thread, so no worker takes part in the decision (deviations log).

## Testing

- `--test-mode`, which the test runner uses, compiles with `-j 1`. The test cases are already spread over processes by
  `test/run-tests.py`, so an additional intra-process parallel back end would only oversubscribe the machine, and the
  reference outputs stay strictly deterministic this way. Test cases can still opt into the parallel back end with a
  `// TEST: -j <n>` header (e.g. `irgenerator/imports/success-parallel-backend`).
- The races are best flushed out with a compiler built with `--sanitizer=thread`, on a project with many imports.

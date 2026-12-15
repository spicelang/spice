# Technical Specification for compile-time evaluation

> **Status: proposal, decisions of the review are in.** Nothing of this is implemented. Names of diagnostics are
> proposals. The open points are listed in [Open questions](#open-questions).

## Decisions of the review

| # | Question                         | Decision                                                                                                              |
|---|----------------------------------|-----------------------------------------------------------------------------------------------------------------------|
| 1 | Keyword for compile-time functions | None. It is not necessary, because the compiler infers whether a function can be evaluated (decision 2)           |
| 2 | Explicit or inferred             | **Inferred.** Any function can be called in a constant context. It succeeds if the evaluation does not hit an operation that cannot run at compile time |
| 3 | Pointers into the heap in results | **Allowed.** Heap memory that a result points to is promoted to static memory, see [Promotion](#promotion-of-heap-memory) |
| 4 | Fix of the folding rules of the former compiler | **Before the implementation of this spec, as a separate task.** See [Prerequisite](#prerequisite-correct-the-operator-fold-separate-task) |

## Implementation steps

- [ ] Prerequisite (separate task, not part of this spec's phases): correct the operator fold
- [ ] Phase 0: Make the body check demand-driven (`BodyQuery`), without a change of behavior
- [ ] Phase 1: Abstract memory and the interpreter for scalars, structs, arrays, calls and the heap
- [ ] Phase 2: Constant contexts for global initializers, field defaults and `static_assert`
- [ ] Phase 3: Constant images and promotion in codegen (`const` tables, `.rodata`)
- [ ] Phase 4: Constant expressions in the declaration phase (array sizes, `case` labels)
- [ ] Phase 5: Value generic parameters (`Array<T, N>`)
- [ ] Add tests (reference tests, unit tests, differential tests) and docs for each phase

## Motivation

Spice evaluates constant expressions only on the level of literals and operators. Everything else needs the runtime:

- The initializer of a global variable is a literal (`GlobalInit` is decoded from a literal node in
  `src/sema/resolve/decl-prepare.spice`). A lookup table has to be filled by code that runs at program start.
- The size of an array is an integer literal or a global that holds one (`readArraySizeOfGlobal` in
  `src/sema/resolve/type-resolver.spice` reads the literal from the AST node).
- Compile-time checks of invariants (the size of a struct, the range of a constant) have no `static_assert`.
- Generic parameters are types only. A container of a fixed size, a matrix with its dimensions in the type or a
  bit set of `N` bits cannot be expressed.

## What exists today

| Part                   | Where                                         | What it does                                                                               |
|------------------------|-----------------------------------------------|--------------------------------------------------------------------------------------------|
| `ConstValue`           | `src/sema/model/const-value.spice`            | A kind and 64 bits. Narrow values are stored zero-extended, a double as its bit pattern    |
| `ConstPool`, `ConstId` | `src/sema/model/const-pool.spice`             | Interned constants. The SIR node `CONST` holds a `ConstId`                                 |
| Operator folding       | `src/sema/consteval/const-fold.spice`         | `foldBinary` and `foldUnary` over `ConstValue`, with the rules of the former compiler      |
| `isConstant`           | `src/sema/check/typed-expr.spice`             | Flag of a checked expression, `constant` holds the `ConstId`                               |
| `FoldedBranch`         | `src/sema/check/stmt-checker.spice:625`       | An `if` with a constant condition checks only the live branch                              |
| Builtins               | `src/sema/check/builtin-meta.spice`           | `sizeof`, `alignof`, `typeid`, `__is_same`, `__is_heap`, build variables fold to constants |
| Target layout          | `src/sema/types/target-layout.spice`          | Size, alignment and field offsets of every type for the target (`ITargetLayout`)           |
| Global variables       | `src/sema/check/atomic-checker.spice:321`     | A reference is always a `GlobalRef` (a load). The value of a `const` global is not used by the checker |

Constraints that follow from the current design:

1. The bodies are checked in rounds over the modules (`src/sema/check/module-rounds.spice`), a fixpoint, and not on
   demand. A body can only be evaluated if it is checked.
2. Array sizes are resolved by the `TypeResolver` before any body is checked.
3. `const-fold.spice` keeps the rules and the bugs of the former compiler: every operand is read with `asLong`, so the
   `int` -1 compares as 4294967295, and a double is folded as its bit pattern, so there is no floating point
   arithmetic at compile time. This is corrected first, see the prerequisite.

## Goals and non-goals

Goals:

- Evaluate calls of functions, with structs, arrays, pointers into constant memory, loops, recursion and heap
  allocation, at compile time.
- The result of an evaluation is identical to the result of the same code at runtime on the target, including when
  cross-compiling.
- Undefined behavior at compile time is an error with a call chain, never a wrong value and never a crash of the compiler.
- A function that is evaluated at compile time is the same function that runs at runtime. There is no second dialect and
  no annotation.

Non-goals:

- Running arbitrary code at compile time (I/O, `extern` calls that are not intrinsics, threads, inline assembly). A build
  script facility is a different feature.
- Compile-time reflection beyond the existing builtins.
- Making the evaluation fast in the first version. A step limit bounds it, the speed is revisited with measurements.

## Prerequisite: correct the operator fold (separate task)

Decision 4. A task of its own, with its own PR, that lands before phase 0. The interpreter reuses these functions, so it
must not inherit the bugs. Scope:

- Read every operand by its kind: sign-extend the narrow signed kinds (`int`, `short`, `char`, `byte` as declared) and
  zero-extend the unsigned ones, so `-1 < 0` is true and `-1 >> 1` is an arithmetic shift for a signed operand.
- The result kind of an operator is the usual arithmetic conversion of the operand types, and not always `long`.
  The wrap-around of `+`, `-`, `*` happens at the width of the result type.
- A double operand folds with IEEE 754 arithmetic (`float`-like narrowing after each operation), or the operator does not
  fold. Casts between integers and doubles convert the value and no longer keep the bits.
- Shifts by at least the width and divisions by zero stay errors. The `isZeroInKind` special case for double divisors in
  the type checker can be removed.
- Tests: unit tests in `consteval-test.spice` for every operator at every width and kind, reference tests for the
  affected programs. The refs that change (IR dumps of programs that fold a negative narrow value or a double) are
  listed in the PR with the old and the new value.
- No new language feature and no change of the pipeline.

## Design

### Why an interpreter over the SIR

| Option                           | Verdict                                                                                                          |
|----------------------------------|------------------------------------------------------------------------------------------------------------------|
| Interpret the AST                | No. It is untyped, overloads and templates are not resolved                                                      |
| Compile to LLVM and run it (JIT) | No. It breaks cross-compilation (host is not target), it is circular for type-level uses (array sizes are needed before codegen), it cannot detect undefined behavior and a bug in user code can hang or crash the compiler |
| Interpret the SIR                | **Yes.** It is typed and resolved, constructor, copy and destructor calls are explicit after lowering, and the target layout is known |

The interpreter lives in `src/sema/consteval/`, next to the operator folding. It may import only layers below `sema`
(`tools/check_layering.py`). The conversion of a result into an LLVM constant lives in `src/codegen/`, which may import
`sema`.

### Memory model

The `ConstValue` stays for scalars that the checker folds directly (the fast path). The interpreter works on abstract
memory:

```
ConstMemory
  allocations: Vector<Allocation>
Allocation
  id, kind (STACK | HEAP | STATIC | STRING), bytes: Vector<byte>, initialized: bit mask, live: bool
Pointer (a value of 64 bits plus a provenance)
  allocation id, byte offset
```

- Layout of every type (size, alignment, field offsets) comes from `target-layout.spice`, the same source as `sizeof`
  and `offsetof`. The interpreter therefore sees the target's layout, also when it differs from the host's.
- A pointer is an allocation id and an offset. It is never a host address. The null pointer is the allocation id 0.
- Reads of bytes that are not initialized, reads and writes outside of an allocation or of a freed allocation and
  dereferences of a null pointer are errors (`COMPTIME_UB`).
- Casting a pointer to an integer and back, and comparing pointers of different allocations by order, is an error in the
  first version.
- Scalars are stored in the byte order of the target.
- Integers wrap on overflow like at runtime (two's complement). A division by zero is an error. A shift by at least the
  bit width is an error. These are the rules of the corrected fold (prerequisite), the interpreter calls the same
  functions.
- `double` and the narrower floating point types use IEEE 754 arithmetic of the host, with explicit rounding to the
  width of the type after every operation. A host without IEEE 754 binary64 is not supported.

### Evaluator

A tree-walker over a `SirBody`:

- One frame per call: the locals of the body as allocations, the temps of the body (`SirBody.temps`), the arguments.
- Statements return a completion (`NORMAL | BREAK | CONTINUE | RETURN`) with the value of a `return`.
- Scope cleanup, drops and constructor calls are already explicit SIR nodes after `src/sema/lower`, so they are executed
  as they are. Destructors of values that a function owns run at compile time.
- A call evaluates the callee's checked and lowered body. It needs the body to exist, see
  [Demand-driven body check](#demand-driven-body-check).
- A virtual call through an interface reference resolves the vtable entry of the dynamic type, like at runtime.
- Limits (options with defaults): 10 million steps, call depth 512, 256 MiB of allocations. Exceeding a limit is an
  error (`COMPTIME_LIMIT`) with the call chain.

#### Inferred usability

There is no annotation and no separate analysis in the first version. A function can be evaluated if the evaluation
of the call, with the arguments of this call, does not reach an operation that cannot run at compile time. The
operations that cannot run are:

- calls of `extern` functions that are no intrinsic (see below), `syscall`, `asm`, atomics, volatile access and the thread
  functions,
- writes to a mutable global, and reads of a global that is not a fully evaluated `const`,
- the pointer operations that are errors (see memory model).

Consequences, which are accepted:

- **The check is dynamic.** An unsupported operation on a path that the evaluation does not take does not matter. A
  function with a `printf` in a branch that is not taken can be evaluated.
- **An edit inside a body can break a constant that uses the function.** The error is reported at the constant, with
  the call chain as notes, down to the operation (`COMPTIME_UNSUPPORTED`, "in constant evaluation of `f` at ..."). The
  notes make this as local as possible.
- **Evaluation is only triggered by the position of an expression**, see [Constant contexts](#constant-contexts). It is
  never triggered because a call happens to have constant arguments. Otherwise the inferred usability would silently
  change what the compiler does when a body is edited, for example which branch of an `if` is checked.

A static summary per instance ("evaluable", "not evaluable because of X at span") is a possible later addition for
`spice lint` and IDE hints. It is not needed for the semantics and not part of the phases.

#### Intrinsics for external functions

The std containers allocate through the runtime and copy through libc functions, so a `String` or `Vector` could not be
evaluated without them. A fixed table of external symbols that are pure or only touch their arguments is implemented by
the interpreter on its memory model: `memcpy`, `memmove`, `memset`, `memcmp`, `strlen`, `strcmp`, `malloc`, `calloc`,
`realloc`, `free` and the runtime's allocation functions behind `__new`. Any other external symbol is
`COMPTIME_UNSUPPORTED`. Phase 1 starts with an inventory of the externs that `std/data/string` and `std/data/vector`
reach, and the table is exactly that set. Every entry has a differential test (evaluated at compile time against the
real function at runtime).

#### Promotion of heap memory

Decision 3. A result may contain `heap` pointers and pointers to memory that the evaluation allocated, for example the
buffer of a `String` or a `Vector`.

- When the result of an evaluation is stored as a constant (the value of a `const` global, a default value, a value
  argument), every `HEAP` allocation that is reachable from it is **promoted** to a `STATIC` allocation: read-only, with
  the bytes as they are, emitted into `.rodata`. The pointers in the image are relocated to the static allocations.
  The size of images is limited (option, default 16 MiB), exceeding it is `COMPTIME_LIMIT`.
- The runtime never owns promoted memory. The destructor of a constant value is **never run**, neither at program exit
  nor when the constant is read. Global variables have no destructor call at exit today either.
- Using a constant at runtime goes through the copy constructor, which allocates new heap memory and reads the static
  memory. A move out of a `const` global is already rejected (`HEAP_MOVE_FROM_GLOBAL`, #2097), so static memory is
  never freed or written by compiler-generated code. A write through a pointer cast that removes the `const` would write
  to read-only memory. That is undefined behavior like for any `const` object.
- Heap memory that the evaluation allocated and that is not reachable from the result is discarded with the evaluation
  (a leak of the evaluated function is no leak of the program). A later warning is possible.
- `COMPTIME_ESCAPE` remains for pointers to `STACK` allocations and to freed memory in a result: they would dangle.

### Demand-driven body check

The central architectural change. An evaluation of a call needs the callee's body checked and lowered, but the bodies
are checked in module rounds. Phase 0 adds a query to the checker:

```
BodyQuery.require(InstanceId instance) -> RequireResult { READY | CYCLE | ERROR }
```

- `READY`: the body of the instance is checked, lowered and drop-elaborated. If it was not, the query checks it now, in the
  context of its own module, and then returns.
- `CYCLE`: the instance is being checked or evaluated already further up the chain (a constant that needs a function that
  reads the constant). The caller reports `COMPTIME_CYCLE` with the chain.
- `ERROR`: the body has a hard error. The evaluation stops without a second diagnostic.

The query is the same mechanism that `module-rounds.spice` uses per instance. The rounds stay the default order and the
query is the exception. **Phase 0 is a refactoring without a change of observable behavior and has to land first, with
its own tests** (the existing reference tests, `python test/run-tests.py`, must not change). An early spike should
confirm that the checker and the lowering can run for one instance in the middle of another body check (state in
`SemaContext`, the fixpoint of inference inside a body).

### Constant contexts

A *constant context* is a position that needs a value at compile time. Its expression is evaluated with the interpreter
if the scalar fold does not decide it. A failure of the evaluation is an error at that position.

| Context                                  | Phase | Note                                                                   |
|------------------------------------------|-------|------------------------------------------------------------------------|
| initializer of a global variable         | 2     | Today only a literal. The grammar takes an expression, see below       |
| default value of a struct field          | 2     | Today `checkFieldDefault` folds scalars only                           |
| argument of `static_assert`              | 2     |                                                                        |
| `case` label of a `switch`               | 4     | Duplicates are already reported (#2103), now for any constant          |
| array size                               | 4     | Needs the demand-driven query in the declaration phase                 |
| value argument of a generic              | 5     |                                                                        |

Anything else is not a constant context, in particular: the initializer of a local variable (`const` or not), the
condition of an `if` and every other expression in a function body. Such an expression is compiled as it is, and
LLVM may fold it. This keeps the compile-time behavior predictable (see inferred usability above).

Inside a constant context, a reference to a `const` global reads the value from the constant image of that global, so
`const unsigned int N = popcount(0xFFu); const unsigned int M = N * 2u;` works. The same reference outside of a constant
context stays a load (`GlobalRef`), so the IR of existing programs does not change. A `const` global is evaluated on
demand, in the order of its uses, and `COMPTIME_CYCLE` reports a dependency of a global on itself.

**Grammar change of phase 2.** The initializer of a global is a literal today (`node.constant` in `decl-parser.spice`),
which the preparation decodes into a `GlobalInit`. It becomes an expression. A literal keeps its current path (no
interpreter, no new IR). The expression of any other global initializer must evaluate at compile time, and a
non-constant initializer is an error (`COMPTIME_NOT_CONSTANT`, which has the position of the first operation that was
not constant), because there is no dynamic initialization of globals. A non-`const` global with such an initializer is
allowed and gets its initial value from the image.

The array size is the hard case, because the `TypeResolver` runs before the bodies exist. Phase 4 resolves an array size
that is not a literal lazily: the type gets a pending size, and the first use that needs the layout (or the end of the
declaration phase) forces the evaluation through `BodyQuery`. The rules for cycles are the same as above.

### `static_assert`

```spice
static_assert(sizeof<Header>() == 16l, "Header must be 16 bytes");
```

A builtin that is allowed at global scope and in function bodies. The condition is a constant context. A false condition
is an error (`STATIC_ASSERT_FAILED`) with the message, which must be a string literal. It is added to
`src/sema/check/builtins.def` and its generated data, and the global-scope form needs a grammar change.

### Constant images

The result of an evaluation of an aggregate type is a *constant image*: the bytes and pointer relocations of the
allocation, with all relocations pointing into `STATIC` or `STRING` allocations (after promotion). A global with a
constant image is emitted as an LLVM constant by `src/codegen/` (phase 3, with `.rodata` for `const`). Until then, only
globals with a scalar result fold, the other results are the error `COMPTIME_UNSUPPORTED` ("not supported yet"), and
`static_assert` needs scalars only.

### Value generic parameters (phase 5)

```spice
type Array<type T, int N> struct {
    T[N] items
}
```

(The syntax of the template list is a proposal, see open questions.) This is a type-system change and is specified in
its own section once phases 0 to 4 are done. What it requires, to scope the work:

- A type argument can be a constant. The type store interns `Array<int, 4>` by the type and the `ConstValue`.
- Template matching in `src/sema/instantiate/template-match.spice` matches a value parameter by evaluating the
  argument (a constant context) and compares by value. Inference of `N` from `T[N]` of an array argument is a follow-up.
- Name mangling (`media/specs/name-mangling.md`) encodes the value of a value argument. The mangling of nothing that
  exists today changes.
- `typeid` and `typename` include the value.

## Diagnostics

All new diagnostics are added in `src/diag/diagnostics.def` (see the `spice-diagnostics` skill) and have
`exception.out` tests.

| Code                    | When                                                                                       |
|-------------------------|--------------------------------------------------------------------------------------------|
| `COMPTIME_NOT_CONSTANT` | The expression of a constant context does not evaluate to a value (first operation named)  |
| `COMPTIME_UNSUPPORTED`  | An operation that cannot run at compile time (`extern` call, `asm`, mutable global, ...)   |
| `COMPTIME_UB`           | Out-of-bounds access, uninitialized read, null dereference, division by zero, bad shift    |
| `COMPTIME_LIMIT`        | Step, depth, memory or image size limit exceeded                                           |
| `COMPTIME_CYCLE`        | A constant depends on itself through a call or a global                                    |
| `COMPTIME_ESCAPE`       | The result points into stack memory or freed memory                                        |
| `STATIC_ASSERT_FAILED`  | The condition of a `static_assert` is false                                                |

Every error that happens during an evaluation carries notes `in constant evaluation of 'f(...)' at <span>` for each frame
of the call chain, innermost first. The primary span is the operation that failed, so the user sees where the problem is
and not only where the evaluation started.

## Interaction with existing features

- **`FoldedBranch`**: unchanged. The condition of an `if` is not a constant context, so it folds only if the scalar fold
  decides it, as today. A constant of a `const` global is a load there. See open question 4.
- **Builtins** such as `sizeof` stay checker folds. The interpreter calls the same functions when it meets them in a body.
- **Move semantics and drops**: the evaluator executes the drops that the SIR contains, so a function that owns a `heap`
  pointer frees it at compile time.
- **Lambdas** can be called at compile time if their body does not reach an unsupported operation. A lambda that
  captures is a `Lambda` value with captured memory, no special case.
- **Std**: the std needs no change. Functions of the std that reach an unsupported extern outside of the intrinsics are
  not usable at compile time. The inventory of phase 1 shows which ones.
- **Doc tests**: new code examples in `docs/` follow `tools/check_doc_examples.py`. A page `compile-time.md` in
  `docs/docs/language/` documents constant contexts, the inferred usability and the limits.

## Testing

1. **Unit tests** (`*-test.spice` next to the code in `src/sema/consteval/`): memory model (bounds, init mask, provenance),
   every operator at every width, evaluator control flow, limits, promotion.
2. **Reference tests** (see the `spice-add-test` skill) under `test/test-files/`: one success case per constant context,
   and one `exception.out` case per diagnostic.
3. **Differential tests**: a corpus of functions (hashes, sorting networks, bit tricks, small state machines, recursion,
   struct and array manipulation, `String` and `Vector` building) that is evaluated at compile time into a `const` and
   at runtime in `main`, and the program asserts equality of the two. This is the main guard of the rule "same result as
   at runtime". It runs for each supported target of the CI, so it also covers the layout differences. The intrinsics are
   covered the same way.
4. **Fuzzing** (later): random expression trees over the integer and floating point operators, folded by the interpreter
   and compiled at `-O0` and run.
5. **Bootstrap**: the compiler must still reach its fixed point (`python bootstrap.py`). The prerequisite and phase 0 must
   not change the emitted code of the compiler, except where the corrected fold changes a constant (listed in its PR).

## Phases in detail

| Phase        | Scope                                                                                                      | Exit criterion                                                                 |
|--------------|------------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------|
| Prerequisite | Correct operator fold, see above                                                                           | Unit tests, changed refs listed, bootstrap reaches the fixed point             |
| 0            | `BodyQuery`: check, lower and elaborate one instance on demand, with cycle detection                       | All existing tests and the bootstrap unchanged. A unit test that requires an instance from inside another check |
| 1            | `ConstMemory`, evaluator, scalar and aggregate values, calls, heap, extern intrinsics, limits               | Unit tests. An internal driver flag evaluates a named function and prints the result |
| 2            | Global initializers as expressions, field defaults, `static_assert`, `const` global reads in constant contexts, `COMPTIME_*` diagnostics | Reference tests, first differential corpus, docs page |
| 3            | Constant images, promotion, relocations, emission as LLVM constants, floating point results                | A `const` lookup table of 256 entries is in `.rodata` (checked in the IR reference). A `const String` copies at runtime |
| 4            | `case` labels, array sizes through pending sizes                                                           | `int[popcount(0xFFu)]` compiles. Cycle diagnostics                             |
| 5            | Value generic parameters                                                                                   | `Array<int, 4>` and `Array<int, 8>` are different types and mangle differently |

Each phase is its own PR (title format `[Compiler] Description`, see `AGENTS.md`). Phase 2 touches the grammar, so it
follows the `spice-language-feature` skill.

## Open questions

1. **Syntax of value generics.** `<type T, int N>` against `<T, N>` with `N` declared elsewhere, and whether a value
   parameter can have a default.
2. **Order of the evaluation of globals.** The spec uses the demand order (a global is evaluated at its first use in a
   constant context), which is deterministic with cycle detection and a fixed traversal order. The alternative is the
   order of declaration, which is simpler to explain but fails for a use before the declaration.
3. **Forcing evaluation in a body.** A local `const` is no constant context (see above), so there is no way to demand
   compile-time evaluation of an expression inside a function. A builtin such as `__const(expr)` would add it. Not
   needed for the phases above.
4. **`if` on a `const` global.** A `const` global is a load in an `if` condition, so `if USE_FAST_PATH` does not select
   a branch at checking time. Making it a constant context would turn the `if` into a compile-time `if` (the dead
   branch is not checked), which changes the meaning of existing code. It probably wants an explicit form.
5. **Caching.** Memoizing `(instance, arguments)` is trivial for scalar arguments and not for pointers. The first version
   does not memoize.
6. **Interaction with incremental compilation.** An evaluation reads function bodies of other modules. A future
   incremental build must record these as dependencies of the constant.
7. **Leaks of the evaluated code.** Heap memory that the evaluation does not free and that the result does not reach is
   silently discarded. Whether that should be a warning (like a leak at runtime) can wait for real programs.

# Technical Specification for compile-time evaluation

> **Status: implemented**, see [Implementation steps](#implementation-steps). Spice code can use it in
> `static_assert`, in the initializers of global variables, in `case` labels, in enum item values and in array sizes. Names of diagnostics are proposals. The open points are listed in [Open questions](#open-questions).

## Decisions of the review

| # | Question                         | Decision                                                                                                              |
|---|----------------------------------|-----------------------------------------------------------------------------------------------------------------------|
| 1 | Keyword for compile-time functions | None. It is not necessary, because the compiler infers whether a function can be evaluated (decision 2)           |
| 2 | Explicit or inferred             | **Inferred.** Any function can be called in a constant context. It succeeds if the evaluation does not hit an operation that cannot run at compile time |
| 3 | Pointers into the heap in results | **Allowed.** Heap memory that a result points to is promoted to static memory, see [Promotion](#promotion-of-heap-memory) |
| 4 | Fix of the folding rules of the former compiler | **Before the implementation of this spec, as a separate task.** Done |
| 5 | Order of the evaluation of globals | **Demand order.** A global is evaluated at its first use in a constant context, with cycle detection |
| 6 | Memoization of evaluations        | **None in the first version**                                                                                         |
| 7 | Reads of `const` globals          | **Option B: a read of a `const` global with a known value folds to a constant everywhere**, so `if` on such a global is a compile-time `if`. Done |
| 8 | Default values of struct fields    | **No constant context.** They stay expressions that run at each construction, because programs rely on that. The interpreter runs them when it builds a struct |

## Implementation steps

- [x] Phase 0: Make the body check demand-driven (`BodyQuery`), without a change of behavior
- [x] Phase 1: Abstract memory and the interpreter for scalars, structs, arrays, calls and the heap
- [x] Phase 2: Constant contexts for global initializers and `static_assert`
- [x] Phase 3: Constant images and promotion in codegen (`const` tables, `.rodata`): arrays, structs, strings, pointers with the
      memory that they point to, functions, unions and lambdas without captures
- [x] Phase 4: Constant expressions in the declaration phase (array sizes, `case` labels)
- [x] Add tests (reference tests, unit tests, differential tests) and docs for each phase

## Motivation

Before this spec, Spice evaluated constant expressions only on the level of literals and operators. Everything else needed
the runtime:

- The initializer of a global variable was a literal. A lookup table had to be filled by code that runs at program start.
- The size of an array was an integer literal or a global that holds one.
- Compile-time checks of invariants (the size of a struct, the range of a constant) had no `static_assert`.

## Starting point

This section describes the compiler before the implementation of this spec.

| Part                   | Where                                         | What it did                                                                                |
|------------------------|-----------------------------------------------|--------------------------------------------------------------------------------------------|
| `ConstValue`           | `src/sema/model/const-value.spice`            | A kind and 64 bits. Narrow values are stored zero-extended, a double as its bit pattern    |
| `ConstPool`, `ConstId` | `src/sema/model/const-pool.spice`             | Interned constants. The SIR node `CONST` holds a `ConstId`                                 |
| Operator folding       | `src/sema/consteval/const-fold.spice`         | `foldBinary` and `foldUnary` over `ConstValue`, with the rules of the former compiler      |
| `isConstant`           | `src/sema/check/typed-expr.spice`             | Flag of a checked expression, `constant` holds the `ConstId`                               |
| `FoldedBranch`         | `src/sema/check/stmt-checker.spice`           | An `if` with a constant condition checks only the live branch                              |
| Builtins               | `src/sema/check/builtin-meta.spice`           | `sizeof`, `alignof`, `typeid`, `__is_same`, `__is_heap`, build variables fold to constants |
| Target layout          | `src/sema/types/target-layout.spice`          | Size, alignment and field offsets of every type for the target (`ITargetLayout`)           |
| Global variables       | `src/sema/check/atomic-checker.spice`         | A reference is a `GlobalRef` (the place). A read of a `const` global with a literal initializer is also a constant (`foldConstGlobal`) |

Constraints that followed from that design:

1. The bodies were checked in rounds over the modules (`src/sema/check/module-rounds.spice`), a fixpoint, and not on
   demand. A body can only be evaluated if it is checked.
2. Array sizes were resolved by the `TypeResolver` before any body was checked.
3. `const-fold.spice` kept the rules and the bugs of the former compiler: every operand was read with `asLong`, so the
   `int` -1 compared as 4294967295, and a double was folded as its bit pattern, so there was no floating point
   arithmetic at compile time. This was corrected before this spec.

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
- Value generic parameters (`Array<T, N>`). They are a type-system feature of their own and need a separate proposal. The
  constant contexts of this spec are the foundation that such a proposal would build on.
- A way to force compile-time evaluation of an expression inside a function body (a builtin like `__const(expr)`). It can
  be added later, separately.
- Recording the function bodies that an evaluation read as dependencies of the constant, for incremental compilation.
- A warning for heap memory that the evaluated code leaks. Such memory is discarded with the evaluation.
- Making the evaluation fast in the first version. A step limit bounds it, the speed is revisited with measurements.

## Design

### Why an interpreter over the SIR

| Option                           | Verdict                                                                                                          |
|----------------------------------|------------------------------------------------------------------------------------------------------------------|
| Interpret the AST                | No. It is untyped, overloads and templates are not resolved                                                      |
| Compile to LLVM and run it (JIT) | No. It breaks cross-compilation (host is not target), it is circular for type-level uses (array sizes are needed before codegen), it cannot detect undefined behavior and a bug in user code can hang or crash the compiler |
| Interpret the SIR                | **Yes.** It is typed and resolved, constructor, copy and destructor calls are explicit after lowering, and the target layout is known |

The interpreter lives in `src/sema/consteval/`, next to the operator folding. It may import the layers below `sema` and
`sema/sir` (`tools/check_layering.py` allows that for `consteval`), but not `check` and `lower`: it gets the bodies of the
callees through an interface (`ICalleeBodies`), which `BodyQuery` implements. The conversion of a result into an LLVM constant lives in `src/codegen/`, which may import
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
- An encoded pointer takes 8 bytes. On targets with narrower pointers (`wasm32`), loading or storing a pointer is
  `COMPTIME_UNSUPPORTED`, so method calls, references and the std containers cannot be evaluated there yet.
- Integers wrap on overflow like at runtime (two's complement). A division by zero is an error. A shift by at least the
  bit width is an error. These are the rules of the corrected fold, the interpreter calls the same
  functions.
- `double` uses IEEE 754 arithmetic of the host. A host without IEEE 754 binary64 is not supported.

### Evaluator

A tree-walker over a `SirBody`:

- One frame per call: the locals of the body as allocations, the temps of the body (`SirBody.temps`), the arguments.
- Statements return a completion (`NORMAL | BREAK | CONTINUE | RETURN`) with the value of a `return`.
- Scope cleanup, drops and constructor calls are already explicit SIR nodes after `src/sema/lower`, so they are executed
  as they are. Destructors of values that a function owns run at compile time.
- A call evaluates the callee's checked and lowered body. It needs the body to exist, see
  [Demand-driven body check](#demand-driven-body-check).
- A virtual call through an interface reference resolves the vtable entry of the dynamic type, like at runtime.
- There is no memoization of calls in the first version.
- Fixed limits (`EvalLimits`): 10 million steps, call depth 512, 256 MiB of allocations. Exceeding a limit is an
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
the interpreter on its memory model (`src/sema/consteval/intrinsics.spice`). The table is exactly the set of externs
that `String`, `Vector` and the memory runtime reach: `malloc`, `realloc`, `free`, `memcpy`, `memmove`, `memcmp`,
`strlen` and `strcmp`. `__new` is a builtin that the interpreter evaluates itself. Any other external symbol is
`COMPTIME_UNSUPPORTED`. Only the sign of the result of `memcmp` and `strcmp` is defined, the interpreter gives -1, 0
or 1. Every entry has a differential test (evaluated at compile time against the
real function at runtime).

#### Promotion of heap memory

Decision 3. A result may contain `heap` pointers and pointers to memory that the evaluation allocated, for example the
buffer of a `String` or a `Vector`.

- When the result of an evaluation is stored as a constant (the value of a `const` global, a default value, a value
  argument), every `HEAP` allocation that is reachable from it is **promoted** to a `STATIC` allocation: read-only, with
  the bytes as they are, emitted into `.rodata`. The pointers in the image are relocated to the static allocations.
  The size of images is limited to 16 MiB, exceeding it is `COMPTIME_LIMIT`.
- The runtime never owns promoted memory. The destructor of a constant value is **never run**, neither at program exit
  nor when the constant is read. Global variables have no destructor call at exit today either.
- Using a constant at runtime goes through the copy constructor, which allocates new heap memory and reads the static
  memory. A move out of a `const` global is already rejected (`HEAP_MOVE_FROM_GLOBAL`, #2097), so static memory is
  never freed or written by compiler-generated code. A write through a pointer cast that removes the `const` would write
  to read-only memory. That is undefined behavior like for any `const` object.
- A method without `const` that is called on a `const` object is only a warning (#1827). A direct call on a global with
  promoted memory is an error instead, because it may reallocate that memory. A call through a reference stays a warning.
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

The implicit members of a struct name the constructors and destructor of its fields, which for a field of a generic struct type
exist once the struct check has instantiated them. A request for an implicit member therefore runs the check of that struct first.

### Constant contexts

A *constant context* is a position that needs a value at compile time. Its expression is evaluated with the interpreter
if the scalar fold does not decide it. A failure of the evaluation is an error at that position.

| Context                                  | Phase | Note                                                                   |
|------------------------------------------|-------|------------------------------------------------------------------------|
| initializer of a global variable         | 2     | The grammar takes an expression, see below                             |
| argument of `static_assert`              | 2     |                                                                        |
| `case` label of a `switch`               | 4     | Duplicates are already reported (#2103), now for any constant          |
| array size                               | 4     | Needs the demand-driven query in the declaration phase                 |
| value of an enum item                    | 4     | Can read the items before it that have an explicit value               |

Anything else is not a constant context, in particular: the initializer of a local variable (`const` or not), the
condition of an `if` and every other expression in a function body. A *call* in such an expression is compiled as it is,
and LLVM may fold it, so the compile-time behavior stays predictable (see inferred usability above). Reads of `const`
globals are different: they fold everywhere, so `if FAST` selects a branch at compile time when `FAST`
is a `const` global, also when its initializer is the result of an evaluation, like in
`const bool FAST = popcount(MASK) > 4u;`. The evaluation happens at the initializer of `FAST`, which is a constant
context, and not at the `if`.

A `const` global is evaluated on demand, in the order of its uses, and `COMPTIME_CYCLE` reports a dependency of a global on
itself. `const unsigned int N = popcount(0xFFu); const unsigned int M = N * 2u;` works for that reason.

**On-demand evaluation.** `GlobalEvaluator` (`src/driver/pipeline/global-evaluator.spice`) evaluates a global when a
body check reads it first, and evaluates the rest once all bodies are checked, followed by another run of the module
rounds. A global with a computed value needs an explicit type, because its type is needed before the initializer is
checked. A function that reads a global, whose value calls that function, is a cycle, also if the read is on a path that
the evaluation would not take.

**Grammar change of phase 2.** The initializer of a global was a literal (`node.constant` in `decl-parser.spice`),
which the preparation decodes into a `GlobalInit`. It is an expression now. A literal keeps its current path (no
interpreter, no new IR). The expression of any other global initializer must evaluate at compile time, and a
non-constant initializer is an error (`COMPTIME_NOT_CONSTANT`, which has the position of the first operation that was
not constant), because there is no dynamic initialization of globals. A non-`const` global with such an initializer is
allowed and gets its initial value from the image.

The array size is the hard case, because the `TypeResolver` runs before the bodies exist. Phase 4 resolves an array size
that is not a literal lazily: the type gets a pending size, and the first use that needs the layout (or the end of the
declaration phase) forces the evaluation through `BodyQuery`. The rules for cycles are the same as above.

Pending sizes are not implemented: the interned types, the signatures and the layouts would all have to be patched.
Instead, a size in a declaration is evaluated while the declaration is prepared, which happens in the order of the source.
The evaluation checks the bodies of the functions that it calls, and a body is checked once, so everything that these bodies
can reach has to be prepared. `DeclarationReadiness` (`src/driver/pipeline/declaration-readiness.spice`) decides that before
anything is checked, by the names in the expression and in the declarations that they stand for:

- A module that is prepared together with all of its imports is ready as a whole.
- In any other module (the one that is being prepared, or one in a cycle of imports), a declaration has to stand before the use.
  All overloads of a called function have to be prepared, because another one could be the better match.
- The structs, interfaces and unions of such a module are never ready, because the implicit members of a struct are decided
  once its module is prepared. An operator function that does not take one of them could be used without its name, so it has
  to be prepared as well.

The names are followed without the scopes of the local variables. A local variable with the name of a function that is declared
later is rejected, too.

### `static_assert`

```spice
static_assert(sizeof<Header>() == 16l, "Header must be 16 bytes");
```

A statement of its own, not a builtin, which is allowed at global scope and in function bodies. The condition is a
constant context. A false condition is an error (`STATIC_ASSERT_FAILED`) with the message, which must be a string
literal. The statement is evaluated behind the middle end, once all bodies are checked and lowered, so it needs no
demand-driven check, and the code generation skips it.

### Constant images

The result of an evaluation of an aggregate type is a *constant image*: the bytes and pointer relocations of the
allocation, with all relocations pointing into `STATIC` or `STRING` allocations (after promotion). A global with a
constant image is emitted as an LLVM constant by `src/codegen/` (with `.rodata` for `const`). Only
globals with a scalar result fold, and `static_assert` needs scalars only.

The image of a union is its tag and the image of the active field. Its LLVM type has an array of bytes as the payload, which
cannot hold an address. So a constant that holds a union with an active field is a packed struct with explicit padding,
which has the layout of the lowered type and the active field with its own type. The global has the type of that constant
and the alignment of the lowered type.

A lambda in an image is the id of its body. The function that made it might not be emitted, or be emitted once per instance,
so the global gets functions of its own for its lambdas (`<global>.lambda0`). They are emitted once all globals of the
module are declared, because their bodies can use them. Two cases are the error `COMPTIME_UNSUPPORTED`: a lambda with captures,
whose memory has no type, and a lambda of another module, whose body can use the private functions of that module.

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

- **`FoldedBranch`**: unchanged. The condition of an `if` is constant when it consists of literals and
  `const` globals, so such an `if` is a compile-time `if`. An `if` with a call in the condition is a runtime `if`, even if
  the arguments are constant.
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
4. **Fuzzing**: `tools/fuzz_comptime.py` generates functions with random expression trees over the integer, floating point
   and bool operators. Each one is evaluated by the interpreter, and compiled at `-O0` and run. The operands that are undefined
   behavior are avoided, and so is the smallest integer divided by -1, which wraps at compile time and traps on some targets.
5. **Bootstrap**: the compiler must still reach its fixed point (`python bootstrap.py`). Phase 0 must
   not change the semantics of the compiler or the emitted code.

## Phases in detail

| Phase        | Scope                                                                                                      | Exit criterion                                                                 |
|--------------|------------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------|
| 0            | `BodyQuery`: check, lower and elaborate one instance on demand, with cycle detection                       | All existing tests and the bootstrap unchanged. A unit test that requires an instance from inside another check |
| 1            | `ConstMemory`, evaluator, scalar and aggregate values, calls, heap, extern intrinsics, limits               | Unit tests. An internal driver flag evaluates a named function and prints the result |
| 2            | Global initializers as expressions, `static_assert`, `const` globals whose value is evaluated (they fold like the literal ones), `COMPTIME_*` diagnostics | Reference tests, first differential corpus, docs page |
| 3            | Constant images, promotion, relocations, emission as LLVM constants, floating point results                | A `const` lookup table of 256 entries is in `.rodata` (checked in the IR reference). A `const String` copies at runtime |
| 4            | `case` labels, array sizes through pending sizes                                                           | `int[popcount(0xFFu)]` compiles. Cycle diagnostics                             |

Each phase is its own PR (title format `[Compiler] Description`, see `AGENTS.md`). Phase 2 touches the grammar, so it
follows the `spice-language-feature` skill.

## Open questions

None at the moment. Open points of the review were decided or moved out of scope, see the decisions and the non-goals.

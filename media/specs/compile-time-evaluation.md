# Technical Specification for compile-time evaluation

> **Status: proposal.** Nothing of this is implemented. Names of keywords and diagnostics are proposals and are listed
> in [Open questions](#open-questions).

## Implementation steps

- [ ] Phase 0: Make the body check demand-driven (`BodyQuery`), without a change of behavior
- [ ] Phase 1: Abstract memory and the interpreter for scalars, structs, arrays and calls
- [ ] Phase 2: `comptime` functions, `const` initializers that call them, `static_assert`
- [ ] Phase 3: Constant images in codegen (`const` tables)
- [ ] Phase 4: Constant expressions in the declaration phase (array sizes, `case` labels)
- [ ] Phase 5: Value generic parameters (`Array<T, N>`)
- [ ] Add tests (reference tests, unit tests, differential tests) and docs for each phase

## Motivation

Spice evaluates constant expressions only on the level of literals and operators. Everything else needs the runtime:

- A `const` global cannot be initialized by a function call, so lookup tables are built at program start.
- The size of an array has to be an integer literal or a global that holds one (`readArraySizeOfGlobal` in
  `src/sema/resolve/type-resolver.spice` reads the literal from the AST node).
- Compile-time checks of invariants (the size of a struct, the range of a constant) have no `static_assert`.
- Generic parameters are types only. A container of a fixed size, a matrix with its dimensions in the type or a
  bit set of `N` bits cannot be expressed.

## What exists today

| Part                  | Where                                                | What it does                                                                                |
|-----------------------|------------------------------------------------------|---------------------------------------------------------------------------------------------|
| `ConstValue`          | `src/sema/model/const-value.spice`                   | A kind and 64 bits. Narrow values are stored zero-extended, a double as its bit pattern     |
| `ConstPool`, `ConstId` | `src/sema/model/const-pool.spice`                   | Interned constants. The SIR node `CONST` holds a `ConstId`                                  |
| Operator folding      | `src/sema/consteval/const-fold.spice`                | `foldBinary` and `foldUnary` over `ConstValue`, with the rules of the former compiler       |
| `isConstant`          | `src/sema/check/typed-expr.spice`                    | Flag of a checked expression, `constant` holds the `ConstId`                                |
| `FoldedBranch`        | `src/sema/check/stmt-checker.spice:625`              | An `if` with a constant condition checks only the live branch                               |
| Builtins              | `src/sema/check/builtin-meta.spice`                  | `sizeof`, `alignof`, `typeid`, `__is_same`, `__is_heap`, build variables fold to constants  |
| Target layout         | `src/sema/types/target-layout.spice`                 | Size, alignment and field offsets of every type for the target (`ITargetLayout`)            |

Constraints that follow from the current design:

1. The bodies are checked in rounds over the modules (`src/sema/check/module-rounds.spice`), a fixpoint, and not on
   demand. A body can only be evaluated if it is checked.
2. Array sizes are resolved by the `TypeResolver` before any body is checked.
3. `const-fold.spice` keeps the rules and the bugs of the former compiler on purpose: every operand is read with `asLong`,
   so the `int` -1 compares as 4294967295, and a double is folded as its bit pattern, so there is no floating point
   arithmetic at compile time.

## Goals and non-goals

Goals:

- Evaluate calls of functions, with structs, arrays, pointers into constant memory, loops and recursion, at compile time.
- The result of an evaluation is identical to the result of the same code at runtime on the target, including when
  cross-compiling.
- Undefined behavior at compile time is an error with a call chain, never a wrong value and never a crash of the compiler.
- A function that is evaluated at compile time is the same function that runs at runtime. There is no second dialect.

Non-goals:

- Running arbitrary code at compile time (I/O, `extern` calls, threads, inline assembly). A build script facility is
  a different feature.
- Compile-time reflection beyond the existing builtins.
- Making the evaluation fast in the first version. A step limit bounds it, the speed is revisited with measurements.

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

The 8-byte `ConstValue` stays for scalars that the checker folds directly (the fast path, unchanged). The interpreter
works on abstract memory:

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
  derefences of a null pointer are errors (`COMPTIME_UB`).
- Casting a pointer to an integer and back, and comparing pointers of different allocations by order, is an error in the
  first version.
- Scalars are stored in the byte order of the target.
- `bool`, `char`, `byte`, `short`, `int`, `long` wrap on overflow like at runtime (two's complement). A division by zero is
  an error. A shift by at least the bit width is an error.
- `float`-like narrowing and `double` use IEEE 754 arithmetic of the host with explicit rounding to the width of the
  type after every operation. A host that does not provide IEEE 754 binary64 is not supported.

### Evaluator

A tree-walker over `SirBody`:

- One frame per call: the locals of the body as allocations, the temps of the body (`SirBody.temps`), the arguments.
- Statements return a completion (`NORMAL | BREAK | CONTINUE | RETURN`) with the value of a `return`.
- Scope cleanup, drops and constructor calls are already explicit SIR nodes after `src/sema/lower`, so they are executed
  as they are. Destructors of a function that runs at compile time run at compile time.
- A call evaluates the callee's checked and lowered body. It needs the body to exist, see
  [Demand-driven body check](#demand-driven-body-check).
- A virtual call through an interface reference resolves the vtable entry of the dynamic type, like at runtime.
- Limits (options with defaults): 10 million steps, call depth 512, 256 MiB of allocations. Exceeding a limit is an
  error (`COMPTIME_LIMIT`) with the call chain.
- Not allowed (error `COMPTIME_UNSUPPORTED`, naming the operation): calls of `extern` and runtime functions, `syscall`,
  `asm`, atomics, volatile access, thread functions, reading or writing a mutable global, reading a global that is not
  itself fully evaluated.
- Heap allocation (`__new`, `heap` pointers) is allowed inside an evaluation. An evaluation that returns, or stores in
  a constant, a pointer into a `HEAP` allocation is an error (`COMPTIME_ESCAPE`). Phase 3 may relax that by promoting the
  pointee to a static allocation.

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

The query is the same mechanism that `module-rounds.spice` uses per instance. The rounds become the default order and the
query the exception. **Phase 0 is a refactoring without a change of observable behavior and has to land first, with its
own tests** (the existing reference tests, `python test/run-tests.py`, must not change). An early spike should confirm that
the checker and the lowering can run for one instance in the middle of another body check (state in `SemaContext`, the
fixpoint of inference inside a body).

### Constant contexts

A *constant context* is a place that needs a value at compile time and evaluates its expression with the interpreter if
the scalar fold does not decide it:

| Context                                       | Phase | Note                                                          |
|-----------------------------------------------|-------|---------------------------------------------------------------|
| initializer of a `const` global               | 2     | The value is a constant image (phase 3) or a scalar           |
| initializer of a `const` local                | 2     | Evaluated if all operands are constant, else a plain local    |
| argument of `static_assert`                   | 2     |                                                               |
| default value of a struct field               | 2     | Today `checkFieldDefault` folds scalars only                  |
| `case` label of a `switch`                    | 4     | Duplicates are already reported (#2103), now for any constant |
| array size                                    | 4     | Needs the demand-driven query in the declaration phase        |
| value argument of a generic                   | 5     |                                                               |

An expression outside of these contexts is never evaluated at compile time, even if all its operands are constant: the
code generator and LLVM decide.

The array size is the hard case, because the `TypeResolver` runs before the bodies exist. Phase 4 resolves an array size
that is not a literal lazily: the type gets a pending size, and the first use that needs the layout (or the end of the
declaration phase) forces the evaluation through `BodyQuery`. The rules for cycles are the same as above.

## Language surface

### `comptime` functions and procedures

A function or procedure that may be evaluated at compile time is marked with the qualifier `comptime` (proposed
keyword):

```spice
comptime f<unsigned int> popcount(unsigned int value) {
    unsigned int count = 0u;
    while value != 0u {
        count += value & 1u;
        value >>= 1u;
    }
    return count;
}

const unsigned int BITS = popcount(0xFFu); // 8, evaluated at compile time

f<int> main() {
    unsigned int runtime = popcount(readValue()); // an ordinary call at runtime
    ...
}
```

Rules:

1. A `comptime` function is an ordinary function. It can be called at runtime and at compile time.
2. The body of a `comptime` function may call only other `comptime` functions and procedures, constructors and
   destructors that are `comptime` (or implicit and trivial), and the builtins that fold. This is checked at the
   definition (`COMPTIME_CALLS_RUNTIME`), so a later edit inside a body cannot break callers silently.
3. The body may not use the operations that the evaluator rejects (see Evaluator). It is checked at the definition where
   it can be decided syntactically (`asm`, `syscall`, `extern` call) and by the evaluator otherwise.
4. `comptime` is not part of the signature: it does not take part in overloading or in interface conformance. A
   `comptime` method may implement an interface method, and a call through an interface is evaluated like any other call.
5. Generic functions can be `comptime`. The instance is checked as `comptime` after substitution.
6. A call in a constant context to a function that is not `comptime` is an error (`COMPTIME_NOT_COMPTIME`, notes at the
   function).

### `static_assert`

```spice
static_assert(sizeof<Header>() == 16l, "Header must be 16 bytes");
```

A builtin that is allowed at global scope and in function bodies. The condition is a constant context. A false condition
is an error (`STATIC_ASSERT_FAILED`) with the message, which must be a string literal.

### Constant images

The result of an evaluation of an aggregate type is a *constant image*: the bytes and pointer relocations of the
allocation, with all relocations pointing into `STATIC` or `STRING` allocations. A `const` global with a constant image is
emitted as an LLVM constant in `.rodata` by `src/codegen/` (phase 3). Until then, a `const` global with an aggregate
type is initialized at program start by the existing code path, and only scalar results fold.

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
- Name mangling (`media/specs/name-mangling.md`) encodes the value of a value argument. This changes the mangling of
  nothing that exists today.
- `typeid` and `typename` include the value.

## Diagnostics

All new diagnostics are added in `src/diag/diagnostics.def` (see the `spice-diagnostics` skill) and have
`exception.out` tests.

| Code                      | When                                                                                      |
|---------------------------|-------------------------------------------------------------------------------------------|
| `COMPTIME_NOT_COMPTIME`   | A constant context calls a function that is not `comptime`                                |
| `COMPTIME_CALLS_RUNTIME`  | The body of a `comptime` function calls a function that is not `comptime`                 |
| `COMPTIME_UNSUPPORTED`    | An operation that cannot run at compile time (`extern` call, `asm`, mutable global, ...) |
| `COMPTIME_UB`             | Out-of-bounds access, uninitialized read, null dereference, division by zero, bad shift   |
| `COMPTIME_LIMIT`          | Step, depth or memory limit exceeded                                                      |
| `COMPTIME_CYCLE`          | A constant depends on itself through a call                                               |
| `COMPTIME_ESCAPE`         | The result points into interpreter heap memory                                            |
| `STATIC_ASSERT_FAILED`    | The condition of a `static_assert` is false                                               |

Every error that happens during an evaluation carries notes `in constant evaluation of 'f(...)' at <span>` for each frame
of the call chain, innermost first. The primary span is the operation that failed, so the user sees where the problem is
and not only where the evaluation started.

## Interaction with existing features

- **`FoldedBranch`**: unchanged. An `if` whose condition folds to a constant still checks only the live branch. With
  `comptime` calls in the condition (phase 2), a condition like `if popcount(MASK) > 4u` selects a branch at compile time.
  Nothing else in the checker has to change, because the branch is decided by `isConstant`.
- **Builtins** such as `sizeof` stay checker folds. The interpreter calls the same functions when it meets them in a body.
- **Move semantics and drops**: the evaluator executes the drops that the SIR contains, so a `comptime` function that
  owns a `heap` pointer frees it at compile time.
- **Lambdas** can be called at compile time if their body satisfies the rules. A lambda that captures is a `Lambda`
  value with captured memory, no special case.
- **Std**: container types are not `comptime` in the first version. Marking `std` functions `comptime` is a separate,
  incremental change that starts with `std/math` and `std/type`.
- **Doc tests**: new code examples in `docs/` follow `tools/check_doc_examples.py`.

## Testing

1. **Unit tests** (`*-test.spice` next to the code in `src/sema/consteval/`): memory model (bounds, init mask, provenance),
   every operator at every width, evaluator control flow, limits.
2. **Reference tests** (see the `spice-add-test` skill) under `test/test-files/`: one success case per constant context,
   and one `exception.out` case per diagnostic.
3. **Differential tests**: a corpus of `comptime` functions (hashes, sorting networks, bit tricks, small state machines,
   recursion, struct and array manipulation) that is evaluated at compile time into a `const` and at runtime in `main`,
   and the program asserts equality of the two. This is the main guard of the rule "same result as at runtime". It
   runs for each supported target of the CI, so it also covers the layout differences.
4. **Fuzzing** (later): random expression trees over the integer operators, folded by the interpreter and compiled at
   `-O0` and run.
5. **Bootstrap**: the compiler must still reach its fixed point (`python bootstrap.py`). Phase 0 must not change the
   emitted code of the compiler.

## Phases in detail

| Phase | Scope                                                                                                             | Exit criterion                                                         |
|-------|-------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------|
| 0     | `BodyQuery`: check, lower and elaborate one instance on demand, with cycle detection                              | All existing tests and the bootstrap unchanged. A unit test that requires an instance from inside another check |
| 1     | `ConstMemory`, evaluator, scalar and aggregate values, calls, limits, `COMPTIME_UB`/`LIMIT`/`UNSUPPORTED`         | Unit tests. An internal driver flag evaluates a named function and prints the result |
| 2     | `comptime` qualifier (lexer, parser, AST, collector, checker), `COMPTIME_*` definition checks, `const` initializers, `static_assert`, field defaults | Reference tests, first differential corpus, docs page `compile-time.md` |
| 3     | Constant images, relocations, emission as LLVM constants. Floating point                                          | A `const` lookup table of 256 entries is in `.rodata` (checked in the IR reference) |
| 4     | `case` labels, array sizes through pending sizes                                                                  | `int[popcount(0xFFu)]` compiles. Cycle diagnostics                     |
| 5     | Value generic parameters                                                                                          | `Array<int, 4>` and `Array<int, 8>` are different types and mangle differently |

Each phase is its own PR (title format `[Compiler] Description`, see `AGENTS.md`). Phase 2 touches the grammar, so it
follows the `spice-language-feature` skill.

## Open questions

1. **Keyword.** `comptime`, `constexpr`, `const eval` or an attribute `#[comptime]`? `const` before `f<...>` is already
   the const-method qualifier, so plain `const f<...>` is out. An attribute does not need a new keyword, but a
   qualifier is more discoverable and shows up in the signature.
2. **Explicit or inferred.** The spec says explicit. An inferred rule (any function whose body satisfies the rules is
   callable at compile time, as in D) needs no annotations, but a change in a body then changes what callers can do.
3. **Heap in results.** Is `COMPTIME_ESCAPE` too restrictive for `String` and `Vector` results? Promotion to static memory
   needs the destructor of the value to run never (it is not freed at runtime), which has to be a decision.
4. **Global reads.** Reading another `const` global during an evaluation is allowed once that global is evaluated.
   Is the order of the evaluation of globals the order of declaration, or the demand order? The demand order is
   deterministic only with cycle detection and a fixed traversal order, which the spec assumes.
5. **Syntax of value generics.** `<type T, int N>` against `<T, N>` with `N` declared elsewhere, and whether a value
   parameter can have a default.
6. **Fixing the folding rules of the former compiler.** `const-fold.spice` reads narrow operands zero-extended. The
   interpreter should use the real type of the operand, so `-1 < 0` is true. A fold that changes a result needs a
   `[Compiler]` PR of its own with the affected test refs listed, before phase 1 reuses it.
7. **Caching.** Memoizing `(instance, arguments)` is trivial for scalar arguments and not for pointers. The first version
   does not memoize.
8. **Interaction with incremental compilation.** An evaluation reads function bodies of other modules. A future
   incremental build must record these as dependencies of the constant.

# Technical Specification for Inline Assembly in Spice

## Implementation steps:

- [x] Phase 1: `asm` builtin
    - [x] Register the builtin
    - [x] Type checking incl. structural constraint string and template verification
    - [x] IR generation
    - [ ] Extend the `getInlineAsm` LLVM binding (alignStack, canThrow) - deferred, nothing needs it yet
    - [x] Turn LLVM inline asm diagnostics into Spice compiler errors
    - [x] Tests and docs
- [x] Phase 2: emit `syscall` via the same inline asm helper as `asm`

## Syntax

Inline assembly is a builtin call expression, that may only be used within `unsafe` blocks. It passes the LLVM inline
asm template string and constraint string through to LLVM verbatim:

```spice
unsafe {
    // One direct output ($0), two inputs; "0" ties the first input to the output register
    const int sum = asm<int>("addl $2, $0", "=r,0,r", a, b);

    // No output, memory clobber (compiler barrier)
    asm("mfence", "~{memory}");

    // Indirect output through a pointer argument
    long value;
    asm("movq $$42, $0", "=*m", &value);
}
```

- The optional template type is the result type. Without it, the call has no result (like `__volatile_store`).
- The template string uses the LLVM syntax: operands `$0`, `${0:w}` (with modifier), `$$` for a literal `$`.
- The constraint string uses the LLVM syntax: outputs `=r`, explicit registers `{rax}`, clobbers `~{memory}`, indirect
  operands `=*m`, tied operands `0`…`9`.

Using the LLVM syntax as-is avoids a translation layer, is documented by LLVM, and is already what the `syscall` builtin
emits internally. A builtin needs no lexer, parser, AST or visitor changes, since builtins go through
`lookupBuiltinFunction` and the `visitBuiltin…Call` methods of the type checker and the IR generator.

## Phase 1: `asm` builtin

### Builtin registration

`src/sema/check/builtins.def`: add the line `ASM asm 0 1 2 unlimited` (and the `ASM` member of `BuiltinKind` in `src/sema/sir/sir.def`), then run `python tools/gen/generate.py`.

### Type checking

`TypeChecker.visitBuiltinAsmCall`:

- Only allowed in unsafe scopes (`Scope.doesAllowUnsafeOperations()`), otherwise `UNSAFE_OPERATION_IN_SAFE_CONTEXT`.
- The template string and the constraint string must be compile-time string values (`EXPECTED_COMPILE_TIME_VALUE`).
  They are read via `GlobalResourceManager.getCompileTimeStringValue`, like `__get_build_var` does.
- The result type and the operand types must be primitive, pointer (incl. `string`) or enum types. Structs, arrays and
  interfaces are rejected with `BUILTIN_ARG_TYPE_MISMATCH`. References are unwrapped.
- Structural verification of the constraint string, mirroring `llvm::InlineAsm::verify`. `LLVMGetInlineAsm` does not
  verify anything, so a malformed constraint string would otherwise hit an assertion or crash later inside LLVM:
    - Split the constraint string into outputs (`=`), inputs and clobbers (`~`).
    - Number of direct outputs == 1 if a result type is given, 0 otherwise (only one direct output in phase 1).
    - Number of arguments == number of indirect outputs + number of inputs.
    - Every `*` (indirect) operand has a pointer argument.
    - Tied operands (`0`…`9`) refer to an existing output.
    - Clobbers come last.

  Whether a register class is valid for the target is left to LLVM (see "Assembler errors").
- With the TPDE backend, report `UNSUPPORTED_BY_BACKEND` (TPDE does not support inline assembly, same as for `syscall`).

### IR generation

`IRGenerator.visitBuiltinAsmCall`:

- Build the function type: result type (or `void`) and the operand types, with `ptr` for indirect operands.
- `llvm::getInlineAsm(fctType, asmString, constraints, hasSideEffects = true)`, then `createCall`.
- Add the `elementtype` parameter attribute for every indirect operand (`addCallParamTypeAttr`, as `syscall` does).
- Always marking the asm as having side effects (like GCC's `asm volatile`) is the conservative default.

### LLVM bindings

`std/bindings/llvm/llvm.spice`: extend `getInlineAsm` with optional `alignStack` and `canThrow` parameters, so that
existing callers (`syscall`) stay unchanged.

### Assembler errors

An invalid template (e.g. `"movq %rax"`) is only detected by the integrated assembler at object emission (or at link
time with LTO). LLVM's default diagnostic handler prints the error and calls `exit(1)`, bypassing Spice's error
handling. Therefore:

- Bind `LLVMContextSetDiagnosticHandler`, `LLVMGetDiagInfoDescription` and `LLVMGetDiagInfoSeverity`.
- Install a handler, that turns errors into a Spice compiler error.
- The callback can likely be passed with the same fat pointer trick as `pthread_create` in `std/os/thread.spice`
  (`{fn, ctx}` matches the C `(handler, context)` pair). Verify first, that the captures pointer is passed where C
  expects the context argument.
- Limitation: the C API does not expose the `!srcloc` cookie of `DiagnosticInfoInlineAsm`, so the error contains the
  asm line, but not the Spice source location. Add the enclosing function name as context instead.

### Tests

- Type checker error tests: outside of `unsafe`, non-compile-time strings, direct output count vs. result type mismatch,
  too few/too many arguments, `*` operand without a pointer argument, tied operand out of range, struct operand, TPDE.
- IR generator tests with `--target` for x86_64 and aarch64: direct output, indirect output, clobber-only, tied operand.
- One executable test (x86_64 only).
- One test for an invalid template, that goes through the diagnostic handler.

### Docs

- New `asm` section in `docs/docs/language/builtins.md`.
- Extend the TPDE limitations in `docs/docs/how-to/experimental-backends.md` (currently mentions `syscall` only).

### Implementation notes

- The constraint parser and the template verification live in `src/sema/sir/asm-constraints.spice` and are shared by the
  body checker (`src/sema/check/asm-checker.spice`) and the code generator (`src/codegen/llvm/asm-emitter.spice`).
- The template verification is required, not optional: LLVM aborts the compilation with `report_fatal_error` on an
  invalid operand reference like `$42` (instead of `$$42`) in the template.
- Stricter than LLVM: label constraints (`!`), multiple alternatives (`|`) and inputs tied to indirect outputs are
  rejected. A tied input must have the result type.
- New error types: `INVALID_ASM_CONSTRAINTS`, `INVALID_ASM_TEMPLATE` (semantic), `BACKEND_ERROR` (compiler) and the
  `BACKEND_WARNING` warning, for the diagnostics of the backend.
- On x86, `~{dirflag},~{fpsr},~{flags}` are appended to the constraints, like clang does, since GCC semantics assume
  that inline asm always clobbers the flags.
- `bool` operands and results are passed as `i8` like clang does, since the backends cannot allocate registers for `i1`.
- The diagnostic handler is installed by `LLVMObjectEmitter.emit` only for the duration of the emission
  (`llvm::DiagnosticCollector` in the LLVM bindings).

## Phase 2: Extensions

- Emit `syscall` via the same inline asm helper as `asm` (`IRGenerator.emitInlineAsm`), so both share the call
  emission, the `elementtype` attributes of indirect operands and the implicit x86 clobbers. `syscall` keeps its builtin
  API and still builds its per-target template and constraints itself.

Moving `syscall` into the std was rejected: it would change the user API (an import would be needed), and importing the
std module would fail with the TPDE backend, even without calling it.

Not planned: pure asm without the side effect flag, and multiple direct outputs (indirect outputs cover this case).

## Further notes

- MemorySanitizer needs no work. Its conservative asm handling (`-msan-handle-asm-conservative`, on by default) treats
  direct outputs as initialized and unpoisons indirect outputs before the call, with the size of their `elementtype`
  attribute. Covered by the `success-msan-asm` instrumentation test.
- Debug info needs no work, the asm gets the location of the call.

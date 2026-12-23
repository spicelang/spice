---
title: Attributes
---

Spice offers the option to annotate single function or whole modules via attributes.

!!! note "Optional value for bool attributes"
    For attributes of type bool, the value `true` can be omitted.

## Module attributes
```spice
// Attribute for the whole module
#![core.linker.flag = "-pthread"]

// ...
```

### Available attributes
- `core.linker.flag: string (default: "")`: Append linker flag
- `core.linux.linker.flag: string (default: "")`: Append linker flag for Linux
- `core.darwin.linker.flag: string (default: "")`: Append linker flag for macOS
- `core.windows.linker.flag: string (default: "")`: Append linker flag for Windows

A linker flag can reference environment variables (`$VAR` on Linux and macOS, `%VAR%` on Windows). A flag, that is quoted
in backticks as a whole, is a command, that runs at build time and whose output becomes the flags, e.g.
`` "`pkg-config --cflags --libs openssl`" ``. Its program has to be `pkg-config` or `pkgconf`, see
[C/C++ interoperability](../how-to/cpp-interop.md).

Since a source file can come from a package, only these flags are accepted, also in the output of an environment variable
or of `pkg-config`. Any other flag is a linker error.

- `-l`, `-L`, `-I`, `-D`, `-U`, `-F`, `-isystem`, `-iquote`, `-idirafter`, `-framework`, `-weak_framework`
- Library and object files (`.a`, `.so`, `.dylib`, `.tbd`, `.lib`, `.o`, `.obj`)
- `-std=`, `-stdlib=`, `-march=`, `-mcpu=`, `-mtune=`, `-msse*`, `-mavx*`, `-mthreads`, `-mwindows`, `-mconsole`,
  `-municode`, `-pthread`, `-fopenmp`, `-fPIC`, `-fpic`, `-fexceptions`, `-fno-exceptions`, `-fno-rtti`, `-rdynamic`
- `-Wl,` with `-rpath`, `-rpath-link`, `-framework`, `-z` (`relro`, `now`, `noexecstack`), `--start-group`, `--end-group`,
  `--as-needed`, `--no-as-needed`, `--whole-archive`, `--no-whole-archive`, `--export-dynamic`, `--enable-new-dtags`,
  `-Bstatic`, `-Bdynamic`

- `core.linker.additionalSource: string (default: "")`: Compile and link an additional C/C++ source file, given relative to the annotated module
- `core.compiler.alwaysKeepOnNameCollision: bool (default: false)`: Always keep the symbols of this source files when merging the name registries of multiple source files
- `core.compiler.requiresOs: bool (default: false)`: Mark the module as one, that needs a hosted operating system, e.g.
  because it calls functions of the C standard library. Importing it, or a module that depends on it, in freestanding mode
  is a compile error (see the [freestanding how-to](../how-to/freestanding.md#standard-library-tiers))
- `core.compiler.warnings.ignore: bool (default: false)`: Suppress the compiler warnings and the
  [lint findings](../cli/lint.md) for the module


## Function attributes
```spice
#[core.compiler.mangle = false]
f<int> test(long input) {
    return input == 0 ? 123 : 456;
}

// ...
```

### Available attributes
- `core.compiler.mangle: bool (default: true)`: Enable/disable name mangling for the annotated function
- `core.compiler.mangledName: string`: Set the mangled name for the annotated function
- `core.compiler.redZone: bool`: Allow or forbid the use of the red zone below the stack pointer in the annotated
  function. Overrides `--no-red-zone`, which sets the default for all other functions. Only x86_64 has a red zone. Code
  that runs while interrupts can push onto its stack, like a kernel, must not use it. The experimental TPDE backend
  always uses the red zone on x86_64, so it rejects `false` there (on AArch64, the value is accepted and has no effect)
- `core.compiler.noReturn: bool`: Promise that the annotated function never returns to its caller, e.g. because it
  always exits the process. The optimizer treats the code after each call as unreachable. A call to it ends the
  control flow, so a function does not need a return statement after it. Returning from such a function anyway is
  undefined behavior
- `core.compiler.cold: bool`: Mark the annotated function as rarely called, e.g. for error handling. The optimizer
  treats paths that call it as unlikely and lays them out away from the hot paths
- `core.compiler.panicHandler: bool`: Make the annotated procedure the panic handler of a freestanding program. Panics,
  failed assertions and accesses to inactive union fields call it with their message and code location. It must have the
  signature `p(string message, string file, unsigned int line)` and the `core.compiler.noReturn` attribute. There is at
  most one per program, and it is only supported in freestanding mode (see the
  [freestanding how-to](../how-to/freestanding.md))
- `core.compiler.allocFunction: bool`, `core.compiler.reallocFunction: bool`, `core.compiler.deallocFunction: bool`: Make
  the annotated function the allocator of a freestanding program, that the heap types use. The signatures are
  `f<heap byte*>(unsigned long size)`, `f<heap byte*>(heap byte* ptr, unsigned long size)` and `p(heap byte* ptr)`. There
  is at most one of each kind per program, and they are only supported in freestanding mode (see the
  [freestanding how-to](../how-to/freestanding.md#heap-allocations))
- `core.compiler.noBuiltins: bool`: Keep the optimizer from replacing code of the annotated function with calls to C
  functions, e.g. a copy loop with a call to `memcpy`. Needed for implementations of these functions themselves
- `core.compiler.implicitCtor: bool`: Mark the annotated constructor as one, that the declaration of a variable calls
  implicitly: `T x = value;` is `T x = T(value);` if the constructor that is chosen for `value` has this attribute (see
  [implicit construction](constructors-destructors.md#implicit-construction-in-declarations))
- `ignoreUnusedReturnValue: bool`: Suppress the warning about an unused return value at the call sites of the annotated
  function. It does not apply to a discarded `Result<T>`, which is always an error (see
  [mandatory error handling](error-handling.md#mandatory-error-handling))
- `test: bool`: Mark the annotated function as test
- `test.name: string`: Set the name of the test (only functions or procedures with the `test` attribute are considered as tests)
- `test.skip: bool`: Skip the annotated function (only functions or procedures with the `test` attribute are considered as tests)
- `testOnly: bool`: Mark the annotated function, procedure or method as one, that only tests call. It is not reported as
  unused outside of test builds, and only a `test` function, another `testOnly` function or a lambda in one of them may
  call it, also implicitly like a copy constructor. It cannot be used on a destructor or on a method that implements an
  interface method (see [test-only functions](../cli/test.md#test-only-functions))


## External declaration attributes
External declarations are not name-mangled by default, so they link against C symbols (and `extern "C"` C++ symbols)
without any attribute.

```spice
#[core.compiler.mangledName = "strlen"]
ext f<unsigned long> cStringLength(string);

// ...
```

### Available attributes
- `core.compiler.mangle: bool (default: false)`: Enable/disable name mangling for the annotated declaration, e.g. to
  link against a Spice function from another compilation unit
- `core.compiler.mangledName: string`: Set the linker symbol for the annotated declaration
- `core.compiler.noReturn: bool`: Promise that the declared function never returns to its caller, like `exit` from the C
  standard library (see function attributes)
- `core.compiler.cold: bool`: Mark the declared function as rarely called (see function attributes)
- `core.linker.dll: bool`: Enable linkage as dll (only relevant for Windows)


## Struct attributes
```spice
#[core.compiler.alwaysEmitVTable = true]
public type A struct {
    // ...
}
```

### Available attributes
- `core.compiler.alwaysEmitVTable: bool`: Always emit a vtable for the annotated struct
- `core.compiler.packed: bool`: Pack the annotated struct
- `core.compiler.arraySpan: bool`: Mark the annotated struct, which has the fields `T* data` and `unsigned long size`
  and one template type, as the struct that a sized array converts to when it is passed to a parameter of this type
  (see [arrays as spans](arrays.md#arrays-as-spans)). It is used by `Span<T>` of the std

## Field attributes
```spice
type Box struct {
    #[core.compiler.manualLifetime]
    String value
    bool hasValue
}

p Box.ctor(string value) {
    this.value = String(value); // Does not destruct the unconstructed old value
    this.hasValue = true;
}

p Box.dtor() {
    if this.hasValue {
        this.value.dtor();
    }
}
```

### Available attributes
- `core.compiler.manualLifetime: bool`: The compiler neither constructs, copies nor destructs the annotated field, neither
  in the implicit members nor in the preambles of constructors and destructors, and an assignment to it does not destruct
  the old value. The struct manages the lifetime of the field itself and has to declare a destructor, like `Result<T>` of
  the std does

## Interface attributes
```spice
#[core.compiler.fixedTypeId = 230]
public type A interface {
    // ...
}
```

### Available attributes
- `core.compiler.fixedTypeId: int`: Set a fixed type id for the annotated interface. Intended for internal use only.
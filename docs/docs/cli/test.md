---
title: Test subcommand
tags:
  - Command Line Interface
  - Test
---

The `test` subcommand can be used to run individual tests or the whole test suite.

## Usage
=== "Long form"
    Use the `test` subcommand by executing:
    ```sh
    $ spice test [options] [main-source-file]
    ```
=== "Short form"
    Use the `test` subcommand by executing:
    ```sh
    $ spice t [options] [main-source-file]
    ```

## Main source file
The main source file is optional. If you leave it out, the `entry` of the `spice.toml` manifest of your project is used. The manifest is
searched in the current directory and its parent directories, so the subcommand also works from a subdirectory of the project. Without the `entry`
key, the entry is `src/main.spice`, relative to the directory of the manifest.

## Test discovery
Besides the files that the main source file imports, `spice test` loads all `.spice` files in the directory of the main source file and its
subdirectories. So the tests in a file are found, even if no other file imports it. Hidden directories and the `spice_packages` directory are left
out.

## Test-only functions
The test files are only loaded by `spice test`. A function or method, that only the tests in other files call, would be
reported as unused by every other build. Mark it with the `testOnly` attribute instead:

```spice
// counter.spice
public type Counter struct {
    public int n
}

public p Counter.bump() {
    this.n++;
}

#[testOnly]
public p Counter.reset() {
    this.n = 0;
}
```

```spice
// counter-test.spice
import "counter";

#[test]
f<bool> testReset() {
    Counter c = Counter{1};
    c.reset();
    return c.n == 0;
}
```

Outside of test builds, a test-only function is not reported as unused, and a call to it is an error, unless it is in a
`test` function, another `testOnly` function or a lambda in one of them. So the program code cannot depend on it. This
holds for the calls, that the compiler inserts, too: a test-only copy constructor may only copy a by-value argument in a
test. A destructor runs implicitly at the end of every scope and a method, that implements an interface method, can be
called through the interface from any code, so neither of them can be test-only. `spice test` loads all test files, so
it reports a test-only function, that no test calls anymore, as unused.

Calls through a function pointer and of operator overloads are not checked.

## Arguments for the test executable
Everything after `--` is passed to the executable of the tests as its command line arguments:
```sh
$ spice test main.spice -- foo
```

## Options
You can apply following options to the `test` subcommand:

| Option                    | Short        | Description                                                                                                                                                                                                                                                                                                         |
|---------------------------|--------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `--archiver`              | -            | Archiver for static libraries, e.g. `llvm-ar`, or the path of one. A name is looked up in the usual directories, then on the `PATH`. Default: the first supported archiver that is found                                                                                                                            |
| `--backend`               | -            | Codegen backend. <br> Valid values: `llvm` (default), `tpde` (experimental, see the [how-to](../how-to/experimental-backends.md); only available, if the compiler was built with the TPDE libraries) |
| `--build-var`             | `-b`         | Add build variable to parametrize the compiled program (e.g. `-b key=value`). Can be passed multiple times |
| `--code-model`            | -            | Code model. <br> Valid values: `default` (`small`), `tiny` (AArch64 ELF), `small`, `kernel` (x86_64), `medium` (x86_64), `large`                                                                                                                                                                                    |
| `--coverage`              | -            | Instrument code for coverage analysis (gcov-compatible `.gcno`/`.gcda` output). Implies `--debug-info=line-only` if no debug info level was requested explicitly, rejects an explicit `--debug-info=none`, and is incompatible with `-lto`.                                                                         |
| `--cpu-features`          | -            | Comma-separated list of CPU features to enable (`+`) or disable (`-`) for the target, e.g. `+avx2,-sse4.1`                                                                                                                                                                                                          |
| `--debug-info`            | `-g`         | Generate debug info to debug the executable in GDB, etc. <br> Valid values: `full` (default when the flag is given without a value), `line-only` (DWARF line tables only) and `none`. <br> A level can only be attached to the long form (e.g. `--debug-info=line-only`); `-g` is an alias for `--debug-info=full`. |
| `--debug-output`          | `-d`         | Print compiler output for debugging.                                                                                                                                                                                                                                                                                |
| `--disable-verifier`      | -            | Disable LLVM module and function verification (only recommended for debugging the compiler)                                                                                                                                                                                                                         |
| `--dump-assembly`         | `-s`, `-asm` | Dump Assembly code                                                                                                                                                                                                                                                                                                  |
| `--dump-ast`              | `-ast`       | Dump AST as serialized string and SVG image                                                                                                                                                                                                                                                                         |
| `--dump-cache-stats`      | -            | Dump stats for compiler-internal lookup caches                                                                                                                                                                                                                                                                      |
| `--dump-instances`        | -            | Dump the emitted functions and structs in emission order (std library excluded)                                                                                                                                                                                                                                     |
| `--dump-dependency-graph` | -            | Dump compile unit dependency graph                                                                                                                                                                                                                                                                                  |
| `--dump-ir`               | `-ir`        | Dump LLVM-IR                                                                                                                                                                                                                                                                                                        |
| `--dump-object-file`      | -            | Dump object files                                                                                                                                                                                                                                                                                                   |
| `--dump-sir`              | -            | Dump the SIR of the checked and lowered function bodies                                                                                                                                                                                                                                                             |
| `--dump-stats`            | -            | Write compile statistics (stage times, peak memory usage, counters) as JSON to the given file.                                                                                                                                                                                                                      |
| `--dump-symtab`           | -            | Dump serialized symbol tables                                                                                                                                                                                                                                                                                       |
| `--dump-types`            | -            | Dump all used types                                                                                                                                                                                                                                                                                                 |
| `--jobs <n>`              | `-j <n>`     | Set number of jobs to parallelize compilation (default is auto)                                                                                                                                                                                                                                                     |
| `--keep-frame-pointers`   | -            | Set up a frame pointer in every function, so profilers can walk the stack                                                                                                                                                                                                                                           |
| `--linker`                | -            | Linker, e.g. `mold`, `lld` or `gold`, or the path of one. A name is looked up in the usual directories, then on the `PATH`. Not supported with a `gcc` invoker, which cannot select a linker by path. Default: the first supported linker that is found                                                                                                                                       |
| `--linker-invoker`        | -            | Program that invokes the linker: `clang` or `gcc`, or the path of one (e.g. `/usr/bin/gcc-13`). A name is looked up in the usual directories, then on the `PATH`. The kind of the program is taken from its name. With `gcc`, the linker is the default `ld` of gcc. Default: the first of `clang` and `gcc` that is found                                             |
| `--llvm-args`             | `-llvm`      | Additional arguments for LLVM. Can be passed multiple times |
| -                         | `-lto`       | Enable link-time-optimization. `-lto=thin` selects ThinLTO, `-lto` and `-lto=full` select full LTO |
| `--module-shards <n>`     | -            | Largest number of object files that the generic code of a module is split into, to optimize it in parallel (default is auto, `1` disables the split)                                                                                                                                                                |
| `--native-features`       | -            | Tune the output for the CPU of the compiling machine. The output might not run on other machines                                                                                                                                                                                                                    |
| `--no-red-zone`           | -            | Do not use the red zone below the stack pointer (x86_64), e.g. for kernel code                                                                                                                                                                                                                                      |
| -                         | `-O<x>`      | Set optimization level. <br> Valid options: `-O0` (default), `-O1`, `-O2`, `-O3`, `-Os`, `-Oz`                                                                                                                                                                                                                      |
| `--profile-generate`      | -            | Profile-guided optimization, step 1: instrument the program, so that it writes a raw profile (`.profraw`) when it exits. With `--profile-generate=<dir>`, it goes into that directory, else into the working directory of the program. Needs `clang` as linker invoker. See the [how-to](../how-to/profile-guided-optimization.md) |
| `--profile-use`           | -            | Profile-guided optimization, step 2: optimize with the given profile (`.profdata`), which `llvm-profdata merge` makes from raw profiles. See the [how-to](../how-to/profile-guided-optimization.md)                                                                                                                 |
| `--quiet`                 | `-q`         | Do not show the compile progress bar.                                                                                                                                                                                                                                                                               |
| `--relocation-model`      | -            | Relocation model. <br> Valid values: `default` (`pie`, `pic` for shared libraries), `static`, `pic`, `pie`                                                                                                                                                                                                          |
| `--sanitizer`             | -            | Enable instrumentation for sanitizer, see [Sanitizers](../how-to/sanitizers.md). <br> Valid values: `none` (default), `address`, `thread`, `memory` and `type`.                                                                                                                                                     |
| `--use-lifetime-markers`  | -            | Generate lifetime markers to enhance optimizations                                                                                                                                                                                                                                                                  |
| `--use-tbaa-metadata`     | -            | Generate metadata for type-based alias analysis to enhance optimizations                                                                                                                                                                                                                                            |
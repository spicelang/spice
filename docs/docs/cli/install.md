---
title: Install subcommand
tags:
  - Command Line Interface
  - Install
---

The `install` subcommand can be used to compile your Spice project to an executable file and copy it to a binary directory in the PATH variable.

## Usage
=== "Long form"
    Use the `install` subcommand by executing:
    ```sh
    $ spice install [options] [main-source-file]
    ```
=== "Short form"
    Use the `install` subcommand by executing:
    ```sh
    $ spice i [options] [main-source-file]
    ```

## Main source file
The main source file is optional. If you leave it out, the `entry` of the `spice.toml` manifest of your project is used. The manifest is
searched in the current directory and its parent directories, so the subcommand also works from a subdirectory of the project. Without the `entry`
key, the entry is `src/main.spice`, relative to the directory of the manifest.

## Options
You can apply following options to the `install` subcommand:

| Option                    | Short        | Description                                                                                                                                |
|---------------------------|--------------|--------------------------------------------------------------------------------------------------------------------------------------------|
| `--archiver`              | -            | Archiver for static libraries, e.g. `llvm-ar`, or the path of one |
| `--backend`               | -            | Codegen backend. <br> Valid values: `llvm` (default), `tpde` (experimental, see the [how-to](../how-to/experimental-backends.md); only available, if the compiler was built with the TPDE libraries) |
| `--build-mode`            | `-m`         | Controls the build mode. <br> Valid values: `debug` (default) and `release`                                                                |
| `--build-var`             | `-b`         | Add build variable to parametrize the compiled program (e.g. `-b key=value`). Can be passed multiple times |
| `--code-model`            | -            | Code model: `default`, `tiny`, `small`, `kernel`, `medium`, `large`                                                                        |
| `--cpu-features`          | -            | CPU features to enable (`+`) or disable (`-`), e.g. `+avx2,-sse4.1`                                                                        |
| `--debug-output`          | `-d`         | Print compiler output for debugging.                                                                                                       |
| `--dump-assembly`         | `-s`, `-asm` | Dump Assembly code                                                                                                                         |
| `--dump-ast`              | `-ast`       | Dump AST as serialized string and SVG image                                                                                                |
| `--dump-cache-stats`      | -            | Dump stats for compiler-internal lookup caches                                                                                             |
| `--dump-instances`        | -            | Dump the emitted functions and structs in emission order (std library excluded)                                                            |
| `--dump-dependency-graph` | -            | Dump compile unit dependency graph                                                                                                         |
| `--dump-ir`               | `-ir`        | Dump LLVM-IR                                                                                                                               |
| `--dump-object-file`      | -            | Dump object files                                                                                                                          |
| `--dump-sir`              | -            | Dump the SIR of the checked and lowered function bodies                                                                                    |
| `--dump-stats`            | -            | Write compile statistics (stage times, peak memory usage, counters) as JSON to the given file.                                             |
| `--dump-symtab`           | -            | Dump serialized symbol tables                                                                                                              |
| `--dump-types`            | -            | Dump all used types                                                                                                                        |
| `--freestanding`          | -            | Compile without hosted libc, crt0 and OS                                                                                                   |
| `--jobs <n>`              | `-j <n>`     | Set number of jobs to parallelize compilation (Default is auto)                                                                            |
| `--keep-frame-pointers`   | -            | Set up a frame pointer in every function, so profilers can walk the stack                                                                  |
| `--linker`                | -            | Linker, e.g. `mold`, `lld` or `gold`, or the path of one |
| `--linker-invoker`        | -            | Program that invokes the linker: `clang` or `gcc`, or the path of one |
| `--llvm-args`             | `-llvm`      | Additional arguments for LLVM. Can be passed multiple times |
| -                         | `-lto`       | Enable link-time-optimization. `-lto=thin` selects ThinLTO, `-lto` and `-lto=full` select full LTO |
| `--module-shards <n>`     | -            | Largest number of object files that the generic code of a module is split into, to optimize it in parallel (default is auto, `1` disables the split)|
| `--native-features`       | -            | Tune the output for the CPU of the compiling machine (output not portable)                                                                 |
| `--no-red-zone`           | -            | Do not use the red zone below the stack pointer (x86_64), e.g. for kernel code                                                             |
| -                         | `-O<n>`      | Set optimization level. <br> Valid options: `-O0` (default in `debug` mode), `-O1`, `-O2` (default in `release` mode), `-O3`, `-Os`, `-Oz` |
| `--quiet`                 | `-q`         | Do not show the compile progress bar.                                                                                                      |
| `--relocation-model`      | -            | Relocation model: `default`, `static`, `pic`, `pie`                                                                                        |
| `--use-lifetime-markers`  | -            | Generate lifetime markers to enhance optimizations                                                                                         |
| `--use-tbaa-metadata`     | -            | Generate metadata for type-based alias analysis to enhance optimizations |

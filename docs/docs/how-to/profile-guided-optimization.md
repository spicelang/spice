---
title: Profile-guided optimization
---

The optimizer has to guess which parts of your program are hot. With profile-guided optimization (PGO), it does not have to:
you build the program once with counters in it, run it on a typical workload, and build it again with the recorded profile.
The optimizer then knows how often each branch is taken and each function is called, and uses that to decide what to inline,
how to lay out the code and which indirect calls to turn into direct ones.

## Workflow

PGO takes three steps. You need Clang as linker invoker and the tool `llvm-profdata`, which is part of LLVM.

1. Build an instrumented program and run it. It writes a raw profile, when it exits:
    ```sh
    $ spice build -O2 --profile-generate=profiles -o main-instrumented main.spice
    $ ./main-instrumented typical-input.txt
    ```
2. Convert the raw profiles to an indexed one:
    ```sh
    $ llvm-profdata merge -o main.profdata profiles/*.profraw
    ```
3. Build the optimized program with the profile:
    ```sh
    $ spice build -O2 --profile-use=main.profdata -o main main.spice
    ```

Both options are available on the [`build`](../cli/build.md), [`run`](../cli/run.md) and [`test`](../cli/test.md)
subcommands, and work with `-lto` and `-lto=thin`.

## Where the raw profile goes

- `--profile-generate=<dir>` writes `default_<signature>.profraw` into the given directory, which is created if it does not
  exist. A relative directory is relative to the working directory of the instrumented program, not to the one of the compiler.
- `--profile-generate` without a directory writes the file into the working directory of the program.
- The environment variable `LLVM_PROFILE_FILE` overrides the path at run time, e.g. `LLVM_PROFILE_FILE=run-%p.profraw`.

Several runs of the same program add up in the same file, so you can train the program with more than one input. Delete the
raw profiles before you start over.

## Things to keep in mind

- **Train with a realistic workload.** Code that the training run does not reach is treated as cold, and optimized for size
  rather than for speed.
- **Use the same options for both builds**, above all the same optimization level. From `-O1` on, the compiler inlines small
  functions before it adds the counters, so a profile of an `-O0` build does not fit an optimized one, and the other way around.
  The compiler prints a warning for each function that does not fit. Run it from the same directory as well, because private
  functions are matched by the path of their source file, too.
- **Refresh the profile, when the code changes.** A function whose control flow changed since the profile was generated is
  built without its profile, and the compiler prints a warning. The rest of the profile stays in use.
  There is no warning for packages and for files that ignore warnings, so refresh the profile after updating a dependency, too.
- **The versions of LLVM have to match.** The profile runtime comes from the Clang that Spice uses as linker invoker. If it
  is too old, the program prints `Runtime and instrumentation version mismatch` and writes no profile. Select a Clang of the
  LLVM version, that Spice is built with, by `--linker-invoker=<path>`. An `llvm-profdata` of that version is needed as well.
- **The program has to exit normally**, by returning from `main` or calling `exit`. If it is killed by a signal, there is no
  profile.
- **Counters are not atomic.** In programs with several threads, some counts get lost, which rarely matters for the result.
- **If you link yourself**, link with `clang -fprofile-generate`. With `--output-container=obj` or `lib`, Spice does not link the
  program, so the profile runtime has to come from your own link step.
- **Additional C and C++ sources are not instrumented.** PGO only covers the Spice code.

PGO is not supported by the [TPDE backend](experimental-backends.md), and `--profile-generate` is not supported in
[freestanding mode](freestanding.md).

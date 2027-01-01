---
name: spice-build
description: Build the Spice compiler (`spice`) from its Spice sources in `src/` with the stage0 compiler. Use when the user wants to compile/rebuild the compiler, produce a release/debug build, bootstrap the compiler to a fixed point, or set up the environment before running or testing.
---

# Build Spice

The compiler is self-hosted: it is written in Spice (`src/`, entry point `src/main.spice`) and built by a released Spice
compiler, the **stage0 compiler**. Its version is pinned in `.github/stage0-version`; `python fetch-stage0.py` downloads it
for the current platform into `build/stage0/spice`.

## Prerequisites

The compiler builds on official packages ([spicelang/packages](https://github.com/spicelang/packages)): the LLVM C API
bindings (`llvm`), the TPDE bindings (`tpde`) and `manifest`, which finds and describes `spice.toml` (with `semver` as its
dependency). They are declared in `src/spice.toml` and pinned with their checksums in
`src/spice.lock`. Spice Shaker installs them into `src/spice_packages` (ignored by git) with `spice-shaker sync` in `src/`;
`build.py`, `bootstrap.py`, `test/run-tests.py` and the benchmark runner do that on their own, and so does
`python fetch-stage0.py --sync-packages`. They use the Spice Shaker, that the stage0 release ships next to the compiler, so
it is pinned along with `.github/stage0-version`. `fetch-stage0.py` extracts it into `build/stage0/spice-shaker/` (`SPICE_SHAKER`
overrides it). To bump a package, change the
constraint in `src/spice.toml` if needed and run `spice-shaker update` in `src/`, then commit both files. The compiler sources import the packages relative to the main source
file: `import "@/spice_packages/llvm/llvm" as llvm;`.

The llvm package links LLVM statically, so building the compiler needs an LLVM build. The scripts find it via `LLVM_DIR` (`<llvm-build>/lib/cmake/llvm`) or `llvm-config`, or take `LLVM_LIB_DIR` and
`LLVM_INCLUDE_DIRS` (`-I<dir1> -I<dir2>`) directly. The local dev setup builds LLVM into `./llvm/build-release`:

```sh
export LLVM_DIR=$PWD/llvm/build-release/lib/cmake/llvm
```

If LLVM and third-party libs are missing, run `python dev-setup.py` once (slow: it clones and builds LLVM).
`python setup-deps.py` alone updates the submodules and builds libbacktrace into the std. `python setup-deps.py --tpde`
(Linux, needs `LLVM_DIR` or `llvm-config`) also builds TPDE with its own CMake project and installs it into
`std/bindings/tpde/`, where the compiler picks it up for `--backend=tpde` and the tpde package (via `TPDE_FLAGS`).

## Build

```sh
# Unoptimized with debug info, to build/spice (downloads the stage0 compiler first, if missing)
python build.py

# Optimized with LTO
python build.py --build-type Release

# Other output path or compiler to build with
python build.py --output build/spice-dev --compiler build/spice

# Forward options to the compiler (after the ones of the build type)
python build.py -- --backend=tpde # TPDE rejects -lto, which Release enables
```

An optimized LTO build of the compiler takes a few minutes.

If `ccache` is installed (not on Windows), `build.py`, `bootstrap.py` and `test/run-tests.py` use it for the C++ wrappers of
the packages, by passing a script, that runs the compiler through it, as `--linker-invoker`. To not recompile the wrappers
when building by hand, run one of these scripts once, then pass the same option: `--linker-invoker=$PWD/build/ccache/clang`
(`build/ccache/gcc`, if there is no clang).

To build by hand, set `SPICE_STD_DIR=<repo>/std` and run e.g. `build/stage0/spice build -O0 --output build/spice src/main.spice`.

## Bootstrap to a fixed point

```sh
python bootstrap.py                      # stage0 builds stage1, which builds stage2, ...
python bootstrap.py --output build/spice # copy the fixed point compiler
```

It succeeds as soon as two consecutive self-compiled stages are bit-identical. CI runs it on every push.

## Build with PGO

```sh
python build-pgo.py --output build/spice # stage0 -> stage1 -> instrumented build -> training -> optimized build
```

The release workflow does this on Linux (not on Windows and macOS). The training runs are listed in `train` of `build-pgo.py`.
It needs `llvm-profdata` and a profile runtime of the LLVM version that the compiler is linked with (`LLVM_PROFDATA`,
`LLVM_PROFILE_RUNTIME`).

## Tips

- `python test/run-tests.py` builds the compiler under test on its own (into `build/test-tmp/compiler`); pass
  `--compiler build/spice` to reuse a build instead. See the `spice-test` skill.
- See the `spice-dump` skill for inspecting the IR/assembly output of the built compiler.
- When `src/` starts to use a language feature, that the pinned stage0 compiler does not support yet, the stage0 version
  has to be bumped to a release that does (see `fetch-stage0.py`).

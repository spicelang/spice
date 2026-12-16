---
name: spice-dump
description: Dump compiler intermediate output (LLVM IR, assembly, AST, symbol table, types) for a Spice source or test-input file using the `spice` CLI dump flags. Use when the user wants to inspect what the compiler generates for a `.spice` file, debug codegen, or regenerate reference dumps.
---

# Dump Spice compiler output

The `spice` compiler (built at `build/spice`, see the `spice-build` skill) can dump every stage of compilation via flags
on the `build` / `run` / `test` subcommands.

## Quick start

```sh
SPICE=build/spice

# Dump LLVM IR for a source file (unoptimized)
$SPICE build -O0 -ir path/to/source.spice

# Dump assembly
$SPICE build -O0 -s path/to/source.spice

# Inspect IR for an existing test input
$SPICE build -O0 -ir test/test-files/irgenerator/for-loops/success-for-loop/source.spice
```

Many test-case dirs reference IR at `-O2`/`-O3` — pass the matching opt level to
reproduce those (e.g. `-O2 -ir` to compare against `ir-code-O2.ll`).

## Dump flags (build / run / test subcommands)

| Flag | Aliases | Dumps |
|------|---------|-------|
| `--dump-ast` | `-ast` | Abstract syntax tree (serialized + SVG) |
| `--dump-symtab` | | Serialized symbol tables (module scopes, member tables, lexical scopes) |
| `--dump-types` | | All used types (the `TypeStore`) |
| `--dump-ir` | `-ir` | LLVM IR |
| `--dump-assembly` | `-asm`, `-s` | Assembly |
| `--dump-object-file` | | Object files |
| `--dump-dependency-graph` | | Compile-unit dependency graph |
| `--dump-cache-stats` | | Counters of the compiler-internal lookup caches |
| `--dump-instances` | | The emitted functions and structs in emission order (std library excluded) |
| `--dump-sir` | | The SIR (the typed, explicit IR of the semantic analysis) of the checked and lowered function bodies |

Control flags (build subcommand):

- `--dump-to-files` — write dumps to files instead of stdout.
- `--abort-after-dump` — stop after the first requested dump (skip the rest of
  compilation/linking). Handy for fast IR/AST inspection without producing a binary.

Useful companions:

- Optimization: `-O0`/`-O1`/`-O2`/`-O3`/`-Os`/`-Oz` (IR/asm differ per level).
- `-d` / `--debug-output` — verbose compiler debug output.
- `--target`, `--target-arch`, `--target-os` — cross-target IR/assembly
  (e.g. assembly refs are kept per target like `assembly-linux-aarch64.asm`).
- `--build-mode test -ir` (or the `test` subcommand) — dump IR for the test
  harness variant of a file.

## Common recipes

```sh
SPICE=build/spice
SRC=test/test-files/irgenerator/for-loops/success-for-loop/source.spice

# Just the IR, nothing else, fast
$SPICE build -O0 -ir --abort-after-dump $SRC

# IR at O2 (matches ir-code-O2.ll references)
$SPICE build -O2 -ir --abort-after-dump $SRC

# AST as SVG/text
$SPICE build -ast --abort-after-dump $SRC

# Symbol table and type registry
$SPICE build --dump-symtab --dump-types --abort-after-dump $SRC

# The SIR of the function bodies: what the semantic analysis decided, before the code generator runs
$SPICE build --dump-sir --abort-after-dump $SRC

# Cross-target assembly
$SPICE build -O2 -s --target-arch aarch64 --target-os linux --abort-after-dump $SRC
```

## Reading the SIR dump

`--dump-sir` prints the SIR in the tree form of `src/sema/dump/sir-text.spice`, which reads like source code. With `--dump-to-files` it writes `<name>-sir.out` to the output dir instead, and the reference file is `sir.out`.

```
fn f<Test> choose(%cond: bool, %ref: const Test&) {
  return Ternary(%cond, Test.ctor(), %ref) @{mode=BRANCH, falseCopies, copyCtor=Test.ctor(const Test&)} : Test
}

fn main() {
  let %t: Test = default Test.ctor()
  {
    let %v: Test = choose(bool,const Test&)(true, ref %t)
    exit { drop %v via Test.dtor(); end %v }
  }
  exit { drop %t via Test.dtor(); end %t }
}
```

- Locals are `%name` (`%name.2` for the second local of that name in a body, `%#<id>` for an anonymous one, `%tmp#<id>` for a temporary).
- A call is `[receiver.]signature(args)`. An argument is `ref`, `copy` or `move` if it is not passed by value.
- `exit { ... }` lists the cleanups of the scope or the jump that it follows, which run when it is left.
- A binary operator is `(lhs op[lowering] rhs)`, with `rhsFirst` in the brackets if the right operand is evaluated first.
- Every node without a form of its own is the generic `Kind(children) @{attribute, name=value}`: a missing optional child is `_` and
  an attribute is a field that differs from its default, except for `ConvKind` and `BuiltinKind`, which are always written. A position in the source (e.g. the `traceOrigin` span of `ErrPropagate`) is never written. A new field in `sir.def` shows up there after `python tools/gen/generate.py`.

## Relation to reference tests

The dump filenames above correspond to reference files in
`test/test-files/<group>/<case>/` (e.g. `ir-code.ll`, `ir-code-O2.ll`,
`assembly-linux-amd64.asm`, `symbol-table.json`, `type-registry.out`,
`syntax-tree.dot`, `instances.out`). `symbol-table.json`, `type-registry.out` and `cache-stats.out` serialize the
data model of the compiler, so they change with it; review their diff. To regenerate those en masse after an intended compiler
change, prefer `python test/run-tests.py --update-refs` (see the `spice-test` skill) rather
than hand-copying dumps. Use the manual dumps here for ad-hoc inspection and
debugging of a single file.

Run `$SPICE --help` (or `$SPICE build --help`) to see the full, current option list.

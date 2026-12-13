---
name: spice-language-feature
description: End-to-end recipe for adding or changing a Spice language construct — extend the lexer and parser, add/extend an AST node in ast.def (generated), then thread the construct through the declaration collector, the body checker (SIR), the lowering and the code generator, and add tests. Use when implementing new syntax/semantics in the compiler.
---

# Add a Spice language feature

A new construct touches the whole pipeline in `src/` (see the `spice-architecture` skill for the map). Work front-to-back;
the compiler won't build until the AST, the SIR and their consumers are consistent. Remember that the compiler is built by
the pinned stage0 compiler: the compiler sources themselves can only use the new construct once a release with it is the
stage0 compiler (see the `spice-build` skill).

Respect the layering (`python tools/check_layering.py src`): the syntax layer knows no semantics, `sema` makes every
semantic decision, and `codegen` only emits what the SIR says.

## 1. Lexer — `src/syntax/lexer/`

Add new tokens to `TokenType` in `src/syntax/lexer/token.spice` and recognize them in `src/syntax/lexer/lexer.spice`
(keywords are matched by their identifier text).

## 2. AST node — `src/syntax/ast/ast.def` (generated)

The AST is **generated**. Do not edit `nodes-*.spice`, `ast-store.spice`, `ast-visitor.spice` or the other generated files
in `src/syntax/ast/`. Edit the definition `src/syntax/ast/ast.def` (the format is described in its header):

- `node <KIND> <group>` adds a node kind. Under it, `child`, `list` and `field` lines declare typed children, child lists
  and syntactic facts. The children are visited in the order of their declaration.
- Semantic data (types, scopes, resolved symbols, constant values) is **not** part of the AST. The parser keeps only
  syntactic facts.

Then regenerate and check:

```sh
pip install -r tools/gen/requirements.txt   # once
python tools/gen/generate.py                # writes the node structs, the AstStore, the visitor and the kind names
python tools/gen/generate.py --check        # CI: are the committed generated files up to date?
```

If you only extend an existing construct, add fields or children to the existing node instead. The AST dump
(`--dump-ast`, `src/syntax/ast/dot-printer.spice`) and the visitor (`IAstVisitor`) follow from the definition.

## 3. Parser — `src/syntax/parser/`

The hand-written recursive descent parser lives in `parser.spice` and the files it delegates to: `decl-parser.spice`,
`stmt-parser.spice`, `expr-parser.spice`, `type-parser.spice` and `attr-parser.spice`. Add or extend the `parseXyz`
method of the matching file: fill the generated node struct (e.g. `ForLoopNode`), consume tokens through the parser state,
and finish with `this.state.store.addXyz(node, this.state.finishSpan(start))`. Call it from the parse method of the
enclosing construct. Syntax errors are reported to the diagnostic sink (see the `spice-diagnostics` skill), and the first
one ends the parse.

If the construct has a canonical layout, extend the formatter (`src/tools/format/`). If a lint rule should know it, extend
`src/tools/lint/`.

## 4. Semantic analysis — `src/sema/`

Work through the components that the construct touches:

- **Declarations** (`collect/collector.spice`, `resolve/`, `members/`): a construct that introduces a declaration, a
  scope or a member is collected there, and its signature or layout is resolved before the bodies are checked.
- **Body checker** (`check/`): `stmt-checker.spice`, `expr-checker.spice` (and the checker files named after the construct,
  e.g. `call-checker.spice`, `lambda-checker.spice`, `switch-checker`) dispatch on the AST node kind and **build the
  SIR** of the body. Type rules, overload resolution (`overload/`), conversions, copies and moves are decided here and
  recorded as SIR nodes. Lifetime rules are in `lifetime/`, constant evaluation in `consteval/`, generics in
  `instantiate/`.
- **SIR** (`sir/sir.def`, generated like the AST): if the construct needs a new SIR node or a new field, add it to
  `sir.def` (the format is described in its header) and run `python tools/gen/generate.py`. Check `sir/sir-verifier.spice`.
- **Lowering** (`lower/`): desugaring and drop elaboration, if the construct has cleanups.

Every decision the code generator needs must be a SIR node or field. It must not look anything up.

## 5. Code generation — `src/codegen/llvm/`

Emit the new SIR node in the matching emitter (`stmt-emitter.spice`, `expr-emitter.spice`, `call-emitter.spice`,
`op-emitter.spice`, ...), via the LLVM bindings of the `llvm` package (`src/spice_packages/llvm`). Type lowering is in
`type-lowering.spice`, debug info in `debug-info-emitter.spice`.

Emit diagnostics for invalid uses via the `spice-diagnostics` skill.

## 6. Build, inspect, test

```sh
python build.py --build-type Debug
# Eyeball each stage for a scratch file (see spice-dump skill)
build/spice build -ast --dump-symtab --dump-sir -ir --abort-after-dump scratch.spice
```

Add unit tests next to the code (`*-test.spice`, `#[test]` functions: `parser-test.spice`, `stmt-checker-test.spice`,
`stmt-emitter-test.spice`, ...), then reference tests (see `spice-add-test` skill): typically a `parser`/`typechecker`/
`irgenerator` case with `source.spice` plus generated refs via `--update-refs`, and an error case with `exception.out`
for invalid syntax/semantics. Update `docs/docs/language/` if the feature is user-facing.

## Checklist

- [ ] Tokens in `token.spice` / `lexer.spice`
- [ ] AST node in `ast.def`, `python tools/gen/generate.py`
- [ ] `parseXyz` in the parser
- [ ] Collector / resolver (if it declares something)
- [ ] Body checker builds the SIR (and `sir.def` if a node or field is new)
- [ ] Lowering (if it has cleanups)
- [ ] Code generator emits the SIR
- [ ] Formatter / linter (if relevant)
- [ ] Diagnostics for misuse
- [ ] Unit tests, reference tests (success + error) and docs

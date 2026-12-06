# Port log of the compiler re-implementation

The legacy compiler (`src/`) keeps changing while the new compiler (`src-next/`) is built, see section 8.7 of
[compiler-reimplementation.md](compiler-reimplementation.md). This log lists every legacy commit after the fork point that
changes compiler behavior, with the new component it affects. A work package is not done until its port-log entries are
ported (definition of done, section 10.3).

## Fork point

**`a270b2a`** (2026-11-26): *Bump the stage0 compiler to 0.30.2 and re-enable the container move ctors (#1887)*. It is
the last commit that changed the legacy compiler, the std or the test cases before the plan (`a49ded7`) was merged. The
plan, the work packages of phase 0 (#1889 to #1894) and everything else up to the next entry changed only tooling,
documentation and `src-next/`. The plan and the numbers in it (line numbers of the legacy sources, the 78 AST node
kinds, the test counts) refer to this commit.

## What belongs into the log

A commit after the fork point that changes one of these, because the new compiler has to behave the same:

- anything below `src/`, i.e. diagnostics, semantics, IR generation, the formatter, the linter, CLI options
- the std, if the compiler relies on it (builtin tests, `core.*` linker flags)
- test cases or reference files below `test/test-files`, because the ratchet then shows them as failing for `spice-next`

A commit that only touches docs, CI, benchmarks, the std without a compiler dependency or `src-next/` is left out.

## How to keep it up to date

List the candidates since the last entry (or since the fork point, if there is none):

```sh
git log --first-parent --format='%h %ad %s' --date=short a270b2a..main -- src std test/test-files
```

Add one row per commit (or per PR) at the end of the table. Every session that starts a work package checks for new
candidates first, and a legacy PR that changes behavior adds its own row. The affected component is the owner from
appendix A of the plan. If a change has no counterpart yet, because the component is not ported, the status is `open`.
The work package that ports the component ports the entry and sets the status to `ported` with its PR.

| Status   | Meaning                                                                   |
|----------|---------------------------------------------------------------------------|
| `open`   | The new compiler does not contain the change yet                         |
| `ported` | Ported in the given PR, the differential harness shows no difference     |
| `n/a`    | Affects only code that the re-implementation does not carry over (reason) |

## Entries

| Commit | PR | Summary | Behavior change | New component | Status | Ported in |
|--------|----|---------|-----------------|---------------|--------|-----------|
| (this change) | | Fix the legacy lexer bugs #1906, #1907 and #1908 | `..` without a third `.`, a string that ends in a `\` and a block comment that ends in a `*` at the end of the input are lexer errors instead of failed assertions. `/**/` is an empty block comment and `**/` ends a block comment. An unterminated block or doc comment is the lexer error ``token recognition error at: '/*'`` (``'/**'`` for a doc comment) at its start. New LexerTests cases | `syntax/lexer` | `ported` | the follow-up of WP 2.2 (same change set) |
| (this change) | | Fix the legacy parser bugs #1911, #1912, #1913 and #1914 | A token that is no qualifier where `parseQualifierLst` expects one (a stray token in an interface body, an attribute in front of an enum or alias) is the parser error `Unexpected token`, not a failed assertion. A comma behind a `>>` that closes two nested type lists belongs to the outer list. `a < B >> (c)` is no call of `a<B>`. A node that ends in a split `>>` or `<<` ends after the first char. New ParserTests and TypeCheckerTests cases | `syntax/parser` | `ported` | the follow-up of WP 2.3 (same change set) |
| (this change) | | Forbid the import of the own file (#1923) | An import that resolves to the importing file (also through a link or the `@/` prefix) is the hard error `Import of the own file: The source file '<file>' imports itself` (new `SemanticErrorType::IMPORT_OF_OWN_FILE`). Circular imports between several files stay supported. New TypeCheckerTests cases `imports/error-import-own-file` and `imports/error-import-own-file-main-relative` | `modules/resolve` | `ported` | the same change set (legacy and `resolveImport`) |
| (this change) | | Fix the legacy name registry bug #1939 | A name that three (or any odd number of) imports expose is reported as `Ambiguous symbol`, where the third import registered it again and the name resolved to it. `SourceFile.addNameRegistryEntry` adds an import that exposes an already collided name to the colliding imports, instead of registering it. The late entries of the type checker (no import) keep the old behavior. New case `typechecker/imports/error-ambiguous-struct-three-imports`. `op-rule-conversion-manager.spice` imports `scope`, that it used without an import | `sema/names` (`NameRegistry.add`) | `ported` | the follow-up of WP 4.2a (`fix/next-names-three-exposers`) |
| `9b7288c` | #1952 | Fix the crash on an `ext` declaration after a function with the same signature | An `ext` declaration that follows a function or procedure with the same signature is the hard error `FUNCTION_DECLARED_TWICE` / `PROCEDURE_DECLARED_TWICE` at the `ext` declaration, where the legacy compiler failed an assertion. New cases `typechecker/ext-decl/error-ext-after-function-def`, `error-ext-after-procedure-def`, `error-function-def-after-ext`, `error-procedure-def-after-ext` | `sema/resolve` (`FunctionPreparer.checkExtNotDeclaredTwice`) | `ported` | the same change set (legacy fix and `testExtDeclTakesPartInTheDuplicateCheck`) |
| `a215d6c` | #1930 | Report a keyword token where a name is expected as a reserved keyword (WP 2.7) | Two next-only cases (`parser/error-keyword-parameter-name`, `error-keyword-variable-name`) with `-next` references. No legacy source changed | `syntax/parser` | `ported` | #1930 (the same change set) |
| `3bd099d` | #1922 | Remove the explicit `error_trace_rt` import from `error_rt` | `std/runtime/error_rt.spice` no longer imports `error_trace_rt`, so a program that does not use the stack trace does not load that runtime module. The type registry, IR and dependency graph references of three cases changed | `modules/runtime`, `PipelineHooks` (5g, the hooks that load the runtime modules of a body) | `open` | |
| `90a7d1c` | #1961 | Add the call checker for functions and procedures (WP 5b.2) | New case `typechecker/imports/error-circular-missing-return` (the missing return statement of a function in a circular import). No legacy source changed | `sema/check` (`ControlFlowAnalyzer`) | `ported` | #1961 (the same change set) |
| `459ad66` | #1979 | Add the `--dump-instances` debug flag (WP 5d.1) | New flag `--dump-instances` (white-box dump of the emitted instances in emission order, std library excluded), new reference file `instances.out` and cases `irgenerator/instances/*`. No change of the generated code | `sema/dump` (`InstanceDumper`), `tools/diff_compilers.py` (stage `whitebox-instances`) | `open` | |
| (this change) | | Report a struct that fails its type conditions where the instance is needed (WP 5d.4) | Three next-only cases (`typechecker/generics/error-failing-type-condition-struct-decl`, `-param`, `-field-access`) with `-next` references: the use of `Box<string>` for `type T int\|double;` is the soft error `UNKNOWN_DATATYPE`, where legacy asserts. No legacy source changed | `sema/check` (`reportUnmadeManifestation`) | `ported` | (the same change set) |
| (this change) | | Check the instances that a call creates for a declaration of another module (WP 5d.5a) | Two cases (`typechecker/imports/error-instance-body-other-module`, `-transitive-modules`) with legacy references: an error in the body of a generic function that only the instance shows, reported where the instance is checked. No legacy source changed | `sema/check` (`ModuleRounds`), `sema/instantiate` (`FunctionInstantiator.release`) | `ported` | (the same change set) |
| (this change) | | Load the runtime modules that the checkers request (WP 5d.5b) | Two cases (`typechecker/imports/error-runtime-module-string-type`, `-string-two-modules`) with legacy references: a program that uses `String` loads `string_rt` and reports its type error like legacy. No legacy source changed | `driver/pipeline` (`RuntimeRequests`, `PipelineHooks`), `modules/loader` (`ModuleSyntaxTable`) | `ported` | (the same change set) |
| (this change) | | Decide the implicit members of struct manifestations (WP 5d.6a) | Two cases (`typechecker/structs/error-missing-no-args-ctor-manifested-field`, `-nested`) with legacy references: a struct that holds a manifestation whose field needs a constructor reports `No matching ctor found`, which the bail-out hid before. A third case (`typechecker/imports/error-runtime-module-signature-requests-module`) covers the table fix of 5d.5b. No legacy source changed | `sema/members` (`DefaultMembers`), `sema/model` (`IManifestationHooks`), `sema/instantiate` (`AggregateInstantiator`), `sema/overload`, `sema/check` | `ported` | (the same change set) |
| (this change) | | Make the callees of the implicit members of struct manifestations (WP 5d.6b) | No test case changed: the instance dump of `generics_successNestedGenericStructMixedCtor` now matches legacy (one case less in the `whitebox-instances` diff, none new). No legacy source changed | `sema/members` (`lookupMethod`, `DefaultMembers`), `sema/check` (`StructChecker`, `BodyChecker`), `sema/model` (`NominalInstanceState`), `driver/pipeline` | `ported` | (the same change set) |
| (this change) | | Check switch statements (WP 5e.1) | Seven `typechecker/switch-stmts` cases (`errorFallthroughNotAllowed2..4`, `errorInvalidCaseExpr`, `errorSwitchCaseTypeMismatch`, `errorSwitchExprNotPrimitive`, `errorSwitchWithoutDefaultMissingReturn`) pass and are in the ratchet; the `whitebox-instances` diff of `scopeCleanup_fallthroughCleanup` is gone (one case less, none new). No legacy source changed | `sema/check` (`StmtChecker`, `AtomicChecker`, `ExprChecker`, `FnCheckContext`, `expr-util`) | `ported` | (the same change set) |
| (this change) | | Report an item of an enum that is not prepared yet (WP 5e.2) | One case (`typechecker/enums/error-item-before-enum`) with a legacy reference: `Mode::FAST` as the default value of a field that comes before the enum is the soft error `USED_BEFORE_DECLARED`. Not ratcheted until non-constant default values are checked. No legacy source changed | `sema/check` (`AtomicChecker.checkEnumItem`) | `ported` | (the same change set) |
| (this change) | | Check the default methods of interfaces (WP 5e.4a) | Two cases (`typechecker/interfaces/error-default-method-without-signature`, `error-default-method-param-name-mismatch`) pass and are in the ratchet: a default method that implements no signature of its interface is the hard error `INVALID_DEFAULT_METHOD`, a parameter with the wrong name is the soft error `PARAM_NAME_MISMATCH`, and the body of a default method is checked. No legacy source changed | `sema/check` (`InterfaceMethodChecker`, `BodyChecker`) | `ported` | (the same change set) |
| (this change) | | Check that structs implement the methods of their interfaces (WP 5e.4b) | Eight cases (`typechecker/interfaces/error-default-method-field-access`, `-multiple-interfaces`, `-signature-mismatch`, `error-interface-param-expects-interface`, `-param-name-mismatch`, `error-struct-interface-method-not-found1..3`) pass and are in the ratchet: a method of an interface that the struct does not implement is the soft error `INTERFACE_METHOD_NOT_IMPLEMENTED` at the struct definition (four texts), a struct inherits the default methods of its interfaces. No legacy source changed | `sema/members` (`DefaultMethods`, `DefaultMembers.decide`), `sema/check` (`InterfaceConformanceChecker`, `StructChecker`), `sema/model` (`NominalInstanceState.interfacesChecked`) | `ported` | (the same change set) |
| (this change) | | Check the call of a method through an interface (WP 5e.4c) | Two cases (`typechecker/interfaces/error-interface-returned-by-value`, `-ptr`) and `std/iterators/generic-interface-ref` pass and are in the ratchet: a method that returns an interface by value cannot be called through the interface (`INTERFACE_RETURNED_BY_VALUE`). No legacy source changed | `sema/check` (`CallChecker.checkInterfaceCall`), `sema/model` (`DeclTable.findByCustomTypeId`) | `ported` | (the same change set) |
| (this change) | | Check a function or procedure as a value (WP 5f.1) | Five cases (`typechecker/function-pointers/error-overloaded-fct`, `error-generic-param-types`, `error-type-mismatch1..3`) pass and are in the ratchet: the name of a function with optional parameters or of a generic one is the soft error `REFERENCED_OVERLOADED_FCT`, a function type that does not fit the signature is the assign error. No legacy source changed | `sema/check` (`AtomicChecker.checkFunctionReference`) | `ported` | (the same change set) |

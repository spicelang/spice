# Design note: fields with a manual lifetime

**Status:** implemented in WP 5j.5 of the compiler re-implementation (decision D8), with the
defaults of this note: the five open questions at the end were not answered, so the proposed answers were used. Where the
implementation differs from the first version of this note, the text below says so ("Changed in 5j.5"). Issue:
[#1812](https://github.com/spicelang/spice/issues/1812).

## Problem

`Result<T>` holds a `T data` next to an `Error error`, and `Optional<T>` holds a `T data` next to a `bool present`. In the
error or empty state `data` is never constructed, because the constructors `Result.ctor(const Error&)` and
`Optional.ctor()` do not assign it. The compiler treats `data` like any other field though:

| Place                          | What it does with `data`                                                                                     | Legacy                                                                             |
|--------------------------------|--------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------|
| Preamble of a constructor      | Calls the default constructor of a struct field, stores the default value, zero-initializes (debug builds)    | `createCtorBodyPreamble` (TC:7731-7778), `generateCtorBodyPreamble` (IRG:6743-6827) |
| Implicit copy and move ctor    | Copies the field with the copy constructor of its type, a `heap` field with a transfer, the rest bit by bit   | `createCopyCtorBodyPreamble`, `generateCopyCtorBodyPreamble` (IRG:6869-6940, 6983-7041) |
| End of every destructor        | Destructs every field of the struct, also after the body of a destructor that the source declares            | `getVarsGoingOutOfScope` (`scope.spice:652-691`), `generateDtorBodyPreamble` (IRG:7054-7101) |

So a failed `Result<Buffer>` runs `Buffer.dtor()` on stack garbage, and a copy of it copies that garbage. The standard
library cannot fix this alone: the cleanup of the fields is appended after the user's destructor body, and the std is
compiled by the stage0 compiler, so it cannot use a new builtin before stage0 is bumped.

## Decision D8

The compiler gets a general mechanism and hard-codes no std type: **a struct field can have a manual lifetime**. It is
comparable to a member of a C++ union, which `std::optional` is built on. The implicit members and the preambles neither
construct, copy nor destruct such a field. The struct manages it itself.

`Result` and `Optional` adopt the mechanism (see [Adoption](#adoption)), which closes the issue. The mechanism and its tests live in `src/`. The legacy compiler, which was replaced at the cutover, never had them.

## Syntax

A field attribute, using the attribute grammar that already exists for functions, structs and variables:

```spice
public type Slot<T> struct {
    #[core.compiler.manualLifetime]
    T value
    bool present = false
}
```

Grammar change: `field: topLevelDefAttr? dataType IDENTIFIER (ASSIGN ternaryExpr)?`. The `#[` preamble token cannot start a
data type, so the grammar stays unambiguous with one token of lookahead. The attribute has the form of the other boolean
attributes, like `#[core.compiler.noReturn]`, and `= false` switches it off.

Why an attribute and no new keyword:

- No identifier becomes reserved (`manual` and `unmanaged` are plausible names of variables and fields in user code).
- An attribute is easy to extend and does not change the type grammar, which has many entry points (parameters, return
  types, casts, template arguments).
- It is a property of the field, not of its type. A `T` in a field is the same type as a `T` in a parameter.

## Semantics

A field with the attribute is called a *manual field* below. Its type, its offset in the LLVM struct and the name
mangling are the same as without the attribute, so no existing program and no existing reference file changes.

### Where it is allowed

| Position                                | Result                                                                        |
|-----------------------------------------|-------------------------------------------------------------------------------|
| Field of a struct (also a generic one)  | Allowed. For `Slot<int>` and `Slot<Buffer>` alike, the instances share the declaration |
| Field of a union                        | Error `INVALID_ATTR_TARGET`. A union only holds trivial types and has no members that run code |
| Field with a reference type             | Error. A reference field has to be bound in the constructor                   |
| Field that composes (`compose`)         | Error. The interfaces and the vtable of a base struct need a constructed base |
| Field with a default value              | Error. A default value is a construction, so it contradicts the attribute      |
| Anywhere else (local, parameter, ...)   | Error `INVALID_ATTR_TARGET` of the existing attribute check (`sema/collect/attr-check.spice`) |

### Constructors

The preamble of a constructor skips a manual field: no call of its default constructor, no default value and no
zero-initialization, also not in debug and test builds. The bytes are whatever the memory held. The check that the struct of a field has a no-args
constructor (the cases `error-missing-no-args-ctor-*`) leaves out manual fields.

### Copy and move constructor, destructor

The struct has to declare its own destructor (`DTOR_REQUIRED`, reported at the struct definition once all definitions of
the module are collected, because the methods are declared outside of the struct). The compiler does not generate an
implicit copy constructor, move constructor or destructor for it, because every body it could generate is wrong for at
least one state of the struct. A declared copy constructor is the fallback of a move, like for any other struct.

**Changed in 5j.5.** The first version of this note said that the copy constructor is mandatory "as for `heap`
(`COPY_CTOR_REQUIRED`, TC:7500-7530)". That is not how legacy works: a struct with a `heap` field gets a *generated* copy
constructor (TC:7515), and `COPY_CTOR_REQUIRED` is only raised where a struct that is not trivially copyable is copied
and has none (legacy `ir-generator.spice:1124`, not ported to the new compiler yet). So no new check is needed: a struct with a manual
field has no implicit copy constructor and is not trivially copyable. Legacy then raises `COPY_CTOR_REQUIRED` at a copy of it
without a declared copy constructor. The compiler accepts such a copy until that check is ported (for all structs, with the IR
generation work packages). Likewise the implicit move constructor is not generated
(`decideMoveCtor` already returns if a copy constructor is declared, and does so for a manual field now), so a move falls
back to the declared copy constructor.

The cleanup of a destructor that the source declares leaves out manual fields: `CleanupPlanner.collectFields` skips
them, so the destructor body is the only place that destructs the payload. The other fields are cleaned up as before.

### Assignment

An assignment to a manual field never destructs the old value: it constructs in place. The field is never treated as
initialized, whatever the lifetime state of the field says, so `decideTargetDtor` returns no destructor for it. This is
what a constructor needs (`this.data = data;` copies or moves the value into the field, `STEAL_TEMPORARY` for a
temporary, `COPY_ASSIGN`/`MOVE_ASSIGN` for a variable, all without the destructor call).

Destruction is explicit. The destructor of the payload is called by name, which the language and the std already allow
(`obj.dtor()`, as in `sDestruct`). An assignment cannot do both, so there is no implicit replace-and-destruct for a
manual field. The struct that wants it writes `this.data.dtor();` and assigns after that.

### Reads, lifetime state, triviality

- A read of a manual field is not checked: no use-before-initialization diagnostic, no field state. The struct knows
  whether the payload is alive.
- `isTriviallyConstructible`, `isTriviallyCopyable` and `isTriviallyDestructible` are false for a struct with a manual
  field, whatever its type is. Otherwise a value pass or a copy of the struct could be a `memcpy` of a payload that does
  not exist, and an array of such structs could skip its destructor calls. (Triviality is about what the compiler may do
  without running the declared members: the declared ones decide.)
- The generics substitute as usual: `Slot<int>` has a manual field of type `int`. Nothing is constructed or destructed
  for an `int` anyway, but the rules above (no zero-initialization, no implicit members) hold.
- `heap` fields: `#[core.compiler.manualLifetime] heap byte* bytes` is allowed. The generated destructor does not free
  it, and the struct has to declare its own, so a free of an uninitialized pointer (the release-build case of #1812) is
  not reachable.

## Diagnostics

All are semantic errors, reported at the field (or at the struct definition for the missing members). The new ones go into
`diagnostics.def` at the end of their family.

| Name                                  | Text                                                              |
|---------------------------------------|-------------------------------------------------------------------|
| `MANUAL_LIFETIME_FIELD_TYPE`          | A field with a manual lifetime cannot be a reference or a composed field |
| `MANUAL_LIFETIME_DEFAULT_VALUE`       | A field with a manual lifetime cannot have a default value        |
| `INVALID_ATTR_TARGET` (exists)        | Invalid attribute target (a union field and every other place)    |
| `COPY_CTOR_REQUIRED` (exists)         | Missing mandatory copy ctor: raised at the copy, as in legacy (not part of 5j.5, see above) |
| `DTOR_REQUIRED` (new)                 | Missing mandatory dtor                                            |

## Where it lives in `src/`

| Layer / folder   | Change                                                                                                                         |
|------------------|--------------------------------------------------------------------------------------------------------------------------------|
| `syntax/parser`  | `DeclParser.parseField` parses `topLevelDefAttr?`. `FieldNode` gets an `attrs` child (AST definition and generator in `tools/gen`) |
| `syntax` tools   | The formatter and the linter print and pass the new child                                                                      |
| `sema/collect`   | Reads the attribute into a flag of the field declaration (`StructDecl.fields`), reports the placement errors above (`attr-check.spice` for the target) and `DTOR_REQUIRED` after all definitions. `aggregate-prepare.spice` reports the reference field, because the type is resolved there, and `aggregate-instantiator.spice` reports it again after the substitution of a template type (`Slot<int&>`) |
| `sema/model`     | `triviality.spice` and `member-queries.spice` read the flag                                                                    |
| `sema/members`   | `default-members.spice` generates no copy and move constructor for a struct with a manual field, and its default constructor and destructor skip the field |
| `sema/check`     | `scope-cleanup.spice` (`collectFields`), `struct-assign.spice` (`decideTargetDtor`, via `TypedExpr.manualField`) and the field lookups of the preamble in `struct-checker.spice` (`checkFieldCalls`, which is where the no-args constructor check is) |
| `sema/lower`     | `implicit-members.spice` (`addPreamble`, `addTransfer`, `addFieldDrops`) skips manual fields                                    |

SIR gets no new node: the skipped members are missing statements. The SIR dump of every program without the attribute is
unchanged, which is the check for the parity gate. The back end needs no change.

## Adoption

`Result` and `Optional` mark their `data` field and declare a copy constructor and a destructor, like this:

```spice
public type Result<T> struct {
    #[core.compiler.manualLifetime]
    T data
    Error error
}

public p Result.ctor(const T& data) { this.data = data; }

public p Result.ctor(const Error& error) { this.error = error; }

public p Result.ctor(const Result<T>& other) {
    if !other.isErr() { this.data = other.data; }
    this.error = other.error;
}

public p Result.dtor() {
    if !this.isErr() { sDestruct(this.data); }
}
```

**Done in the std** (issue #1812, after the bump of stage0 to 0.31.0). The final code differs from the shape above in a few places:

- A payload that the struct has not constructed yet is built in place with `__placement_new<T>(&this.data, ...)` and not assigned, because the assignment
  runs a user-defined `operator=` of the payload type (like the one of `Vector`), which destructs the old value that is not there.
- A `heap` payload is freed by the destructor (the generated destructor did that for a plain field) and transferred by the copy constructor
  (`sMove` of the source, as the implicit copy constructor of a struct with a `heap` field does), so that exactly one holder frees it.
- `Optional.clear()` destructs the payload, and `Optional.set()` clears first, because an assignment to a manual field never destructs the old value.
- There is no move constructor: a move falls back to the declared copy constructor.

## Tests of 5j.5

- Parser (`parser-test.spice`): attribute on a field, with and without a default value, on a union field.
- Collect and prepare: one error case per diagnostic in `typechecker/structs` (`error-manual-field-union`,
  `-reference`, `-generic-reference`, `-compose`, `-default-value`, `-without-dtor`, `-unknown-attribute`, `exception.out`).
- `sema/members` (`members-test.spice`): no implicit members for a manual field, the other fields still decide, the struct is
  never trivial, `hasManualField` and `isManualField`. `sema/lower` (`implicit-members-test.spice`): the preamble skips the field,
  also in a debug build.
- Case `typechecker/structs/success-manual-field-lifetime`: a `Slot` with a manual `Tracked` payload that has no
  constructor without arguments, a declared copy constructor and destructor. It compiles and runs, and its `cout.out` is its output.
- The four reproducers of #1812 with `Result` and `Optional` themselves: `std/runtime/result-owning-payload-lifetime` and `std/data/optional-owning-payload-lifetime`, and `typechecker/structs/success-optional-without-default-ctor-payload` (the former `error-field-not-constructed-optional`).
- The SIR dump of the corpus was unchanged when the mechanism landed (checked with the differential harness, which was removed at the cutover).

## Check for constructors that leave a generic payload unconstructed

The compiler rejects the problem at its source (issue #1812): a
constructor has to construct every field whose declared type is a template parameter of the struct, if that type has a destructor or a copy constructor that is not
trivial and no constructor that can be called without arguments (`Struct field not constructed`). The constructor constructs the field with an assignment to it or
with a call of one of its constructors. The check ignores constructors that delegate to another constructor and constructors that call a method of the struct or pass
`this` on, because such a call may construct the field. It does not apply to the fields of a concrete type, which are also built by an init method in practice
(two-phase initialization). With the attribute, the field is exempt from the check, as it is from the preamble.

## Alternatives considered

| Alternative                                                                       | Why not                                                                                                      |
|-----------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------|
| Special-case `Result<T>` and `Optional<T>` in the compiler                        | Hard-codes two std types, and a user-defined optional or variant has the same bug. Rejected in D8             |
| Allow non-trivial fields in a `union`                                             | A union has no members that run code and a runtime check of the active field. It would need all of this and more |
| A wrapper type `ManualLifetime<T>` that the compiler knows                         | Special-cases a std type again, and the field type changes (`this.data.value`), which breaks every use of `Result` |
| A keyword (`manual T data`)                                                       | Reserves a word, and a qualifier can appear in many type positions the attribute does not                    |
| Skip the field in the implicit copy and move constructor instead of having none         | The copy would hold an unconstructed payload without any hint in the source. A struct with a manual field has to say how it is copied |

## Open questions of the review (not answered, the proposed defaults were implemented)

1. **Syntax.** The attribute `#[core.compiler.manualLifetime]` on a field (proposed), or a keyword? The name of the attribute?
2. **Mandatory members.** The destructor has to be declared and there is no implicit copy and move constructor (implemented), or is
   skipping the field silently in the implicit members preferred?
3. **Assignment.** Never destructs the old value (proposed), or should an assignment to a manual field whose struct
   declares a state flag be able to opt in?
4. **Zero-initialization.** A manual field is not zeroed in debug builds (proposed, so debug and release behave the same),
   or keep the zeroing as a debugging help?
5. **Composition and interfaces.** `compose` fields are rejected (proposed). Is there a use for a manual composed field
   that outweighs the vtable problem?

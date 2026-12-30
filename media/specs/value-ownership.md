# Design note: value ownership

**Status:** all phases are implemented (see [Phases](#phases)).

## Problem

A struct that owns memory has to be copied, moved or taken over whenever its value reaches a new owner. If the compiler
copies it bit by bit instead, two owners free the same memory. If it copies or takes over when it should not, the program
leaks or changes a value that it should not. These bugs keep coming back one at a time (#1409, #1548, #1715, #2283 and
others).

A test of 210 programs (15 kinds of value, 14 destinations, built with AddressSanitizer) on `main` at b54adca4a found
more of them. Every error below was confirmed with a standalone program, all in code without `unsafe`:

| Program                          | Result              |
|----------------------------------|---------------------|
| `dyn x = a;` (plain local)       | use after free      |
| `dyn x = w.h;`                   | use after free      |
| `dyn x = *ptr;`                  | use after free      |
| `dyn x = arr[0];`                | use after free      |
| `x = arr[0];`                    | use after free      |
| `w.h = arr[0];`                  | use after free      |
| `result = arr[0];`               | use after free      |
| `arr = [a];`, `H[1] arr = [a];`  | use after free      |

`H x = w.h;` is correct where `dyn x = w.h;` is not. The released compiler 0.31.4 has the `dyn x = a;` and the
`x = arr[0]` errors too (the others were not tried with it).

The same test showed two limitations, which are not memory safety errors:

- An array never runs the destructors of its elements, so `H[1] arr = [H{...}];` leaks. `array-construction.spice`
  states this.
- An array literal rejects a value of a reference type next to a value: `[a, mk()]` with `H& a` is an error.

## Cause

The decision "copy, move, take over or bit copy" is not made in one place:

| Destination                             | Decided in                                                           |
|-----------------------------------------|----------------------------------------------------------------------|
| Declaration, assignment, return         | `StructAssign.perform`, reached over `AssignRules.getAssignResultType` |
| Field of a struct literal               | `AssignRules.getFieldAssignResultType`                               |
| By-value argument                       | `call-args.spice`, `call-checker.spice`                              |
| Operand of an overloaded operator       | `op-overload.spice`                                                  |
| Ternary                                 | `binary-checker.spice`                                               |
| Item of a `foreach`                     | `iterator-checker.spice`                                             |

Each derives the answer from `isTemporary`, the reference wrapper of the type and, for subscripts, `isSubscriptItem`.
None of the three says what has to be known: **who owns the value**. The errors follow from that:

- An array literal stores its elements bit by bit, also the ones that are places.
- A `dyn` target returns the type of the value early and never reaches the struct rules (except for `move(x)`).
- A call that returns a reference is "temporary" without owning anything (#2283).
- A subscript item is a place that an assignment takes over bit by bit (`takesBitwise`), although the array or pointer
  still owns it.

Nothing checks the result: a bit copy of a struct with a destructor is valid SIR.

## Goals

- One function decides for every destination.
- A new expression kind or destination cannot silently end up with a bit copy.
- A matrix of all combinations runs in CI.

Not a goal: a borrow checker, or a change of what safe references and pointers allow.

## Design

### 1. Ownership of a value

Every checked expression of a struct type gets one of three categories, set where the expression is created:

| Category  | Meaning                               | Examples                                                                       |
|-----------|---------------------------------------|--------------------------------------------------------------------------------|
| `OWNED`   | Nobody else will destruct it          | struct literal, ctor call, function returning a value                          |
| `PLACE`   | Something else owns it and keeps it   | variable, field, dereference, subscript, reference, call returning a reference |
| `EXPIRING`| Owned elsewhere, the source agrees to be moved from | `move(x)`                                                        |

This replaces `isTemporary`, `isSubscriptItem` and the tests for a reference in the ownership decisions. `isTemporary`
stays where it means "may bind to `T&&`" in overload resolution.

The category is `TypedExpr.ownership`, and `getOwnership` reads it. An expression of a reference type is always a `PLACE`, or
`EXPIRING` for a `T&&`. The functions that make an expression set it (`makeTemporaryExpr`, `makePlaceExpr`). An expression
that is built without them has no category, and the compiler panics as soon as its struct value reaches a new owner.

Two expressions are temporaries for the overload resolution, but do not own their value:

- The value of an assignment `a = b` is a `PLACE`: `a` owns it. The result of an overloaded assignment operator is the one of
  its call.
- The cast of a struct has the category of its operand, and stays the same temporary.

### 2. One decision

```spice
type OwnershipAction enum {
    TAKE_OVER, // OWNED: the destination is the new owner, the temporary is no longer tracked
    MOVE,      // EXPIRING: move ctor, else copy ctor
    COPY,      // PLACE: copy ctor
    ELIDE      // A local that a return passes on
}

f<OwnershipAction> OwnershipRules.decide(const TypedExpr& value, const QualType& targetType, DestinationKind destination);
```

| Category   | New owner (declaration, field, element, argument, result) | Overwrite (assignment)                  |
|------------|-----------------------------------------------------------|-----------------------------------------|
| `OWNED`    | take over                                                 | destruct the old value, take over       |
| `EXPIRING` | move                                                      | destruct the old value, move            |
| `PLACE`    | copy                                                      | destruct the old value, copy            |
| trivial    | bit copy                                                  | bit copy                                |

A `PLACE` that needs a copy but cannot be copied correctly is an error at the place of the copy (see
[Non-copyable structs](#non-copyable-structs)). It is never turned into a bit copy.

The exceptions are explicit and few: a destination of a reference type binds, a local in a return is elided, an
overloaded `operator=` replaces the overwrite, and `unsafe` code keeps the bit copy of a subscript item. The order in the
overwrite column matters for `x = x`, which must not destruct the value before it is copied.

An array element and the pointee of a subscript are places like any other: in safe code `x = arr[0]` copies, and taking
the item over takes `move(arr[0])`. Inside `unsafe` blocks the assignment stays a bit copy, which the containers of std
rely on.

`dyn` only infers the type. It then goes through `decide` like a declaration with that type. A value of a `T&` infers the
reference type, so `dyn x = ref` binds `x` to the referent and copies nothing.

A struct or array literal takes each value where it is written, from left to right: the value is copied, moved or read
before the next one is evaluated. A later value cannot change what an earlier one took. The code generator and the
constant evaluator both follow this order.

A value that a literal or a by-value parameter takes over, or the copy that is made for it, belongs to nobody until the
literal is complete or the call is made. If a later value returns an error with `!`, the pending values are destructed
first, the last one first, and then the scopes that the error leaves.

### 3. Non-copyable structs

A struct cannot be copied, if it declares no copy constructor and

- it holds an owning `heap` pointer, directly or through a field, or
- a field needs a copy constructor, but has none that can be called.

The implicit copy constructor used to handle a `heap` field by allocating the size of one pointee and copying its bytes.
That was wrong for a buffer, which has more than one element, and for a pointee that needs its own copy constructor. It
is no longer generated for these structs. `heap-specifier.md` already states that the copy constructor is mandatory for a
struct with a `heap` field.

The error is reported where a copy is needed, not at the declaration of the struct: a struct that is only constructed,
moved and destructed needs no copy constructor. The message names the struct and the field, and suggests to declare a copy
constructor or to use `move`.

This breaks programs that copy such a struct today, including ones where the copy of the single pointee was correct. In
std, the `Node` types of `binary-tree.spice`, `linked-list.spice` and `doubly-linked-list.spice` have `heap` fields and no
copy constructor; their containers have to be checked for copies.

### 4. A check on the SIR

A verifier pass (`src/sema/sir/ownership-verifier.spice`) runs behind the lowering, in compilers that are built in debug
mode. The tests and the matrix run with such a compiler. For every node that stores a struct value into an owning slot,
it compares what the node records with the value:

- A copy or a move names its constructor.
- A value that is taken over is a temporary, and its scope does not destruct it any more.
- A local variable that a return passes on is the `handedLocal` of the return.
- A bit copy without any of these needs a struct that is trivially copyable.
- An assignment in an `unsafe` block, that copies the bits on purpose, has a kind of its own (`AssignKind::BIT_COPY`).

Everything else is an internal compiler error at the place of the node. This catches a destination that nobody taught
about ownership, even if no test runs the program. The nodes have no field for the action: it would repeat what they
record already, and could be wrong itself. Instead of an action `TRIVIAL`, the verifier asks whether the type is
trivially copyable.

An array that owns its elements is checked like a struct. The verifier does not look at the arguments of external
functions, which do not destruct them.

### 5. Array elements

An array destructs its elements when its lifetime ends, in the reverse order of their construction, and an assignment to
an element destructs the old value like any other overwrite.

An array of structs that are not trivially copyable or not trivially destructible *owns its elements* (`ownsElements`).
`decide` handles it like a struct: an array literal and a call that returns an array are temporaries, a copy or a move
calls the constructor for every element, and a literal takes its temporaries over. The nodes of the SIR stay the same: a
constructor or destructor on a node whose type is an array applies to all elements. The implicit members of a struct
treat an array field like a field of the type of its elements. All other arrays are still copied bit by bit.

Only constructed elements may be destructed:

- An array that is declared without a value constructs its elements with their constructor without arguments. If the
  elements need a destructor and have no such constructor, the declaration is an error, like the one of a single struct.
  Elements that need no destructor keep the zero value then.
- `result` has to be assigned as a whole before it is used in any other way, if a variable of its type has to be
  constructed or destructed: the caller destructs the whole value. Everything else is the error `RESULT_NOT_CONSTRUCTED`.
  This also applies to a single struct. Any other `result` starts with its default value.
- The first assignment to an element constructs it, if nothing did before: in a
  constructor for an element of a field whose struct has no constructor without arguments. A later assignment to an
  element of such a field in the same constructor cannot be told from the first one, so it leaks the old element.

An array parameter is the array of the caller, so it owns nothing: the callee does not destruct it, and returning it
copies the elements. An overloaded `operator=` of the struct is not called for the assignment of a whole array.

This changes programs that free the members of the elements of an array themselves, which free them a second time now. A
release note announces the change.

### 6. The matrix test

`tools/fuzz_ownership.py`, in the style of the other fuzzers:

- **Sources:** every category and expression kind, including generic structs, unions, interfaces, lambda captures and
  globals.
- **Destinations:** every row of the table above, plus `foreach` items, lambda arguments, operator operands, `sNew`.
- **Types:** trivial, with destructor only, with copy ctor, with move ctor, non-copyable heap field, nested.
- **Oracle:** AddressSanitizer for double frees and use after free, and a type that counts its constructions,
  destructions and copies. The counts catch what no sanitizer sees: a copy instead of a move, or a destructor that never
  runs.

One program per case, each with its own output directory (two builds into the same directory overwrite each other's
object files). The full matrix runs in the CI of every pull request. Failing combinations that are not fixed yet are
listed in the script, so the list can only shrink.

An array of structs and a struct with an array field are kinds of values, too. The copies and moves of a statement are
counted per element.

Not part of the matrix yet: unions, interfaces, globals (a global cannot have a struct type), `foreach` items without an
initializer, `sNew` and a struct with a destructor only. For the last one, the design does not say whether a bit copy is
correct.

## Phases

| Phase | Content                                                             | Result                              |
|-------|---------------------------------------------------------------------|-------------------------------------|
| 1     | Matrix test with the list of known failures                         | The full extent is known            |
| 2     | Fix the `dyn`, subscript and array literal errors in the current code | No known use after free             |
| 3     | Categories and `decide`, one destination per pull request           | One decision, behavior pinned by 1  |
| 4     | The error for non-copyable structs                                  | No wrong implicit copies            |
| 5     | SIR verifier                                                        | New gaps fail at compile time       |
| 6     | Destructors for array elements, with a release note                 | The array leak is gone              |

Phase 3 is done: declarations, assignments, returns, the fields of struct literals, the elements of array literals, the
sides of a ternary, by-value arguments, also the ones of `__new` and `__placement_new`, the operands of overloaded
operators and the items of `foreach`. An assignment to a reference writes its referent. A reference field is always
bound, except in the constructor that initializes it, so its referent is destructed like any other value that is
overwritten. An external function does not destruct its parameters, so it always gets a copy, that the caller destructs.
The item of a `foreach` is a reference to a value of the iterator or a copy of it, and the loop destructs the value of
an initializer before. An iterator that is not made by the loop belongs to somebody else, so the loop does not destruct
it. A ternary is a reference only if both sides refer to a place. Next to a temporary, it is a value, also for a struct
that needs no destructor.

Phase 4 is done: a copy of a struct that cannot be copied is the error `COPY_CTOR_REQUIRED`, also for a struct with a
field of a manual lifetime. A move of a struct is an error, too, if a field can neither be moved nor copied. The
explicit copies `T(value)` and `__new<T>(value)` report that the value does not bind to the move constructor. The
assignment of a subscript item in an `unsafe` block stays a bit copy. Every instantiation of a generic struct gets an
implicit move constructor now: one that was made late had none, and its moves fell back to the implicit copy
constructor.

Phase 5 is done. The verifier found the value of an expression lambda (`() -> captured`), which was returned without a
decision: a captured struct or a field was destructed twice, and the parameters and temporaries of the expression
leaked. It is returned like the value of a return statement now. The default value of a field that names a global shared
the memory of the global. The field gets a copy now, and so does a global that is initialized with another one.

The pointee of a `heap T*` is a `T` without the `heap` qualifier, which belongs to the pointer. So `*ptr` is copied like any
other place, and the pointer still owns its pointee.

Phase 2 comes before the refactoring, because the errors are in released code. Phase 3 is a set of `[NFC]` changes where
the matrix does not change, and fixes where it does.

`src/` is built by the stage0 compiler, which keeps these bugs until the next bump. It must not use the affected forms.

## Testing

Every fix adds a reference test with `--sanitizer=address` under `test/test-files/irgenerator`. The matrix finds bugs, the
reference tests pin them.

Phase 6 is done. Before, a copy of an array shared the memory of its elements with the original, and a function that
returned an array destructed the elements before the caller could use them. A lambda captures an array of structs by
reference, like a struct.

The elements of an array literal are values, also if they are given as references: `[a, make()]` with `H& a` copies `a`, and
`[a, a]` is an `H[2]`. With that, the matrix has no known failures left.

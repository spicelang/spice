---
title: Compile-time Evaluation
---

The compiler can run code while it compiles. Where a value is needed at compile time, it may call functions, build
structs and use types of the standard library like `String`.

## Static assertions

A `static_assert` checks a condition at compile time. It takes the condition and a message, which has to be a string
literal. If the condition is false, the compilation fails with the message.

```spice
type Header struct {
    int tag
    long length
}

f<int> square(int x) {
    return x * x;
}

static_assert(sizeof<Header>() == 16l, "Header must be 16 bytes");
static_assert(square(4) == 16, "square is broken");

f<int> main() {
    static_assert(String("hello").getLength() == 5ul, "wrong length");
}
```

A `static_assert` can stand outside of functions and in function bodies. It generates no code. It is checked behind a
`return` as well, but not in a branch that the compiler removes, like the body of an `if false`. In a generic function or a
method of a generic struct it is checked for every set of types that the program uses:

```spice
type T dyn;

p store<T>(T value) {
    static_assert(sizeof<T>() <= 8l, "The value does not fit into a slot");
}

f<int> main() {
    store<int>(1);
}
```

## Global variables

The initializer of a global variable can be any expression. It is evaluated at compile time, so a table size, a bit mask
or a flag can be computed by a function. A `const` global with a computed value behaves like one with a literal: a read
of it is a constant, so an `if` on it is decided while compiling.

```spice
f<int> square(int x) {
    return x * x;
}

const int LIMIT = SIZE * 2; // The order of the declarations does not matter
const int SIZE = square(8);
const bool LARGE = SIZE > 32;

f<int> main() {
    if LARGE {
        printf("%d %d\n", SIZE, LIMIT);
    }
}
```

A global with a computed value needs an explicit type: `int`, `short`, `long`, `byte`, `char`, `bool`, `double`, `string`,
an enum, a pointer, or an array or a struct. [Tables and structs](#tables-and-structs) and [Heap memory](#heap-memory)
describe what these can hold. A `const` global of type `int` can also be the [size of an array](#array-sizes). The
initializer can only read globals that are `const`, and a global whose value depends on itself is an error.

## Tables and structs

A computed array or struct becomes a part of the program, so nothing has to fill it at runtime. A `const` one is placed in
read-only memory.

```spice
f<int[256]> makeSquares() {
    int[256] table;
    for int i = 0; i < 256; i++ {
        table[i] = i * i;
    }
    return table;
}

const int[256] SQUARES = makeSquares();

f<int> main() {
    printf("%d\n", SQUARES[12]);
}
```

Every element of the result has to be set. Interface values are not supported in such a value yet. A computed value takes
at most 16 MiB.

A union in such a value keeps its active field, which can hold everything that a field of a struct can hold.

A field of such a value can refer to a function, which builds a table of functions at compile time. A function
of another module has to be `public`. The field can also refer to a lambda, if the lambda is written in the same module and
has no captures.

## Heap memory

The result of an evaluation may own heap memory, like a `String` or a `Vector`. That memory becomes a read-only part of the
program. Using the constant at runtime copies it with the copy constructor, which allocates new heap memory.

```spice
f<String> makeGreeting() {
    String greeting = String("Hello");
    greeting.append(" World");
    return greeting;
}

const String GREETING = makeGreeting();

f<int> main() {
    String copy = GREETING;
    copy.append("!");
    printf("%s\n", copy.getRaw());
}
```

A `string` or a pointer can be computed as well. A computed `string` behaves like a literal. The memory that a computed
pointer points to is promoted like the one above.

Such a global has to be `const`, because the memory can neither be freed nor reallocated. For the same reason, calling a
method without `const` on it is an error. Writing to it in another way, like through a `const String&` parameter, is
undefined behavior. A result that points to a local variable of the evaluated function, or to freed memory, is an error.

## Case labels

The label of a `case` can be any expression with a value of a type that a `switch` takes. It is evaluated at compile
time, and two labels with the same value are an error.

```spice
f<int> square(int x) {
    return x * x;
}

f<int> main() {
    switch 9 {
        case 1 + 1, square(3): { printf("small"); }
        default: { printf("other"); }
    }
}
```

Such a label cannot read the variables of the function around it, and it cannot use its generic types.

## Enum item values

The value of an enum item can be any expression of type `int`, which is evaluated at compile time.

```spice
const int SHIFT = 4;

f<int> square(int x) {
    return x * x;
}

type Flags enum {
    SMALL = 1 << 0,
    LARGE = 1 << SHIFT,
    BOTH = Flags::SMALL | Flags::LARGE,
    SQUARE = square(5)
}

f<int> main() {
    printf("%d %d", Flags::BOTH, Flags::SQUARE);
}
```

Like an [array size in a declaration](#array-sizes), such a value can only use what is declared before the enum. It can also
use the items of the same enum that come before it, if they have an explicit value.

## Array sizes

The size of an array can be any expression of type `int`, which is evaluated at compile time.

```spice
f<int> square(int x) {
    return x * x;
}

f<int> main() {
    int[square(3)] values;
    printf("%d", len(values));
}
```

The sizes in the declaration of a struct field, a parameter, a return type or a global variable can also call functions, but
only use what is declared before them:

```spice
const int BASE = 4;
const int DOUBLED = BASE * 2;

f<int> popcount(unsigned int value) {
    int count = 0;
    while value != 0u {
        count += cast<int>(value & 1u);
        value = value >> 1u;
    }
    return count;
}

type Block struct {
    int[DOUBLED + 1] values
    int[popcount(0xFFu)] bits
}

f<int> main() {
    Block block;
    printf("%d %d", len(block.values), len(block.bits));
}
```

This also holds for the functions that a called function uses, and for all of its overloads. In addition, these functions
cannot use the structs, interfaces and unions of the same source file. Those of an imported source file can be used, unless it
imports this one back. Move the functions to a source file of their own if they need more.

Inside of template arguments, not every expression is accepted yet. `Vector<int[BASE * 2]>` works, but
`Vector<int[BASE + 1]>` and `Vector<int[cast<int>(2)]>` are parser errors. Put such a size into a constant first.

## What can be evaluated

There is no annotation for functions. A function can be called at compile time if the evaluation of this call does not
reach an operation that only works at runtime. These are:

- calls of external functions, other than these functions of libc: `malloc`, `realloc`, `free`, `memcpy`, `memmove`,
  `memcmp`, `strlen` and `strcmp`
- builtins like `printf`, `syscall` or `asm`, atomic and volatile accesses and threads
- reads and writes of global variables that are not `const`

The check happens while the code is evaluated, so a `printf` in a branch that is not taken does no harm.

The condition of a `static_assert` cannot read the variables of the function around it. It can only read globals that are
`const`, like the initializer of a global variable.

Undefined behavior, like a division by zero or an access out of bounds, is a compile error. The error message shows the
chain of calls that led to it.

## Limits

The evaluation of one `static_assert` or one global variable stops with an error after 10 million steps, at a call depth of 512 or if it
allocates more than 256 MiB. Work on memory counts as steps too: every 64 bytes that are allocated, read, written or copied
count as one, so a few calls like `memcpy` on large blocks cannot run without end. These limits cannot be changed.

On targets with 32-bit pointers, like `wasm32`, code that uses pointers or references cannot be evaluated yet. This includes
method calls and types like `String`. Calculations with numbers and arrays work.

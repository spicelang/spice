---
title: Primitive data types
---

Spice supports eight different primitive data types out of the box: `double`, `int`, `short`, `long`, `byte`, `char`, `string` and
`bool`. In addition, there is a builtin type-inferred type, called `dyn`.
Let us take a look at each one individually!

## The `double` data type
Doubles are signed double-precision 64-bit IEEE 754 floating point numbers.

### Variables
In Spice, variables of type `double` can be defined like this:
```spice
double variable1 = 56.9042;

double variable2;
variable2 = -0.2349;
```

### Literals
Double literals require a decimal separator, may have a preceding sign and the scientific notation is supported.

They must match the following regular expression:
```
[-]?[0-9]*[.][0-9]+([eE][+-]?[0-9]+)?
```

Examples:
```spice
-0.5
611.456
2.51e-11
```

## The `int` data type
Integers are whole numbers of 32-bit.
Signed integers have a range from a min of -2,147,483,648 to a max of 2,147,483,647.
Unsigned integers have a range from a min of 0 to a max of 4,294,967,295.

### Variables
In Spice, variables of type `int` can be defined like this:
```spice
int variable1 = 903;

int variable2;
variable2 = -2;

unsigned int variable3 = 4294967295u;
```

### Literals
Integer literals may have a preceding sign. The literal can be noted in decimal, binary, hexadecimal or octal system,
each with its respective prefix and number/letter range. For unsigned int literals, the suffix `u` can be appended.
Scientific notation is currently not supported.

They must match the following regular expression:
```
INT_LIT := [-]?(DEC_LIT | BIN_LIT | HEX_LIT | OCT_LIT)[u]?;
DEC_LIT := ([0][dD])?[0-9]+;
BIN_LIT := [0][bB][01]+;
HEX_LIT := [0][xXhH][0-9a-fA-F]+;
OCT_LIT := [0][oO][0-7]+;
```

Examples:
```spice
123
-5
0D6
0b101
0xf6a9
0o71037u
```

## The `short` data type
Shorts are whole numbers of 16-bit.
Signed shorts have a range from a min of -32,768 to a max of 32,767.
Unsigned shorts have a range from a min of 0 to a max of 65535.

### Variables
In Spice, variables of type `short` can be defined like this:
```spice
short variable1 = 15s;

short variable2;
variable2 = 0s;

unsigned short variable3 = 65535us;
```

### Literals
Short literals may have a preceding sign. The literal can be noted in decimal, binary, hexadecimal or octal system,
each with its respective prefix and number/letter range. For unsigned short literals, the suffix `u` can be appended.
The literal must end with the suffix `s`.
Scientific notation is currently not supported.

They must match the following regular expression:
```
SHORT_LIT := [-]?(DEC_LIT | BIN_LIT | HEX_LIT | OCT_LIT)[u]?s;
DEC_LIT := ([0][dD])?[0-9]+;
BIN_LIT := [0][bB][01]+;
HEX_LIT := [0][xXhH][0-9a-fA-F]+;
OCT_LIT := [0][oO][0-7]+;
```

Examples:
```spice
0s
-87s
0d45us
0b0010s
0x76cbus
0o04324s
```

## The `long` data type
Longs are whole numbers of 64-bit.
Signed long have a range from a min of -9,223,372,036,854,775,808 to a max of 9,223,372,036,854,775,807.
Unsigned integers have a range from a min of 0 to a max of 18,446,744,073,709,551,615.

### Variables
In Spice, variables of type `long` can be defined like this:
```spice
long variable1 = 12492309573l;

long variable2;
variable2 = -34945968l;

unsigned long variable3 = 18446744073709551615ul;
```

### Literals
Long literals may have a preceding sign. The literal can be noted in decimal, binary, hexadecimal or octal system,
each with its respective prefix and number/letter range. For unsigned long literals, the suffix `u` can be appended.
The literal must end with the suffix `l`.
Scientific notation is currently not supported.

They must match the following regular expression:
```
LONG_LIT := [-]?(DEC_LIT | BIN_LIT | HEX_LIT | OCT_LIT)[u]?l;
DEC_LIT := ([0][dD])?[0-9]+;
BIN_LIT := [0][bB][01]+;
HEX_LIT := [0][xXhH][0-9a-fA-F]+;
OCT_LIT := [0][oO][0-7]+;
```

Examples:
```spice
9283423923l
-435987l
0d7539ul
0b11001ul
0x7821l
0o6666ul
```

## Signedness of integer literals and operations
Integer literals with the suffix `u` (e.g. `1u`, `1us`, `1ul`) are unsigned, all others are signed.

Arithmetic and bitwise operations on `int`, `short` and `long` operands work like in C: both operands are converted to the
wider of both types, and the result is unsigned if the operand of that type is unsigned. Examples:

- `unsigned long + unsigned long`, `long + unsigned long` and `unsigned int + unsigned long` result in an `unsigned long`
- `unsigned int + long` results in a `long`, because a `long` can hold all values of an `unsigned int`

The result of a shift operation and of a compound assignment like `+=` has the signedness of the left operand. Division,
remainder and comparisons are performed unsigned, if the common type of both operands is unsigned. Unary operators that
return an integer (e.g. `-`, `~`, `++` and `--`) keep the signedness of their operand.

### Integer overflow
Addition, subtraction and multiplication (also in the form of `+=`, `-=`, `*=`, `++` and `--`) wrap around on overflow,
for signed and unsigned operands. The result is the one of two's complement arithmetic, so the maximum value plus one is
the minimum value of the type. Signed overflow is not undefined behavior, as it is in C, and the compiler does not assume
that it never happens when it optimizes:

```spice
int max = 2147483647;
max++; // max is -2147483648 now
```

Overflow is not detected at runtime. If you have to detect it, check the operands before the operation.

## The `byte` data type
Bytes are unsigned whole numbers of 8-bit, which have a range from a min of 0 to a max of 255.

### Variables
In Spice, variables of type `byte` can be defined like this:
```spice
byte variable1 = cast<byte>(11);

byte variable2;
variable2 = cast<byte>(12);
```

### Literals
There are no byte literals in Spice. Use type casting to cast an int, short or long literal to a byte.

```spice
byte b = cast<byte>(123u);
```

## The `char` data type
Chars are unsigned whole numbers of 8-bit, which have a range from a min of 0 to a max of 255. The value of a char represents the UTF-8 sign of the  8-bit integer value.

### Variables
In Spice, variables of type `char` can be defined like this:
```spice
char variable1 = 'A';

char variable2;
variable2 = '.';
```

### Literals
Char literals are noted either as a single character or a single [escape sequence](#escape-sequences), enclosed in single
quotes.

Examples:
```spice
'c'
'\n'
'\x41'
```

## The `string` data type
Strings are immutable sequences of 8-bit integers (chars) and contain text-like information. The length of a string is unlimited.

!!! info "Note"
    This type of string is immutable. So if you want to mutate your string at runtime, you can use the
    [builtin String data type](builtin-types.md#the-string-data-type).

!!! tip "Tip"
    Use the `string` primitive type over the `String` builtin type as much as possible, due to its advantages in runtime
    performance. The usage of the `String` builtin type is only recommended, when you need to modify the value of the
    string at runtime.

### Variables
In Spice, variables of type `string` can be defined like this:
```spice
string variable1 = "test string";

string variable2;
variable2 = "Hello World!";
```

A `string` variable without an initializer is a null pointer, like any other pointer. It does not point to an empty
string. Compare it to `nil<string>` to check, whether it was assigned, and do not pass it to functions that expect a valid
C string, like `printf("%s", ...)`.
```spice
string text;
assert text == nil<string>;
```

### Literals
String literals are noted as a sequence of characters and/or [escape sequences](#escape-sequences), enclosed in double
quotes. They must be terminated in the same line.

Examples:
```spice
"this is a test"
"\n\t\r\"' hello"
"\x1B[1mbold\033[0m"
```

## Escape sequences
Char and string literals support the same escape sequences:

| Escape sequence | Meaning                                                                      |
|-----------------|------------------------------------------------------------------------------|
| `\a`            | Bell (`0x07`)                                                                |
| `\b`            | Backspace (`0x08`)                                                           |
| `\f`            | Form feed (`0x0C`)                                                           |
| `\n`            | Line feed (`0x0A`)                                                           |
| `\r`            | Carriage return (`0x0D`)                                                     |
| `\t`            | Horizontal tab (`0x09`)                                                      |
| `\v`            | Vertical tab (`0x0B`)                                                        |
| `\\`            | Backslash                                                                    |
| `\?`            | Question mark                                                                |
| `\'`            | Single quote                                                                 |
| `\"`            | Double quote                                                                 |
| `\ooo`          | Octal value with one to three octal digits, up to `\377` (e.g. `\0`, `\033`) |
| `\xHH`          | Hex value with exactly two hex digits (e.g. `\x1B`)                          |

Any other escape sequence is a compile error. To write a backslash, escape it as `\\`.

## The `bool` data type
Booleans are 1-bit integers and can be assigned with the exactly two values: `true` or `false`.

!!! info "Additional information"
    Many language components like [if statements](if-statements.md), [for loops](for-loops.md),
    [while loops](while-loops.md), etc. use the `bool` data type as evaluation unit for conditions.
    You can find more information about that in the respective sections.

### Variables
In Spice, variables of type `bool` can be defined like this:
```spice
bool variable1 = true;

bool variable2;
variable2 = false;
```

### Literals
Bool literals are either the keyword `true` or `false`.

## The `dyn` data type
The `dyn` data type (`dyn` stands for dynamic) is a more unconventional data type. The concrete type of a `dyn`
variable or field gets inferred at compile time so that the language stays type-safe. This also means, that once you
assign a value to a `dyn` variable, the type is pinned and can't be inferred anymore. Assigning a value of another type
to the same variable will result in a compile error.

!!! note "Usage of the dyn data type"
    The dyn data type can not be used everywhere. Function arguments can only be declared as `dyn`, when they have a default value
    attached to them, from which the type can be inferred. For more information about [functions](functions.md), please visit the respective
    documentation section.

### Variables
Dyn variables can be defined like this:

```spice
dyn variable1 = 1.24;
dyn variable2 = -67;
dyn variable3;
dyn variable4 = false;

variable3 = "demo string";
```

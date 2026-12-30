---
title: Operator Precedence
---

The following table shows how Spice prioritizes the supported operators. The list is sorted top to bottom in descending precedence.

## Precedence table

| Precedence | Operator       | Description                          | Associativity | Modifying |
| ---------- |----------------| ------------------------------------ | ------------- | --------- |
| 1          | `a()`          | Function/procedure call              | left to right | no        |
| 1          | `::`           | Scope access operator                | left to right | no        |
| 1          | `.`            | Member access operator               | left to right | no        |
| 1          | `a[]`          | Subscript operator                   | left to right | no        |
| 1          | `a++`          | Postfix increment operator           | left to right | yes       |
| 1          | `a--`          | Postfix decrement operator           | left to right | yes       |
| 1          | `a!`           | Error propagation operator           | left to right | no        |
| 2          | `-`            | Unary minus operator                 | right to left | no        |
| 2          | `++a`          | Prefix increment operator            | right to left | yes       |
| 2          | `--a`          | Prefix decrement operator            | right to left | yes       |
| 2          | `!`            | Logical not operator                 | right to left | no        |
| 2          | `~`            | Bitwise not operator                 | right to left | no        |
| 2          | `*`            | Indirection operator                 | right to left | no        |
| 2          | `&`            | Address-of operator                  | right to left | no        |
| 3          | `cast<type>()` | Type cast operator                   | right to left | no        |
| 4          | `*`            | Multiplication                       | left to right | no        |
| 4          | `/`            | Division                             | left to right | no        |
| 4          | `%`            | Remainder                            | left to right | no        |
| 5          | `+`            | Addition                             | left to right | no        |
| 5          | `-`            | Subtraction                          | left to right | no        |
| 6          | `<<`           | Bitwise left shift operator          | left to right | no        |
| 6          | `>>`           | Bitwise right shift operator         | left to right | no        |
| 7          | `<`            | Relational less operator             | left to right | no        |
| 7          | `>`            | Relational greater operator          | left to right | no        |
| 7          | `<=`           | Relational less equal operator       | left to right | no        |
| 7          | `>=`           | Relational greater equal operator    | left to right | no        |
| 8          | `==`           | Equal operator                       | left to right | no        |
| 8          | `!=`           | Not equal operator                   | left to right | no        |
| 9          | `&`            | Bitwise and operator                 | left to right | no        |
| 10         | `^`            | Bitwise xor operator                 | left to right | no        |
| 11         | `|`            | Bitwise or operator                  | left to right | no        |
| 12         | `&&`           | Logical and operator                 | left to right | no        |
| 13         | `||`           | Logical or operator                  | left to right | no        |
| 14         | `a?b:c`        | Ternary conditional                  | right to left | no        |
| 15         | `=`            | Assign operator                      | right to left | yes       |
| 15         | `+=`           | Compound sum assign operator         | right to left | yes       |
| 15         | `-=`           | Compound difference assign operator  | right to left | yes       |
| 15         | `*=`           | Compound product assign operator     | right to left | yes       |
| 15         | `/=`           | Compound quotient assign operator    | right to left | yes       |
| 15         | `%=`           | Compound remainder assign operator   | right to left | yes       |
| 15         | `<<=`          | Compound shift left assign operator  | right to left | yes       |
| 15         | `>>=`          | Compound shift right assign operator | right to left | yes       |
| 15         | `&=`           | Compound bitwise and assign operator | right to left | yes       |
| 15         | `|=`           | Compound bitwise or assign operator  | right to left | yes       |
| 15         | `^=`           | Compound bitwise xor assign operator | right to left | yes       |
| 16         | `,`            | Comma                                | left to right | no        |

## Nesting limit

Expressions, statement blocks, data types and the branches of an `else if` chain can be nested up to 256 levels deep. They share this budget: a function body takes one level, and every nested pair of parentheses, brackets, blocks or generic type arguments takes one more, as does every `else if` branch of a chain. So a chain can have up to 254 `else if` branches, use a `switch` for more. Deeper input is rejected with the error `Nesting is too deep` and does not crash the compiler. Every link of a chain of postfix operators takes one level as well, i.e. the member accesses, subscripts and calls of `a.b[0].c()`, and `++`, `--` and `!`. Flat chains of binary operators like `a + b + c + ...` do not count as nesting, but have a limit of their own: an expression can chain up to 2048 binary operators. Split longer ones into several statements, e.g. with `+=`.

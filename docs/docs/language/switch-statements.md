---
title: Switch Statements
---

Switch statements in Spice can be used to execute different code paths based on the value of a variable. This is similar to
`switch` statements in other languages, but with some differences. The expression in the `switch` statement can be of type `int`,
`long`, `short`, `byte`, `char`, `bool` or an enum and the individual match expressions need to be literals or enum items of the
respective type.

## Usage

Here's a simple example for an `switch` statement:
```spice
switch number {
    case 0: { printf("Zero"); }
    case 1: { printf("One"); }
    case 2: { printf("Two"); }
    case 3: { printf("Three"); }
    case 4: { printf("Four"); }
    case 5: { printf("Five"); }
    case 6: { printf("Six"); }
    case 7: { printf("Seven"); }
    case 8: { printf("Eight"); }
    case 9: { printf("Nine"); }
    default: { printf("NaN"); }
}
```
Each `case` branch gets executed, if the value of the `switch` statement matches the value of the case branch. If no case branch
matches, the optional `default` branch gets executed. The default branch must be the last branch in the `switch` statement, the
order of case branches does not matter.

!!! note "Optional parentheses"
    As with the for, foreach and while loops, the parentheses around the head of the `switch` statement are optional.

Let's take a look at a switch statement:
```spice
switch (input) {
    case 0, 2, 4, 6, 8: { printf("Even"); }
    case 1, 3, 5, 7, 9: { printf("Odd"); }
}
```
This piece of code is a bit pointless, but you can see, that you can also assign two constant values to result in the same branch
being executed. A constant may occur only once in a `switch` statement: a `case` branch with the value of an earlier one, in the same
or in another branch, is a compile-time error.

## Returning from a switch statement

A `switch` statement only returns on all control paths, if all of its branches return. Without a `default` branch, the control
flow continues after the `switch` statement if no case branch matches. So a function, whose last statement is a `switch` statement
without `default` branch, needs a trailing `return` statement:
```spice
f<int> classify(int value) {
    switch value {
        case 1: { return 10; }
        case 2: { return 20; }
    }
    return 99; // Executed for all other values
}
```
The only exception are `switch` statements over enums, whose case branches cover all items of the enum:
```spice
type Color enum { RED, GREEN, BLUE }

f<bool> isWarm(Color color) {
    switch color {
        case Color::RED: { return true; }
        case Color::GREEN, Color::BLUE: { return false; }
    }
    // No return required, since the switch statement above is exhaustive
}
```

## Fallthrough

In Spice, the `switch` statement does not fall through by default. This means, that you don't need to use the `break` keyword to
prevent the next case from being executed, like in other languages. In Spice, you have to use the `fallthrough` keyword to fall
through to the next case branch. This originated from the assumption, that you more often want to execute one branch, instead of
having fallthrough behavior.

The fallthrough keyword can be used like this:
```spice
int i = 1;
switch i {
    case 1, 2: {
        printf("1 or 2\n");
        fallthrough;
    }
    case 6, 9: {
        printf("6 or 9\n");
    }
    default: {
        printf("Default\n");
    }
}
```
The `fallthrough` keyword ensures that in the above example, the `case 6, 9` branch gets executed, even though the value of `i`
is `1` or `2` and the respective branch was executed beforehand.

The last case branch falls through to the `default` branch. If the switch statement has no `default` branch, there is no branch
to fall through to, so `fallthrough` is not allowed in its last case branch.

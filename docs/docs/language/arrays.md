---
title: Arrays
---

You can use arrays in Spice for any [primitive](primitive-types.md) or custom [struct](structs.md) data type.

## Usage

To initialize an `array` e.g. of type string, you can write:
```spice
string[3] myStringArray = [ "First item", "Second Item", "Third item" ];
```

The `3` in the brackets is the size of the array. It must be at least `1`. The initial values can be provided in square brackets after the assign operator and
must be of the same data type. <br>
You can only initialize an array with the number of items equal the arrays size or no items.

| Type     | Default value                               |
|----------|---------------------------------------------|
| `int`    | `0`                                         |
| `double` | `0.0`                                       |
| `string` | `""`                                        |
| `bool`   | `false`                                     |
| `struct` | Instance with default values for all fields |

To access an array item, you can use the index. The indexes are >= 0 per definition:
```spice
string item3Value = myStringArray[2];
```

More complex expressions for initial array values and item indexing are possible. Here's an example:
```spice
// Initialize array
dyn condition = 1 != 2;
bool[3] myBoolArray = [ condition ? true : false, false, true ];

// Access item 0
int i = 2;
bool itemValue = myBoolArray[i -= 2];

printf("Value: %u", itemValue);
```

## Arrays as parameters

Like in C, an array parameter decays to a pointer to the callers array. No copy is made when calling the function, so
assigning to an item of the parameter modifies the array of the caller:

```spice
p setFirst(int[3] values) {
    values[0] = 42; // Modifies the array of the caller
}

f<int> main() {
    int[3] numbers = [ 1, 2, 3 ];
    setFirst(numbers);
    printf("First item: %d", numbers[0]); // Prints 42
}
```

If you want the callee to work on its own copy, pass a copy explicitly. To hand over an array of arbitrary size, use an
unsized array parameter (e.g. `int[]`) instead, which is a plain pointer without a known item count.

## Arrays as spans

A `Span<T>` from `std/data/span` is a non-owning view of a sequence of items: the address of the first item and the number of
items. A sized array converts to a span implicitly when it is passed to a parameter of a span type, so the callee gets the
item count without a second argument. A generic span parameter infers its item type from the array:

```spice
import "std/data/span";

type T dyn;

f<T> sum<T>(Span<const T> items) {
    T total = items.get(0ul);
    for unsigned long i = 1ul; i < items.getSize(); i++ {
        total += items.get(i);
    }
    return total;
}

f<int> main() {
    int[3] numbers = [ 1, 2, 3 ];
    printf("Sum: %d\n", sum(numbers)); // Prints 6
    printf("Sum: %d\n", sum([ 4, 5 ])); // Prints 9
}
```

The items are not converted: an `int[3]` does not convert to a `Span<long>`. A span gives write access to the items, so a
`const` array only converts to a span of `const` items, like `Span<const int>`. The span does not extend the lifetime of the
items: a span over an array literal is only valid until the end of the statement that contains the literal.

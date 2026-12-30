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
must be of the same data type. The items are values, so a [reference](references.md) is copied into its item. <br>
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

## Arrays of structs

An array owns its elements. It treats each of them like a variable of the struct:

- An array that is declared without a value calls the [constructor](constructors-destructors.md) without arguments for every
  element. If the struct has a destructor and other constructors, but none without arguments, the array needs a value.
- An array literal takes over the temporaries it consists of, and copies all other values.
- A copy or a [`move`](builtins.md#the-move-builtin) of the array copies or moves every element. An array of structs that
  cannot be copied can still be moved.
- An assignment to an element destructs the old element.
- A function that returns such an array has to assign [`result`](functions.md#the-implicit-result-variable) as a whole before
  it uses single elements of it. To fill the elements one by one, use a local array and return it.
- At the end of its lifetime, the array destructs its elements, the last one first. This also applies to a struct with an
  array field.

```spice
type Item struct {
    int id
}

p Item.ctor(int id = 0) {
    this.id = id;
}

p Item.dtor() {
    printf("dtor %d\n", this.id);
}

f<int> main() {
    Item[2] items = [Item(1), Item(2)];
    items[0] = Item(3); // prints "dtor 1"
} // prints "dtor 2" and "dtor 3"
```

!!! note
    Up to version 0.31, an array did not destruct its elements. Programs that worked around this by releasing the memory of
    the elements themselves release it twice now. Remove the manual cleanup.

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

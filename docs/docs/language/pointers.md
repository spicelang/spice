---
title: Pointers
---

Spice supports pointers by providing the address-of operator `&` and indirection operator `*`. <br>
For any primitive or custom data type you can also use the respective pointer type. For the `int` type, the pointer type is `int*`.

## Usage

See an example here:
```spice
int variable = 1234;
int* variablePtr = &variable;
printf("Value: %d, Pointer: %p", *variablePtr, variablePtr);
```

Here is a more complex example where pointers are used to pass a reference of a person to a procedure and modify a field.

```spice
type Person struct {
    string firstName
    string lastName
    int age
}

p birthday(Person* person) {
    person.age++;
}

f<int> main() {
    dyn mike = Person { "Mike", "Miller", 32 };
    printf("Age before birthday: %d\n", mike.age);
    birthday(&mike);
    printf("Age after birthday: %d", mike.age);
}
```

## Returning pointers

A local variable or a by-value parameter only lives until the function returns, so its address would dangle in the
caller. Therefore, returning the address of a local variable, a by-value parameter or a field or array item, that is
stored in one of them, is a compile error. This also applies to a local array, that decays to a pointer. Within an
`unsafe` block, the compiler only emits a warning instead:

<!-- doc-test: expect-error Return of address of local variable -->
```spice
f<int*> getValue() {
    int value = 42;
    return &value; // Error: The returned pointer would dangle
}

f<int> main() {
    printf("%d", *getValue());
}
```

## Global pointers

Global variables can also be of pointer type, e.g. to hold a singleton instance. They are implicitly initialized with
`nil`, so they can not have an initializer:

```spice
type Registry struct {
    int counter
}

Registry* ACTIVE_REGISTRY;

f<int> main() {
    Registry registry = Registry{ 0 };
    ACTIVE_REGISTRY = &registry;
    ACTIVE_REGISTRY.counter++;
    printf("Counter: %d", registry.counter);
}
```

!!! tip "Multiple pointers"
    Spice also supports the usage of double, triple, ... pointers like `char***` or types like `int*[]*`.
    Please use such types sparingly and only where necessary, due to readability reasons. <br>
    To get the pointer to a pointer to an integer, take the address of the pointer variable (`&intPtr`), and use
    `**doubleIntPtr` in reverse. <br>
    The member access operator automatically de-references the left side, no matter how many indirections there are.
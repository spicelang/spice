---
title: Constructors and destructors
---

Sometimes you want to initialize the field of a struct or execute some action right after creating an instance of it. Spice
enables you doing that, by supporting constructors. To clean up a struct instance, destructors can be used.

## Constructors

Whenever you create a struct instance like this, Spice will automatically call the `ctor` method of this struct:

```spice
type ExampleStruct struct {
	string message
	bool showMessage
}

p ExampleStruct.ctor() {
	this.message = "Hello world!";
	this.showMessage = false;
}

f<int> main() {
	// Note the parentheses instead of the braces of a normal struct instantiation
	ExampleStruct es = ExampleStruct();
	// Do something with 'es' ...
}
```

Constructors can also have arguments to pass some information from the caller to the constructor of the struct:

<!-- doc-test: skip continues the struct definition above -->
```spice
// Struct definition ...

p ExampleStruct.ctor(string msg = "Hello World!") {
	this.message = msg;
	this.showMessage = false;
}

f<int> main() {
	ExampleStruct es = ExampleStruct("Hi fellow programmers!");
	// Do something with 'es' ...
}
```

The `ctor` method can also be called manually like calling [other methods](methods.md).

Before the body of a constructor runs, every field is initialized with its
[default value](structs.md#default-field-values) or its constructor without arguments. A field of a struct type that needs a
constructor, but has none without arguments, is not constructed until its first assignment. Until then, its fields hold their
constant default values. A default value that is no constant, e.g. a function call, is not evaluated for it, so such a field
is zero.

## Constructor overloading

A struct can have multiple constructors with different parameter lists, just like [function overloading](functions.md):

```spice
type Vec2 struct {
    double x
    double y
}

p Vec2.ctor() {
    this.x = 0.0;
    this.y = 0.0;
}

p Vec2.ctor(double x, double y) {
    this.x = x;
    this.y = y;
}

f<int> main() {
    Vec2 origin = Vec2();         // calls the no-arg constructor
    Vec2 point  = Vec2(3.0, 4.0); // calls the two-arg constructor
}
```

A constructor can delegate to another constructor of the same struct, by starting its body with a `this.ctor(...)` call:

```spice
p Vec2.ctor(double xy) {
    this.ctor(xy, xy); // delegates to the two-arg constructor
}
```

The called constructor then initializes the fields, i.e. it calls the constructors of struct fields and stores the
default field values. The delegating constructor does not do this itself, so every field is constructed exactly once.
Inside a constructor, a `this.ctor(...)` call must therefore be the first statement, and its arguments must not access
`this` (e.g. `this.ctor(this.size)`), because no constructor has initialized the fields at that point. The compiler
rejects all other `this.ctor(...)` calls in a constructor.

## Implicit construction in declarations

A constructor can be marked with the attribute `core.compiler.implicitCtor`. The declaration of a struct variable with a
value of another type then calls this constructor with the value: `T x = value;` is the same as `T x = T(value);`. This is
the only place where a constructor is called implicitly. Assignments, function arguments and return statements need
the explicit call.

The compiler chooses the constructor like for the call `T(value)`. If the chosen constructor has the attribute, it is
called. In any other case, e.g. if no constructor matches, or the chosen one has no attribute, the declaration is the
same error as without the feature. Constructors without the attribute are never called implicitly, so the constructor that
takes a capacity, for example, does not make `Vector<int> v = 5;` valid.

```spice
type Celsius struct {
    double degrees
}

#[core.compiler.implicitCtor]
p Celsius.ctor(double degrees) {
    this.degrees = degrees;
}

type Pixels struct {
    int count
}

p Pixels.ctor(int count) { // No attribute: has to be called explicitly
    this.count = count;
}

f<int> main() {
    Celsius c = 21.5;              // Calls Celsius.ctor(double)
    Pixels px = Pixels(3);         // Pixels px = 3; would be an error
    printf("%f %d\n", c.degrees, px.count);
}
```

The declared variable is constructed in place, like with an explicit constructor call. It works for `const` variables as
well, but not for references and pointers, or for the parameters of a function.

The standard library uses this for `Vector<T>`, which accepts a sized array (see [arrays as spans](arrays.md)), and for
`String`, which accepts a raw string:

```spice
import "std/data/vector";

f<int> main() {
    Vector<int> numbers = [1, 2, 3];  // Same as Vector<int>([1, 2, 3])
    String greeting = "Hello";        // Same as String("Hello")
    printf("%d %s\n", numbers.getSize(), greeting.getRaw());
}
```

## Copy constructors

When a struct value is copied (passed by value, returned by value, or assigned), Spice calls the *copy constructor*
if one is defined. The copy constructor takes a `const` reference to an instance of the same type:

```spice
type Buffer struct {
    int copies
}

p Buffer.ctor() {
    this.copies = 0;
}

p Buffer.ctor(const Buffer& other) {
    this.copies = other.copies + 1;
    printf("copy #%d\n", this.copies);
}

f<int> main() {
    Buffer a = Buffer();
    Buffer b = a;   // prints "copy #1"
    Buffer c = b;   // prints "copy #2"
}
```

If no copy constructor is defined, Spice generates a default one that copies each field.

### Structs that cannot be copied

A struct that owns memory through a [`heap` pointer](declaration-qualifiers.md#the-heap-qualifier) gets no default copy
constructor, because the compiler does not know how to copy the memory. The same applies to a struct that contains a
struct that cannot be copied. Such a struct can still be constructed, moved and destructed, but copying it without a
user-defined copy constructor is an error:

<!-- doc-test: expect-error cannot be copied -->
```spice
import "std/runtime/memory_rt";

type Handle struct {
    heap int* value
}

f<int> main() {
    Handle a = Handle{__new<int>(42)};
    Handle b = move(a); // Fine: 'b' takes the memory over
    Handle c = b;       // Error: 'b' and 'c' would both own the memory
}
```

A move transfers the memory, but it needs all other fields to be movable or copyable. A struct with a field that has the
attribute `core.compiler.manualLifetime` needs a user-defined move constructor for `move(value)`. The elements of
[arrays](arrays.md#arrays-of-structs) are copied, moved and destructed one by one.

To make the struct copyable, define a copy constructor that allocates new memory for the copy. Containers like
`Vector<T>` copy the values that are added to them, so they need a copyable type, too.

## Move constructors

A *move constructor* takes an [RValue reference](references.md#rvalue-references) `T&&` to an instance of the same type.
It transfers the contents of the source to the new instance instead of copying them, and leaves the source in a valid,
but empty state. The source is still destructed as usual afterwards. Only RValues bind to the move constructor:
temporaries and values, that are moved explicitly with the [`move` builtin](builtins.md#the-move-builtin). Values with a
name are copied, so they are never emptied by accident:

```spice
type Buffer struct {
    int size
}

p Buffer.ctor(int size) {
    this.size = size;
}

p Buffer.ctor(const Buffer& other) {
    this.size = other.size;
    printf("copy\n");
}

p Buffer.ctor(Buffer&& other) {
    this.size = other.size;
    other.size = 0;
    printf("move\n");
}

f<int> main() {
    Buffer a = Buffer(42);
    Buffer b = Buffer(a);       // prints "copy"
    Buffer c = Buffer(move(a)); // prints "move"
    Buffer d = move(b);         // prints "move"
}
```

A variable, a by-value parameter, a field or a return value, that is initialized with `move(x)`, is move constructed as
well. If the type has no move constructor, it is copied instead.

If a struct has no user-defined move and copy constructor, but owns heap memory or has fields with move constructors,
Spice generates a default move constructor. It moves each field and nulls the owning heap pointers of the source.

### Move assign operators

The [assign operator](operator-overloading.md) can be overloaded for RValues the same way, to take over the contents of
the RValue instead of copying them:

```spice
type Buffer struct {
    int size
}

p operator=(Buffer& this, const Buffer& other) {
    this.size = other.size;
    printf("copy assign\n");
}

p operator=(Buffer& this, Buffer&& other) {
    this.size = other.size;
    other.size = 0;
    printf("move assign\n");
}

f<int> main() {
    Buffer a;
    Buffer b;
    a = b;          // prints "copy assign"
    a = Buffer{42}; // prints "move assign"
    a = move(b);    // prints "move assign"
}
```

## Destructors

You have the option to create a destructor by providing a `dtor` method on a struct. It does not allow any arguments and has no
return type, since it is a procedure. Destructors can be especially useful for de-allocating objects in heap memory, that were
allocated via `malloc()`. Whenever a struct variable goes out of scope somewhere in the program, the compiler searches for a
destructor and calls it if available.

Here is an example for a custom destructor:

```spice
// Declarations of the generic type T as well as malloc() and free() ...

type ExampleStruct<T> struct {
	string message
	T* messageObject
}

p ExampleStruct.dtor() {
    free(this.messageObject);
}
```

### By-value parameters

A function, that takes a struct with a copy constructor by value, gets its own copy of the argument, even if the argument is a
reference. The function owns this copy: it is destructed when the parameter goes out of scope at the end of the function,
not when the caller's scope ends. Changes to the parameter therefore never affect the caller's value. A temporary, like the
result of a constructor or function call, is moved into the parameter instead of copied, since the caller has no further use
for it.

```spice
p consume(Buffer buffer) {
    buffer.append("x"); // Only changes the copy
} // buffer is destructed here
```

Structs without a copy constructor, whose fields are all trivially copyable (e.g. a struct holding a handle), are passed as
bitwise copies instead. Those stay owned by the caller and are not destructed by the called function. Functions declared with
`ext` never destruct their parameters, so the caller destructs the copies it passes to them.

## Visibility

Constructors and destructors follow the same visibility rules as other methods. A non-public constructor or destructor can only
be called from the source file that defines it. This also applies to the calls, that the compiler inserts implicitly: copying
a value of an imported struct requires a public copy constructor, and a local variable or field of an imported struct
requires a public destructor, if the struct defines one. Otherwise, the compiler reports an insufficient visibility error.

The same applies to generic code of another source file: a struct, that is stored in a container like `Vector<T>`, requires a
public copy constructor and a public destructor, if it defines them, because the container calls them.

```spice
// dep.spice
public type S struct {
    public int x
}

public p S.ctor() {
    this.x = 1;
}

p S.ctor(const S& original) { // Non-public copy constructor
    this.x = original.x;
}
```

<!-- doc-test: skip imports dep.spice of the code block above -->
```spice
// main.spice
import "dep";

f<int> main() {
    dep::S a = dep::S();
    dep::S b = a; // Error: the copy constructor of dep::S has insufficient visibility
}
```

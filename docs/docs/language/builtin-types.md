---
title: Builtin data types
---

In extension to the [primitive data types](primitive-types.md), Spice offers several builtin data types.

## The `String` data type
In opposite to the [string primitive type](primitive-types.md#the-string-data-type), the `String` builtin type is
mutable and offers several ways to modify the contained value.

!!! tip "Tip"
    Use the `string` primitive type over the `String` builtin type as much as possible, due to its advantages in runtime
    performance. The usage of the `String` builtin type is only recommended, when you need to modify the value of the
    string at runtime. `string` values are always immutable.

### Constructors
The `String` builtin type offers the following constructors:

- `void String()`: Initialize empty
- `void String(string)`: Initialize with a raw `string` as start value
- `void String(char)`: Initialize with a single char
- `void String(const String&)`: Initialize by copying another `String` (copy constructor) 
- `void String(int)`: Initialize with an initial size
- `void String(long)`: Initialize with an initial size

### Methods
The `String` builtin type offers the following methods:

- `void append(string)`: Appends a raw string
- `void append(const String&)`: Appends a string
- `void append(char)`: Appends a single char
- `void insert(unsigned int, string)`: Insert a substring at a given position
- `void insert(unsigned long, string)`: Insert a substring at a given position
- `void insert(unsigned int, const String&)`: Insert a substring at a given position
- `void insert(unsigned long, const String&)`: Insert a substring at a given position
- `void insert(unsigned int, char)`: Insert a character at a given position
- `void insert(unsigned long, char)`: Insert a character at a given position
- `string getRaw()`: Returns a char* to the heap allocated value
- `unsigned long getLength()`: Returns the length of the string in chars
- `unsigned long getCapacity()`: Returns the allocated space in bytes
- `bool isEmpty()`: Checks if the string has a length of 0
- `bool isFull()`: Checks if the length is equal with the capacity
- `void clear()`: Clear the value of the string
- `long find(string, unsigned int)`: Returns the index, where a substring was found, starting from a start index
- `long find(string, unsigned long)`: Returns the index, where a substring was found, starting from a start index
- `long find(char, unsigned long)`: Returns the index, where a subchar was found, starting from a start index
- `long rfind(string, unsigned int)`: Returns the index, where a substring was found, starting from reversed at a start index
- `long rfind(string, unsigned long)`: Returns the index, where a substring was found, starting from reversed at a start index
- `long rfind(char, unsigned long)`: Returns the index, where a subchar was found, starting from reversed at a start index
- `bool contains(string)`: Checks if the string contains a substring
- `bool startsWith(string)`: Checks if the string starts with a substring
- `bool endsWith(string)`: Checks if the string ends with a substring
- `void reverse()`: Reverses the value of the string
- `void replace(string, string, unsigned long)`: Replaces a substring with another string, starting from a start index
- `void replaceAll(string, string)`: Replaces all occurrences of a substring with another string
- `void replaceAll(char, char)`: Replaces all occurrences of a subchar with another char
- `String getSubstring(unsigned int, long)`: Returns the substring from start index `x` and length `y`
- `String getSubstring(unsigned long, long)`: Returns the substring from start index `x` and length `y`
- `String getSubstring(unsigned short, long)`: Returns the substring from start index `x` and length `y`
- `String trim()`: Remove whitespace from the front and back
- `void reserve(unsigned int)`: Increase the capacity to the given number
- `void reserve(unsigned long)`: Increase the capacity to the given number
- `void reserve(unsigned short)`: Increase the capacity to the given number

### Static functions
The `String` builtin type offers the following static functions:

- `getRawLength(string)`: Returns the length of a raw string
- `isRawEqual(string, string)`: Checks if two raw strings are equal in value

### Operators
The `String` builtin type overrides the following operators:

- `String operator+(const String&, const String&)`: Concatenates two strings and returns the result
- `String operator+(const String&, const string&)`: Concatenates a string and a raw string and returns the result
- `String operator+(const String&, const char&)`: Concatenates a string and a raw string and returns the result
- `String operator+(const string&, const String&)`: Concatenates a raw string and a string and returns the result
- `String operator+(const string&, const string&)`: Concatenates two raw strings and returns the result
- `String operator+(const string&, const char&)`: Concatenates two raw strings and returns the result
- `void operator+=(String&, String)`: Appends a string
- `void operator+=(String&, string)`: Appends a raw string
- `void operator+=(String&, char)`: Appends a single char
- `String operator*(const String&, int)`: Concatenates a string with itself n times
- `String operator*(const String&, long)`: Concatenates a string with itself n times
- `String operator*(const String&, short)`: Concatenates a string with itself n times
- `String operator*(int, const String&)`: Concatenates a string with itself n times
- `String operator*(long, const String&)`: Concatenates a string with itself n times
- `String operator*(short, const String&)`: Concatenates a string with itself n times
- `void operator*=(String&, int)`: Concatenates with itself n times
- `void operator*=(String&, long)`: Concatenates with itself n times
- `void operator*=(String&, short)`: Concatenates with itself n times
- `bool operator==(const String&, const String&)`: Checks if two strings are equal in value
- `bool operator==(const String&, string)`: Checks if two strings are equal in value
- `bool operator==(string, const String&)`: Checks if two strings are equal in value
- `bool operator!=(const String&, const String&)`: Checks if two strings are unequal in value
- `bool operator!=(const String&, string)`: Checks if two strings are unequal in value
- `bool operator!=(string, const String&)`: Checks if two strings are unequal in value

## The `Result` data type
The `Result<T>` builtin type is a generic type, which is used to return a value or an error. It is used to handle errors.
See [error handling](error-handling.md) for how to return, propagate and handle errors.

### Constructors
The `Result<T>` builtin type offers the following constructors:

- `void Result(const T&)`: Initialize Result object with a value
- `void Result(const Error&)`: Initialize Result object with an error

### Methods
The `Result<T>` builtin type offers the following methods:

- `T& unwrap()`: Returns the value of the Result object. If the Result object contains an error, the program will panic
- `T& unwrapOr(const T&)`: Returns the value of the Result object, or the given alternative, if it contains an error
- `T& unwrapOrElse(f<T&>(const Error&))`: Returns the value of the Result object, or the result of the given function,
  which is called with the error, if it contains an error
- `T unwrapAndMove()`: Moves the value out of the Result object (see [ownership](#ownership))
- `Error& getErr()`: Returns the error of the Result object. If no error is present, an error object with error code 0 is returned.
- `bool isOk()`: Checks if the Result object contains a value
- `bool isErr()`: Checks if the Result object contains an error
- `void dumpTrace()`: Prints the error and the recorded [error return trace](error-handling.md#error-return-traces) to
  stderr, if the Result object contains an error

### Operators
The `Result<T>` builtin type offers the following operators:

- `result!` (postfix error propagation): Returns the error from the enclosing function, if the Result object contains
  one, or evaluates to its value otherwise (see [propagating errors](error-handling.md#propagating-errors))

### Static functions
The `Result<T>` builtin type offers the following static functions:

- `Result<T> ok(const T&)`: Returns a Result object with a value
- `Result<T> err<T>(const Error&)`: Returns a Result object with an error
- `Result<T> err<T>(int, string)`: Returns a Result object with an error, constructed with an error code and an error message
- `Result<T> err<T>(string)`: Returns a Result object with an error, constructed with an error message

### Ownership

A `Result<T>` owns the value it wraps, as long as it holds no error. Its destructor destructs a struct payload and frees a
heap payload, so a `Result<heap byte*>` releases its block when it goes out of scope. A failed result never constructs the
payload, so it neither destructs nor copies it. Copying a result with a heap payload transfers the payload to the copy.

To keep a heap payload alive beyond the result, take it out of the result with `unwrapAndMove`. This nils the payload
inside the result, which leaves its destructor with nothing to free and makes the caller the single owner of the block:

```spice
Result<heap byte*> allocResult = sAlloc(16l);
heap byte* buffer = allocResult.unwrapAndMove(); // the caller owns the block from here on
```

Unwrapping a heap payload without `unwrapAndMove` yields a borrowed pointer that stays owned by the result. Storing such a
pointer somewhere that outlives the result, or freeing it manually, results in a double free.

## The `Optional` data type
The `Optional<T>` type is a generic wrapper around a value that can be empty. It is a better alternative to `nil` for values
that may be absent. It lives in the standard library and has to be imported with `import "std/data/optional";`.

### Constructors
The `Optional<T>` type offers the following constructors:

- `void Optional()`: Initialize an empty Optional object
- `void Optional(const T&)`: Initialize an Optional object with a value
- `void Optional(const Optional<T>&)`: Copy an Optional object. The value is only copied if the other object holds one

### Methods
The `Optional<T>` type offers the following methods:

- `T& get()`: Returns the value of the Optional object. If it is empty, the program will panic
- `T& orElse(T&)`: Returns the value of the Optional object, or the given default value, if it is empty
- `T& orElseGet(f<T&>())`: Returns the value of the Optional object, or the result of the given function, if it is empty
- `void set(const T&)`: Sets the value of the Optional object. A value that it held before is destructed
- `void clear()`: Empties the Optional object and destructs the value, if there is one
- `bool isPresent()`: Checks if the Optional object holds a value

### Operators
The `Optional<T>` type offers the following operators:

- `lhs == rhs`: Two Optional objects are equal, if both are empty or both hold equal values
- `lhs != rhs`: The negation of `==`

### Ownership

An `Optional<T>` owns the value it wraps, as long as it is present. An empty Optional never constructs the value, so it
neither destructs nor copies it. The destructor and `clear` destruct a struct value and free a heap value, and `set` replaces
the previous value. Copying an Optional with a heap value transfers the value to the copy and leaves the pointer in the source
nil.

References returned by `get`, `orElse` and `orElseGet` point into the Optional object. They become invalid when the Optional
object is cleared, set to another value or goes out of scope.

## The `Error` data type
The `Error` builtin type is used to represent an error. It can be used e.g. in combination with the `Result<T>` type.

### Constructors
The `Error` builtin type offers the following constructors:

- `void Error()`: Initialize an empty error object. This object has the error code 0 (`ErrorCode::Ok`) and the error message
  `<no error>`
- `void Error(ErrorCode, string)`: Initialize an error object with an error code and an error message
- `void Error(string)`: Initialize an error object with an error message and the error code 1 (`ErrorCode::RuntimeError`)

### Methods
The `Error` builtin type offers the following methods:

- `ErrorCode getCode()`: Returns the error code
- `string getMessage()`: Returns the error message
- `bool isOk()`: Checks if the error code is 0, which means that there is no error
- `void print()`: Prints the error code and message to the standard error output
- `void triggerPanic()`: Triggers a panic with this error
- `void dumpTrace()`: Prints the error and the recorded [error return trace](error-handling.md#error-return-traces) to
  stderr, if the error code is not 0
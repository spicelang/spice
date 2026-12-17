# Technical Specification for Interfaces in Spice

## Implementation steps:

- [x] Adjust grammar
- [x] Update IntelliJ plugin
- [x] Add semantic checks
- [x] Add tests for semantic checks
- [x] Allow template types for interface methods
- [x] Allow optional args for interface methods
- [x] Default methods for interfaces
- [x] Default methods for generic interfaces

## Syntax

```spice
type AstNode interface {
    f<bool> accept(ASTVisitor*);
    p dump();
}

type MainFctDefNode struct : AstNode {
    SymbolTable* extFunctionScope
    bool takesArgs
}

// Must exist. Otherwise the compiler throws an error
f<bool> MainFctDefNode.accept(ASTVisitor* v) {
    // Do something
}
```

## Functionality
Interfaces in Spice enable the programmer to define a bunch of methods that a struct must implement, when the interface is attached
to it. The interface needs to be attached to a struct explicitly to make it clearer for the reader, that the struct is part of the
collection of structs, implementing this particular interface.

## Memory layout and virtual calls
A struct holds one implicit field per interface, in the order in which the interfaces are attached, in front of its own
fields. Each of these interface subobjects only consists of a vtable pointer. A pointer or reference to an interface points to
the interface subobject of the struct, not to the struct itself. Therefore, the conversion of a pointer or reference to a
struct to a pointer or reference to one of its interfaces advances the pointer to the respective subobject. This happens for
implicit conversions (declarations, assignments, arguments, return values, struct instantiations) as well as for explicit
casts. A nil pointer stays nil. Behind more levels of indirection (e.g. `Second**` from `Impl**`, or a `Second*&` bound to an
`Impl*`), the pointer cannot be adjusted, so the type checker only allows such conversions for the first interface of a
struct, whose subobject sits at offset 0.

```spice
type First interface { f<int> one(); }
type Second interface { f<int> two(); }
type Impl struct : First, Second { int value }
```

```llvm
%struct.Impl = type { %interface.First, %interface.Second, i32 }
@_ZTV4Impl = { [3 x ptr], [3 x ptr] } {
  [3 x ptr] [ptr null, ptr @_ZTI4Impl, ptr @_ZN4Impl3oneEv],      ; segment of First, address point at index 2
  [3 x ptr] [ptr null, ptr @_ZTI4Impl, ptr @_ZThn8_N4Impl3twoEv]  ; segment of Second, address point at index 2
}
```

The vtable of the struct consists of one segment per interface. A segment holds a nullptr, the TypeInfo of the struct and the
methods, that implement the methods of the interface, in the order of the interface methods. The ctor of the struct stores the
address point of each segment (behind the TypeInfo) to the vtable pointer of the respective interface subobject. A call
through an interface loads the vtable pointer from the subobject and uses the index of the method within the interface.

The methods of the struct expect a pointer to the struct as `this`. For the interfaces, whose subobject does not sit at offset
0 of the struct, the vtable segment therefore refers to a thunk instead of the method itself (`_ZThn<offset>_<method>`, like
the non-virtual thunks of the Itanium C++ ABI). It subtracts the offset of the subobject from `this` and calls the method.
Inherited default methods expect a pointer to the interface subobject anyway, so their slots refer to the default method
directly. A method, that implements a method of multiple interfaces, appears in the segment of each of these interfaces.

## Optional parameters
A parameter of a signature can have a default value, which makes it optional (`p log(string message, int level = 1);`). The
parameters behind an optional one have to be optional as well.

```spice
type ILogger interface {
    p log(string message, int level = 1);
}

p FileLogger.log(string message, int level = 1) { /* ... */ }
```

- **Parser:** The `TYPE_LST` of a signature holds the default value expression of each parameter (`paramDefaults`, a node id or
  no node), next to the names. The collector turns the parameters with a default value into optional `ParamDecl`s.
- **Type checker (prepare):** A signature gets one instance per arity, like a function (`getParamArities`). The default value is
  checked against the declared type with the same code as for a function (`getOptionalParamType`), a `dyn` parameter takes the
  type of the value. Every instance is virtual and has a vtable slot of its own, namely its position in the methods of the
  interface, so a signature with `n` optional parameters takes `n + 1` slots. A call through the interface resolves to the
  instance with the number of arguments, like a call of a function with optional parameters.
- **Conformance:** A struct has to implement every instance. A method with optional parameters has an instance per arity as
  well, so it implements all of them at once. A method, that has mandatory parameters where the signature has optional ones,
  lacks the shorter instances and does not implement the interface. A method may have more optional parameters.
- **Default values:** Every arity of a method has a body of its own, in which the omitted parameters are initialized with their
  default value. A call through the interface ends up in the instance of the implementation for the number of arguments, so
  the default value of the implementation is used. The default value of the signature only marks the parameter as optional,
  its text is not evaluated (the syntax of the interface is not at hand when a struct of another source file is checked, so
  it cannot be compared to the one of the implementation).
- **Default methods:** A default method can have optional parameters. Each of its arities implements the signature instance
  with the same parameter types and is inherited by structs, that do not implement it.

## Default methods

### Motivation
Interfaces with many methods force every implementing struct to implement all of them, even if most implementations are
identical. The visitor interface of the compiler is a good example: every compiler pass implements ~80 visit methods,
most of them only visiting the children of the node or doing nothing at all.

### Syntax
A default method is defined like any other method, but on the interface instead of a struct. The interface body stays a pure
list of signatures:

```spice
public type IVisitor interface {
    public f<int> visitNode(Node*);
    public f<int> visitChildren(Node*);
}

// Default method
public f<int> IVisitor.visitNode(Node* node) {
    return this.visitChildren(node);
}

type Counter struct : IVisitor {
    int count
}

// Counter only implements visitChildren and inherits visitNode from IVisitor
public f<int> Counter.visitChildren(Node* node) {
    this.count++;
    return this.count;
}
```

### Semantics
Default methods keep the purpose of an interface intact, because they follow these rules:

1. **No state:** Interfaces have no fields. Within a default method, `this` is of the interface pointer type, so the body can
   only call other methods of the interface or pass `this` to functions, that accept the interface. Default methods are
   therefore pure behavior, derived from the contract of the interface.
2. **The struct always wins:** If a struct implements a method itself, its implementation is used. No keyword is required to
   override a default method.
3. **No silent conflicts:** If a struct implements multiple interfaces, that declare the same method, and one of them provides
   a default method for it, the struct has to implement the method itself. Otherwise, the compiler reports an error.
4. **Exact signature:** A default method has to implement a method signature of its interface with exactly the same parameter
   and return types. If the signature names its parameters, the default method has to use the same names, like any other
   implementation of the signature. Default methods cannot be constructors or destructors.
5. **No accidental fallback:** If a struct declares a method with the name of a default method, but with a signature that
   does not match the interface method, the struct does not inherit the default method. Instead, the compiler reports that
   the interface method is not implemented.

Calls from within a default method to other methods of the interface are virtual calls. They always end up in the
implementation of the concrete struct, regardless of whether it is the implementation of the struct or another default method.

### Implementation
- **Symbol table builder:** The method definition `IVisitor.visitNode` resolves to the scope of the interface, if there is no
  struct with that name. The body scope of the default method is a child of the interface scope.
- **Type checker (prepare):** The default method gets `this` type `IVisitor`. It is inserted into the interface scope, but is
  marked as default method (`Function.isInterfaceDefaultMethod`), so that function matching ignores it. Calls on the interface
  still resolve to the method signatures.
- **Type checker (check):** The body of the default method is type-checked once against the interface. Additionally, the
  compiler verifies that the default method implements a method signature of the interface.
  When checking that a struct implements all methods of its interfaces, a missing method is looked up among the default
  methods of the respective interface. If found, an inherited method is inserted into the struct scope. It has no body of its
  own, but refers to the default method (`Function.defaultMethod`). This makes direct calls like `counter.visitNode(node)` work
  and gives the inherited method a vtable slot.
- **IR generator:** The default method is emitted once, by the source file that defines the interface. If the interface is
  public, the default method is public as well, because structs in other source files can inherit it. Inherited methods have
  the mangled name of the default method. The vtable slot of an inherited method points to the default method and direct calls
  pass a pointer to the interface part of the struct as `this`.

### Default methods of generic interfaces
A default method of a generic interface has the template types of the interface, like a method of a generic struct. The
interface does not declare them again on the method definition:

```spice
type T dyn;

type Source<T> interface {
    f<T> next<T>();
    f<T> nextTwo<T>();
}

f<T> Source.nextTwo() {
    const T first = this.next();
    return first + this.next();
}
```

The default method of the interface itself (the preset) has the generic types and is only checked to implement a signature
of the interface (with the generic types of the signature, so that an unused default method reports it as well). Its body is
not checked: like the body of a generic function it is checked for each manifestation, that a struct needs.

A struct that implements the manifestation `Source<int>` and does not implement `nextTwo` inherits the default method for
that manifestation:

- The default method gets an instance for the manifestation (`FunctionInstance.isSubstantiation`, the template types of the
  manifestation, `this` of the manifestation). It is made on demand, when the first struct inherits it, and shared by all
  structs of the same manifestation. Its parameter and return types are the ones of the signature of the manifestation, so
  the match with the vtable slot holds by construction. The signature is found by its position: the manifestation holds the
  signatures of the preset in the same order.
- The inherited method of the struct refers to this instance (`FunctionInstance.defaultMethod`), like the one of a
  non-generic interface does. It has no template types, because the struct is concrete.
- The body checker checks the instance with the template types bound to the generic names of the default method, like an
  instance of a method of a generic struct. The module of the interface visits its bodies again, if the instance is made by
  another module.
- The IR generator emits the instances with the other instances of the default method. Their name is the one of the
  method of the manifestation (`_ZN7SourceIiE7nextTwoEv`). Like for a non-generic interface, the vtable slots of the structs
  point to it and the default method is exported if the interface is public.

A generic struct inherits the default method of its interface for each of its manifestations, because the interface of the
manifestation has the concrete template types (`Box<int>` implements `Source<int>`). The preset of a generic struct inherits
nothing.

### Limitations
- Default methods with template types of their own are not supported yet. A virtual method has a vtable slot per signature,
  which a method with template types of its own does not have.

### Usage in the compiler
Default methods are implemented in `symbol-table-builder.spice`, `type-checker.spice`, `function-manager.spice` and
`ir-generator.spice`. The compiler sources use them as well: The visitor interface `IAbstractAstVisitor` provides default
visit methods, which visit all children of the node, so that each compiler pass only implements the visit methods it needs.

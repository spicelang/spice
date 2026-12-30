#!/usr/bin/env python3
"""Matrix test of the value ownership rules of the Spice compiler (media/specs/value-ownership.md).

Every case is one program, that stores one kind of value (the source) into one kind of destination, for one kind of struct. The program is built with
AddressSanitizer and has to run without a report. The constructors and destructors of the counted struct types print a line each, so two more rules are
checked:

- every constructed value is destructed exactly once,
- the statement under test copies and moves as often as the ownership of the source demands.

An array of structs is a kind of value, too: its elements are copied, moved and destructed one by one. A struct, that cannot be copied, has to be rejected where
a copy is needed.

The cases, that are known to fail, are listed in known_failures(). The run fails on every other failure, and on every known failure, that does not fail anymore, so
the list can only shrink.

Usage:
    python tools/fuzz_ownership.py --compiler build/spice [--jobs N] [--filter PATTERN] [--out DIR]
"""

from __future__ import annotations

import argparse
import fnmatch
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
EXE_SUFFIX = ".exe" if os.name == "nt" else ""
TIMEOUT = 120
NOT_COPYABLE = "cannot be copied"  # Part of the error message for a copy of a struct, that cannot be copied

# Ownership of a source
OWNED, PLACE, EXPIRING = "owned", "place", "expiring"


@dataclass(frozen=True)
class Source:
    expression: str
    ownership: str
    is_reference: bool = False  # The expression has a reference type, so a 'dyn' variable binds to it
    copies: int = 0  # The copies, that the expression makes itself


SOURCES = {
    "local": Source("loc", PLACE),
    "refParam": Source("a", PLACE, True),
    "constRefParam": Source("cr", PLACE, True),
    "refCall": Source("getRef(a)", PLACE, True),
    "constRefCall": Source("getConstRef(a)", PLACE, True),
    "field": Source("w.h", PLACE),
    "heapPointee": Source("*getHeapPointer(ptr)", PLACE),
    "arrayItem": Source("arr[1]", PLACE),
    "vectorGet": Source("vec.get(0)", PLACE, True),
    "vectorBack": Source("vec.back()", PLACE, True),
    "deref": Source("*ptr", PLACE),
    "ternaryPlace": Source("(flag ? a : b)", PLACE, True),
    "ternaryMixed": Source("(flag ? a : make())", PLACE),
    "ternaryMixedCall": Source("(flag ? getRef(a) : make())", PLACE),
    "ctorCall": Source("{new}", OWNED),
    "valueCall": Source("make()", OWNED),
    "assignment": Source("(a = b)", PLACE, copies=1),
    "ternaryAssignment": Source("(flag ? (a = b) : make())", PLACE, copies=1),
    "ternaryAssignments": Source("(flag ? (a = b) : (b = a))", PLACE, copies=1),
    "ternaryCastMove": Source("(flag ? cast<{T}>(move(loc)) : make())", EXPIRING),
    "castRef": Source("cast<{T}>(a)", PLACE),
    "castField": Source("cast<{T}>(w.h)", PLACE),
    "castMove": Source("cast<{T}>(move(loc))", EXPIRING),
    "castCall": Source("cast<{T}>(make())", OWNED),
    "ternaryOwned": Source("(flag ? make() : make())", OWNED),
    "move": Source("move(loc)", EXPIRING),
}


@dataclass(frozen=True)
class Destination:
    statement: str = ""  # '{e}' is the source expression, '{T}' the type and '{new}' a new value of it
    function: str = ""  # A function, that the statement calls, with the body '{body}'
    binds_reference: bool = False  # 'dyn' binds to a source of a reference type instead of copying it
    elides_local: bool = False  # A local, that is returned, is passed on without a copy
    counts: bool = True  # Whether the number of copies and moves of the statement is checked
    copies_always: bool = False  # Stores a copy, whatever the source is
    takes_struct: bool = False  # A by-value parameter: an array is passed by its address


DESTINATIONS = {
    "decl": Destination("{T} x = {e};"),
    "declDyn": Destination("dyn x = {e};", binds_reference=True),
    "declConst": Destination("const {T} x = {e};"),
    "assign": Destination("{T} x = {new};\n    BEGIN x = {e};"),
    "fieldAssign": Destination("Wrapper x = Wrapper{{{new}}};\n    BEGIN x.h = {e};"),
    "literalField": Destination("Wrapper x = Wrapper{{{e}}};"),
    "genericField": Destination("Box<{T}> x = Box<{T}>{{{e}}};"),
    "refVarAssign": Destination("{T} y = make();\n    {T}& x = y;\n    BEGIN x = {e};"),
    "refFieldAssign": Destination("{T} y = make();\n    RefWrapper x = RefWrapper{{y}};\n    BEGIN x.item = {e};"),
    "arrayLiteral": Destination("{T}[2] x = [{e}, make()];"),
    "arrayAssign": Destination("{T}[2] x;\n    BEGIN x[0] = {e};"),
    "byValueArg": Destination("byValue({e});", takes_struct=True),
    "lambdaArg": Destination("p({T}) l = p({T} item) {{}};\n    BEGIN l({e});", takes_struct=True),
    "newArg": Destination("Taker x = Taker{{1}};\n    BEGIN __placement_new<Taker>(&x, {e});", takes_struct=True),
    "operatorLeft": Destination("Taker y = Taker{{1}};\n    BEGIN int x = {e} + y;", takes_struct=True),
    "operatorRight": Destination("Taker y = Taker{{1}};\n    BEGIN int x = y + {e};", takes_struct=True),
    "subscript": Destination("Taker y = Taker{{1}};\n    BEGIN int x = y[{e}];", takes_struct=True),
    # The loop replaces the value of the initializer with a copy of the item
    "foreachInit": Destination("Vector<{T}> items;\n    items.pushBack(make());\n    BEGIN foreach {T} x = {e} : items {{}}", counts=False, copies_always=True),
    "returnValue": Destination("{T} x = forward({args});", "f<{T}> forward({params}) {{\n{locals}    return {e};\n}}", elides_local=True),
    "resultVar": Destination("{T} x = forward({args});", "f<{T}> forward({params}) {{\n{locals}    result = {e};\n}}"),
    "pushBack": Destination("Vector<{T}> x;\n    BEGIN x.pushBack({e});", counts=False, copies_always=True),
    "lambdaValue": Destination("dyn l = () -> {e};\n    BEGIN {T} x = l();"),
    "inLambda": Destination("p() l = p() {{ {T} x = {e}; }};\n    BEGIN l();"),
}


@dataclass(frozen=True)
class Kind:
    definition: str
    name: str  # The type of the values
    counted: bool  # Whether the constructors and destructors are counted
    movable: bool = False
    copyable: bool = True
    destructible: bool = True  # Whether the struct has a destructor
    value: str = "{}.s"  # Reads the content of a value
    value_format: str = "%s"
    new_value: str = ""  # Constructs a value, 'name()' by default
    elements: int = 1  # The number of counted structs in a value

    @property
    def is_array(self) -> bool:
        return self.name.endswith("]")

    @property
    def new(self) -> str:
        return self.new_value or f"{self.name}()"


def counted_struct(move: bool) -> str:
    text = ('type H struct {\n    String s\n}\n\npublic p H.ctor() {\n    this.s = String("a value, that is long enough to live on the heap");\n'
            '    printf("C\\n");\n}\n\npublic p H.ctor(const H& other) {\n    this.s = other.s;\n    printf("K\\n");\n}\n\npublic p H.dtor() {\n    printf("D\\n");\n}\n')
    if move:
        text += '\npublic p H.ctor(H&& other) {\n    this.s = other.s;\n    printf("M\\n");\n}\n'
    return text


KINDS = {
    "copy": Kind(counted_struct(False), "H", True),
    "move": Kind(counted_struct(True), "H", True, True),
    "nested": Kind(counted_struct(False) + "\ntype N struct {\n    H h\n}\n", "N", True, value="{}.h.s"),
    "generic": Kind(counted_struct(False) + "\ntype T dyn;\ntype G<T> struct {\n    T v\n}\n", "G<H>", True, value="{}.v.s"),
    "array": Kind(counted_struct(True), "H[2]", True, True, value="{}[1].s", new_value="[H(), H()]", elements=2),
    "arrayHolder": Kind(counted_struct(True) + "\ntype N struct {\n    H[2] items\n}\n", "N", True, True, value="{}.items[1].s", elements=2),
    "copyOnly": Kind('type H struct {\n    int n\n}\n\npublic p H.ctor() {\n    this.n = 1;\n    printf("C\\n");\n}\n\n'
                     'public p H.ctor(const H& other) {\n    this.n = other.n;\n    printf("K\\n");\n}\n', "H", True, destructible=False,
                     value="{}.n", value_format="%d"),
    "plain": Kind("type H struct {\n    String s\n}\n\np H.ctor() {\n    this.s = String(\"a value, that is long enough to live on the heap\");\n}\n",
                  "H", False),
    "trivial": Kind("type H struct {\n    int n\n}\n\np H.ctor() {\n    this.n = 1;\n}\n", "H", False, value="{}.n", value_format="%d"),
    "heap": Kind('import "std/runtime/memory_rt";\n\ntype H struct {\n    heap int* ptr\n}\n\np H.ctor() {\n    unsafe {\n'
                 '        Result<heap byte*> memory = sAlloc(4l);\n        this.ptr = cast<heap int*>(sMove(memory.unwrap()));\n        *this.ptr = 1;\n'
                 '    }\n}\n', "H", False, copyable=False, value="*{}.ptr", value_format="%d"),
}

@dataclass(frozen=True)
class Case:
    source: str
    destination: str
    kind: str

    @property
    def name(self) -> str:
        return f"{self.source}-{self.destination}-{self.kind}"


def is_applicable(case: Case) -> bool:
    # A vector has no arrays as items, and an array parameter owns nothing
    if KINDS[case.kind].is_array and (case.source.startswith("vector") or case.destination in ("pushBack", "foreachInit") or
                                      DESTINATIONS[case.destination].takes_struct):
        return False
    # A vector copies what it stores, so the setup of these cases would already need a copy
    return KINDS[case.kind].copyable or (not case.source.startswith("vector") and case.destination not in ("pushBack", "foreachInit"))


def make_cases() -> list[Case]:
    cases = (Case(s, d, k) for k in KINDS for s in SOURCES for d in DESTINATIONS)
    return [case for case in cases if is_applicable(case)]


def needs_copy(case: Case) -> bool:
    """Whether the statement under test has to copy the value"""
    source, destination = SOURCES[case.source], DESTINATIONS[case.destination]
    if destination.copies_always:
        return True
    if destination.binds_reference and source.is_reference:
        return False
    if destination.elides_local and case.source == "local":
        return False
    return source.ownership == PLACE


def known_failures() -> dict[str, str]:
    """The failures of the current compiler by case name (source-destination-kind) with their outcome. Every fix removes its group"""
    cases = make_cases()

    def group(outcome: str, destinations: str, sources: str, kinds: str) -> dict[str, str]:
        return {case.name: outcome for case in cases
                if case.destination in destinations.split() and case.source in sources.split() and case.kind in kinds.split()}

    everything = " ".join(KINDS)
    references = "refParam constRefParam refCall constRefCall ternaryPlace move vectorBack vectorGet"
    return {
        # An array literal rejects a value of a reference type next to a value
        **group("rejected", "arrayLiteral", references, everything),
    }


def expected_operations(case: Case) -> tuple[int, int] | None:
    """The number of copies and moves of the statement under test, None if they are not checked"""
    source, destination, kind = SOURCES[case.source], DESTINATIONS[case.destination], KINDS[case.kind]
    if not kind.counted or not destination.counts:
        return None
    if needs_copy(case):
        return (source.copies + 1) * kind.elements, 0
    if source.ownership == EXPIRING:
        return (0, kind.elements) if kind.movable else (kind.elements, 0)
    return source.copies * kind.elements, 0


def render(case: Case) -> str:
    source, destination, kind = SOURCES[case.source], DESTINATIONS[case.destination], KINDS[case.kind]
    type_name = kind.name
    expression = source.expression.replace("{T}", type_name).replace("{new}", kind.new)
    array_source = case.source == "arrayItem"
    vector = kind.copyable and not kind.is_array
    params = [f"{type_name}& a", f"{type_name}& b", f"const {type_name}& cr", f"{type_name}* ptr", "Wrapper& w", "bool flag"]
    args = ["a", "b", "cr", "ptr", "w", "flag"]
    if vector:
        params.append(f"Vector<{type_name}>& vec")
        args.append("vec")
    if array_source:
        params.append(f"{type_name}[2]& arr")
        args.append("arr")
    local = f"    {type_name} loc = {kind.new};\n" if "loc" in expression else ""
    values = {"e": expression, "T": type_name, "new": kind.new, "params": ", ".join(params), "args": ", ".join(args), "locals": local}
    function = destination.function.format(**values)
    statement = destination.statement.format(**values)
    # The statement under test is the part behind 'BEGIN', or all of it
    setup, _, tested = statement.rpartition("BEGIN ")
    body = ("" if function else local) + (f"    {setup}" if setup else "") + f'    printf("BEGIN\\n");\n    {tested}\n    printf("END\\n");\n'

    array_setup = f"    {type_name}[2] arr;\n    arr[0] = make();\n    arr[1] = make();\n" if array_source else ""
    vector_setup = f"    Vector<{type_name}> vec;\n    vec.pushBack(a);\n" if vector else ""
    values_read = ["a", "w.h"] + (["vec.get(0)"] if vector else []) + (["arr[1]"] if array_source else [])
    read_format = " ".join([kind.value_format] * len(values_read))
    read_values = ", ".join(kind.value.format(value) for value in values_read)
    by_value = "" if kind.is_array else f"""p byValue({type_name} item) {{}}

type Taker struct {{
    int n
}}

p Taker.ctor({type_name} item) {{
    this.n = 2;
}}

f<int> operator+({type_name} item, const Taker& taker) {{
    return taker.n;
}}

f<int> operator+(const Taker& taker, {type_name} item) {{
    return taker.n;
}}

f<int> operator[](Taker& taker, {type_name} item) {{
    return taker.n;
}}

"""
    text = f"""import "std/data/vector";

{kind.definition}
type Wrapper struct {{
    {type_name} h
}}

type U dyn;
type Box<U> struct {{
    U value
}}

f<{type_name}> make() {{
    return {kind.new};
}}

f<{type_name}&> getRef({type_name}& value) {{
    return value;
}}

f<const {type_name}&> getConstRef(const {type_name}& value) {{
    return value;
}}

f<heap {type_name}*> getHeapPointer({type_name}* ptr) {{
    unsafe {{
        return cast<heap {type_name}*>(ptr);
    }}
}}

{by_value}type RefWrapper struct {{
    {type_name}& item
}}

"""
    if function:
        text += function + "\n\n"
    text += f"""p run({", ".join(params)}) {{
{body}}}

p test() {{
    {type_name} a = make();
    {type_name} b = make();
    Wrapper w = Wrapper{{make()}};
{vector_setup}    {type_name}* ptr = &a;
{array_setup}    run({", ".join("true" if arg == "flag" else "a" if arg == "cr" else arg for arg in args)});
    // Read all values once more, which fails, if the statement under test freed one of them
    printf("{read_format}\\n", {read_values});
}}

f<int> main() {{
    test();
    printf("DONE\\n");
}}
"""
    return text


def check_output(case: Case, output: str) -> tuple[str, str]:
    """The outcome and the detail of a program, that ran without a sanitizer report"""
    lines = output.splitlines()
    if not KINDS[case.kind].counted:
        return "", ""
    constructed = sum(1 for line in lines if line in ("C", "K", "M"))
    destructed = sum(1 for line in lines if line == "D")
    if not KINDS[case.kind].destructible:
        constructed = destructed
    if constructed != destructed:
        return "unbalanced", f"{constructed} constructions, {destructed} destructions"
    expected = expected_operations(case)
    if expected is None:
        return "", ""
    tested = lines[lines.index("BEGIN") + 1:lines.index("END")]
    actual = tested.count("K"), tested.count("M")
    if actual != expected:
        return "operations", f"expected {expected[0]} copies and {expected[1]} moves, got {actual[0]} and {actual[1]}"
    return "", ""


def run_case(case: Case, compiler: Path, out_dir: Path) -> tuple[str, str]:
    """The outcome of a case, an empty string if it passes, and its detail"""
    # A directory of its own: two builds into the same directory overwrite the object files of each other
    case_dir = out_dir / case.name
    case_dir.mkdir(parents=True, exist_ok=True)
    source_file = case_dir / "source.spice"
    source_file.write_text(render(case))
    executable = case_dir / f"program{EXE_SUFFIX}"
    env = dict(os.environ, SPICE_STD_DIR=str(ROOT_DIR / "std"))
    must_reject = not KINDS[case.kind].copyable and needs_copy(case)
    try:
        build = subprocess.run([str(compiler), "build", "--sanitizer=address", "-o", str(executable), str(source_file)],
                               capture_output=True, text=True, env=env, timeout=TIMEOUT, errors="replace")
        if build.returncode != 0:
            output = build.stdout + build.stderr
            crashed = build.returncode < 0 or "Internal compiler" in output or "Assertion failed" in output
            if must_reject and not crashed and NOT_COPYABLE in output:
                return "", ""
            return "crash" if crashed else "rejected", output
        if must_reject:
            return "accepted", "A value, that cannot be copied, was copied"
        run = subprocess.run([str(executable)], capture_output=True, text=True, env=env, timeout=TIMEOUT, errors="replace")
    except subprocess.TimeoutExpired:
        return "hang", ""
    report = re.search(r"ERROR: (?:Address|Leak)Sanitizer:? ([^\n]*)", run.stderr)
    if report:
        kind = "leak" if "detected memory leaks" in report[1] else "memory"
        return kind, run.stderr
    if run.returncode != 0:
        return "exit", f"exit code {run.returncode}\n{run.stderr}"
    return check_output(case, run.stdout)


def evaluate(outcomes: dict[str, str], known: dict[str, str]) -> tuple[list[str], list[str]]:
    """The names of the new failures and of the known ones, that do not fail like that anymore, for the outcomes by case name"""
    new = [name for name, outcome in outcomes.items() if outcome and known.get(name) != outcome]
    stale = [name for name, outcome in outcomes.items() if name in known and known[name] != outcome]
    return new, stale


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--compiler", type=Path, required=True, help="Compiler under test")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 4, help="Cases, that run at the same time")
    parser.add_argument("--filter", default="*", help="Only run the cases, whose name matches the pattern")
    parser.add_argument("--out", type=Path, default=ROOT_DIR / "build" / "fuzz-ownership", help="Directory of the programs of the cases")
    args = parser.parse_args()

    compiler = args.compiler.resolve()
    if not compiler.is_file():
        parser.error(f"Compiler not found: {compiler}")
    cases = [case for case in make_cases() if fnmatch.fnmatchcase(case.name, args.filter)]
    if not cases:
        parser.error(f"No case matches '{args.filter}'")

    def run(case: Case) -> tuple[str, str]:
        outcome, detail = run_case(case, compiler, args.out.resolve())
        if not outcome:
            shutil.rmtree(args.out.resolve() / case.name)
        else:
            (args.out.resolve() / case.name / "result.txt").write_text(f"{outcome}\n{detail}")
        return outcome, detail

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = dict(zip((case.name for case in cases), pool.map(run, cases)))

    outcomes = {name: outcome for name, (outcome, _) in results.items()}
    known = known_failures()
    new, stale = evaluate(outcomes, known)
    for name in new:
        print(f"FAIL {name}: {outcomes[name]} (see {args.out / name})")
    for name in stale:
        print(f"STALE {name}: does not fail with '{known[name]}' anymore, update known_failures()")
    failing = sum(1 for outcome in outcomes.values() if outcome)
    print(f"{len(cases)} cases, {failing} fail, {len(new)} of them are new, {len(stale)} known entries are stale")
    return 1 if new or stale else 0


if __name__ == "__main__":
    sys.exit(main())

"""Generator of the SIR (media/specs/compiler-reimplementation.md, sections 4.4 and 6.6, appendix B).

Reads src-next/sema/sir/sir.def (the format is described in its header) and writes, below src-next/sema/sir/:
  sir-enums.spice       the enums of the fields, SirKind and the kind names
  sir-nodes-<group>.spice the node structs: a header, typed child fields (SirId), list fields and value fields
  sir-store.spice       SirStore: one IdVec per kind, the node table, the child and id arrays, add<Kind> and get<Kind>
  sir-store-test.spice  a test that adds and reads back a node of every kind
  sir-children.spice    getSirHeader and collectSirChildren, a switch over the kinds
  sir-printer.spice     printSirNode, the one-line text form of a node, for the dump and the tests
"""
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate import header  # noqa: E402

NAME = "sir"
DEF_PATH = "src-next/sema/sir/sir.def"
OUT_DIR = "src-next/sema/sir/"
GENERATOR = "tools/gen/gen_sir.py"
COPYRIGHT = "// Copyright (c) 2021-2026 ChilliBits. All rights reserved."
GROUPS = ("place", "value", "op", "call", "temp", "stmt")
KEYWORDS = {"type", "struct", "enum", "interface", "alias", "const", "signed", "unsigned", "public", "inline", "heap", "compose",
            "import", "as", "unsafe", "assert", "default", "case", "switch", "return", "nil", "true", "false", "this", "f", "p",
            "if", "else", "for", "foreach", "while", "do", "break", "continue", "fallthrough", "ext", "dyn", "sizeof", "alignof",
            "string", "int", "long", "short", "byte", "char", "bool", "double", "ctor", "dtor", "header"}
# Value types of a field that are no enum, with the Spice expression of the initial value ("no id" for the ids)
SCALARS = {"bool": "false", "unsigned int": "0u", "unsigned long": "0ul", "Span": "Span()", "QualType": "QualType()",
           "SirId": "noSirId()", "LocalId": "noLocalId()", "TempId": "noTempId()", "FieldIndex": "noFieldIndex()",
           "ConstId": "noConstId()", "StringId": "noStringId()", "OpRuleId": "noOpRuleId()", "DeclId": "noDeclId()",
           "FunctionInstanceId": "noFunctionInstanceId()", "StructInstanceId": "Id<StructInstance>(UINT_MAX_VALUE)",
           "InterfaceInstanceId": "Id<InterfaceInstance>(UINT_MAX_VALUE)"}
ID_TYPES = {"SirId", "LocalId", "TempId", "FieldIndex", "ConstId", "StringId", "OpRuleId", "DeclId", "FunctionInstanceId",
            "StructInstanceId", "InterfaceInstanceId"}
ID_LISTS = {"LocalId": "Id<LocalTag>", "FieldIndex": "Id<FieldTag>"}  # the types of an `ids` member and their constructor


@dataclass
class Member:
    form: str  # child, list, ids or field
    name: str
    type: str
    optional: bool = False
    default: str | None = None


@dataclass
class Node:
    kind: str
    group: str
    members: list[Member] = field(default_factory=list)

    @property
    def name(self) -> str:
        return camel(self.kind)

    @property
    def struct(self) -> str:
        return self.name + "Node"

    @property
    def var(self) -> str:
        return self.name[0].lower() + self.name[1:] + "Nodes"


@dataclass
class Definition:
    imports: list[str] = field(default_factory=list)
    enums: list[tuple[str, list[str]]] = field(default_factory=list)
    nodes: list[Node] = field(default_factory=list)


def camel(kind: str) -> str:
    return "".join(part.capitalize() for part in kind.split("_"))


def fail(number: int, message: str):
    raise SystemExit(f"error: {DEF_PATH}:{number}: {message}")


def parse(text: str) -> Definition:
    """Parses the definition. Raises SystemExit with the line number on a malformed definition."""
    d = Definition()
    for number, raw in enumerate(text.split("\n"), 1):
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        words = line.split()
        if not raw[0].isspace():
            if words[0] == "import" and len(words) == 2 and re.fullmatch(r'"[^"\\]+"', words[1]):
                d.imports.append(words[1])
            elif words[0] == "enum" and len(words) > 2 and words[1].endswith(":"):
                members = words[2:]
                if not words[1][:-1].isidentifier() or any(not re.fullmatch(r"[A-Z][A-Z0-9_]*", m) for m in members):
                    fail(number, "malformed enum")
                if len(set(members)) != len(members) or words[1][:-1] in (e for e, _ in d.enums):
                    fail(number, "duplicate enum or enum member")
                d.enums.append((words[1][:-1], members))
            elif words[0] == "node" and len(words) == 3:
                if not re.fullmatch(r"[A-Z][A-Z0-9_]*", words[1]) or words[2] not in GROUPS:
                    fail(number, f"malformed node or unknown group (known: {', '.join(GROUPS)})")
                if any(n.kind == words[1] for n in d.nodes):
                    fail(number, f"node {words[1]} is defined twice")
                d.nodes.append(Node(words[1], words[2]))
            else:
                fail(number, f"unknown directive '{line.strip()}'")
            continue
        if not d.nodes:
            fail(number, "member before the first node")
        form, _, rest = line.strip().partition(" ")
        name, sep, type_ = rest.partition(":")
        name, type_ = name.strip(), type_.strip()
        default = None
        if form == "field" and " = " in type_:
            type_, _, default = type_.partition(" = ")
            type_, default = type_.strip(), default.strip()
        optional = name.endswith("?")
        name = name.rstrip("?")
        if form not in ("child", "list", "ids", "field") or not sep or not type_ or not name.isidentifier() or name in KEYWORDS:
            fail(number, f"malformed member '{line.strip()}'")
        if optional and form != "child":
            fail(number, "only a child can be optional")
        if any(m.name == name for m in d.nodes[-1].members):
            fail(number, f"member '{name}' is defined twice")
        d.nodes[-1].members.append(Member(form, name, type_, optional, default))
    validate(d)
    return d


def validate(d: Definition) -> None:
    kinds = {n.kind for n in d.nodes}
    enums = {e for e, _ in d.enums}
    for n in d.nodes:
        for m in n.members:
            if m.form in ("child", "list"):
                for k in m.type.split("|"):
                    if k not in kinds and k != "EXPR":
                        raise SystemExit(f"error: {DEF_PATH}: {n.kind}.{m.name} refers to the unknown kind '{k}'")
            elif m.form == "ids":
                if m.type not in ID_LISTS:
                    raise SystemExit(f"error: {DEF_PATH}: {n.kind}.{m.name} has the unsupported id list type '{m.type}'")
            elif m.type not in SCALARS and m.type not in enums:
                raise SystemExit(f"error: {DEF_PATH}: {n.kind}.{m.name} has the unsupported type '{m.type}'")


def file_start(imports: list[str]) -> list[str]:
    # The formatter wants exactly one blank line between the copyright and the first declaration when there are no imports
    return [header(GENERATOR, DEF_PATH).rstrip("\n"), COPYRIGHT, ""] + ([f"import {i};" for i in imports] + [""] if imports else [])


BODY_IDS = '"@/sema/model/body-ids"'


def own(path: str) -> str:
    return f'"@/sema/sir/{path}"'


TYPE_IMPORTS = {"Span": '"@/source/span"', "QualType": '"@/sema/types/type-store"', "DeclId": '"@/sema/model/decl-id"',
                "FunctionInstanceId": '"@/sema/model/instances"', "StructInstanceId": '"@/sema/model/instances"',
                "InterfaceInstanceId": '"@/sema/model/instances"'}


def node_imports(nodes: list[Node]) -> list[str]:
    """The imports of a node file: only those of the types that its members use"""
    types = {m.type for n in nodes for m in n.members if m.form == "field"}
    imports = {TYPE_IMPORTS[t] for t in types if t in TYPE_IMPORTS}
    if types & {"StructInstanceId", "InterfaceInstanceId"}:
        imports.add('"std/type/types"')  # UINT_MAX_VALUE of the default of the ids
    if types & {"LocalId", "TempId", "FieldIndex", "ConstId", "StringId", "OpRuleId"} or any(m.form == "ids" for n in nodes for m in n.members):
        imports.add(BODY_IDS)
    return sorted(imports) + [own("sir-enums"), own("sir-ids"), own("sir-node")]


def default_of(d: Definition, type_: str) -> str:
    if type_ in SCALARS:
        return SCALARS[type_]
    for name, members in d.enums:
        if name == type_:
            return f"{name}::{members[0]}"
    raise SystemExit(f"error: no default for {type_}")


def emit_enums(d: Definition) -> str:
    out = file_start([])
    for name, members in d.enums:
        out += [f"public type {name} enum {{"] + [f"    {m}{',' if i < len(members) - 1 else ''}" for i, m in enumerate(members)] + ["}", ""]
        out += [f"public f<string> get{name}Name({name} value) {{", "    switch value {"]
        out += [f'        case {name}::{m}: {{ return "{m}"; }}' for m in members]
        out += ["    }", '    panic(Error("Unknown enum value"));', "}", ""]
    kinds = [n.kind for n in d.nodes]
    out += ["/**", " * Kind of a SIR node. INVALID stands for no node", " */", "public type SirKind enum {", "    INVALID,"]
    out += [f"    {k}{',' if i < len(kinds) - 1 else ''}" for i, k in enumerate(kinds)] + ["}", ""]
    out += ["/**", " * @return Number of node kinds without INVALID", " */", "public f<unsigned int> getSirKindCount() {",
            f"    return {len(kinds)}u;", "}", ""]
    out += ["/**", " * Name of a kind in the text form of the SIR, e.g. PrimBinary", " *", " * @param kind Node kind", " * @return Name", " */",
            "public f<string> getSirKindName(SirKind kind) {", "    switch kind {", '        case SirKind::INVALID: { return "Invalid"; }']
    out += [f'        case SirKind::{n.kind}: {{ return "{n.name}"; }}' for n in d.nodes]
    out += ["    }", '    panic(Error("Unknown SIR node kind"));', "}", "", "#[test]", "f<bool> testSirKinds() {",
            f"    assert getSirKindCount() == {len(kinds)}u;", f"    assert cast<unsigned int>(SirKind::{kinds[-1]}) == {len(kinds)}u;",
            f'    assert String(getSirKindName(SirKind::{kinds[0]})) == "{d.nodes[0].name}";',
            f'    assert String(getSirKindName(SirKind::{kinds[-1]})) == "{d.nodes[-1].name}";']
    name, members = d.enums[0]
    out += [f'    assert String(get{name}Name({name}::{members[-1]})) == "{members[-1]}";', "    return true;", "}"]
    return "\n".join(out) + "\n"


def emit_nodes(d: Definition, group: str) -> str:
    group_nodes = [n for n in d.nodes if n.group == group]
    out = file_start(node_imports(group_nodes))
    for n in group_nodes:
        out += ["/**", f" * Node {n.kind}", " */", f"public type {n.struct} struct {{", "    public SirHeader header"]
        for m in n.members:
            kinds = m.type.replace("|", " or ") if m.form in ("child", "list") else ""
            if m.form == "child":
                out.append(f"    public SirId {m.name} // {kinds}{' (optional)' if m.optional else ''}")
            elif m.form == "list":
                out.append(f"    public SirRange {m.name} // {kinds}")
            elif m.form == "ids":
                out.append(f"    public IdRange {m.name} // {m.type}")
            else:
                out.append(f"    public {m.type} {m.name}")
        out += ["}", "", f"public p {n.struct}.ctor() {{", f"    this.header = SirHeader(SirKind::{n.kind});"]
        for m in n.members:
            if m.form == "child":
                out.append(f"    this.{m.name} = noSirId();")
            elif m.form == "list":
                out.append(f"    this.{m.name} = SirRange();")
            elif m.form == "ids":
                out.append(f"    this.{m.name} = IdRange();")
            else:
                out.append(f"    this.{m.name} = {m.default or default_of(d, m.type)};")
        out += ["}", ""]
    return "\n".join(out).rstrip("\n") + "\n"


def emit_store(d: Definition) -> str:
    out = file_start(['"std/data/vector"', '"@/base/id-vec"', BODY_IDS, own("sir-ids"), own("sir-enums"), own("sir-node")]
                     + [own(f"sir-nodes-{g}") for g in GROUPS] + ['"@/sema/types/type-store"', '"@/source/span"'])
    out += ["/**", " * All nodes of a body or module. Every kind has an IdVec of its own, so that a node needs no more memory than its fields. The node",
            " * table maps a SirId to the kind and the index in that vector, the child array holds the lists of children and the id array the lists",
            " * of entity ids. Nodes are only added while a body is checked. The lowering passes and codegen read them.", " */",
            "public type SirStore struct {", "    IdVec<SirNodeEntry> nodes", "    Vector<SirId> childArray", "    Vector<unsigned int> idArray"]
    out += [f"    IdVec<{n.struct}> {n.var}" for n in d.nodes] + ["}", ""]
    out += ["public const f<unsigned int> SirStore.getNodeCount() {", "    return cast<unsigned int>(this.nodes.size());", "}", "",
            "public const f<SirKind> SirStore.getKind(SirId id) {", "    return this.nodes.get(Id<SirNodeEntry>(id.index)).kind;", "}", "",
            "/**", " * Store the children of a list field next to each other", " *", " * @param items Ids of the children, in order",
            " * @return Range of the child array that holds them", " */",
            "public f<SirRange> SirStore.addChildren(const Vector<SirId>& items) {",
            "    const unsigned int start = cast<unsigned int>(this.childArray.getSize());",
            "    foreach SirId item : items {", "        this.childArray.pushBack(item);", "    }",
            "    return SirRange(start, cast<unsigned int>(items.getSize()));", "}", "",
            "public const f<SirId> SirStore.getChild(const SirRange& range, unsigned int i) {", "    assert i < range.count;",
            "    return this.childArray.get(range.start + i);", "}", "",
            "/**", " * Store a list of entity ids next to each other. The ids are stored as their indices", " *", " * @param items Indices of the ids, in order",
            " * @return Range of the id array that holds them", " */",
            "public f<IdRange> SirStore.addIds(const Vector<unsigned int>& items) {",
            "    const unsigned int start = cast<unsigned int>(this.idArray.getSize());",
            "    foreach unsigned int item : items {", "        this.idArray.pushBack(item);", "    }",
            "    return IdRange(start, cast<unsigned int>(items.getSize()));", "}", "",
            "public const f<unsigned int> SirStore.getIdIndex(const IdRange& range, unsigned int i) {", "    assert i < range.count;",
            "    return this.idArray.get(range.start + i);", "}", ""]
    for ty, ctor in ID_LISTS.items():
        out += [f"public const f<{ty}> SirStore.get{ty}(const IdRange& range, unsigned int i) {{", f"    return {ctor}(this.getIdIndex(range, i));", "}", ""]
    for n in d.nodes:
        out += [f"// Add a {n.kind} node. The header is completed here: the id, the type and the span",
                f"public f<SirId> SirStore.add{n.name}({n.struct} node, const QualType& valueType, const Span& span) {{",
                "    const SirId id = makeSirId(cast<unsigned int>(this.nodes.size()));",
                f"    const Id<SirNodeEntry> _ = this.nodes.push(SirNodeEntry(SirKind::{n.kind}, cast<unsigned int>(this.{n.var}.size())));",
                "    node.header.id = id;", "    node.header.valueType = valueType;", "    node.header.span = span;",
                f"    const Id<{n.struct}> _nodeId = this.{n.var}.push(node);", "    return id;", "}",
                "// The reference points into the vector of the kind and is invalid after the next add of a node of this kind",
                f"public const f<{n.struct}&> SirStore.get{n.name}(SirId id) {{",
                f"    assert this.getKind(id) == SirKind::{n.kind};",
                f"    return this.{n.var}.get(Id<{n.struct}>(this.nodes.get(Id<SirNodeEntry>(id.index)).index));", "}", ""]
    return "\n".join(out).rstrip("\n") + "\n"


def emit_store_test(d: Definition) -> str:
    out = file_start(['"std/data/vector"', '"@/sema/types/type-store"', '"@/source/span"', BODY_IDS, own("sir-ids"), own("sir-enums"), own("sir-node")]
                     + [own(f"sir-nodes-{g}") for g in GROUPS] + [own("sir-store")])
    for part, start in enumerate(range(0, len(d.nodes), 20), 1):
        out += ["#[test]", f"f<bool> testAddAndGetEverySirKind{part}() {{", "    SirStore store;"]
        for i, n in enumerate(d.nodes[start:start + 20], start):
            out += [f"    const SirId id{i} = store.add{n.name}({n.struct}(), QualType(), Span());",
                    f"    assert store.getKind(id{i}) == SirKind::{n.kind} && id{i}.index == {i - start}u;",
                    f"    assert store.get{n.name}(id{i}).header.id == id{i} && store.get{n.name}(id{i}).header.kind == SirKind::{n.kind};"]
        out += [f"    assert store.getNodeCount() == {min(20, len(d.nodes) - start)}u;", "    return true;", "}", ""]
    return "\n".join(out).rstrip("\n") + "\n"


def emit_children(d: Definition) -> str:
    out = file_start(['"std/data/vector"', BODY_IDS, own("sir-ids"), own("sir-enums"), own("sir-node")] + [own(f"sir-nodes-{g}") for g in GROUPS] + [own("sir-store")])
    out += ["p pushChild(Vector<SirId>& out, SirId child) {", "    if isSirId(child) {", "        out.pushBack(child);", "    }", "}", "",
            "p pushChildRange(const SirStore& store, Vector<SirId>& out, const SirRange& range) {",
            "    for unsigned int i = 0u; i < range.count; i++ {", "        out.pushBack(store.getChild(range, i));", "    }", "}", ""]
    for n in d.nodes:
        pushes = []
        for m in n.members:
            if m.form == "child":
                pushes.append(f"    pushChild(out, node.{m.name});")
            elif m.form == "list":
                pushes.append(f"    pushChildRange(store, out, node.{m.name});")
        if pushes:
            out += [f"p collect{n.name}Children(const SirStore& store, SirId id, Vector<SirId>& out) {{",
                    f"    const {n.struct}& node = store.get{n.name}(id);"] + pushes + ["}", ""]
        else:
            out += [f"p collect{n.name}Children(const SirStore& store, SirId id, Vector<SirId>& out) {{}}", ""]
    out += ["/**", " * Header of a node", " *", " * @param store Store of the node", " * @param id Id of the node",
            " * @return Pointer to the header, valid until a node of the same kind is added. A copy would be safer, but a function that returns a struct by value from a switch panics the stage0 compiler (Constant fall-through)", " */",
            "public f<const SirHeader*> getSirHeader(const SirStore& store, SirId id) {", "    switch store.getKind(id) {"]
    out += [f"        case SirKind::{n.kind}: {{ return &store.get{n.name}(id).header; }}" for n in d.nodes]
    out += ['        default: { panic(Error("Unknown SIR node kind")); }', "    }", "}", "",
            "/**", " * Append the children of a node to `out`, in the order of their declaration in the SIR definition. A missing optional child is skipped", " *",
            " * @param store Store of the node", " * @param id Id of the node", " * @param out Vector to append the ids to", " */",
            "public p collectSirChildren(const SirStore& store, SirId id, Vector<SirId>& out) {", "    switch store.getKind(id) {"]
    out += [f"        case SirKind::{n.kind}: {{ collect{n.name}Children(store, id, out); }}" for n in d.nodes]
    out += ["        default: {}", "    }", "}"]
    return "\n".join(out) + "\n"


def print_member(d: Definition, m: Member) -> str:
    """The Spice statement that writes the value of one member to the stream `out`"""
    ref = f"node.{m.name}"
    if m.form == "child":
        return f"writeSirIndex(out, {ref}.index);"
    if m.form == "list":
        return f"writeSirChildren(out, store, {ref});"
    if m.form == "ids":
        return f"writeSirIds(out, store, {ref});"
    if m.type == "bool":
        return f"writeSirBool(out, {ref});"
    if m.type in ("unsigned int", "unsigned long"):
        return f"out << toString(cast<long>({ref}));"
    if m.type == "Span":
        return f"out << toString(cast<long>({ref}.start));"
    if m.type == "QualType":
        return f"writeSirQualType(out, {ref});"
    if m.type in ID_TYPES:
        return f"writeSirIndex(out, {ref}.index);"
    return f"out << get{m.type}Name({ref});"


def emit_printer(d: Definition) -> str:
    out = file_start(['"std/text/stringstream"', '"std/type/types"', '"std/type/type-conversion"', '"@/sema/types/type-store"', BODY_IDS, own("sir-ids"), own("sir-enums"), own("sir-node")]
                     + [own(f"sir-nodes-{g}") for g in GROUPS] + [own("sir-store"), own("sir-children")])
    out += ["p writeSirBool(StringStream& out, bool value) {", "    if value {", '        out << "true";', "    } else {", '        out << "false";', "    }", "}", "",
            "// A missing id (the invalid index) is written as a dash", "p writeSirIndex(StringStream& out, unsigned int index) {",
            "    if index == UINT_MAX_VALUE {", '        out << "-";', "    } else {", '        out << "#" << toString(cast<long>(index));', "    }", "}", "",
            "// The type and the qualifier bits of a QualType", "p writeSirQualType(StringStream& out, const QualType& qualType) {",
            '    writeSirIndex(out, qualType.id.index);', '    out << "/" << toString(cast<long>(qualType.quals.bits));', "}", "",
            "p writeSirChildren(StringStream& out, const SirStore& store, const SirRange& range) {", '    out << "[";',
            "    for unsigned int i = 0u; i < range.count; i++ {", "        if i > 0u {", '            out << ", ";', "        }",
            "        writeSirIndex(out, store.getChild(range, i).index);", "    }", '    out << "]";', "}", "",
            "p writeSirIds(StringStream& out, const SirStore& store, const IdRange& range) {", '    out << "[";',
            "    for unsigned int i = 0u; i < range.count; i++ {", "        if i > 0u {", '            out << ", ";', "        }",
            "        out << toString(cast<long>(store.getIdIndex(range, i)));", "    }", '    out << "]";', "}", ""]
    for n in d.nodes:
        out += [f"p write{n.name}(StringStream& out, const SirStore& store, SirId id) {{"]
        if n.members:
            out.append(f"    const {n.struct}& node = store.get{n.name}(id);")
        out.append(f'    out << "{n.name}(";')
        for i, m in enumerate(n.members):
            out += [f'    out << "{", " if i else ""}{m.name}=";', f"    {print_member(d, m)}"]
        out += ['    out << ")";', "}", ""]
    out += ["/**", " * Write the text form of a node on one line to a stream, e.g. `PrimBinary(lhs=#1, rhs=#2, opRule=#3, rhsFirst=false)`. A child is",
            " * written as `#<id>`, a missing optional child or id as `-`. The type of the node is not part of it, the dump of a body prints it next to",
            " * the node. The dump of a body writes all its nodes to one stream.", " *",
            " * @param out Stream to write to", " * @param store Store of the node", " * @param id Id of the node", " */",
            "public p printSirNodeTo(StringStream& out, const SirStore& store, SirId id) {", "    switch store.getKind(id) {"]
    out += [f"        case SirKind::{n.kind}: {{ write{n.name}(out, store, id); }}" for n in d.nodes]
    out += ['        default: { panic(Error("Unknown SIR node kind")); }', "    }", "}", "",
            "/**", " * Text form of a node on one line, see `printSirNodeTo`", " *", " * @param store Store of the node", " * @param id Id of the node",
            " * @return Text form", " */", "public f<String> printSirNode(const SirStore& store, SirId id) {", "    StringStream out;",
            "    printSirNodeTo(out, store, id);", "    return out.str();", "}"]
    return "\n".join(out) + "\n"


def generate(root: Path) -> dict[str, str]:
    d = parse((root / DEF_PATH).read_text(encoding="utf-8"))
    files = {OUT_DIR + "sir-enums.spice": emit_enums(d)}
    for g in GROUPS:
        files[OUT_DIR + f"sir-nodes-{g}.spice"] = emit_nodes(d, g)
    files[OUT_DIR + "sir-store.spice"] = emit_store(d)
    files[OUT_DIR + "sir-store-test.spice"] = emit_store_test(d)
    files[OUT_DIR + "sir-children.spice"] = emit_children(d)
    files[OUT_DIR + "sir-printer.spice"] = emit_printer(d)
    return files

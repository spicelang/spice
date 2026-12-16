"""Generator of the SIR.

Reads src/sema/sir/sir.def (the format is described in its header) and writes, below src/sema/sir/:
  sir-enums.spice       the enums of the fields, SirKind and the kind names
  sir-nodes-<group>.spice the node structs: a header, typed child fields (SirId), list fields and value fields
  sir-enums-test.spice  a test of the kind count and names
  sir-store.spice       SirStore: one IdVec per kind, the node table, the child and id arrays, add<Kind> and get<Kind>
  sir-store-test.spice  a test that adds and reads back a node of every kind
  sir-children.spice    getSirHeader, collectSirChildren and collectSirSlots (the children with their structure), a switch over the kinds
  sir-replace.spice     replaceSirChild, which replaces a child of a node (the lowering wraps an expression in an expression scope)
  sir-printer.spice     printSirNode, the one-line text form of a node, for the tests
  sir-attrs.spice       printSirAttrsTo, the attributes of a node in the tree form of the dump: the fields that are no children and differ from their default
"""
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from templating import render  # noqa: E402

NAME = "sir"
DEF_PATH = "src/sema/sir/sir.def"
OUT_DIR = "src/sema/sir/"
GENERATOR = "tools/gen/gen_sir.py"
GROUPS = ("place", "value", "op", "call", "temp", "stmt")
KEYWORDS = {"type", "struct", "enum", "interface", "alias", "const", "signed", "unsigned", "public", "inline", "heap", "compose",
            "import", "as", "unsafe", "assert", "default", "case", "switch", "return", "nil", "true", "false", "this", "f", "p",
            "if", "else", "for", "foreach", "while", "do", "break", "continue", "fallthrough", "ext", "dyn", "sizeof", "alignof",
            "string", "int", "long", "short", "byte", "char", "bool", "double", "ctor", "dtor", "header"}
# Value types of a field that are no enum, with the Spice expression of the initial value ("no id" for the ids)
SCALARS = {"bool": "false", "unsigned int": "0u", "unsigned long": "0ul", "Span": "Span()", "QualType": "QualType()",
           "SirId": "noSirId()", "LocalId": "noLocalId()", "TempId": "noTempId()", "FieldIndex": "noFieldIndex()",
           "ConstId": "noConstId()", "StringId": "noStringId()", "OpRuleId": "noOpRuleId()", "DeclId": "noDeclId()",
           "FunctionInstanceId": "noFunctionInstanceId()", "SirBodyId": "noSirBodyId()", "StructInstanceId": "Id<StructInstance>(UINT_MAX_VALUE)"}
ID_TYPES = {"SirId", "LocalId", "TempId", "FieldIndex", "ConstId", "StringId", "OpRuleId", "DeclId", "FunctionInstanceId",
            "SirBodyId", "StructInstanceId"}
# The ids that index a table of the compilation, which the stable text form of a node writes as a name (`ISirNames`): the type, the name of the short form
# in the helpers of the printer and the method of `ISirNames`
RESOLVED_IDS = [("FunctionInstanceId", "Function", "getFunctionName"), ("StructInstanceId", "Struct", "getStructName"),
                ("DeclId", "Decl", "getDeclName"), ("OpRuleId", "OpRule", "getOpRuleName"), ("ConstId", "Const", "getConstText"),
                ("StringId", "String", "getStringText"), ("SirBodyId", "Body", "getBodyName")]
# The enums whose first member is a real choice and no neutral default: the attributes of the tree form write them always, the others only if they differ from the first member
ALWAYS_PRINTED_ENUMS = {"ConvKind", "BuiltinKind"}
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


BODY_IDS = '"@/sema/model/body-ids"'


def own(path: str) -> str:
    return f'"@/sema/sir/{path}"'


TYPE_IMPORTS = {"Span": '"@/source/span"', "QualType": '"@/sema/types/type-store"', "DeclId": '"@/sema/model/decl-id"',
                "FunctionInstanceId": '"@/sema/model/instances"', "SirBodyId": '"@/sema/model/instances"', "StructInstanceId": '"@/sema/model/instances"'}


def node_imports(nodes: list[Node]) -> list[str]:
    """The imports of a node file: only those of the types that its members use"""
    types = {m.type for n in nodes for m in n.members if m.form == "field"}
    imports = {TYPE_IMPORTS[t] for t in types if t in TYPE_IMPORTS}
    if "StructInstanceId" in types:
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


def member_view(d: Definition, m: Member) -> dict:
    """What a template needs to know about a member. `init` is the Spice expression its constructor assigns, `print` how the printer
    writes its value (index, children, ids, bool, number, span, qualtype or enum)."""
    if m.form == "child":
        init, print_as = "noSirId()", "child"
    elif m.form == "list":
        init, print_as = "SirRange()", "children"
    elif m.form == "ids":
        init, print_as = "IdRange()", "ids"
    else:
        init = m.default or default_of(d, m.type)
        if m.type == "bool":
            print_as = "bool"
        elif m.type in ("unsigned int", "unsigned long"):
            print_as = "number"
        elif m.type == "Span":
            print_as = "span"
        elif m.type == "QualType":
            print_as = "qualtype"
        elif m.type == "SirId":
            print_as = "child"
        elif m.type in {r[0] for r in RESOLVED_IDS}:
            print_as = "name" + dict((r[0], r[1]) for r in RESOLVED_IDS)[m.type]
        elif m.type in ID_TYPES:
            print_as = "index"
        else:
            print_as = "enum"
    kinds = m.type.replace("|", " or ") if m.form in ("child", "list") else ""
    return {"form": m.form, "name": m.name, "type": m.type, "optional": m.optional, "kinds": kinds, "init": init, "print": print_as,
            "always": m.type in ALWAYS_PRINTED_ENUMS}


def node_view(d: Definition, n: Node) -> dict:
    members = [member_view(d, m) for m in n.members]
    return {"kind": n.kind, "name": n.name, "struct": n.struct, "var": n.var, "members": members,
            "pushes": [m for m in members if m["form"] in ("child", "list")],
            "required": [m for m in members if m["form"] == "child" and not m["optional"]]}


def views(d: Definition) -> dict:
    """The context that all templates share"""
    return {"nodes": [node_view(d, n) for n in d.nodes], "kinds": [n.kind for n in d.nodes]}


def all_node_files() -> list[str]:
    return [own(f"sir-nodes-{g}") for g in GROUPS]


def emit_enums(d: Definition) -> str:
    enums = [{"name": name, "members": members} for name, members in d.enums]
    return render("sir-enums.spice.j2", GENERATOR, DEF_PATH, enums=enums, **views(d))


def emit_enums_test(d: Definition) -> str:
    enums = [{"name": name, "members": members} for name, members in d.enums]
    return render("sir-enums-test.spice.j2", GENERATOR, DEF_PATH, imports=[own("sir-enums")], enums=enums, **views(d))


def emit_nodes(d: Definition, group: str) -> str:
    group_nodes = [n for n in d.nodes if n.group == group]
    return render("sir-nodes.spice.j2", GENERATOR, DEF_PATH, imports=node_imports(group_nodes), nodes=[node_view(d, n) for n in group_nodes])


def emit_store(d: Definition) -> str:
    imports = ['"std/data/vector"', '"@/base/id"', '"@/base/id-vec"', BODY_IDS, own("sir-ids"), own("sir-enums"), own("sir-node")] + all_node_files() \
        + ['"@/sema/types/type-store"', '"@/source/span"']
    id_lists = [{"type": ty, "ctor": ctor} for ty, ctor in ID_LISTS.items()]
    return render("sir-store.spice.j2", GENERATOR, DEF_PATH, imports=imports, id_lists=id_lists, **views(d))


def emit_store_test(d: Definition) -> str:
    imports = ['"std/data/vector"', '"@/sema/types/type-store"', '"@/source/span"', BODY_IDS, own("sir-ids"), own("sir-enums"), own("sir-node")] \
        + all_node_files() + [own("sir-store")]
    nodes = views(d)["nodes"]
    parts = [{"number": number, "entries": [{"index": i, "local": i - start, "node": n} for i, n in enumerate(nodes[start:start + 20], start)]}
             for number, start in enumerate(range(0, len(nodes), 20), 1)]
    return render("sir-store-test.spice.j2", GENERATOR, DEF_PATH, imports=imports, parts=parts)


def emit_children(d: Definition) -> str:
    imports = ['"std/data/vector"', own("sir-ids"), own("sir-enums"), own("sir-node")] + all_node_files() + [own("sir-store")]
    return render("sir-children.spice.j2", GENERATOR, DEF_PATH, imports=imports, **views(d))


def emit_replace(d: Definition) -> str:
    imports = ['"std/data/vector"', own("sir-ids"), own("sir-enums")] + all_node_files() + [own("sir-store")]
    return render("sir-replace.spice.j2", GENERATOR, DEF_PATH, imports=imports, **views(d))


def emit_printer(d: Definition) -> str:
    # A writer for an id type that no node has a field of would be unused
    used_types = {m.type for n in d.nodes for m in n.members}
    resolved = [r for r in RESOLVED_IDS if r[0] in used_types]
    imports = ['"std/text/stringstream"', '"std/type/types"', '"std/type/type-conversion"', '"@/sema/types/type-store"', own("sir-ids"), own("sir-names"), '"@/sema/model/body-ids"', '"@/sema/model/decl-id"', '"@/sema/model/instances"',
               own("sir-enums")] + all_node_files() + [own("sir-store")]
    return render("sir-printer.spice.j2", GENERATOR, DEF_PATH, imports=imports, resolved=resolved, **views(d))


def emit_attrs(d: Definition) -> str:
    imports = ['"std/text/stringstream"', '"std/type/types"', '"std/type/type-conversion"', '"@/sema/types/type-store"', own("sir-ids"), own("sir-names"), '"@/sema/model/body-ids"', '"@/sema/model/decl-id"', '"@/sema/model/instances"',
               own("sir-enums")] + all_node_files() + [own("sir-store"), own("sir-printer")]
    return render("sir-attrs.spice.j2", GENERATOR, DEF_PATH, imports=imports, **views(d))


def generate(root: Path) -> dict[str, str]:
    d = parse((root / DEF_PATH).read_text(encoding="utf-8"))
    files = {OUT_DIR + "sir-enums.spice": emit_enums(d), OUT_DIR + "sir-enums-test.spice": emit_enums_test(d)}
    for g in GROUPS:
        files[OUT_DIR + f"sir-nodes-{g}.spice"] = emit_nodes(d, g)
    files[OUT_DIR + "sir-store.spice"] = emit_store(d)
    files[OUT_DIR + "sir-store-test.spice"] = emit_store_test(d)
    files[OUT_DIR + "sir-children.spice"] = emit_children(d)
    files[OUT_DIR + "sir-replace.spice"] = emit_replace(d)
    files[OUT_DIR + "sir-printer.spice"] = emit_printer(d)
    files[OUT_DIR + "sir-attrs.spice"] = emit_attrs(d)
    return files

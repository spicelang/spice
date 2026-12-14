"""Generator of the AST (media/specs/compiler-reimplementation.md, sections 4.4 and 6.6).

Reads src/syntax/ast/ast.def (the format is described in its header) and writes, below src/syntax/ast/:
  ast-enums.spice     the syntactic enums, TypeModifier, AstNodeKind and the kind names (the labels of the dot output)
  nodes-<group>.spice the node structs: a header, typed child fields (NodeId), list fields (ChildRange) and syntactic fields
  ast-store.spice     AstStore: one IdVec per kind, the node table, the child array, add<Kind> and get<Kind>
  ast-enums-test.spice  a test of the kind count and names
  ast-store-test.spice  a test that adds and reads back a node of every kind
  ast-children.spice  getHeader, setParent and collectChildren, a switch over the kinds
  ast-visitor.spice   IAstVisitor with a default traversal per kind, and acceptAstNode, the dispatch switch
"""
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from templating import render  # noqa: E402

NAME = "ast"
DEF_PATH = "src/syntax/ast/ast.def"
OUT_DIR = "src/syntax/ast/"
GENERATOR = "tools/gen/gen_ast.py"
GROUPS = ("misc", "decl", "stmt", "expr", "type")
KEYWORDS = {"type", "struct", "enum", "interface", "alias", "const", "signed", "unsigned", "public", "inline", "heap", "compose",
            "import", "as", "unsafe", "assert", "default", "case", "switch", "return", "nil", "true", "false", "this", "f", "p",
            "if", "else", "for", "foreach", "while", "do", "break", "continue", "fallthrough", "ext", "dyn", "sizeof", "alignof"}
SCALARS = {"bool": "false", "int": "0", "unsigned int": "0u", "long": "0l", "unsigned long": "0ul", "Symbol": "noSymbol()",
           "Span": None}


@dataclass
class Member:
    form: str  # child, list or field
    name: str
    type: str  # the Spice type of a field, or the allowed kinds of a child, e.g. "ASSIGN_EXPR|TERNARY_EXPR"
    optional: bool = False
    default: str | None = None  # Spice expression of the initial value of a field, instead of the default of its type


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
    structs: list[tuple[str, list[tuple[str, str]]]] = field(default_factory=list)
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
            elif words[0] == "struct" and ":" in line:
                name, _, rest = line[len("struct"):].partition(":")
                fields = [tuple(f.strip().rsplit(" ", 1)) for f in rest.split(",")]
                if not name.strip().isidentifier() or any(len(f) != 2 for f in fields):
                    fail(number, "malformed struct")
                d.structs.append((name.strip(), [(t, n) for t, n in fields]))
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
        if form not in ("child", "list", "field") or not sep or not type_ or not name.isidentifier() or name in KEYWORDS:
            fail(number, f"malformed member '{line.strip()}'")
        if optional and form != "child":
            fail(number, "only a child can be optional")
        if any(m.name == name for m in d.nodes[-1].members) or name == "header":
            fail(number, f"member '{name}' is defined twice")
        d.nodes[-1].members.append(Member(form, name, type_, optional, default))
    validate(d)
    return d


def validate(d: Definition) -> None:
    kinds = {n.kind for n in d.nodes}
    enums = {e for e, _ in d.enums}
    structs = {s for s, _ in d.structs}
    for n in d.nodes:
        for m in n.members:
            if m.form != "field":
                for k in m.type.split("|"):
                    if k not in kinds and k != "EXPR":
                        raise SystemExit(f"error: {DEF_PATH}: {n.kind}.{m.name} refers to the unknown kind '{k}'")
            elif not (m.type in SCALARS or m.type in enums or m.type in structs or m.type.startswith(("SmallVec<", "Vector<"))):
                raise SystemExit(f"error: {DEF_PATH}: {n.kind}.{m.name} has the unsupported type '{m.type}'")


def own(path: str) -> str:
    return f'"@/syntax/ast/{path}"'


def default_of(d: Definition, type_: str) -> str:
    if type_ in SCALARS and SCALARS[type_]:
        return SCALARS[type_]
    if type_ == "Span":
        return "Span()"
    for name, members in d.enums:
        if name == type_:
            return f"{name}::{members[0]}"
    return f"{type_}()"


def member_view(d: Definition, m: Member) -> dict:
    """What a template needs to know about a member. `init` is the Spice expression its constructor assigns, if it assigns one."""
    if m.form == "child":
        init = "noNodeId()"
    elif m.form == "list":
        init = "ChildRange()"
    elif m.type.startswith(("SmallVec<", "Vector<")):
        init = None
    else:
        init = m.default or default_of(d, m.type)
    kinds = m.type.replace("|", " or ") if m.form != "field" else ""
    return {"form": m.form, "name": m.name, "type": m.type, "optional": m.optional, "kinds": kinds, "init": init}


def node_view(d: Definition, n: Node) -> dict:
    members = [member_view(d, m) for m in n.members]
    return {"kind": n.kind, "name": n.name, "struct": n.struct, "var": n.var, "members": members,
            "nontrivial": any(m["type"].startswith(("SmallVec<", "Vector<")) for m in members),
            "pushes": [m for m in members if m["form"] in ("child", "list")]}


def views(d: Definition) -> dict:
    """The context that all templates share"""
    return {"nodes": [node_view(d, n) for n in d.nodes], "kinds": [n.kind for n in d.nodes]}


def all_node_files() -> list[str]:
    return [own(f"nodes-{g}") for g in GROUPS]


IMPORT_TYPES = {'"@/base/small-vec"': "SmallVec", '"@/source/span"': "Span"}


def used_imports(imports: list[str], types: list[str]) -> list[str]:
    """The imports that the given member types need. Imports of types, that appear in no member, would be reported as unused."""
    return [i for i in imports if i not in IMPORT_TYPES or any(re.search(rf"\b{IMPORT_TYPES[i]}\b", t) for t in types)]


def emit_enums(d: Definition) -> str:
    structs = [{"name": name, "fields": [{"type": t, "name": n, "decl": f"{t} {n}", "init": default_of(d, t)} for t, n in fields]}
               for name, fields in d.structs]
    enums = [{"name": name, "members": members} for name, members in d.enums]
    return render("ast-enums.spice.j2", GENERATOR, DEF_PATH, imports=used_imports(d.imports, [t for _, fields in d.structs for t, _ in fields]), enums=enums, structs=structs, **views(d))


def emit_enums_test(d: Definition) -> str:
    return render("ast-enums-test.spice.j2", GENERATOR, DEF_PATH, imports=[own("ast-enums")], **views(d))


def emit_nodes(d: Definition, group: str) -> str:
    nodes = [node_view(d, n) for n in d.nodes if n.group == group]
    return render("ast-nodes.spice.j2", GENERATOR, DEF_PATH, imports=used_imports(d.imports, [m["type"] for n in nodes for m in n["members"]]) + [own("ast-enums"), own("ast-node")], nodes=nodes)


def emit_store(d: Definition) -> str:
    imports = ['"std/data/vector"', '"@/base/id-vec"', own("ast-enums"), own("ast-node")] + all_node_files() + ['"@/source/span"']
    return render("ast-store.spice.j2", GENERATOR, DEF_PATH, imports=imports, **views(d))


def emit_store_test(d: Definition) -> str:
    imports = ['"std/data/vector"', '"@/source/span"', own("ast-enums"), own("ast-node")] + all_node_files() + [own("ast-store")]
    nodes = views(d)["nodes"]
    parts = [{"number": number, "entries": [{"index": i, "local": i - start, "node": n} for i, n in enumerate(nodes[start:start + 20], start)]}
             for number, start in enumerate(range(0, len(nodes), 20), 1)]
    return render("ast-store-test.spice.j2", GENERATOR, DEF_PATH, imports=imports, parts=parts)


def emit_children(d: Definition) -> str:
    imports = ['"std/data/vector"', own("ast-enums"), own("ast-node")] + all_node_files() + [own("ast-store")]
    return render("ast-children.spice.j2", GENERATOR, DEF_PATH, imports=imports, **views(d))


def emit_visitor(d: Definition) -> str:
    imports = ['"std/data/vector"', own("ast-enums"), own("ast-node")] + all_node_files() + [own("ast-store"), own("ast-children")]
    return render("ast-visitor.spice.j2", GENERATOR, DEF_PATH, imports=imports, **views(d))


def generate(root: Path) -> dict[str, str]:
    d = parse((root / DEF_PATH).read_text(encoding="utf-8"))
    files = {OUT_DIR + "ast-enums.spice": emit_enums(d), OUT_DIR + "ast-enums-test.spice": emit_enums_test(d)}
    for g in GROUPS:
        files[OUT_DIR + f"nodes-{g}.spice"] = emit_nodes(d, g)
    files[OUT_DIR + "ast-store.spice"] = emit_store(d)
    files[OUT_DIR + "ast-store-test.spice"] = emit_store_test(d)
    files[OUT_DIR + "ast-children.spice"] = emit_children(d)
    files[OUT_DIR + "ast-visitor.spice"] = emit_visitor(d)
    return files

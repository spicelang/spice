"""Generator of the operator rules (media/specs/compiler-reimplementation.md, sections 5.8 and 6.6).

Reads src-next/sema/ops/ops.def (the format is described in its header) and writes, below src-next/sema/ops/:
  ops-enums.spice  OpKind, LoweringKind, OperandPrep, the flags, ResultSel, SignPolicy and getOpInfo (the properties of an operator)
  ops-rule.spice   OpRule, a row of the table
  ops-rules.spice  OpRuleTable (the rows in the order of the definition, built once, and the lookup by operator and operand kinds)
  ops-rows-<n>.spice  the rows and the finder of each operator, in chunks of at most ROWS_PER_FILE rows (the size budget of a file)
  ops-rules-test.spice  a test that every row is found again by its key, and the row counts of the operators
"""
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate import header  # noqa: E402

NAME = "ops"
DEF_PATH = "src-next/sema/ops/ops.def"
OUT_DIR = "src-next/sema/ops/"
GENERATOR = "tools/gen/gen_ops.py"
COPYRIGHT = "// Copyright (c) 2021-2026 ChilliBits. All rights reserved."
ROWS_PER_FILE = 130

KINDS = {"D": "DOUBLE", "I": "INT", "S": "SHORT", "L": "LONG", "B": "BYTE", "C": "CHAR", "STR": "STRING", "Z": "BOOL", "FN": "FUNCTION",
         "PR": "PROCEDURE", "P": "PTR"}
TYPE_KINDS = {"INVALID", "UNRESOLVED", "DOUBLE", "INT", "SHORT", "LONG", "BYTE", "CHAR", "STRING", "BOOL", "STRUCT", "INTERFACE", "ENUM",
              "GENERIC", "ALIAS", "DYN", "PTR", "REF", "ARRAY", "FUNCTION", "PROCEDURE", "IMPORT", "UNION"}
INT_KINDS = {"INT", "SHORT", "LONG", "BYTE", "CHAR", "BOOL"}
WIDTH = {"LONG": 64, "INT": 32, "SHORT": 16, "BYTE": 8, "CHAR": 8, "BOOL": 8}  # the widths of the bit sizes of legacy (IR:155-162)
SIGNS = ("none", "lhs", "both")
PREPS = ("none", "widen", "rhs-to-lhs")
SPECIAL_RESULTS = {"lhs-type": "LHS_TYPE", "rhs-type": "RHS_TYPE"}


@dataclass
class Rule:
    op: str
    lhs: str
    rhs: str  # INVALID for a unary operator
    result_sel: str  # KIND, LHS_TYPE or RHS_TYPE
    result_kind: str
    flags: list[str]
    lowering: str
    prep: str


@dataclass
class Op:
    name: str
    symbol: str
    unary: bool
    overload: str = ""
    legacy: str = ""
    result: str = "lhs"
    preserve: bool = False
    sign: str = "lhs"
    lower: dict[str, str] = field(default_factory=dict)
    prep: str = "none"
    mixed_lhs: bool = False
    rules: list[Rule] = field(default_factory=list)


@dataclass
class Definition:
    enums: dict[str, list[str]]
    flags: list[str]
    ops: list[Op]

    def rules(self) -> list[Rule]:
        return [r for op in self.ops for r in op.rules]


def fail(number: int, message: str):
    raise SystemExit(f"error: ops.def:{number}: {message}")


def kind_of(token: str, number: int) -> str:
    kind = KINDS.get(token, token)
    if kind not in TYPE_KINDS:
        fail(number, f"unknown type kind '{token}'")
    return kind


def split_options(text: str, number: int) -> dict[str, str]:
    options = {}
    for token in text.split():
        key, sep, value = token.partition("=")
        if not sep:
            fail(number, f"expected key=value, got '{token}'")
        options[key] = value
    return options


def parse_op(match: re.Match, number: int) -> Op:
    op = Op(match.group(1), match.group(2), match.group(3) == "unary")
    for key, value in split_options(match.group(4), number).items():
        if key == "overload":
            op.overload = value
        elif key == "legacy":
            op.legacy = value.replace(";", "; ").replace(",", ", ")
        elif key == "result" and value in ("lhs", "bool"):
            op.result = value
        elif key == "quals" and value in ("fresh", "preserve"):
            op.preserve = value == "preserve"
        elif key == "sign" and value in SIGNS:
            op.sign = value
        elif key == "prep" and value in PREPS:
            op.prep = value
        elif key == "mixed" and value == "lhs":
            op.mixed_lhs = True
        elif key == "lower":
            op.lower = {"*": "NONE"} if value == "NONE" else dict(part.split(":", 1) for part in value.split(","))
        else:
            fail(number, f"invalid option '{key}={value}'")
    if not op.lower:
        fail(number, f"operator {op.name} has no lower option")
    if not op.legacy:
        fail(number, f"operator {op.name} has no legacy option")
    return op


def classify(lhs: str, rhs: str) -> str:
    if "DOUBLE" in (lhs, rhs):
        return "float"
    if lhs in ("FUNCTION", "PROCEDURE"):
        return "fn"
    if lhs == "STRING":
        return "string"
    if lhs == "PTR" and rhs == "PTR":
        return "ptr"
    return "int"


def lowering_of(op: Op, lhs: str, rhs: str, number: int) -> str:
    if "*" in op.lower:
        return op.lower["*"]
    cls = classify(lhs, rhs)
    if cls == "ptr" and cls not in op.lower:
        cls = "int"
    if cls not in op.lower:
        fail(number, f"operator {op.name} has no lowering for the class '{cls}' of {lhs}:{rhs}")
    return op.lower[cls]


def prep_of(op: Op, lhs: str, rhs: str, number: int) -> str:
    if "*" in op.lower:
        return "NONE"  # no lowering, no operand preparation
    if lhs == "DOUBLE" and rhs in INT_KINDS:
        return "RHS_TO_FP"
    if rhs == "DOUBLE" and lhs in INT_KINDS:
        return "LHS_TO_FP"
    if lhs in ("STRING", "FUNCTION", "PROCEDURE"):
        return "LHS_FIRST"  # the call of the string comparison and the addresses of the functions are resolved lhs first (IR:573-610)
    if lhs in INT_KINDS and rhs in INT_KINDS and lhs != rhs:
        if op.prep == "rhs-to-lhs":
            return "RHS_TO_LHS"
        if op.prep == "widen" and WIDTH[lhs] != WIDTH[rhs]:
            return "RHS_TO_LHS" if WIDTH[lhs] > WIDTH[rhs] else "LHS_TO_RHS"
        fail(number, f"operator {op.name} has no conversion for {lhs}:{rhs}")
    return "NONE"


def split_kinds(text: str, number: int) -> list[str]:
    return [kind_of(t, number) for t in text.split()]


def parse_row(op: Op, line: str, number: int, d_flags: list[str]) -> None:
    if op.unary:
        lhs_kinds, rhs_items = split_kinds(line, number), [("INVALID", None)]
    else:
        lhs_text, sep, rhs_text = line.partition(":")
        if not sep:
            fail(number, "expected '<lhs>: <rhs> ...'")
        lhs_kinds = split_kinds(lhs_text, number)
        rhs_items = []
        for token in rhs_text.split():
            rhs, _, result = token.partition(">")
            rhs_items.append((kind_of(rhs, number), kind_of(result, number) if result else None))
    for lhs in lhs_kinds:
        for rhs, result in rhs_items:
            result_kind = result or ("BOOL" if op.result == "bool" else lhs)
            flags = ["SIGN_FROM_LHS"] if op.mixed_lhs and lhs in INT_KINDS and rhs in INT_KINDS and lhs != rhs else []
            op.rules.append(Rule(op.name, lhs, rhs, "KIND", result_kind, flags, lowering_of(op, lhs, rhs, number),
                                 prep_of(op, lhs, rhs, number) if not op.unary else "NONE"))


def parse_special(op: Op, line: str, number: int, d_flags: list[str], d_enums: dict[str, list[str]]) -> None:
    head, sep, tail = line.partition("->")
    if not sep:
        fail(number, "expected '->' in a special row")
    if op.unary:
        lhs_kinds, rhs_kinds = split_kinds(head, number), ["INVALID"]
    else:
        lhs_text, colon, rhs_text = head.partition(":")
        if not colon:
            fail(number, "expected '<lhs>: <rhs>' in a special row")
        lhs_kinds, rhs_kinds = split_kinds(lhs_text, number), split_kinds(rhs_text, number)
    tokens = tail.split()
    if not tokens:
        fail(number, "a special row has no result")
    result_token, rest = tokens[0], tokens[1:]
    if result_token in SPECIAL_RESULTS:
        sel, result_kind = SPECIAL_RESULTS[result_token], "INVALID"
    else:
        sel, result_kind = "KIND", "BOOL" if result_token == "bool" else kind_of(result_token, number)
    flags, lowering, prep = [], None, None
    for token in rest:
        if token.startswith("lower="):
            lowering = token[6:]
        elif token.startswith("prep="):
            prep = token[5:]
        elif token in d_flags:
            flags.append(token)
        else:
            fail(number, f"unknown flag or option '{token}'")
    if lowering is None or prep is None:
        fail(number, "a special row needs lower= and prep=")
    if lowering not in d_enums["LoweringKind"] or prep not in d_enums["OperandPrep"]:
        fail(number, f"unknown lowering or preparation in '{line}'")
    for lhs in lhs_kinds:
        for rhs in rhs_kinds:
            op.rules.append(Rule(op.name, lhs, rhs, sel, result_kind, flags, lowering, prep))


def parse_override(op: Op, line: str, number: int, d_enums: dict[str, list[str]]) -> None:
    head, _, rest = line.partition(" lower=")
    lhs_text, _, rhs_text = head.partition(":")
    lhs, rhs = kind_of(lhs_text.strip(), number), kind_of(rhs_text.strip(), number)
    if rest not in d_enums["LoweringKind"]:
        fail(number, f"unknown lowering '{rest}'")
    for rule in op.rules:
        if rule.lhs == lhs and rule.rhs == rhs:
            rule.lowering = rest
            return
    fail(number, f"no row {lhs}:{rhs} to override")


def parse(text: str) -> Definition:
    d = Definition({}, [], [])
    op: Op | None = None
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].rstrip() if not raw.lstrip().startswith("op ") else raw.rstrip()
        if not line.strip():
            continue
        indented = raw.startswith("  ")
        words = line.split()
        if not indented:
            if words[0] == "enum":
                name, members = line[5:].split(":", 1)
                d.enums[name.strip()] = members.split()
            elif words[0] == "flags":
                d.flags = words[1:]
            elif words[0] == "op":
                match = re.match(r'^op (\w+) "([^"]+)" (binary|unary)(.*)$', line)
                if not match:
                    fail(number, "expected: op <NAME> \"<symbol>\" <binary|unary> <options>")
                op = parse_op(match, number)
                d.ops.append(op)
            else:
                fail(number, f"unknown statement '{words[0]}'")
        else:
            if op is None:
                fail(number, "a row outside of an operator")
            body = line.strip()
            if words[0] == "row":
                parse_row(op, body[3:].strip(), number, d.flags)
            elif words[0] == "special":
                parse_special(op, body[7:].strip(), number, d.flags, d.enums)
            elif words[0] == "override":
                parse_override(op, body[8:].strip(), number, d.enums)
            else:
                fail(number, f"unknown row type '{words[0]}'")
    validate(d)
    return d


def validate(d: Definition) -> None:
    for name in ("LoweringKind", "OperandPrep"):
        if name not in d.enums or d.enums[name][0] != "NONE":
            raise SystemExit(f"error: ops.def: enum {name} is missing or does not start with NONE")
    names = [op.name for op in d.ops]
    for dup in sorted({n for n in names if names.count(n) > 1}):
        raise SystemExit(f"error: ops.def: operator {dup} is defined twice")
    for op in d.ops:
        keys = [(r.lhs, r.rhs) for r in op.rules]
        for key in sorted({k for k in keys if keys.count(k) > 1}):
            raise SystemExit(f"error: ops.def: operator {op.name} has two rows for {key[0]}:{key[1]}")
        if not op.rules:
            raise SystemExit(f"error: ops.def: operator {op.name} has no rows")
        for r in op.rules:
            if r.lowering not in d.enums["LoweringKind"] or r.prep not in d.enums["OperandPrep"]:
                raise SystemExit(f"error: ops.def: operator {op.name} row {r.lhs}:{r.rhs} has the unknown lowering {r.lowering} or preparation {r.prep}")


def file_start(imports: list[str]) -> list[str]:
    return [header(GENERATOR, DEF_PATH).rstrip("\n"), COPYRIGHT, ""] + ([f'import "{i}";' for i in imports] + [""] if imports else [])


def camel(name: str) -> str:
    return "".join(part.capitalize() for part in name.split("_"))


def enum_block(name: str, members: list[str], doc: str) -> list[str]:
    out = ["/**", f" * {doc}", " */", f"public type {name} enum {{"]
    out += [f"    {m}{',' if i < len(members) - 1 else ''}" for i, m in enumerate(members)] + ["}", ""]
    return out


def emit_enums(d: Definition) -> str:
    out = file_start([])
    out += enum_block("OpKind", [op.name for op in d.ops], "An operator that the rule table covers. Prefix and postfix `++` and `--` are four operators")
    out += ["/**", " * @return Number of operator kinds", " */", "public f<unsigned int> getOpKindCount() {", f"    return {len(d.ops)}u;", "}", ""]
    out += enum_block("LoweringKind", d.enums["LoweringKind"], "The recipe that codegen switches over to emit an operator (IR:225-1027)")
    out += enum_block("OperandPrep", d.enums["OperandPrep"],
                      "How codegen prepares the operands: the conversion and the order of evaluation. The rhs is evaluated first, except for "
                      "LHS_FIRST, LHS_TO_RHS, LHS_TO_FP, LHS_TO_I64 and LHS_TO_INT, which evaluate the lhs first (IR:122, 573-610, 873)")
    out += enum_block("ResultSel", ["KIND", "LHS_TYPE", "RHS_TYPE"],
                      "What the result of a row is: a type of the default qualifiers of `resultKind`, or the whole type of an operand")
    out += enum_block("SignPolicy", ["NONE", "LHS", "BOTH"],
                      "Which operands make the result unsigned (`applyIntegerSignedness` of legacy, L:1455-1468)")
    for i, flag in enumerate(d.flags):
        out += [f"public const unsigned int OPF_{flag} = {1 << i}u;"]
    out += ["", "/**", " * The properties of an operator that its rows share", " */", "public type OpInfo struct {",
            "    public string symbol", "    public string overloadName", "    public bool isUnary", "    public bool preserveQuals", "    public SignPolicy sign", "}", "",
            "public p OpInfo.ctor(string symbol, string overloadName, bool isUnary, bool preserveQuals, SignPolicy sign) {",
            "    this.symbol = symbol;", "    this.overloadName = overloadName;", "    this.isUnary = isUnary;", "    this.preserveQuals = preserveQuals;",
            "    this.sign = sign;", "}", ""]
    out += ["/**", " * @param op Operator kind", " * @return The symbol, the name of the overload function (empty if the operator cannot be overloaded) and the result rules", " */",
            "public f<OpInfo> getOpInfo(OpKind op) {", "    switch op {"]
    for op in d.ops:
        out += [f'        case OpKind::{op.name}: {{ return OpInfo("{op.symbol}", "{op.overload}", {str(op.unary).lower()}, {str(op.preserve).lower()}, '
                f'SignPolicy::{op.sign.upper()}); }}']
    out += ["    }", '    panic(Error("Unknown operator kind"));', "}", ""]
    for name in ("OpKind", "LoweringKind", "OperandPrep"):
        members = [op.name for op in d.ops] if name == "OpKind" else d.enums[name]
        out += [f"public f<string> get{name}Name({name} value) {{", "    switch value {"]
        out += [f'        case {name}::{m}: {{ return "{m}"; }}' for m in members]
        out += ["    }", '    panic(Error("Unknown enum value"));', "}", ""]
    return "\n".join(out).rstrip("\n") + "\n"


def flag_expr(flags: list[str]) -> str:
    return " | ".join(f"OPF_{f}" for f in flags) if flags else "0u"


def rule_expr(r: Rule) -> str:
    return (f"OpRule(OpKind::{r.op}, TypeKind::{r.lhs}, TypeKind::{r.rhs}, ResultSel::{r.result_sel}, TypeKind::{r.result_kind}, {flag_expr(r.flags)}, "
            f"LoweringKind::{r.lowering}, OperandPrep::{r.prep})")


def finder_body(op: Op, first_index: int) -> list[str]:
    by_lhs: dict[str, list[tuple[str, int]]] = {}
    for i, r in enumerate(op.rules):
        by_lhs.setdefault(r.lhs, []).append((r.rhs, first_index + i))
    out = ["    switch lhs {"]
    for lhs, items in by_lhs.items():
        out += [f"        case TypeKind::{lhs}: {{", "            switch rhs {"]
        out += [f"                case TypeKind::{rhs}: {{ return {index}u; }}" for rhs, index in items]
        out += ["                default: {}", "            }", "        }"]
    out += ["        default: {}", "    }", "    return UINT_MAX_VALUE;"]
    return out


def chunks(d: Definition) -> list[list[Op]]:
    """The operators in the order of the definition, in groups of at most ROWS_PER_FILE rows (an operator is never split)"""
    groups: list[list[Op]] = [[]]
    for op in d.ops:
        if groups[-1] and sum(len(o.rules) for o in groups[-1]) + len(op.rules) > ROWS_PER_FILE:
            groups.append([])
        groups[-1].append(op)
    return groups


def emit_rows(d: Definition, number: int) -> str:
    group = chunks(d)[number - 1]
    first = sum(len(o.rules) for o in d.ops[:d.ops.index(group[0])])
    out = file_start(["std/data/vector", "std/type/types", "@/sema/ops/ops-enums", "@/sema/ops/ops-rule", "@/sema/types/type-kind"])
    for op in group:
        out += ["/**", f" * Append the rows of the operator {op.name} ({len(op.rules)}), in the order of `ops.def`. The order is the id of a row, so the table",
                " * constructor has to call the functions in the order of the operators", " *", " * @param rules The rows of the table so far", " */",
                f"// legacy: {op.legacy}", f"public p add{camel(op.name)}Rules(Vector<OpRule>& rules) {{"]
        out += [f"    rules.pushBack({rule_expr(r)});" for r in op.rules] + ["}", ""]
        out += ["/**", f" * @param lhs Kind of the lhs operand of {op.name}", " * @param rhs Kind of the rhs operand, INVALID for a unary operator",
                " * @return The index of the row in the whole table (the `OpRuleId`, not an index among the rows of this operator), or UINT_MAX_VALUE if there is none",
                " */", f"// legacy: {op.legacy}",
                f"public f<unsigned int> find{camel(op.name)}Rule(TypeKind lhs, TypeKind rhs) {{"] + finder_body(op, first) + ["}", ""]
        first += len(op.rules)
    return "\n".join(out).rstrip("\n") + "\n"


def emit_rule_struct() -> str:
    out = file_start(["@/sema/ops/ops-enums", "@/sema/types/type-kind"])
    out += ["/**", " * A row of the rule table: the result and the lowering of an operator for two operand kinds. `resultKind` is the kind of a fresh result",
            " * type (`ResultSel::KIND`) and INVALID for the others. For a unary operator `rhs` is INVALID", " */", "public type OpRule struct {",
            "    public OpKind op", "    public TypeKind lhs", "    public TypeKind rhs", "    public ResultSel resultSel", "    public TypeKind resultKind",
            "    public unsigned int flags", "    public LoweringKind lowering", "    public OperandPrep prep", "}", "",
            "public p OpRule.ctor(OpKind op, TypeKind lhs, TypeKind rhs, ResultSel resultSel, TypeKind resultKind, unsigned int flags, LoweringKind lowering,",
            "    OperandPrep prep) {", "    this.op = op;", "    this.lhs = lhs;", "    this.rhs = rhs;", "    this.resultSel = resultSel;",
            "    this.resultKind = resultKind;", "    this.flags = flags;", "    this.lowering = lowering;", "    this.prep = prep;", "}", "",
            "public f<bool> OpRule.hasFlag(unsigned int flag) {", "    return (this.flags & flag) != 0u;", "}", ""]
    return "\n".join(out).rstrip("\n") + "\n"


def emit_rules(d: Definition) -> str:
    out = file_start(["std/data/vector", "std/type/types", "@/sema/model/body-ids", "@/sema/ops/ops-enums", "@/sema/ops/ops-rule", "@/sema/types/type-kind"]
                     + [f"@/sema/ops/ops-rows-{n}" for n in range(1, len(chunks(d)) + 1)])
    out += ["/**", " * The rule table: every row of `ops.def` in its order, so the index of a row is its `OpRuleId`. Build it once per compilation", " */",
            "public type OpRuleTable struct {", "    Vector<OpRule> rules", "}", "", "public p OpRuleTable.ctor() {", f"    this.rules.reserve({len(d.rules())}ul);"]
    out += [f"    add{camel(op.name)}Rules(this.rules);" for op in d.ops] + ["}", ""]
    out += ["public const f<unsigned long> OpRuleTable.getCount() {", "    return this.rules.getSize();", "}", "",
            "public const f<OpRule&> OpRuleTable.get(OpRuleId id) {", "    assert id.index < this.rules.getSize();", "    return this.rules.get(id.index);", "}", "",
            "/**", " * @param op Operator", " * @param lhs Kind of the lhs operand, after the removal of reference wrappers", " * @param rhs Kind of the rhs operand, INVALID for a unary operator",
            " * @return The id of the row for the operator and the kinds, or `noOpRuleId()`. The flags of the row (RHS_UNSIGNED, POINTS_TO_CHAR) are not checked",
            " */", "public const f<OpRuleId> OpRuleTable.find(OpKind op, TypeKind lhs, TypeKind rhs) {", "    unsigned int index = UINT_MAX_VALUE;", "    switch op {"]
    out += [f"        case OpKind::{op.name}: {{ index = find{camel(op.name)}Rule(lhs, rhs); }}" for op in d.ops]
    out += ["    }", "    if index == UINT_MAX_VALUE {", "        return noOpRuleId();", "    }", "    return Id<OpRuleTag>(index);", "}"]
    return "\n".join(out) + "\n"


def emit_rules_test(d: Definition) -> str:
    total = len(d.rules())
    out = file_start(["@/base/id", "@/sema/model/body-ids", "@/sema/ops/ops-enums", "@/sema/ops/ops-rules", "@/sema/types/type-kind"])
    out += ["f<unsigned long> countRulesOf(const OpRuleTable& table, OpKind op) {", "    result = 0ul;",
            "    for unsigned int i = 0u; i < cast<unsigned int>(table.getCount()); i++ {",
            "        if table.get(Id<OpRuleTag>(i)).op == op {", "            result++;", "        }", "    }", "}", "",
            "#[test]", "f<bool> testEveryRuleIsFoundByItsKey() {", "    OpRuleTable table;", f"    assert table.getCount() == {total}ul;",
            "    for unsigned int i = 0u; i < cast<unsigned int>(table.getCount()); i++ {", "        const OpRuleId id = Id<OpRuleTag>(i);",
            "        const OpRule& rule = table.get(id);", "        assert table.find(rule.op, rule.lhs, rule.rhs) == id;", "    }",
            "    assert table.find(OpKind::PLUS, TypeKind::STRING, TypeKind::STRING) == noOpRuleId();", "    return true;", "}", "",
            "#[test]", "f<bool> testRowCountsOfTheOperators() {", "    OpRuleTable table;", f"    assert getOpKindCount() == {len(d.ops)}u;"]
    out += [f"    assert countRulesOf(table, OpKind::{op.name}) == {len(op.rules)}ul;" for op in d.ops] + ["    return true;", "}"]
    return "\n".join(out) + "\n"


def generate(root: Path) -> dict[str, str]:
    d = parse((root / DEF_PATH).read_text(encoding="utf-8"))
    files = {OUT_DIR + "ops-enums.spice": emit_enums(d), OUT_DIR + "ops-rule.spice": emit_rule_struct(), OUT_DIR + "ops-rules.spice": emit_rules(d), OUT_DIR + "ops-rules-test.spice": emit_rules_test(d)}
    for number in range(1, len(chunks(d)) + 1):
        files[OUT_DIR + f"ops-rows-{number}.spice"] = emit_rows(d, number)
    return files

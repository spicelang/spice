"""Generator of the builtin functions (media/specs/compiler-reimplementation.md, sections 5.10 and 6.6).

Reads src-next/sema/check/builtins.def (the format is described in its header) and writes src-next/sema/check/builtin-data.spice: the number of builtins,
`BuiltinInfo`, the name of each builtin and its counts of template types and arguments. The members of the definition have to be the ones of `enum
BuiltinKind` in src-next/sema/sir/sir.def, in the same order, because the SIR stores that enum. The Spice text comes from
tools/gen/templates/builtin-data.spice.j2.
"""
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from templating import render  # noqa: E402

NAME = "builtins"
DEF_PATH = "src-next/sema/check/builtins.def"
SIR_DEF_PATH = "src-next/sema/sir/sir.def"
OUT_PATH = "src-next/sema/check/builtin-data.spice"
GENERATOR = "tools/gen/gen_builtins.py"
FLAGS = ("either", "terminator")
UNLIMITED = "unlimited"


@dataclass
class Builtin:
    kind: str
    name: str
    min_template_types: int
    max_template_types: Optional[int]  # None: no limit
    min_args: int
    max_args: Optional[int]
    either: bool
    terminator: bool


def fail(where: str, message: str) -> None:
    raise SystemExit(f"error: {where}: {message}")


def parse_count(word: str, where: str) -> Optional[int]:
    if word == UNLIMITED:
        return None
    if not word.isdigit():
        fail(where, f"'{word}' is no count: expected a number or '{UNLIMITED}'")
    return int(word)


def parse(text: str) -> list[Builtin]:
    """Returns the builtins in file order. Raises SystemExit on a malformed definition."""
    builtins: list[Builtin] = []
    for number, raw in enumerate(text.split("\n"), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        where = f"{DEF_PATH}:{number}"
        words = line.split()
        if len(words) < 6:
            fail(where, "expected '<KIND> <name> <minTemplateTypes> <maxTemplateTypes> <minArgs> <maxArgs> [flags]'")
        kind, name = words[0], words[1]
        if not re.fullmatch(r"[A-Z][A-Z0-9_]*", kind):
            fail(where, f"kind '{kind}' is not UPPER_SNAKE_CASE")
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            fail(where, f"name '{name}' is no identifier")
        if any(b.kind == kind for b in builtins):
            fail(where, f"kind '{kind}' is defined twice")
        if any(b.name == name for b in builtins):
            fail(where, f"name '{name}' is defined twice")
        counts = [parse_count(w, where) for w in words[2:6]]
        for label, low, high in (("template types", counts[0], counts[1]), ("arguments", counts[2], counts[3])):
            if low is None:
                fail(where, f"the minimum of the {label} cannot be '{UNLIMITED}'")
            if high is not None and high < low:
                fail(where, f"the maximum of the {label} is less than its minimum")
        flags = words[6:]
        for flag in flags:
            if flag not in FLAGS:
                fail(where, f"unknown flag '{flag}', expected one of {', '.join(FLAGS)}")
        if len(set(flags)) != len(flags):
            fail(where, "a flag is repeated")
        builtins.append(Builtin(kind, name, counts[0], counts[1], counts[2], counts[3], "either" in flags, "terminator" in flags))
    if not builtins:
        fail(DEF_PATH, "no builtins")
    return builtins


def parse_sir_enum(text: str) -> list[str]:
    """The members of `enum BuiltinKind` of sir.def."""
    for raw in text.split("\n"):
        words = raw.split()
        if len(words) >= 2 and words[0] == "enum" and words[1] == "BuiltinKind:":
            return words[2:]
    fail(SIR_DEF_PATH, "has no 'enum BuiltinKind'")
    return []


def check_against_sir(builtins: list[Builtin], members: list[str]) -> None:
    """The enum of the SIR and the definition are two lists of the same kinds: they must not drift apart."""
    kinds = [b.kind for b in builtins]
    if kinds == members:
        return
    missing = [k for k in kinds if k not in members]
    extra = [m for m in members if m not in kinds]
    if missing or extra:
        fail(DEF_PATH, f"the kinds differ from 'enum BuiltinKind' of {SIR_DEF_PATH}: only here {missing or '-'}, only there {extra or '-'}")
    fail(DEF_PATH, f"the kinds are in another order than 'enum BuiltinKind' of {SIR_DEF_PATH}")


def flag_args(b: Builtin) -> str:
    """The trailing arguments of the constructor of `BuiltinInfo` that set the flags: none, the first, or both"""
    if b.terminator:
        return f", {'true' if b.either else 'false'}, true"
    return ", true" if b.either else ""


def generate(root: Path) -> dict[str, str]:
    builtins = parse((root / DEF_PATH).read_text(encoding="utf-8"))
    check_against_sir(builtins, parse_sir_enum((root / SIR_DEF_PATH).read_text(encoding="utf-8")))
    context = [
        {
            "kind": b.kind,
            "name": b.name,
            "min_template_types": b.min_template_types,
            "max_template_types": "UINT_MAX_VALUE" if b.max_template_types is None else f"{b.max_template_types}u",
            "min_args": b.min_args,
            "max_args": "UINT_MAX_VALUE" if b.max_args is None else f"{b.max_args}u",
            "flag_args": flag_args(b),
        }
        for b in builtins
    ]
    return {OUT_PATH: render("builtin-data.spice.j2", GENERATOR, DEF_PATH, builtins=context)}

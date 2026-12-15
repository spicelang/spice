"""Generator of the diagnostic catalog (media/specs/compiler-reimplementation.md, section 5.3 and 6.6).

Reads src/diag/diagnostics.def and writes src/diag/codes.spice: one enum per family, the prefix of every code,
and a unit test per family that visits every code, with the number of codes in a helper of the tests (codes-test-util.spice).
The Spice text comes from tools/gen/templates/diagnostics-codes*.spice.j2.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from templating import render  # noqa: E402

NAME = "diagnostics"
DEF_PATH = "src/diag/diagnostics.def"
OUT_PATH = "src/diag/codes.spice"
TEST_OUT_PATH = "src/diag/codes-test.spice"
TEST_UTIL_OUT_PATH = "src/diag/codes-test-util.spice"
GENERATOR = "tools/gen/gen_diagnostics.py"


def parse(text: str) -> list[tuple[str, str, list[tuple[str, str]]]]:
    """Returns [(family, enum name, [(member, prefix)])] in file order. Raises SystemExit on a malformed definition."""
    families: list[tuple[str, str, list[tuple[str, str]]]] = []
    for number, raw in enumerate(text.split("\n"), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        where = f"{DEF_PATH}:{number}"
        if line.startswith("["):
            if not line.endswith("]") or not line[1:-1].isidentifier():
                raise SystemExit(f"error: {where}: malformed family '{line}'")
            if any(f[0] == line[1:-1] for f in families):
                raise SystemExit(f"error: {where}: family '{line[1:-1]}' is defined twice")
            families.append((line[1:-1], "", []))
            continue
        if not families:
            raise SystemExit(f"error: {where}: entry before the first family")
        key, sep, value = line.partition(" = ")
        if not sep or not value:
            raise SystemExit(f"error: {where}: expected '<key> = <value>'")
        family, enum, members = families[-1]
        if key == "enum":
            if not value.isidentifier() or enum:
                raise SystemExit(f"error: {where}: invalid or repeated enum name")
            families[-1] = (family, value, members)
            continue
        if not enum:
            raise SystemExit(f"error: {where}: member before 'enum = ...'")
        if not key.replace("_", "").isalnum() or key != key.upper():
            raise SystemExit(f"error: {where}: member '{key}' is not UPPER_SNAKE_CASE")
        if any(m == key for m, _ in members):
            raise SystemExit(f"error: {where}: member '{key}' is defined twice")
        if '"' in value or "\\" in value:
            raise SystemExit(f"error: {where}: a prefix must not contain quotes or backslashes")
        members.append((key, value))
    for family, enum, members in families:
        if not enum or not members:
            raise SystemExit(f"error: {DEF_PATH}: family '{family}' has no enum name or no members")
    return families


def generate(root: Path) -> dict[str, str]:
    families = parse((root / DEF_PATH).read_text(encoding="utf-8"))
    context = [
        {"family": family, "enum": enum, "members": [{"name": name, "prefix": prefix} for name, prefix in members]}
        for family, enum, members in families
    ]
    return {
        OUT_PATH: render("diagnostics-codes.spice.j2", GENERATOR, DEF_PATH, families=context),
        TEST_OUT_PATH: render("diagnostics-codes-test.spice.j2", GENERATOR, DEF_PATH, imports=['"@/diag/codes"', '"@/diag/codes-test-util"'], families=context),
        TEST_UTIL_OUT_PATH: render("diagnostics-codes-test-util.spice.j2", GENERATOR, DEF_PATH, imports=['"@/diag/codes"', '"@/diag/diagnostic"'],
                                   families=context),
    }

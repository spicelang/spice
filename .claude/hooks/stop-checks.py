#!/usr/bin/env python3
# Stop hook. When the working tree changes the compiler sources (src/) or the code generators (tools/gen/), it runs the fast
# checks of media/specs/compiler-reimplementation.md before Claude ends a turn:
# - 'tools/gen/generate.py --check': the generated AST, SIR, diagnostics and operator files are up to date.
# - 'tools/check_layering.py src': no layering violations.
# Each check runs only once its script exists. If a check fails, the hook keeps Claude working with the failure as the
# reason. It never blocks twice in a row (stop_hook_active), so a check that cannot be fixed does not loop.
import json
import os
import subprocess
import sys

CHECKED_PATHS = ("src/", "tools/gen/", "tools/check_layering.py")


def run(args, cwd):
    try:
        out = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=120)
        return out.returncode, (out.stdout + out.stderr).strip()
    except Exception as e:
        return 1, str(e)


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    if data.get("stop_hook_active"):
        return 0
    root = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    code, status = run(["git", "status", "--porcelain"], root)
    if code != 0 or not any(line[3:].startswith(CHECKED_PATHS) for line in status.splitlines()):
        return 0

    checks = [
        (os.path.join("tools", "gen", "generate.py"), ["--check"], "Generated files are out of date"),
        (os.path.join("tools", "check_layering.py"), ["src"], "Layering violations in src/"),
    ]
    failures = []
    for script, args, title in checks:
        if os.path.isfile(os.path.join(root, script)):
            code, output = run([sys.executable, script, *args], root)
            if code != 0:
                failures.append(f"{title} ('python {script} {' '.join(args)}'):\n{output}")

    if failures:
        print(json.dumps({"decision": "block", "reason": "Fix before finishing:\n\n" + "\n\n".join(failures)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())

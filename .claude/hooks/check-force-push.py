#!/usr/bin/env python3
# PreToolUse hook for the Bash tool. Blocks force pushes ('--force', '-f', combined short flags with 'f', '+<refspec>'), which
# would overwrite remote history. '--force-with-lease' stays allowed.
# Blocks the call with exit code 2 and tells Claude why. Best-effort: commands it cannot parse are let through.
import json
import re
import shlex
import sys


def split_command(command):
    """Split a shell command into the token lists of its segments. Shell comments are dropped, like the shell does"""
    for segment in re.split(r"&&|\|\||[;|\n]", command):
        try:
            yield shlex.split(segment, comments=True)
        except ValueError:
            continue


def check_force_push(command):
    """Return the reason, why the given command is a force push, or None"""
    for tokens in split_command(command):
        if len(tokens) < 2 or tokens[0] != "git" or "push" not in tokens[1:]:
            continue
        args = tokens[tokens.index("push") + 1:]
        forced = any(arg == "--force" or arg.startswith("+") or (re.match(r"^-[a-zA-Z]+$", arg) and "f" in arg)
                     for arg in args)
        if forced:
            return ("Force pushes overwrite remote history and are not allowed. Push normally, or use "
                    "'--force-with-lease' on your own branch, if a rewrite is really needed.")
    return None


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    if data.get("tool_name", "") != "Bash":
        return 0
    reason = check_force_push((data.get("tool_input", {}) or {}).get("command", ""))
    if reason is None:
        return 0
    print(f"Blocked: {reason}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())

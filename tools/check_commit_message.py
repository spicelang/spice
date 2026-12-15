#!/usr/bin/env python3
"""Checks the headline of a commit message or pull request title against the Spice headline format:

    [topic] Description
    [topic][nfc] Description

Examples:
    [compiler][nfc] Simplify function xy
    [std] Introduce new container type Abc
    [docs] Add how-to OOM page

Usage:
    check_commit_message.py <commit-message-file>   (git commit-msg hook: .githooks/commit-msg)
    check_commit_message.py --title "<title>"       (pull request title, see .github/workflows/pr-title.yml)

Exits with 0 if the headline is valid, otherwise with 1 and an explanation on stderr.
"""
import argparse
import re
import sys

MAX_HEADLINE_LENGTH = 72
NFC_TAG = "nfc"  # Non-functional change: no observable change of behavior

TAG_PATTERN = re.compile(r"\[([^\[\]]*)\]")
TOPIC_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
# Headlines that git or GitHub generate. They are not written by hand, so they are not checked
GENERATED_PATTERN = re.compile(
    r"^(Merge (branch|remote-tracking branch|tag|pull request|commit) |Revert \"|(fixup|squash|amend)! )"
)

FORMAT_HELP = f"""\
Expected format: [topic] Description   or   [topic][nfc] Description
  - one or more topic tags in square brackets, all lower case, e.g. [compiler], [std], [docs], [test], [ci]
  - the optional last tag [{NFC_TAG}] marks a non-functional change
  - then a space and a description that starts with a capital letter, written in imperative mood,
    without a trailing period; the whole headline has at most {MAX_HEADLINE_LENGTH} characters
Examples:
  [compiler][nfc] Simplify function xy
  [std] Introduce new container type Abc
  [docs] Add how-to OOM page"""


def check_headline(headline: str) -> list[str]:
    """Returns the violations of the headline format, an empty list if the headline is valid."""
    if GENERATED_PATTERN.match(headline):
        return []

    # Collect the tags in front of the description
    tags = []
    pos = 0
    while match := TAG_PATTERN.match(headline, pos):
        tags.append(match.group(1))
        pos = match.end()
    description = headline[pos:]

    errors = []
    if not tags:
        errors.append("The headline must start with a topic tag in square brackets, e.g. '[compiler]'.")
    for tag in tags:
        if not TOPIC_PATTERN.match(tag):
            hint = " (tags must be lower case)" if tag != tag.lower() else ""
            errors.append(f"Invalid tag '[{tag}]'{hint}. Tags consist of lower case letters, digits and single '-'.")
    if len(set(tags)) != len(tags):
        errors.append("A tag is used more than once.")
    if NFC_TAG in tags:
        if tags[-1] != NFC_TAG:
            errors.append(f"The [{NFC_TAG}] tag must be the last tag, e.g. '[compiler][{NFC_TAG}] ...'.")
        if len(tags) == 1:
            errors.append(f"[{NFC_TAG}] cannot be the only tag. Add a topic in front of it, e.g. '[compiler][{NFC_TAG}]'.")

    if tags:
        if not description:
            errors.append("The description after the tags is missing.")
        else:
            if not description.startswith(" ") or description.startswith("  "):
                errors.append("Separate the tags and the description with exactly one space, e.g. '[std] Add ...'.")
            description = description.strip()
            if description.startswith("["):
                errors.append("Write the tags directly after each other without spaces, e.g. '[compiler][nfc]'.")
            if description[0].islower():
                errors.append("The description must start with a capital letter.")
            if description.endswith("."):
                errors.append("The description must not end with a period.")
    if len(headline) > MAX_HEADLINE_LENGTH:
        errors.append(f"The headline has {len(headline)} characters, at most {MAX_HEADLINE_LENGTH} are allowed.")
    return errors


def headline_of(message: str) -> str | None:
    """Returns the first line of a commit message, that is neither blank nor a comment line (git strips those)."""
    for line in message.splitlines():
        if line.strip() and not line.startswith("#"):
            return line.rstrip()
    return None


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("message_file", nargs="?", help="file with the commit message, as passed to the commit-msg hook")
    group.add_argument("--title", help="check this headline, e.g. the title of a pull request")
    args = parser.parse_args(argv)

    if args.title is not None:
        headline = args.title.strip()
    else:
        with open(args.message_file, encoding="utf-8", errors="replace") as file:
            headline = headline_of(file.read())
        if headline is None:
            return 0  # An empty message is rejected by git itself

    errors = check_headline(headline)
    if not errors:
        return 0
    print(f"Invalid headline: {headline}", file=sys.stderr)
    for error in errors:
        print(f"  - {error}", file=sys.stderr)
    print(FORMAT_HELP, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

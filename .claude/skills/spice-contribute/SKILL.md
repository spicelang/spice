---
name: spice-contribute
description: Guidelines for contributing changes to the Spice GitHub repository — branch naming conventions, commit message format, PR workflow, no-push-to-main rule, and quality gates. Use when preparing a branch for review, writing a commit, opening a PR, or checking that a contribution is ready to merge.
---

# Contribute to Spice

This skill covers the full contribution workflow: naming branches, writing
commits, opening a PR, and satisfying the quality gates before merge.

## Branch naming

All work happens on a dedicated branch, never directly on `main`.

| Prefix | Use for |
|--------|---------|
| `feature/<slug>` | New language features, compiler capabilities, or stdlib additions |
| `fix/<slug>` (or `bug/<slug>`) | Bug fixes in the compiler, runtime, or stdlib |
| `chore/<slug>` | Build system, dependency updates, stage0 bumps, compiler-internal refactors, repo maintenance |
| `ci/<slug>` | GitHub Actions workflows, CI scripts, test infrastructure |
| `std/<slug>` | Standard library changes that aren't strictly a new feature or fix |
| `test/<slug>` | New or updated test cases, test utilities, reference files |
| `docs/<slug>` | Documentation-only changes under `docs/` |
| `security/<slug>` | Security-sensitive fixes (prefer non-public disclosure first — see `CONTRIBUTING.md`) |

Rules:
- Use lowercase `kebab-case` slugs (`fix/lambda-capture-crash`, not `Fix/LambdaCaptureCrash`).
- Keep slugs short but descriptive; the squash-commit headline is taken from the PR title (see below for its format).
- Tie the slug to the issue number when one exists: `fix/1234-lambda-capture-crash`.

```sh
git checkout main
git pull origin main
git checkout -b feature/my-new-thing
```

## Commit message format

The headline has the format `[Topic] Description` or `[Topic][NFC] Description`:

```
[Topic] Short descriptive headline

[optional body — explain WHY, not what]

[optional footer — Fixes #<issue>, Closes #<issue>, Co-authored-by: …]
```

- `topic`: one or more tags in square brackets, e.g. `[Compiler]`, `[Std]`, `[Docs]`, `[Test]`, `[CI]`. Any case passes the
  check, but prefer acronyms in upper case (`CI`) and all other topics capitalized (`Compiler`).
- `[NFC]`: optional, always the last tag. Marks a non-functional change (no observable change of behavior).

### Examples

```
[Compiler][NFC] Simplify function xy
[Std] Introduce new container type Abc
[Docs] Add how-to OOM page
[Compiler] Add support for lambda owning captures
[CI] Add valgrind leak-check step to PR workflow
```

Rules:
- Headline ≤ 72 characters in total (tags included), imperative mood ("Add", "Fix", not "Added", "Fixes").
- The description starts with a capital letter and has no trailing period.
- Exactly one space between the last tag and the description, no spaces between the tags.
- Blank line between headline and body.
- Reference issues in the footer with `Fixes #N` (auto-closes) or `Refs #N`.
- Enforced by the `.githooks/commit-msg` git hook (`git config core.hooksPath .githooks`; `tools/check_commit_message.py`).
  Never bypass it with `--no-verify`. Generated headlines (`Merge ...`, `Revert "..."`, `fixup! ...`) are not checked.

## No-push-to-main rule

`main` is a **protected branch**. Direct pushes are rejected. All changes must
arrive via a pull request that passes CI.

```sh
# Never do this:
git push origin main

# Always do this instead:
git push -u origin feature/my-new-thing
# … then open a PR via GitHub
```

If you accidentally commit to `main` locally, move the work to a branch before
pushing:

```sh
git checkout -b feature/my-new-thing   # create branch at current HEAD
git checkout main
git reset --hard origin/main           # restore main to remote state
git checkout feature/my-new-thing      # continue on the branch
```

## Stay compatible with the stage0 compiler

The compiler in `src/` is written in Spice and built by the released stage0 compiler, pinned in `.github/stage0-version`.
So `src/` may only use language features and std APIs, that the pinned stage0 compiler supports. CI builds the compiler
with the stage0 compiler and bootstraps it to a fixed point (`python bootstrap.py`), so a violation shows up there.

To use a new language feature in `src/`, land the feature first, release it, then bump `.github/stage0-version` in a
separate PR, before using the feature in the compiler sources. The same PR pins the checksums of the new release with
`python fetch-stage0.py --pin-checksums` (`.github/stage0-checksums`): without them, `fetch-stage0.py` refuses to download
the stage0 compiler. If a change has to wait for that, say so under
"Follow-up / known limitations" in the PR description.

## Pre-PR quality gate

Run these checks before opening (or requesting review on) a PR:

```sh
# 1. Build the compiler, if you changed it
python build.py

# 2. Run the tests (narrow the scope with --filter while iterating, run all before the PR)
python test/run-tests.py --compiler build/spice

# 3. If you touched reference files, regenerate and review them
python test/run-tests.py --compiler build/spice --filter='<Suite>.*<Case>*' --update-refs
git diff test/test-files   # review generated output before committing

# 4. If you changed the compiler, check that it still bootstraps to a fixed point
python bootstrap.py
```

If the environment cannot run the full suite (e.g. LLVM not installed), say so
explicitly in the PR description. Do not silently skip checks.

## Opening the pull request

Target branch: **`main`**.

The PR title has the same format as a commit headline (`[Topic] Description` or `[Topic][NFC] Description`). The `PR title` CI check enforces it.

PR description template:

```markdown
## What changed
<!-- 1-3 bullets describing the change -->

## Why
<!-- Motivation, linked issue, or design rationale -->

## How it was validated
<!-- Exact commands run + outcome, e.g.: -->
- `python test/run-tests.py --compiler build/spice --filter='IRGeneratorTests.*'` — all pass
- Manually ran `spice run scratch.spice` — output correct

## Follow-up / known limitations
<!-- Anything deferred, or limitations the reviewer should know -->

Fixes #<issue>
```

Additional rules:
- Keep PRs focused — one logical change per PR.
- Include updated reference files (`test/test-files/`) in the same PR as the
  code change that requires them; do not batch unrelated ref updates.
- Update `docs/docs/` if the PR changes user-visible CLI flags, language
  semantics, or error messages.
- Do not force-push a branch that already has a PR open (use a new commit
  instead) unless a reviewer explicitly asks for a rebase.

## Merge strategy

All PRs are merged by a maintainer using **squash and merge** — every PR lands
as a single commit on `main`. Merge commits are never used. Write clean
incremental commits on your branch so the reviewer can follow the progression;
they will be squashed at merge time.

## Checklist (use in PR description or locally before pushing)

- [ ] Branch named with the correct prefix and a descriptive slug
- [ ] All commits and the PR title have a headline of the format `[Topic] Description` / `[Topic][NFC] Description`
- [ ] Build passes (`python build.py`)
- [ ] Relevant tests pass (full suite or focused filter)
- [ ] `src/` only uses features the pinned stage0 compiler supports
- [ ] Reference files updated and reviewed (`--update-refs` + `git diff`)
- [ ] Docs updated if behavior/CLI/error messages changed
- [ ] Issue linked in footer (`Fixes #N` or `Refs #N`)
- [ ] PR targets `main`, not another feature branch

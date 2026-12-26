---
title: LSP command
---

With the `lsp` command you can start the Spice language server, which gives editors with support for the
[Language Server Protocol](https://microsoft.github.io/language-server-protocol/) diagnostics, navigation, highlighting, references, renaming, completion and formatting for Spice.

## Usage
You can use the lsp command like that:

```sh
spice lsp
```

The editor starts the server and talks to it via stdin and stdout, so there is usually no need to run it by hand. Configure
your editor to start `spice lsp` for files with the extension `.spice`. The server finds the standard library like the
compiler does, e.g. via the `SPICE_STD_DIR` environment variable.

## Features

- **Diagnostics:** The errors and warnings of the compiler, when a file is opened or saved, and shortly after you stop typing.
  Unsaved changes of all open files are included. Lint findings are not.
- **Formatting:** Formats a document like the [format command](format.md), including unsaved changes. A document with a
  syntax error is left as it is.
- **Outline:** The declarations of a file, including unsaved changes.
- **Go to definition and hover:** Where a name is declared, and the declaration with its doc comment. Both know the
  program as it was last checked, which is shortly after a change.
- **Highlights:** The declaration and the uses of the name at the cursor in the same file, from the last check, like go to
  definition.
- **References:** All uses of a name in the source files of the workspace, also of programs that are not open. Hidden
  folders and installed packages are left out. The server checks the programs for each request, so a name that many files
  use in a large project takes some seconds.
- **Rename:** Renames a name everywhere in the workspace. The server checks the renamed programs before it answers, and
  refuses, if that would add an error or change what a name refers to. It also refuses, if the program has errors, for
  declarations of the standard library and of packages, for interface signatures, for methods that may implement one, and
  for names in generic code that stand for different declarations in different instances.
- **Completion:** The names that are visible at the cursor, also behind `::`. Behind a `.`, the fields and methods of the
  value, of which an imported type only offers the public ones. The server checks the current text for this, so it also
  works with unsaved changes, but takes as long as a check of the program.

The server is at an early stage. It has no lint quick fixes yet. Names in a
generic function or struct that is never used cannot be navigated or found, and members behind a `.` in it are not offered. A rename does not change
the names in such a body, or in code of other targets.

## Which program is checked
If the project of a file has a `spice.toml`, the server checks the program of its `entry`. A file that the entry does not
import, or that has no project, is checked on its own. A missing `main` function is only reported for an entry named
`main.spice`.

## Options
| Option    | Long      | Description                                                 |
|-----------|-----------|-------------------------------------------------------------|
| -         | `--stdio` | Communicate via stdin and stdout, which is the only channel |

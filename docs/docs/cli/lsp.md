---
title: LSP command
---

With the `lsp` command you can start the Spice language server, which gives editors with support for the
[Language Server Protocol](https://microsoft.github.io/language-server-protocol/) diagnostics and formatting for Spice.

## Usage
You can use the lsp command like that:

```sh
spice lsp
```

The editor starts the server and talks to it via stdin and stdout, so there is usually no need to run it by hand. Configure
your editor to start `spice lsp` for files with the extension `.spice`. The server finds the standard library like the
compiler does, e.g. via the `SPICE_STD_DIR` environment variable.

## Features

- **Diagnostics:** The errors and warnings of the compiler, when a file is opened or saved. Unsaved changes of other open
  files are included. Lint findings are not.
- **Formatting:** Formats a document like the [format command](format.md), including unsaved changes. A document with a
  syntax error is left as it is.

The server is at an early stage. It does not check while you type. Like the compiler, it reports all syntax errors of a
file, but no other errors of a file with a syntax error.

## Which program is checked
If the project of a file has a `spice.toml`, the server checks the program of its `entry`. A file that the entry does not
import, or that has no project, is checked on its own. A missing `main` function is only reported for an entry named
`main.spice`.

## Options
| Option    | Long      | Description                                                 |
|-----------|-----------|-------------------------------------------------------------|
| -         | `--stdio` | Communicate via stdin and stdout, which is the only channel |

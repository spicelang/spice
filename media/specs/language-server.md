# Technical Specification for the Spice Language Server

The language server gives editors diagnostics, formatting, navigation and completion for Spice. It implements the
[Language Server Protocol](https://microsoft.github.io/language-server-protocol/) (LSP) 3.17 and is part of the compiler:
`spice lsp` starts it. It is written in Spice and reuses the front end and the middle end of the compiler, so editor and
compiler always agree on what is an error.

## Goals

- Report the same diagnostics as `spice build`, also for unsaved changes.
- Format documents like `spice format`.
- Go to definition, hover, document outline, completion, references and rename.
- Work with any LSP client. Editor extensions only start the server.

## Non-goals

- A second parser or type checker.
- Incremental analysis. See [Performance](#performance).
- Debugging, build tasks and package management.
- Lint quick fixes, semantic highlighting, inlay hints and signature help. They can follow once the phases below are done.

## Architecture

```
editor <-- JSON-RPC over stdio --> protocol --> server --> analysis --> loader, sema (no codegen)
                                                  |            |
                                             documents     snapshot (diagnostics, symbol index)
```

| Component | Content                                                                                             |
|-----------|-----------------------------------------------------------------------------------------------------|
| Protocol  | `Content-Length` framing, JSON-RPC messages (`std/text/json`), LSP types                             |
| Documents | Text and version of the open documents, overlay file system                                          |
| Analysis  | Runs the module loader and the middle end for one project and returns a snapshot                     |
| Server    | Lifecycle, dispatch, request handlers on the latest snapshot                                         |

The code lives in `src/driver/lsp/`. The analysis needs the pipeline (`PipelineHooks`), which belongs to the driver
layer, and lower layers must not import the driver (`tools/check_layering.py`).

The server is single-threaded. It processes messages in order and analyzes, when no message is pending.

Only protocol messages may be written to stdout. The engine never prints, but the pipeline has to be checked for direct
output (progress bar, dumps, `printf`). Logging goes to stderr.

## Analysis

### Project and root file

The compiler loads a main file and everything it imports, and `@/` imports are relative to the directory of that main
file. So the server has to find the right root for a document:

1. Find the `spice.toml` of the document and use its `entry`, if the document is reachable from it.
2. Otherwise, analyze the document as its own root.

Files that are not reachable from the entry, such as `*-test.spice` files, fall back to rule 2, where `@/` imports still
resolve against the manifest entry directory.

A `main` function is only required, if the root is the manifest entry and named `main.spice`, because library packages
have an entry without `main`. All other roots are checked like a library, so their public functions are not reported as
unused. Std files are not analyzed.

### Overlay file system

The module loader reads all sources through `IFileSystem`. An `OverlayFileSystem` answers `exists`, `canonical` and
`readFile` from the open documents and forwards everything else to the real file system.

### Snapshots

Each analysis uses a fresh `CompileContext` and runs from scratch. It stops after the middle end. The result is an
immutable snapshot with:

- the version of every document that went into it
- the diagnostics that a build would print: the errors, or the warnings if there is no error
- the symbol index (phase 3)

Requests are answered from the latest snapshot. If an analysis fails early (e.g. an import cannot be resolved), the
server publishes its diagnostics and keeps the previous symbol index for navigation.

A snapshot holds only its own data, so the compile context can be destructed after the analysis.

### Scheduling

A document is analyzed, when it is opened or saved. A change is analyzed after 200 ms without another one. The server
waits for the next message with a timeout on stdin, so it handles pending messages first and needs no second thread. All
documents that changed until then are analyzed together, and so are the other programs that load one of them. A running
analysis is not canceled. Changes that arrive meanwhile are applied afterwards and trigger one new analysis.

Requests are answered from the latest snapshot, also while a change is waiting.

## Diagnostics

The server publishes `textDocument/publishDiagnostics` for every file with diagnostics and an empty list for files, whose
diagnostics disappeared. Lint findings are not published yet. Std and package files get no warnings and lint findings, as in the compiler.

A diagnostic has one `Span`, which maps to the LSP range. Diagnostics without a file (CLI, manifest, missing source file)
are sent as `window/showMessage`.

### Positions

`Span` uses byte offsets. LSP positions are zero-based and count UTF-16 code units by default. The server offers `utf-8`
(`general.positionEncodings`) and supports `utf-16` as required by the protocol. The conversion is separate from
`SourceManager.getLineAndColumn`, which is one-based and counts code points.

## Error recovery

This is the largest part of the work. Today the pipeline is made to stop at errors:

- The loader ends the visit of a module, whose front end failed without a tree.
- `DiagnosticEngine` keeps only the first fatal error, apart from the lexer and parser errors.

Recovery is also useful for `spice build` and should be the same for both.

### Lexer

The lexer emits an error token for the erroneous text and continues. An error directly behind another one is not reported.

### Parser

- After an error, skip to a synchronization point: `;`, the closing `}` of the current block, a keyword that starts a
  declaration at the start of a line, or the next line for struct fields. Skipping respects nested braces.
- Report no further error until a token was consumed successfully.
- The tree of a file with syntax errors leaves out the failed definitions and statements, and every struct, interface or
  union with a failed member. A statement list with a left out statement is marked, so that the check of its body does not
  report what needs the whole body, like a missing return. There are no error nodes, so no pass has to know about them.
- A file has no tree at all, if the parser cannot go on: after too many errors or too deep nesting, and for a type of a
  reserved name, whose uses would mean the type of the std without it. A std module with syntax errors counts as failed.

The formatter keeps rejecting files with syntax errors.

### Middle end

- What cannot be resolved has an unresolved type. Operations on it succeed silently, so one mistake produces one
  diagnostic.
- The identifiers in left out text are recorded. A lookup that fails for one of them is not reported. After a left out
  import, no failed lookup is.
- A hard error ends the check of the current body or declaration, not of the whole compilation.
- All passes between collector and body checker must accept partial trees and failed declarations. Each place that stops the
  pipeline (`mustStop`) has to be audited.
- Lowering and code generation never see a tree with errors.

## Symbol index

The index (`src/driver/lsp/symbol-index.spice`) maps source ranges to declarations:

- **Definitions:** name, kind, file, name range, full range, signature, doc comment
- **Uses:** range of a name and the definition it stands for

The definitions are all nodes of the loaded syntax trees that declare a name, including locals and parameters. An
imported file is a definition as well. Signature and doc comment are read from the source text.

SIR nodes have spans, value types and, for some node kinds, a `DeclId` (`global`, `calleeDecl`), which does not cover all
names, e.g. type names and fields. So name resolution records the uses into an optional sink (`UseRecorder`), which is
only set by the language server. The qualifiers in front of `::` have no resolution step of their own, so the index reads
them from the source text in front of a use. The recording functions are `cold`, so that they are not inlined into the
checker, which would grow the stack frames of its recursion.

Limitations:

- A generic body is checked per instantiation. Definition and hover take the first one, references and rename all of them. A generic function or
  struct that is never instantiated gets no semantic information in its body.
- Uses of the names of generic types (`T`) are not recorded.

## Features

| Request                                             | Source                                              | Phase |
|-----------------------------------------------------|-----------------------------------------------------|-------|
| `initialize`, `initialized`, `shutdown`, `exit`     | server                                              | 1     |
| `textDocument/didOpen`, `didChange` (full), `didSave`, `didClose` | documents                             | 1     |
| `textDocument/publishDiagnostics`                   | snapshot                                            | 1     |
| `textDocument/formatting`                           | `tools/format` on the document text                 | 1     |
| `textDocument/documentSymbol`                       | AST of the document                                 | 3     |
| `textDocument/definition`, `hover`                  | symbol index                                        | 3     |
| `textDocument/documentHighlight`                    | symbol index                                        | 3     |
| `textDocument/completion`                           | scope at the cursor, members of the receiver type   | 4     |
| `textDocument/references`, `rename`                 | symbol index of all files of the workspace          | 5     |

Document symbols are parsed from the current text of the document, so they follow unsaved changes and work with syntax
errors. Locals and parameters are left out.

Definition and hover are answered from the index of the last analysis of the document's root. A program that could not
be loaded keeps the previous index. As the index is as old as the analysis, a request is only answered if the name under
the cursor is still the one of the definition. Until the server analyzes after changes, that means that names behind an
unsaved change may not be found. A std file is not analyzed on its own, it is navigated with the index of a program that
imports it.

Document highlights are answered from the same index: the declaration and the uses of the definition in the document. A
range, where the current text has another name than the one at the cursor, is left out. The highlights have no kind, as the
index does not tell reads from writes.

Completion offers the names that are in scope at the cursor, behind a `::` qualifier the ones below it. Locals and the
declarations of the document are read from its current text, where open blocks are closed and the unfinished word is left
out, so that the statement around it does not break the rest. What the document sees of imported files comes from the name
registry of its module, stored in the index of the last analysis. Builtin functions and keywords are not offered, and std
and package files only offer their own names.

Completion after `foo.` needs the type of `foo` in the current text, which no snapshot has. The unfinished member name is
replaced by a placeholder, the arguments of a call of it are left out, and the statement and the open blocks around it are
closed. So the parser builds an ordinary member access node. This text is analyzed like the document, and the member
checker answers the access of the placeholder with the members of the receiver (`MemberProbe`): the fields, also of
composed fields, and the methods. The snapshots are not affected. As in the index, a generic body that is never
instantiated has no types, so nothing is offered in it.

References and rename must cover all files that can see a declaration, not only those reachable from one root. The server
searches the workspace for each request, so there is no index to keep up to date:

- The root of the document is analyzed, and the name under the cursor is resolved in its index. The last analysis of the
  document is used again, if nothing changed since. It keeps every question that it asked the file system, with the
  answer, and the manifests, the project entry and the std dir that it depends on. The request asks the same questions again and compares the answers, so that
  unsaved texts and changes of other programs are noticed without a rule for each of them. That matters for rename, as
  outdated positions would edit the wrong text.
- Every other source file of the workspace folders, that contains the name as a word, is analyzed with the entry of its
  project, or on its own if that does not load it. A file that an earlier analysis has checked is skipped. Locals and
  parameters are only visible in their file, so no other root is analyzed for them.
- A declaration is the same in two analyses, if its file, position and kind are the same. The uses of all analyses are
  merged.

Uses in a generic body are only found, if one of these analyses instantiates it first. A method of a struct and the
signature of the interface that it implements are different declarations.

Rename writes the new name to the declaration and its uses. It is only answered, if the compiler cannot tell the renamed
program apart from the old one:

- The request is refused for declarations in std and package files, for names that are no identifier or have a special
  meaning (`main`, `ctor`, `dtor`, operators), also as the new name, for interface signatures, module, generic type and external names, and if a program with the
  declaration has errors, as they may hide uses.
- A method that has the name of an interface signature is not renamed: a rename could silently make its struct inherit the
  default method instead.
- A name in a generic body may stand for different declarations in different instances, all of which the index records. The
  request is refused, if that is the case for one of the edits.
- The same programs are analyzed again with the edited texts. The request is refused, if that adds errors, or if the uses
  of the declaration are not exactly the edits, e.g. because the new name shadows another one.

Code that no analysis checks is not renamed: generic bodies that are never instantiated, and files of other targets.

## Robustness

- A failed assert or a `panic` in the compiler ends the server. Clients restart it. If this happens often, the analysis
  moves to a child process.
- A long-running process shows leaks, that a single compilation hides. CI runs a session with many analyses under ASan and
  LeakSanitizer.
- The server does not run code of the project. Compile-time evaluation does run during the analysis, so its limits must
  apply, and calls into the C library must be checked for side effects before the server is released.

## Performance

Measured with a local development build and `--dump-stats` (wall time of front end plus middle end):

| Program                                   | Front end and middle end |
|-------------------------------------------|--------------------------|
| Compiler itself (375 files, 100k lines)   | about 1.0 s              |
| Small program with `std/data` imports     | about 15 ms              |

The compiler build needed a peak of 430 MB, including the back end. Analysis from scratch is good enough to start with.
If large projects feel slow, the first candidate is caching lexed and parsed modules of unchanged files.

## Testing

- Unit tests (`#[test]`) for framing, JSON-RPC, position conversion, overlay and parser recovery.
- A test suite `test/test-files/lsp/`: each case has the project files, a list of client messages and the expected server
  messages. `test/run-tests.py` replaces absolute paths before it compares them.
- `tools/fuzz_frontend.py` checks, that parser recovery and the analysis neither crash nor hang on mutated files. Its
  `lsp` target also checks, that the server gives the same diagnostics for the same text, after it analyzed other texts.

## Implementation steps:

- [x] Phase 1: diagnostics on save and formatting
    - [x] Protocol layer and server lifecycle, `spice lsp`
    - [x] Analysis entry point, that stops after the middle end
    - [x] Root file resolution
    - [x] Position conversion
    - [x] Tests and docs
    - [x] VS Code extension (`spicelang/vscode-spice`)
- [x] Phase 2: diagnostics while typing
    - [x] Overlay file system
    - [x] Lexer and parser recovery: all syntax errors of a file are reported
    - [x] Errors of all bodies and modules: a hard error no longer stops the check
    - [x] Failed declarations: the preparation goes on behind them, and their uses are silent
    - [x] Partial trees, so that files with syntax errors are checked
    - [x] Fuzzing of recovery
    - [x] Analysis after changes, with the versions of the documents
- [x] Phase 3: navigation
    - [x] Symbol index
    - [x] Document symbols, go to definition, hover
- [x] Phase 4: completion
    - [x] Scope query at a position
    - [x] Member completion on incomplete code
- [x] Phase 5: references and rename
    - [x] Workspace-wide index
    - [x] Find references
    - [x] Rename

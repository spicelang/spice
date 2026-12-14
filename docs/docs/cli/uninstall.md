---
title: Uninstall subcommand
tags:
  - Command Line Interface
  - Uninstall
---

The `uninstall` subcommand can be used to delete an installed executable again.

## Usage
=== "Long form"
    Use the `uninstall` subcommand by executing:
    ```sh
    $ spice uninstall [options] [main-source-file]
    ```
=== "Short form"
    Use the `uninstall` subcommand by executing:
    ```sh
    $ spice u [options] [main-source-file]
    ```

## Main source file
The main source file is optional. If you leave it out, the `entry` of the `spice.toml` manifest of your project is used. The manifest is
searched in the current directory and its parent directories, so the subcommand also works from a subdirectory of the project. Without the `entry`
key, the entry is `src/main.spice`, relative to the directory of the manifest.

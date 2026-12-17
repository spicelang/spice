<p align="center">
  <img alt="Spice Logo" src="https://raw.githubusercontent.com/spicelang/spice/main/docs/docs/static/avatar.png" height="220" />
  <h3 align="center">Spice Programming Language</h3>
  <p align="center">Compiler and standard library for the Spice programming language.</p>
  <p align="center">
    <a target="_blank" href="https://github.com/spicelang/spice/releases/latest"><img src="https://img.shields.io/github/v/release/spicelang/spice?include_prereleases"></a>
    <a target="_blank" href="https://hub.docker.com/r/chillibits/spice"><img src="https://img.shields.io/docker/pulls/chillibits/spice"></a>
    <a target="_blank" href="https://github.com/spicelang/spice/actions/workflows/ci.yml"><img src="https://github.com/spicelang/spice/actions/workflows/ci.yml/badge.svg"></a>
    <a target="_blank" href="https://github.com/spicelang/spice/actions/workflows/ci-asan.yml"><img src="https://github.com/spicelang/spice/actions/workflows/ci-asan.yml/badge.svg"></a>
    <a target="_blank" href="https://makeapullrequest.com"><img src="https://img.shields.io/badge/PRs-welcome-brightgreen.svg"></a>
    <a target="_blank" href="https://github.com/spicelang/spice/blob/main/LICENSE"><img src="https://img.shields.io/github/license/spicelang/spice"></a>
  </p>
</p>

---

This is the home repo of the Spice programming language. Spice is a compiled language which sets a focus on performance and practicality. It is considered as a systems language, which means it is especially useful to write cli tools or device drivers. Spice supports cross-compilation to all target platforms.

> **Warning:** The compiler of the Spice language is still in alpha stages and under development. Please note that code may behave differently in the future or even break due to the volatility of the compiler.

## Documentation
Please visit the documentation at [spicelang.com](https://www.spicelang.com).

## Usage
You can use Spice by directly installing it on your system or by using the Docker container.

### Install Spice
For installation instructions for Linux, Windows, etc., please visit the [installation guide](https://www.spicelang.com/install/linux).

## QuickStart with Docker
The image is also available from the GitHub Container Registry as `ghcr.io/spicelang/spice`.

```sh
# Linux and macOS
$ docker run --rm -it -v $(pwd):/spice/out chillibits/spice <command>

# Windows PowerShell
$ docker run --rm -it -v ${pwd}:/spice/out chillibits/spice <command>
```

*Note for Windows users: These commands do not work with the Windows CMD command line. Please use Windows PowerShell instead.*

To use the package manager Spice Shaker, override the entrypoint:

```sh
$ docker run --rm -it -v $(pwd):/spice/out --entrypoint spice-shaker chillibits/spice install <package>
```

## Contribute otherwise to the project
If you want to contribute to this project, please ensure you comply with the [contribution guidelines](https://github.com/spicelang/spice/blob/main/CONTRIBUTING.md).

© ChilliBits 2021-2026
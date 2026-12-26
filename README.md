<p align="center">
  <img alt="Spice Logo" src="./docs/docs/static/logo_large_white_background_blur.png" height="230" />
  <h3 align="center">Spice Programming Language</h3>
  <p align="center">A compiled systems programming language, with its compiler written in Spice.</p>
  <p align="center">
    <a target="_blank" href="https://github.com/spicelang/spice/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/spicelang/spice?include_prereleases"></a>
    <a target="_blank" href="https://hub.docker.com/r/chillibits/spice"><img alt="Docker pulls" src="https://img.shields.io/docker/pulls/chillibits/spice"></a>
    <a target="_blank" href="https://github.com/spicelang/spice/actions/workflows/ci.yml"><img alt="CI status" src="https://github.com/spicelang/spice/actions/workflows/ci.yml/badge.svg"></a>
    <a target="_blank" href="https://github.com/spicelang/spice/actions/workflows/ci-asan.yml"><img alt="ASAN status" src="https://github.com/spicelang/spice/actions/workflows/ci-asan.yml/badge.svg"></a>
    <a target="_blank" href="./LICENSE"><img alt="License" src="https://img.shields.io/github/license/spicelang/spice"></a>
    <a target="_blank" href="https://discord.gg/D6sCsJyWPg"><img alt="Discord server" src="https://dcbadge.limes.pink/api/server/D6sCsJyWPg?style=flat"></a>
  </p>
  <p align="center">
    <a href="https://www.spicelang.com">Documentation</a> ·
    <a href="https://spice.compiler-explorer.com">Playground</a> ·
    <a href="#install">Install</a> ·
    <a href="#contribute">Contribute</a>
  </p>
</p>

---

Spice is a general-purpose language with a focus on performance and practicality, meant for systems programming such as
command line tools and device drivers. It compiles to native code with LLVM, and the compiler is written in Spice itself.

> [!WARNING]
> Spice is in an alpha stage. Code may behave differently in future versions, or stop compiling.

## A first look

```spice
import "std/data/vector";

type Shape interface {
    const f<double> area();
}

type Circle struct : Shape {
    double radius
}

p Circle.ctor(double radius) {
    this.radius = radius;
}

const f<double> Circle.area() {
    return 3.14159 * this.radius * this.radius;
}

f<int> main() {
    Vector<Circle> circles;
    circles.pushBack(Circle(1.0));
    circles.pushBack(Circle(2.5));

    foreach const Circle& circle : circles {
        printf("Area: %.2f\n", circle.area());
    }
}
```

```sh
spice run shapes.spice
```

## Features

- **Language:** structs, interfaces, generics, lambdas, tagged unions, operator overloading, `Result<T>` based error
  handling, and code that runs at compile time
- **Targets:** cross-compilation, WebAssembly and freestanding builds
- **Standard library:** containers, text and regular expressions, files, processes, threads, networking and more
- **Tooling in one binary:** build, run, test, lint, format, install, and a language server (`spice lsp`) for editors
- **Packages:** [Spice Shaker](https://github.com/spicelang/spice-shaker), the package manager, ships with every release
- **Interoperability:** call into C libraries with `ext` declarations

For editor support, there are extensions for [VS Code](https://github.com/spicelang/vscode-spice) and
[IntelliJ IDEA](https://github.com/spicelang/intellij-spice).

## Install

To link programs, Spice needs `clang` or `gcc` on your system.

| Platform | Recommended way                                                                             |
|----------|---------------------------------------------------------------------------------------------|
| Linux    | From the ChilliBits package repository, see the [Linux guide](./docs/docs/install/linux.md) |
| macOS    | `brew tap spicelang/tap && brew install --cask spice`                                       |
| Windows  | `winget install ChilliBits.Spice`                                                           |
| Docker   | `docker run --rm -it -v $(pwd):/spice/out chillibits/spice`                                 |

### Downloads

All files of the [latest release](https://github.com/spicelang/spice/releases/latest), with their checksums:

| Format                       | x86_64                                                                                              | arm64                                                                                               |
|------------------------------|-----------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------|
| Debian, Ubuntu, Raspbian     | [deb](https://github.com/spicelang/spice/releases/latest/download/spice_amd64.deb)                  | [deb](https://github.com/spicelang/spice/releases/latest/download/spice_arm64.deb)                  |
| Fedora, CentOS               | [rpm](https://github.com/spicelang/spice/releases/latest/download/spice_amd64.rpm)                  | [rpm](https://github.com/spicelang/spice/releases/latest/download/spice_arm64.rpm)                  |
| Alpine                       | [apk](https://github.com/spicelang/spice/releases/latest/download/spice_amd64.apk)                  | [apk](https://github.com/spicelang/spice/releases/latest/download/spice_arm64.apk)                  |
| Arch Linux                   | [pkg.tar.zst](https://github.com/spicelang/spice/releases/latest/download/spice_amd64.pkg.tar.zst)  | [pkg.tar.zst](https://github.com/spicelang/spice/releases/latest/download/spice_arm64.pkg.tar.zst)  |
| Other Linux distributions    | [tar.gz](https://github.com/spicelang/spice/releases/latest/download/spice_linux_amd64.tar.gz)      | [tar.gz](https://github.com/spicelang/spice/releases/latest/download/spice_linux_arm64.tar.gz)      |
| macOS                        | -                                                                                                   | [tar.gz](https://github.com/spicelang/spice/releases/latest/download/spice_darwin_arm64.tar.gz)     |
| Windows                      | [msi](https://github.com/spicelang/spice/releases/latest/download/spice_x64_setup.msi), [zip](https://github.com/spicelang/spice/releases/latest/download/spice_windows_amd64.zip) | - |

## Target platforms

Stable support: `linux/x86_64`, `linux/aarch64`, `windows/x86_64`, `darwin/aarch64` and WebAssembly.

You can also compile for the following architectures, without stability promises: `aarch64`, `amdgpu`, `armv5`, `armv6`,
`armv7`, `mips`, `nvptx`, `powerpc`, `riscv`, `x86` and `x86_64`.

## Build from source

`dev-setup.py` prepares everything: it installs the dependencies, builds LLVM into `llvm/`, downloads the released
compiler that builds the sources (the stage0 compiler) and builds Spice into `build/`. Building LLVM takes a while.

It installs its dependencies with `apt-get`, so it expects Debian or Ubuntu. On Windows, install `g++`, `lld`, `cmake`
and `ninja` first.

```sh
git clone https://github.com/spicelang/spice.git
cd spice
python dev-setup.py
```

After changing the sources:

```sh
python build.py                       # unoptimized, with debug info
python build.py --build-type Release  # optimized
python test/run-tests.py              # run the tests
```

More details are in the [guide to building from source](./docs/docs/install/source.md).

## Repository layout

| Path      | Content                                |
|-----------|----------------------------------------|
| `src/`    | The compiler, written in Spice         |
| `std/`    | The standard library                   |
| `test/`   | Test runner and test cases             |
| `docs/`   | Sources of the documentation site      |
| `media/`  | Design documents and specs             |
| `tools/`  | Checks and fuzzers                     |

## Contribute

Contributions are welcome. Please read the [contribution guidelines](./CONTRIBUTING.md), the
[style guide](./STYLE_GUIDE.md) and the [code of conduct](./CODE_OF_CONDUCT.md). Report security issues as described in
the [security policy](./SECURITY.md), not as public issues. Test coverage is published at
[coverage.spicelang.com](http://coverage.spicelang.com).

If you like Spice, please consider giving it a star ⭐

© ChilliBits 2021-2026

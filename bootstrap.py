#!/usr/bin/env python3
"""Bootstrap the Spice compiler until it reaches a fixed point.

Stage 0 is the compiler, that the bootstrapping starts from: usually the released compiler, that fetch-stage0.py downloads.
Every following stage n is the compiler from the source root src/ built by stage n-1.
Stage 1 and stage 2 naturally differ, because they come from different compilers. From stage 3 on, every stage is built by
a compiler that was built from the very same sources, so stage n and stage n-1 have to be bit-identical. The script
succeeds as soon as two consecutive stages have the same hash (the fixed point) and fails if this does not happen within
the given number of iterations or if any stage fails to build.
"""
import argparse
import hashlib
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

GREEN = "\033[0;92m"
RED = "\033[0;91m"
NC = "\033[0m"

ROOT_DIR = Path(__file__).resolve().parent
EXE_NAME = "spice.exe" if sys.platform == "win32" else "spice"
# Optimized with LTO, like the test runner builds the compiler under test (see test/run-tests.py)
DEFAULT_BUILD_FLAGS = ["-O3", "-lto=thin", "--native-features", "--strip-symbols"]
# Flags of the build types of build.py. The benchmark runner compiles the compiler with them as well
BUILD_TYPE_FLAGS = {
    "Release": ["--build-mode=release", "-O3", "-lto=thin"],
    "Debug": ["--build-mode=debug", "-O0", "-g"],
}


def log(msg: str) -> None:
    print(f"{GREEN}{msg}{NC}", flush=True)


def fail(msg: str) -> None:
    print(f"{RED}{msg}{NC}", file=sys.stderr, flush=True)
    sys.exit(1)


def find_stage0_compiler() -> Path | None:
    # Downloaded by fetch-stage0.py. A download of another version than the pinned one (e.g. from before a version bump or
    # from another checkout) is not used silently
    stage0_dir = ROOT_DIR / "build" / "stage0"
    candidate = stage0_dir / EXE_NAME
    if not candidate.is_file():
        return None
    pinned_version = (ROOT_DIR / ".github" / "stage0-version").read_text().strip()
    stamp = stage0_dir / "version"
    downloaded_version = stamp.read_text().strip() if stamp.is_file() else "unknown"
    if downloaded_version != pinned_version:
        fail(f"The stage0 compiler in {stage0_dir} has version {downloaded_version}, but {pinned_version} is pinned. "
             "Download it again with 'python fetch-stage0.py'")
    return candidate


def sources_need_llvm(source_dir: Path) -> bool:
    """Only source roots, that depend on the llvm package, need the LLVM libraries and headers"""
    import tomllib
    try:
        manifest = tomllib.loads((source_dir / "spice.toml").read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return True
    return "llvm" in manifest.get("dependencies", {})


def find_llvm_lib_dir() -> str | None:
    # Derive it from LLVM_DIR (<llvm-build>/lib/cmake/llvm), which the TPDE build in setup-deps.py uses as well
    if llvm_dir := os.environ.get("LLVM_DIR"):
        lib_dir = Path(llvm_dir).resolve().parent.parent
        if lib_dir.is_dir():
            return str(lib_dir)
    if llvm_config := shutil.which("llvm-config"):
        return subprocess.run([llvm_config, "--libdir"], check=True, capture_output=True, text=True).stdout.strip()
    return None


def find_llvm_include_dirs() -> str | None:
    # The LLVM std bindings compile a C wrapper, which needs the LLVM headers. In an LLVM build tree, they live in two
    # directories (source and build tree), which LLVMConfig.cmake lists in LLVM_INCLUDE_DIRS
    if llvm_dir := os.environ.get("LLVM_DIR"):
        config_file = Path(llvm_dir) / "LLVMConfig.cmake"
        if config_file.is_file():
            match = re.search(r'set\(LLVM_INCLUDE_DIRS "([^"$]+)"\)', config_file.read_text())
            if match:
                return " ".join(f"-I{include_dir}" for include_dir in match.group(1).split(";"))
        # An installed LLVMConfig.cmake refers to ${LLVM_INSTALL_PREFIX}/include instead (LLVM_DIR = <prefix>/lib/cmake/llvm)
        include_dir = Path(llvm_dir).resolve().parent.parent.parent / "include"
        if (include_dir / "llvm-c").is_dir():
            return f"-I{include_dir}"
    if llvm_config := shutil.which("llvm-config"):
        include_dir = subprocess.run([llvm_config, "--includedir"], check=True, capture_output=True, text=True).stdout.strip()
        return f"-I{include_dir}"
    return None


def export_llvm_environment() -> None:
    """Set LLVM_LIB_DIR and LLVM_INCLUDE_DIRS, which the llvm package needs, unless they are set"""
    if "LLVM_LIB_DIR" not in os.environ:
        llvm_lib_dir = find_llvm_lib_dir()
        if llvm_lib_dir is None:
            fail("LLVM library directory not found. Set LLVM_LIB_DIR or LLVM_DIR, or put llvm-config on the PATH")
        os.environ["LLVM_LIB_DIR"] = llvm_lib_dir
    if "LLVM_INCLUDE_DIRS" not in os.environ:
        llvm_include_dirs = find_llvm_include_dirs()
        if llvm_include_dirs is None:
            fail("LLVM include directories not found. Set LLVM_INCLUDE_DIRS (e.g. '-I<dir1> -I<dir2>') or LLVM_DIR, or put "
                 "llvm-config on the PATH")
        os.environ["LLVM_INCLUDE_DIRS"] = llvm_include_dirs


def find_spice_shaker() -> Path | None:
    """
    Spice Shaker, that installs the packages of the compiler sources: the one of SPICE_SHAKER, or else the one of the stage0
    release, that fetch-stage0.py extracts into build/stage0/spice-shaker/. One of another stage0 release (or a separate download
    from before Spice Shaker was taken from the stage0 release) is not used, so that fetch-stage0.py replaces it
    """
    if custom := os.environ.get("SPICE_SHAKER"):
        return Path(custom)
    shaker_dir = ROOT_DIR / "build" / "stage0" / "spice-shaker"
    candidate = shaker_dir / ("spice-shaker.exe" if sys.platform == "win32" else "spice-shaker")
    stamp = shaker_dir / "stage0-version"
    pinned_version = (ROOT_DIR / ".github" / "stage0-version").read_text().strip()
    if not candidate.is_file() or not stamp.is_file() or stamp.read_text().strip() != pinned_version:
        return None
    return candidate


def packages_sync_state(shaker: Path, source_dir: Path) -> str | None:
    """
    State of the inputs of 'spice-shaker sync': the manifest, the lock file and the Spice Shaker executable. None if a package
    of the lock file is not installed, so that it has to be synced in any case
    """
    import tomllib
    lock_file = source_dir / "spice.lock"
    try:
        lock = tomllib.loads(lock_file.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return None
    if not all((source_dir / "spice_packages" / str(entry.get("name", ""))).is_dir() for entry in lock.get("package", [])):
        return None
    digest = hashlib.sha256()
    for path in (source_dir / "spice.toml", lock_file, shaker):
        digest.update(path.read_bytes() if path.is_file() else b"")
    return digest.hexdigest()


def install_packages(shaker: Path | None = None, source_dir: Path = ROOT_DIR / "src") -> None:
    """
    Install the packages of the compiler sources (source_dir/spice.lock) into source_dir/spice_packages with 'spice-shaker sync'.
    Spice Shaker is downloaded first (see fetch-stage0.py), if it is missing. 'spice-shaker sync' always asks the registry, so
    it only runs if the manifest, the lock file or Spice Shaker changed since the last successful sync, or a package is
    missing. That keeps rebuilds working offline
    """
    shaker = shaker or find_spice_shaker()
    if shaker is None:
        subprocess.run([sys.executable, str(ROOT_DIR / "fetch-stage0.py")], check=True, stdout=subprocess.DEVNULL)
        shaker = find_spice_shaker()
    if shaker is None or not shaker.is_file():
        fail("Spice Shaker not found. Download it with 'python fetch-stage0.py' or set SPICE_SHAKER")
    # Outside of spice_packages, which Spice Shaker manages
    stamp = source_dir.parent / "build" / "packages-synced"
    state = packages_sync_state(shaker, source_dir)
    if state is not None and stamp.is_file() and stamp.read_text().strip() == state:
        return
    stamp.unlink(missing_ok=True)
    try:
        result = subprocess.run([str(shaker), "sync"], cwd=source_dir)
    except OSError as error:
        fail(f"Could not run Spice Shaker ({shaker}): {error}")
    if result.returncode != 0:
        fail(f"Installing the packages of {source_dir / 'spice.lock'} with '{shaker} sync' failed")
    # Spice Shaker may have updated the lock file, so the state is taken after the sync
    if (state := packages_sync_state(shaker, source_dir)) is not None:
        stamp.parent.mkdir(parents=True, exist_ok=True)
        stamp.write_text(state + "\n")


def uses_tpde_backend(build_flags: list[str]) -> bool:
    for i, flag in enumerate(build_flags):
        if flag.lower() == "--backend=tpde":
            return True
        if flag == "--backend" and i + 1 < len(build_flags) and build_flags[i + 1].lower() == "tpde":
            return True
    return False


def std_ships_tpde() -> bool:
    # 'setup-deps.py --tpde' builds the TPDE libraries into the std, like the Linux release packages ship them
    tpde_dir = ROOT_DIR / "std" / "bindings" / "tpde"
    return (tpde_dir / "include" / "tpde-llvm" / "LLVMCompiler.hpp").is_file() and (tpde_dir / "lib" / "libtpde_llvm.a").is_file()


def export_std_tpde_flags() -> None:
    """
    Set TPDE_FLAGS from the TPDE libraries in the std, unless TPDE_FLAGS is set (an empty value disables TPDE). The compiler
    sources link the TPDE libraries through this variable (see the tpde package), and the compiler does not derive it from the
    std itself. Only Linux is supported, since TPDE emits ELF objects
    """
    if "TPDE_FLAGS" in os.environ or not sys.platform.startswith("linux") or not std_ships_tpde():
        return
    tpde_dir = ROOT_DIR / "std" / "bindings" / "tpde"
    libs = [tpde_dir / "lib" / name for name in ("libtpde_llvm.a", "libtpde.a", "libfadec.a", "libdisarm64.a", "libspdlog.a")]
    # The libraries reference each other, so they go into a group, that the linker rescans until all references are resolved
    os.environ["TPDE_FLAGS"] = (f"-I{tpde_dir / 'include'} -Wl,--start-group {' '.join(str(lib) for lib in libs if lib.is_file())} "
                                "-lstdc++ -lm -Wl,--end-group")


def find_linker_invoker() -> str | None:
    """
    The compiler, that 'spice build' picks as linker invoker on its own (see src/link/tool-finder.spice): clang, then gcc, each
    looked up in the system directories before the PATH
    """
    for name in ("clang", "gcc"):
        for directory in ("/usr/bin", "/usr/local/bin", "/bin"):
            if os.path.isfile(candidate := os.path.join(directory, name)):
                return candidate
        if on_path := shutil.which(name):
            return os.path.abspath(on_path)
    return None


def ccache_flags(build_flags: list[str]) -> list[str]:
    """
    Flags, that route the C++ compiles of 'spice build' through ccache, if it is installed. The compiler sources have C++
    wrappers around LLVM and TPDE (see the llvm and tpde packages), which take much longer to compile than all the Spice code
    of an unoptimized build. The compiler has no option for a compiler launcher, so it gets a script as its linker invoker,
    that runs the invoker it would pick on its own through ccache. ccache passes link commands through. The script has the
    name of that compiler, because the Spice compiler tells clang and gcc apart by the file name.
    No flags on Windows, without ccache or if the build flags select a linker invoker already
    """
    ccache = shutil.which("ccache")
    if sys.platform == "win32" or ccache is None or any(flag.split("=")[0] == "--linker-invoker" for flag in build_flags):
        return []
    invoker = find_linker_invoker()
    if invoker is None:
        return []
    wrapper = ROOT_DIR / "build" / "ccache" / os.path.basename(invoker)
    script = f'#!/bin/sh\nexec {shlex.quote(os.path.abspath(ccache))} {shlex.quote(invoker)} "$@"\n'
    if wrapper.is_symlink() or not wrapper.is_file() or wrapper.read_text() != script:
        wrapper.parent.mkdir(parents=True, exist_ok=True)
        # Builds may run concurrently, so the script is written aside and moved into place in one step
        with tempfile.NamedTemporaryFile("w", dir=wrapper.parent, delete=False) as temporary:
            temporary.write(script)
        os.chmod(temporary.name, 0o755)
        os.replace(temporary.name, wrapper)
    return [f"--linker-invoker={wrapper}"]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def print_stage_diff(previous: Path, current: Path, max_ranges: int = 10) -> None:
    # Show where two stage executables differ, which hints at the source of the non-determinism (e.g. a few bytes in the
    # file header for a link timestamp vs. many ranges across the code for non-deterministic code generation)
    old, new = previous.read_bytes(), current.read_bytes()
    print(f"\nDifferences between {previous.parent.name} ({len(old)} bytes) and {current.parent.name} ({len(new)} bytes):",
          file=sys.stderr)
    # Only the first ranges are kept for printing, the totals are counted over all of them
    shown_ranges = []
    range_count = 0
    diff_bytes = 0

    def add_range(begin: int, end: int) -> None:
        nonlocal range_count, diff_bytes
        if len(shown_ranges) < max_ranges:
            shown_ranges.append((begin, end))
        range_count += 1
        diff_bytes += end - begin

    common_length = min(len(old), len(new))
    start = None
    for offset in range(common_length):
        if old[offset] != new[offset]:
            if start is None:
                start = offset
        elif start is not None:
            add_range(start, offset)
            start = None
    # The bytes beyond the end of the shorter executable differ as well
    if len(old) != len(new):
        add_range(common_length if start is None else start, max(len(old), len(new)))
    elif start is not None:
        add_range(start, common_length)

    for begin, end in shown_ranges:
        print(f"  0x{begin:08x}-0x{end:08x} ({end - begin} bytes)", file=sys.stderr)
    if range_count > max_ranges:
        print(f"  ... {range_count - max_ranges} more ranges", file=sys.stderr)
    print(f"  {range_count} differing ranges, {diff_bytes} differing bytes in total", file=sys.stderr)


def build_stage(compiler: Path, stage: int, work_dir: Path, build_flags: list[str], timeout: int, verbose: bool,
                source_dir: Path) -> Path:
    stage_dir = work_dir / f"stage{stage}"
    shutil.rmtree(stage_dir, ignore_errors=True)
    stage_dir.mkdir(parents=True)
    output = stage_dir / EXE_NAME
    cmd = [str(compiler), "build", *build_flags, "--output", str(output), str(source_dir / "main.spice")]

    log(f"[Stage {stage}] Building with {compiler} ...")
    start = time.monotonic()
    try:
        result = subprocess.run(cmd, cwd=ROOT_DIR, capture_output=not verbose, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        fail(f"[Stage {stage}] Build timed out after {timeout}s: {' '.join(cmd)}")
    # The compiler sources emit lots of warnings, so only print the output if something went wrong
    if result.returncode != 0 or not output.is_file():
        if not verbose:
            print(result.stdout, end="")
            print(result.stderr, end="", file=sys.stderr)
        fail(f"[Stage {stage}] Build failed with exit code {result.returncode}: {' '.join(cmd)}")
    log(f"[Stage {stage}] Done in {time.monotonic() - start:.1f}s.")
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="Bootstrap the Spice compiler until it reaches a fixed point.")
    parser.add_argument("--stage0-compiler", dest="stage0_compiler", type=Path, default=None,
                        help="Path to the stage0 compiler, that builds stage 1 (default: the released stage0 compiler from "
                             "'fetch-stage0.py' in build/stage0/)")
    parser.add_argument("--work-dir", type=Path, default=ROOT_DIR / "build" / "bootstrap",
                        help="Directory for the stage executables (default: build/bootstrap)")
    parser.add_argument("--max-iterations", type=int, default=5,
                        help="Maximum number of self-compilations, after stage 1 was built by the stage0 compiler (default: 5)")
    parser.add_argument("--build-flags", default=" ".join(DEFAULT_BUILD_FLAGS),
                        help=f"Flags passed to every 'spice build' invocation (default: '{' '.join(DEFAULT_BUILD_FLAGS)}'). "
                             "With '--backend=tpde', the TPDE libraries are taken from the std (see 'setup-deps.py --tpde'), "
                             "unless TPDE_FLAGS is set")
    parser.add_argument("--stage-timeout", type=int, default=1800,
                        help="Timeout in seconds for building a single stage (default: 1800)")
    parser.add_argument("--output", type=Path, default=None,
                        help="Copy the fixed point compiler executable to this path")
    parser.add_argument("-v", "--verbose", action="store_true", help="Print the compiler output of every stage")
    # argparse treats a value starting with '-' as an option, so glue the value to the option name, to also allow e.g.
    # '--build-flags "--backend=tpde"' and not only '--build-flags="--backend=tpde"'
    argv = sys.argv[1:]
    for i in range(len(argv) - 1):
        if argv[i] == "--build-flags" and argv[i + 1] not in ("-v", "--verbose"):
            argv[i:i + 2] = [f"--build-flags={argv[i + 1]}"]
            break
    args = parser.parse_args(argv)

    if args.max_iterations < 2:
        fail("At least two iterations are required to compare two self-compiled stages")

    source_dir = (ROOT_DIR / "src").resolve()
    if not (source_dir / "main.spice").is_file():
        fail(f"No main.spice found in the source root {source_dir}")

    stage0_compiler = args.stage0_compiler or find_stage0_compiler()
    if stage0_compiler is None or not stage0_compiler.is_file():
        fail("Stage0 compiler not found. Download it first ('python fetch-stage0.py') or pass --stage0-compiler")
    stage0_compiler = stage0_compiler.resolve()

    # Environment, the stage compilers need to compile the compiler sources
    if (source_dir / "spice.lock").is_file():
        install_packages(source_dir=source_dir)
    os.environ.setdefault("SPICE_STD_DIR", str(ROOT_DIR / "std"))
    if sources_need_llvm(source_dir):
        export_llvm_environment()

    work_dir = args.work_dir.resolve()
    build_flags = args.build_flags.split()

    # The TPDE backend is used to build every stage from stage 2 on, so the stage compilers must be backed by TPDE as well
    if uses_tpde_backend(build_flags):
        if not sys.platform.startswith("linux"):
            fail("The TPDE backend is only supported on Linux")
        if any(flag == "-lto" or flag.startswith("-lto=") for flag in build_flags):
            fail("The TPDE backend does not support LTO. Remove -lto from --build-flags")
        export_std_tpde_flags()
        if not os.environ.get("TPDE_FLAGS"):
            fail("TPDE libraries not found. Build them with 'python setup-deps.py --tpde' or set TPDE_FLAGS "
                 "(e.g. '-I<tpde-include-dir> <libtpde_llvm.a> <libtpde.a> ...')")

    build_flags += ccache_flags(build_flags)

    # Stage 1: built by the stage0 compiler
    compiler = build_stage(stage0_compiler, 1, work_dir, build_flags, args.stage_timeout, args.verbose, source_dir)
    hashes = [sha256(compiler)]
    print(f"  sha256: {hashes[0]}")

    # Stage 2..n: built by the previous stage, until two consecutive self-compiled stages are identical
    for stage in range(2, args.max_iterations + 2):
        compiler = build_stage(compiler, stage, work_dir, build_flags, args.stage_timeout, args.verbose, source_dir)
        hashes.append(sha256(compiler))
        print(f"  sha256: {hashes[-1]}")
        if stage >= 3 and hashes[-1] == hashes[-2]:
            log(f"Fixed point reached: stage {stage - 1} and stage {stage} are identical.")
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(compiler, args.output)
                log(f"Copied the fixed point compiler to {args.output}")
            return

    print("\nStage hashes:", file=sys.stderr)
    for stage, digest in enumerate(hashes, start=1):
        print(f"  stage{stage}: {digest}", file=sys.stderr)
    print_stage_diff(work_dir / f"stage{args.max_iterations}" / EXE_NAME, compiler)
    fail(f"No fixed point reached within {args.max_iterations} iterations. The stage executables are kept in {work_dir}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Build the Spice compiler with profile-guided optimization (PGO), like the release workflow does for Linux.

Three builds and a training run are needed, all with the same flags (the arguments after '--'):
  Stage 1: the stage0 compiler builds the compiler. The profile has to come from the compiler that uses it, and the stage0
           compiler may not support PGO
  Stage 2: stage 1 builds the instrumented compiler, which compiles and formats Spice code to record a profile
  Stage 3: stage 1 builds the compiler again, optimized with the profile

Only the Spice code is optimized with the profile. The LLVM libraries are linked as they are.

The tools for the profile have to match the LLVM version that the compiler is linked with. They are taken from
  LLVM_PROFDATA         Path of llvm-profdata (default: the one on the PATH)
  LLVM_PROFILE_RUNTIME  Path of the static library of the profile runtime (default: the one that the linker invoker ships)
The setup-llvm action of the workflows builds both with 'profile-tools: "true"'.
"""
import argparse
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
import bootstrap  # noqa: E402

ROOT_DIR = bootstrap.ROOT_DIR
fail = bootstrap.fail
log = bootstrap.log


def profile_runtime_flags(build_flags: list[str], work_dir: Path) -> list[str]:
    """
    Flags, that link the profile runtime of LLVM_PROFILE_RUNTIME. clang always links the runtime it ships for
    '-fprofile-generate' and has no option for another one. So the linker invoker is a script, that replaces the flag. It is
    called clang, because the Spice compiler tells clang and gcc apart by the file name
    """
    runtime = os.environ.get("LLVM_PROFILE_RUNTIME")
    if not runtime:
        return build_flags
    if not Path(runtime).is_file():
        fail(f"The profile runtime {runtime} of LLVM_PROFILE_RUNTIME does not exist")
    # The option can be written as '--linker-invoker=<path>' and '--linker-invoker <path>'
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--linker-invoker", default="clang")
    selected, flags = parser.parse_known_args(build_flags)
    invoker = shutil.which(selected.linker_invoker)
    if invoker is None:
        fail("clang not found. It is needed to link the instrumented compiler")
    wrapper = work_dir / "clang"
    # The linker only takes the runtime out of the archive, if something refers to it. That is what clang passes as well
    wrapper.write_text(f"""#!/bin/sh
for arg do
  shift
  if [ "$arg" = -fprofile-generate ]; then
    set -- "$@" -u__llvm_profile_runtime {shlex.quote(str(Path(runtime).resolve()))}
  else
    set -- "$@" "$arg"
  fi
done
exec {shlex.quote(os.path.abspath(invoker))} "$@"
""")
    wrapper.chmod(0o755)
    return [*flags, f"--linker-invoker={wrapper}"]


def train(compiler: Path, work_dir: Path) -> None:
    """
    Run the instrumented compiler on typical input. Code, that does not run here, counts as cold and can get slower than without
    a profile, so every command, whose speed matters, has to be covered. Each run uses one thread, since the counters are not
    atomic
    """
    generics = "benchmark/compile/std-generics/source.spice"
    build = ["build", "-j", "1", "--output-container=obj", "--output", str(work_dir / "training" / "out.o")]
    (work_dir / "training").mkdir(exist_ok=True)
    runs = [
        [*build, "-O0", "src/main.spice"],
        [*build, "-O0", generics],
        [*build, "-O2", generics],
        ["format", "--check", "src"],
    ]
    for args in runs:
        log(f"[Training] spice {' '.join(args)}")
        result = subprocess.run([str(compiler), *args], cwd=ROOT_DIR, capture_output=True, text=True)
        if result.returncode != 0:
            print(result.stdout + result.stderr, file=sys.stderr)
            fail(f"The training run failed with exit code {result.returncode}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the Spice compiler with profile-guided optimization.")
    parser.add_argument("--output", type=Path, required=True, help="Path of the optimized compiler")
    parser.add_argument("--work-dir", type=Path, default=ROOT_DIR / "build" / "pgo",
                        help="Directory for the stages and the profile (default: build/pgo)")
    parser.add_argument("--stage-timeout", type=int, default=1800, help="Timeout in seconds for building a single stage (default: 1800)")
    parser.add_argument("build_flags", nargs="*", help="Flags for 'spice build', after '--' (default: '-O3 -lto')")
    args = parser.parse_args()
    build_flags = args.build_flags or ["-O3", "-lto"]
    if sys.platform == "win32":
        fail("Building the compiler with PGO is not supported on Windows")

    profdata = os.environ.get("LLVM_PROFDATA") or shutil.which("llvm-profdata")
    if not profdata:
        fail("llvm-profdata not found. Put it on the PATH or set LLVM_PROFDATA")
    stage0 = bootstrap.find_stage0_compiler()
    if stage0 is None:
        fail("Stage0 compiler not found. Download it first ('python fetch-stage0.py')")
    bootstrap.install_packages()
    os.environ.setdefault("SPICE_STD_DIR", str(ROOT_DIR / "std"))
    bootstrap.export_llvm_environment()
    bootstrap.export_std_tpde_flags()

    work_dir = args.work_dir.resolve()
    work_dir.mkdir(parents=True, exist_ok=True)
    raw_dir, profile = work_dir / "raw", work_dir / "spice.profdata"
    # Profiles of an earlier build do not fit and would be merged into the new one
    shutil.rmtree(raw_dir, ignore_errors=True)

    def build(compiler: Path, stage: int, flags: list[str]) -> Path:
        return bootstrap.build_stage(compiler, stage, work_dir, flags, args.stage_timeout, False, ROOT_DIR / "src")

    stage1 = build(stage0, 1, build_flags)
    instrumented = build(stage1, 2, [*profile_runtime_flags(build_flags, work_dir), f"--profile-generate={raw_dir}"])
    train(instrumented, work_dir)
    # The runtime only prints a message, if it cannot write the profile
    raw_profiles = sorted(raw_dir.glob("*.profraw"))
    if not raw_profiles:
        fail("The training wrote no profile. Does the profile runtime match the LLVM version of the compiler?")
    subprocess.run([profdata, "merge", "-o", str(profile), *map(str, raw_profiles)], check=True)
    optimized = build(stage1, 3, [*build_flags, f"--profile-use={profile}"])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(optimized, args.output)
    log(f"Copied the optimized compiler to {args.output}")


if __name__ == "__main__":
    main()

# Technical Specification for the Benchmark Suite of Spice

The benchmark suite measures the performance of the compiler and of the code it emits: end-to-end compile time, the time
of each compile stage, peak memory usage of the compiler, runtime and size of the emitted executables. The results are
stored as a history per benchmark and visualized as trend graphs. Every night, the head of `main` is benchmarked against
the commit of the previous nightly run, and the run fails, if a benchmark regresses more than a configured threshold.

## Implementation steps:

- [x] Phase 1: compiler statistics
    - [x] `--dump-stats <file>` CLI option, that writes a JSON file
    - [x] Stage timers in microseconds, exclusive front-end and middle-end stage times, timers for LTO and linking
    - [x] Peak memory usage of the compiler process (`getPeakMemoryUsage` in `std/os/system`)
    - [x] Counters (source files, lines, types, type checker runs, IR functions and instructions)
    - [x] Tests and docs
- [x] Phase 2: benchmark runner and benchmarks
    - [x] `benchmark/run-benchmarks.py` with the `run`, `compare`, `noise` and `export` commands
    - [x] Benchmark registry `benchmark/benchmarks.toml`
    - [x] Compile-time, runtime and self-compile benchmarks
    - [x] A/A noise measurement (local), thresholds derived from it. To be repeated on the CI runner in phase 3
- [x] Phase 3: nightly check
    - [x] Pre-merge check per pull request (PR #1704), replaced by the nightly check (see below)
    - [x] `.github/workflows/benchmark.yml`, comparing the head of `main` against the commit of the previous nightly run
    - [x] Report as job summary, the run fails on a regression
    - [x] A/A noise measurement on the CI runner (manual run of the workflow), thresholds unchanged
    - [x] Duration of the `full` suite on the CI runner (62 minutes for two compilers, first nightly run)
- [x] Phase 4: history and visualization
    - [x] Bencher project [`spice`](https://bencher.dev/perf/spice) (public)
    - [x] Project API key as repository secret `BENCHER_API_KEY`
    - [x] Upload the results of the nightly run (job `Upload to Bencher`)
    - [x] Names and units of the custom measures in the Bencher project (`benchmark/bencher-setup.py`)
    - [x] Trend graphs of the main measures per benchmark group as plots of the project
      (`benchmark/bencher-setup.py`), linked from `benchmark/README.md`

## Design principles

- **Gate only on stable measures.** GitHub-hosted runners are shared VMs, wall-clock times vary by 5-20 % between runs.
  Only measures that are stable across runs (instruction counts, peak RSS with one job, sizes) can fail a check. Wall
  times are recorded and graphed, but never fail a check.
- **Compare within one job.** The nightly check builds the compilers of the baseline and of the head commit in the same
  job and benchmarks them on the same machine. It never compares against numbers from the history store, which come from
  other machines. The history is for trends only.
- **The check does not depend on the history store.** The comparison and the pass/fail decision are done by the runner
  script, so the store can be exchanged and an outage of the store does not hide regressions.

## Measures

| Measure        | Unit         | Source                                                  | Stability | Gated | Default threshold |
|----------------|--------------|---------------------------------------------------------|-----------|-------|-------------------|
| `instructions` | instructions | `valgrind --tool=cachegrind --cache-sim=no`, `Ir` total | ~±0.1 %   | yes   | 2 %               |
| `max-rss`      | bytes        | compiler: `--dump-stats`; executables: GNU `time`       | ~±1 %     | yes   | 5 %               |
| `file-size`    | bytes        | size of the emitted executable                          | exact     | yes   | 3 %               |
| `wall-time`    | ns           | runner, median of N interleaved runs                    | noisy     | no    | -                 |
| `stage-<name>` | µs           | `--dump-stats`                                          | noisy     | no    | -                 |
| `count-<name>` | count        | `--dump-stats`                                          | exact     | no    | -                 |

- The thresholds are the defaults. A benchmark can override them in the registry. The values are checked against the
  A/A noise measurement (see below): `max(default, 5 σ)`.
- A measure regresses, if the candidate value exceeds the baseline value by more than the threshold and by more than the
  minimum delta of the measure (`max-rss`: 1 MiB). Improvements beyond both are reported, but never fail the check.
- The counters are not gated, but shown in the report next to a regression, since they often explain it (e.g. more
  manifestations of a generic function).
- `instructions` is measured without `--trace-children`, so the linker invoked by the compiler is not counted.
- Wall times are compared with a Mann-Whitney U test. A difference of more than 10 % and 1 ms with `p < 0.01` is
  highlighted in the report as a warning. The absolute minimum keeps the stage times of small programs (a few µs) out.
  The percentage minimum is needed as well: in the first nightly run, with identical compiler sources,
  `self-compile-stage1/release` was 1.42 % faster with `p = 0.008`.

### Determinism

The instruction count of a compiler run must not depend on anything else than the compiler and the input:

- All compiler runs pass `-j 1`. The parallel back end makes RSS and the order of work depend on thread scheduling.
- The runner disables ASLR (`setarch -R`), so that the iteration order of pointer-keyed hash maps is stable.
- The compiler embeds the paths of the source files relative to its working directory, e.g. in panic messages. So every
  compiler runs in a work dir in its own checkout (`build/bench-tmp/c<idx>/<benchmark>`) and compiles a copy of the
  benchmark sources in that work dir. The relative paths to the sources and to the std of its checkout are then the
  same for every compiler. With a shared work dir, the base compiler saw `../../../../../base/std` instead of
  `../../../../std`, which changed the instruction counts by up to 0.36 % and the file sizes by 64 to 128 bytes in the
  first CI run.
- The base and the head compiler use the std of their own checkout. The CI checks them out to paths of the same length
  (`head/` and `base/`), so that the absolute paths do not differ in length either. Their content still changes the
  instruction counts a little (e.g. hashes of path strings): `compile/std-generics/O0-llvm` executes 0.04 % more
  instructions with the std in `.../base/std` than in `.../head/std`. In an A/A comparison of two checkouts of the same
  commit, the instruction counts differ by up to 0.13 %, the file sizes not at all. The first nightly run (2026-11-03,
  [run 41606909244](https://github.com/spicelang/spice/actions/runs/41606909244)) compared two commits with the same
  compiler and std sources (only the workflow and docs changed): up to 0.15 % (`self-compile/release`), the file sizes
  not at all. The thresholds cover that; the same absolute path for both compilers would need a mount namespace per
  process.

The A/A measurement (the same commit benchmarked against itself, 10 times) verifies this on the CI runner and after
changes to the runner.

### A/A noise measurement (local)

`run-benchmarks.py noise --repetitions 10` on a Ryzen 9 5950X (2026-11-01, 1b0b3f8d):

- `instructions`: identical in all 10 repetitions for every benchmark (σ = 0).
- `file-size`: identical for every benchmark, also between independent builds of the same program.
- `max-rss`: σ ≤ 0.9 % and a maximum deviation ≤ 2 % for everything above 10 MiB (the compiler always uses more than
  48 MiB, the self-compile 592 MiB with σ = 0.08 %). The small runtime programs fluctuate more in relative terms:
  `regex` (4.4 MiB) by up to 11.7 %, `n-body` (1.9 MiB) by up to 6.2 %, but by at most 0.52 MiB in absolute terms. The
  minimum delta of 1 MiB covers them, so the default thresholds hold for all benchmarks.

### A/A noise measurement (CI)

Manual run of the `Benchmark` workflow in the mode `noise` on `ubuntu-26.04` (2026-11-02, 61960ff1,
[run 41527641727](https://github.com/spicelang/spice/actions/runs/41527641727)), 10 repetitions:

- `instructions` and `file-size`: identical in all 10 repetitions for every benchmark (σ = 0).
- `max-rss`: less noisy than locally. The compiler runs deviate by at most 0.16 % (`compile/std-generics/O2-llvm`,
  168 KiB), the self-compile by at most 0.04 % (598 MiB). The largest relative deviations are the small runtime
  programs `regex` (4.9 MiB, 2.3 %, 115 KiB) and `fannkuch` (1.8 MiB, 1.7 %, 32 KiB), the largest absolute one
  `sieve` (49 MiB, 0.46 %, 234 KiB).
- 5 σ stays below the default threshold for every benchmark and measure, so the thresholds are unchanged.

The repetitions run in one checkout, so the measurement does not include the difference between two checkouts of the
same commit (up to 0.13 % `instructions`, see determinism), which the 2 % threshold covers as well.

The measurement takes 57 minutes on the CI runner (the noise step, without the build).

## Compiler statistics (`--dump-stats`)

The option `--dump-stats <file>` of `build`, `run`, `test`, `lint` and `install` writes the statistics of the
compilation as JSON file, after the compilation and the linker have finished. Implemented in
`src/global/compile-stats.spice`.

```json
{
  "version": 1,
  "compiler": { "version": "0.30.0", "gitHash": "9ec464eb", "llvmVersion": "23.1.4" },
  "options": { "optLevel": "O0", "lto": false, "backend": "llvm", "jobs": 1 },
  "wallTime": { "frontEnd": 6566, "middleEnd": 48347, "backEnd": 79376, "linker": 22889, "total": 157476 },
  "stages": {
    "lexerAndParser": 14019, "importCollector": 1909, "symbolTableBuilder": 2527, "typeCheckerPre": 10246,
    "typeCheckerPost": 25212, "irGenerator": 25489, "irOptimizer": 2519, "bitcodeLinker": 0, "ltoOptimizer": 0,
    "objectEmitter": 50048
  },
  "counters": {
    "sourceFiles": 19, "lines": 3812, "types": 360, "typeCheckerRuns": 29, "irFunctions": 271, "irInstructions": 8615
  },
  "peakMemoryBytes": 104304640
}
```

- All times are in µs. `wallTime` is measured by the global timers of the `GlobalResourceManager` and by a timer around
  the whole compilation (`total`, from the start of `compileProject` until the statistics are written).
- `stages` are the sums of the per-file stage times (`TimerOutput` in `src/source-file.spice`) over all source files.
- The front-end and middle-end stages nest: the import collector runs the front ends of the imported files, and the type
  checker loads runtime modules, which runs their front end and type checker. `SourceFile.startStageTimer` pauses the
  timer of the enclosing stage, while a nested stage runs (stack of running timers in the `GlobalResourceManager`), so
  each stage is measured exclusively and the stage times add up to at most the wall time. A stage time accumulates over
  repeated runs of the stage (e.g. type checker revisits). The back-end stages do not nest and run in parallel, so with
  `-j > 1` they add up to more than `wallTime.backEnd`.
- With LTO, `irOptimizer` is the pre-link optimization of the source files, `bitcodeLinker` and `ltoOptimizer` are the
  linking and the post-link optimization of the whole program.
- `irFunctions` (functions with a body) and `irInstructions` are counted on the module, that the object emitter emits:
  one module per source file, or the LTO module. They are only counted, if the statistics are requested.
- `peakMemoryBytes` is the peak resident set size of the compiler process (`getPeakMemoryUsage`: `getrusage` on Linux
  and macOS, `K32GetProcessMemoryInfo` on Windows). The linker runs in a process of its own and is not included.
- The format is versioned. Fields can be added without a version bump, the runner ignores unknown fields.

## Benchmarks

Layout:

```
benchmark/
├── README.md
├── run-benchmarks.py
├── benchmarks.toml
├── generators.py
├── compile/<name>/source.spice
└── runtime/<name>/source.spice
```

The programs in `test/test-files/benchmark` are tests with small inputs and reference outputs. The benchmark programs
are separate.

### Kinds

- **`compile`**: compiles a program and measures the compiler. Measures: `instructions`, `max-rss`, `wall-time`,
  `stage-*`, `count-*`. Runs once per configured optimization level and backend. The source is either
  `benchmark/compile/<name>/source.spice` or generated by a function in `benchmark/generators.py` with a given scale, so
  that large synthetic programs need not be checked in.
- **`runtime`**: compiles a program (not measured) and measures the emitted executable. Measures: `instructions`,
  `max-rss`, `wall-time`, `file-size`. Each program takes its workload size as first command line argument, so that the
  instruction count is measured on a small workload and the wall time on a large one. Each program prints a result, so
  that the work cannot be optimized away.
- **`self-compile`**: compiles `src/main.spice` of the compiler's own checkout with the flags of the Release build type
  (`BUILD_TYPE_FLAGS` in `bootstrap.py`, which `build.py` uses as well). The output is the stage1 compiler. Measures:
  `max-rss`, `wall-time`, `stage-*`, `count-*`, `file-size` of the stage1 compiler; `instructions` only in the `full`
  suite, because of the cachegrind slowdown. A commit that changes the compiler sources changes the input as well, the
  counters (`count-lines`, `count-ir-instructions`) show that.
- **`self-compile/<opt level>`** (`opt-levels` in the `[self-compile]` table, `self-compile/o0` in the registry): the same
  compilation with a plain optimization level instead of the flags of the Release build type, without a stage1 variant.
  The performance budget of the compiler re-implementation counts the instructions at `-O0`
  (`media/specs/compiler-reimplementation.md`, section 6.5). Measures like `self-compile`, the `file-size` is the one of the
  executable that the compilation emits.
- **`self-compile-stage1`**: the same compilation, but done by the stage1 compiler of the `self-compile` benchmark. The
  compiler under test is built by the stage0 compiler, so changes to the code generation do not show in its own
  performance. The stage1 compiler shows them on a large real-world program.

### Initial set

| Name                  | Kind    | Covers                                                                      |
|-----------------------|---------|-----------------------------------------------------------------------------|
| `hello-world`         | compile | fixed cost: startup, runtime modules, object emission, linking              |
| `std-generics`        | compile | manifestations of `Vector`, `Map`, `UnorderedMap`, `Set`, `PriorityQueue`, `Pair`, `Optional`, `Result`, algorithms with lambdas |
| `many-instantiations` | compile | generated: 100 struct types, each with a generic struct, function and `Vector` |
| `deep-imports`        | compile | generated: chain of 100 source files, each importing the next one          |
| `large-function`      | compile | generated: one function with 1000 (O0) or 200 (O2) blocks of statements     |
| `binary-trees`        | runtime | heap allocation, recursion                                                  |
| `n-body`              | runtime | floating point arithmetic, struct fields                                    |
| `fannkuch`            | runtime | array accesses, integer arithmetic                                          |
| `sieve`               | runtime | `Vector<bool>` accesses in tight loops                                      |
| `hash-map`            | runtime | `UnorderedMap` inserts, lookups, removals                                   |
| `string-builder`      | runtime | `String` appends, reallocation, number formatting                           |
| `regex`               | runtime | `std/text/regex` matching                                                   |
| `self-compile`        | special | the whole compiler                                                          |
| `self-compile-stage1` | special | codegen quality on a large program                                          |

The compile benchmarks run with `-O0` and `-O2` with the LLVM backend, the small ones with `-O0` and the TPDE backend as
well. TPDE benchmarks are skipped, if the std of a compiler under test does not ship TPDE. The benchmark ID is
`<kind>/<name>/<config>`, e.g. `compile/std-generics/O2-llvm`, `runtime/sieve/O2` or `self-compile/release`.

The O2 compile time of `large-function` grows steeply with the size of the function: about 1 s for 200 blocks, 5.5 s for
400 and 44 s for 1000. This is worth an investigation of its own.

### Registry (`benchmark/benchmarks.toml`)

```toml
[defaults]
runs = 5   # Measured wall-time runs per benchmark and compiler
warmup = 1 # Unmeasured runs before

[defaults.thresholds] # Percent
instructions = 2.0
max-rss = 5.0
file-size = 3.0

[defaults.min-deltas] # Absolute, in the unit of the measure
max-rss = 1048576

[defaults.warnings] # Highlighting of time differences
percent = 10.0
min-delta-ms = 1.0
p-value = 0.01

[[compile]]
name = "large-function"
generator = "large_function"
scale = 1000
configs = ["O0-llvm"]

[[runtime]]
name = "binary-trees"
opt-level = "O2"
args-instructions = ["12"]
args-wall-time = ["17"]
thresholds = { max-rss = 10.0 } # Optional override

[self-compile]
build-type = "Release"
opt-levels = ["O0"] # Optional: more self-compiles at a plain optimization level
runs = 5
warmup = 0
```

## Runner (`benchmark/run-benchmarks.py`)

```
python benchmark/run-benchmarks.py run --compiler base=../base/build/spice --compiler head=build/spice \
    [--suite quick|full] [--filter 'compile/*'] [--exclude '...'] [--measures instructions,timed] [--runs 5] \
    [--output build/benchmark-results.json]
python benchmark/run-benchmarks.py compare build/benchmark-results.json --baseline base --candidate head \
    [--markdown report.md] [--report-only]
python benchmark/run-benchmarks.py noise --compiler build/spice [--repetitions 10]
python benchmark/run-benchmarks.py export build/benchmark-results.json --compiler head
```

- `run` measures every benchmark with every given compiler. The timed runs are interleaved between the compilers
  (`ABAB...`), after the warm-up runs, so that drifts of the machine hit all compilers equally. Then the instructions
  are counted, one cachegrind run per compiler.
- Each compiler uses the std of the checkout it lives in (the first parent directory with `std/` and `src/main.spice`),
  via `SPICE_STD_DIR`. The self-compile compiles the sources of that checkout.
- `--suite quick` (the default) skips the instruction count of the self-compile benchmarks, `--suite full` measures
  everything.
  `--measures` restricts the measure groups: `instructions` (cachegrind) and `timed` (all other measures).
- The results file contains the metadata of each compiler (commit, stage0 version, CPU, kernel, runner image), the
  thresholds of each benchmark, and per compiler the results in BMF and the raw samples of the timed measures:

  ```json
  {
    "version": 1,
    "metadata": { "head": { "commit": "...", "stage0": "0.29.2", "cpu": "...", "runnerImage": "..." } },
    "config": { "suite": "full", "thresholds": { "runtime/sieve/O2": { "instructions": 2.0 } }, "warnings": { } },
    "results": {
      "head": {
        "compile/std-generics/O2-llvm": {
          "instructions": { "value": 5120098304 },
          "wall-time": { "value": 815200000, "lower_value": 801000000, "upper_value": 840000000 }
        }
      }
    },
    "samples": { "head": { "compile/std-generics/O2-llvm": { "wall-time": [815200000, ...] } } }
  }
  ```

- `compare` prints a Markdown report: the gated measures, that changed, the time differences above the warning limit,
  all wall times (collapsed) and the changed counters. It exits with 1, if a gated measure regressed, unless
  `--report-only` is given. Benchmarks with results of only one compiler are listed, but not compared.
- `noise` runs the suite repeatedly with the same compiler (one timed run per repetition, interleaved) and prints the
  standard deviation and the maximum deviation of every gated measure, with the suggested threshold
  `max(default, 5 σ)`.
- `export` prints the BMF results of one compiler, the input of the Bencher upload.
- Only the Python standard library is used (`tomllib`, `statistics`). The Mann-Whitney U test is implemented in the
  script: exact for small samples without ties, normal approximation otherwise.
- The runner needs Linux, `valgrind`, GNU `time` and `setarch`. Running it locally gives the same numbers as CI only for
  `instructions`.

### Peak memory usage

Python starts processes with `vfork`, and Linux keeps the peak RSS across `exec`. So the peak RSS of a direct child of
the runner, and the one the compiler reads with `getrusage`, is at least the RSS of the Python process (about 12 MiB
for a program, that needs 2 MiB). The runner therefore launches every timed run via GNU `time`, which forks from a small
process: for executables it takes the peak RSS reported by `time`, for the compiler the `peakMemoryBytes` of
`--dump-stats`, which does not include the linker.

### Wall time

The runner waits for the processes with a blocking wait and a timer for the timeout. `Popen.wait` with a timeout polls
with sleeps of up to 50 ms, which quantizes the wall times.

### Duration

On a Ryzen 9 5950X, the `quick` suite takes about 8.5 minutes per compiler, of which the two self-compile benchmarks
take about 5 minutes (28 s per compilation, 5 runs each) and the O2 compile benchmarks under cachegrind most of the
rest. The self-compile needs 5 runs, because the Mann-Whitney U test cannot reach p < 0.01 with fewer samples (the
minimum p for 3 vs. 3 samples is 0.1).

## Nightly check (`.github/workflows/benchmark.yml`)

```
on: schedule (02:00 UTC), workflow_dispatch (mode 'nightly' with an optional baseline, mode 'noise', or mode 'next')
```

The benchmarks run nightly instead of per pull request: the pre-merge check (PR #1704) added about 30 minutes to the
CI of every PR, and needed a PR comment workflow (`workflow_run`, because the token of a fork PR cannot comment) and a
label to accept intended regressions (`pull_request_target`, to re-run the gate). A regression is now found up to a day
after its merge, and attributed to the commit range of one night instead of one PR.

- Runs on `ubuntu-26.04` (Linux/x86_64) only. One platform is enough to detect regressions, and instruction counts on
  different platforms are not comparable anyway.
- Two jobs: `Benchmark baseline` determines the baseline commit and whether anything has to be benchmarked.
  `Benchmark - Linux/x86_64` measures, reports and fails on regressions.
- Nightly runs are in one `concurrency` group without `cancel-in-progress`, so that a run, that starts while the
  previous one is still running, waits for its artifact.
- The scheduled run only runs in `spicelang/spice`, not in forks, that enabled scheduled workflows.

### Baseline

The baseline is the commit, that the previous nightly run benchmarked as head: the head commit of the newest unexpired
artifact `benchmark-nightly` of a run on `main` (all pages of the artifact list). Only scheduled runs upload this
artifact, whenever the comparison succeeded, also on a regression. So every commit range is compared exactly once: a
regression fails one nightly run, the next run compares against the regressed commit. A run, that failed before the
comparison (e.g. a broken build), uploads no artifact, so the next run covers its commits as well.

- No artifact (the first run, or no run for 90 days, the retention of the artifact): the parent commit of the head.
- The artifact commit is not an ancestor of the head (history rewritten): the parent commit, with a warning.
- The baseline is the head (no new commits), or the commits change only `docs/**`, `media/**` or `**.md` (like the
  `paths-ignore` of `ci.yml`): the benchmark job is skipped, and the baseline stays.

### Steps

1. Check out the head to `head/`, with the full history, and the baseline to `base/` (`git worktree add`). The two
   paths have the same length (see determinism).
2. Set up the toolchain and LLVM with the existing composite actions of the head checkout, `setup-deps.py --tpde` (in
   both checkouts), install `valgrind` and `time`. `CCACHE_BASEDIR` lets the TPDE build of the base checkout reuse the
   ccache entries of the head checkout.
3. Build both compilers with `build.py`, each with the stage0 compiler pinned in its own checkout. A stage0 bump is
   thereby benchmarked correctly. LLVM is the one of the head checkout for both, so the effect of an LLVM bump on the
   compiler is not measured.
4. `head/benchmark/run-benchmarks.py run --suite full` with both compilers. Both are measured with the benchmarks and
   the runner of the head checkout.
5. `run-benchmarks.py compare`. The report is written to the job summary (`$GITHUB_STEP_SUMMARY`), below a link to the
   compared commit range, and uploaded as an artifact (`benchmark-nightly` for scheduled runs), together with
   `results.json`. The job fails, if a gated measure regressed. GitHub notifies the user, who last changed the `cron` of
   the workflow, about failed scheduled runs.

An intended regression needs no action: the next nightly run compares against it.

A manual run in the mode `nightly` does the same for the selected branch. Without the input `baseline`, it compares
against the commit of the previous nightly run on `main`, if that is an ancestor of the branch, otherwise against the
parent commit. With `baseline` set to the merge base of a PR branch, it benchmarks the PR like the former pre-merge
check. Its artifact is named `benchmark-manual`, so it never moves the baseline of the nightly runs: a manual run on
`main` with an explicit baseline would otherwise let the next nightly run skip the commits between the previous nightly
commit and that baseline.

Time budget: the job timeout is 6 hours, the limit of GitHub-hosted runners. The `quick` suite took 29.5 minutes for two
compilers, including the builds (PR #1704). The `full` suite additionally counts the instructions of the four
self-compilations under cachegrind. In the first nightly run, it took 62 minutes for two compilers (the `run` step), the
whole job 71.5 minutes, of which about 9 minutes are the setup and the builds.

### Compiler re-implementation (mode `next`)

The manual run in the mode `next` builds the legacy compiler (`src/`) and `spice-next` (`python build.py --sources src-next
--output-name spice-next`, the same release flags) from the selected commit, runs the `full` suite with both and compares
`next` against `legacy`. Both compilers live in the same checkout, so that they compile the same sources (`src/`) with
the same std, and the paths that they embed are equal. The comparison fails the run if a gated measure of `next` regressed
beyond its threshold. This is the performance budget of `media/specs/compiler-reimplementation.md`, section 6.5. The
artifact is named `benchmark-next`, it never moves the baseline of the nightly runs.

### A/A noise measurement

The manual run in the mode `noise` (input `repetitions`, default 10) builds only the head compiler and runs
`run-benchmarks.py noise` with the `quick` suite. The noise report is written to the job summary and uploaded as the
artifact `benchmark-noise`. It is repeated after changes to the runner or the runner image, and the thresholds in
`benchmarks.toml` are raised, if they do not cover the noise.

## History and visualization

The history is stored in [Bencher](https://bencher.dev): BMF is its native upload format, it supports multiple measures
per benchmark, draws the trend graphs and is free for open-source projects. It can be self-hosted later, if needed.

- The job `Upload to Bencher` of the scheduled runs downloads the artifact `benchmark-nightly` of its run, exports the
  BMF results of the head compiler (`run-benchmarks.py export`) and uploads them with
  `bencher run --branch main --testbed ubuntu-26.04-x86_64 --hash <commit> --adapter json --file bmf.json`. The results
  of the baseline compiler are not uploaded, the previous nightly run uploaded them as its head.
- It also runs, if the benchmark job failed because of a regression, since the results are valid. It does not run, if
  the comparison failed, or for manual runs, which would add points of other branches or commit ranges.
- The CLI is installed with the action `bencherdev/bencher`. The actions of the job are pinned to the commit of a
  release (with the version as comment, which Dependabot updates), since the job handles the API key. The CLI itself
  is the latest release (the `version` input of the action is meant for self-hosted Bencher only), which matches the
  Bencher Cloud API.
- The project is [`spice`](https://bencher.dev/perf/spice) (public). The project API key (`bencher_run_*`, limited to
  uploads) is the repository secret `BENCHER_API_KEY`. Without it, the job is skipped with a notice. The job is
  separate from the benchmark job, so the key is never exposed to the job, that builds and runs the compilers. Within
  the job, only the configuration check and the upload step get the key, not the actions.
- Bencher creates the branch, the testbed, the benchmarks and the measures on the first upload (measures by slug:
  `instructions`, `max-rss`, `file-size`, `wall-time`, `stage-*`, `count-*`). Bencher's own thresholds are not used,
  the check is done by the runner (see design principles).
- The first upload (2026-11-03, [run 41606909244](https://github.com/spicelang/spice/actions/runs/41606909244)) created
  21 benchmarks with 295 metrics in 9 seconds. The testbed got the slug `ubuntu-26-04-x86-64`; its name stays
  `ubuntu-26.04-x86_64`, which `--testbed` matches. `instructions` and `file-size` were matched to Bencher's built-in
  measures, which have their names and units already. The other 18 measures were created with their slug as name and
  the placeholder unit `Measure (units)`.

### Project configuration (`benchmark/bencher-setup.py`)

The names and units of the measures and the plots of the perf page are set by `benchmark/bencher-setup.py`, not in the
Bencher console, so that they are reproducible (e.g. for a self-hosted Bencher) and can be extended with the benchmarks.
It needs a user API key (`bencher_user_*`) in `BENCHER_API_KEY`, since the project key can only upload, and is run
manually after the first nightly upload of a new benchmark or measure. `--dry-run` prints the changes without a key.

- Measures: `max-rss` "Peak Memory" in bytes, `wall-time` "Wall Time" in ns, `stage-*` "Stage: ..." in µs, `count-*`
  "Count: ..." as count. The upload refers to the measures by slug, so the names can change.
- Plots: 17, for the main measures of each benchmark group: compile -O0 and -O2 (instructions, wall time, peak
  memory), runtime (instructions, wall time, peak memory, binary size), self-compile (instructions, wall time, peak
  memory), and for `self-compile/release` the front-end and back-end stage times, the compiler binary size and the IR
  size. The other measures (e.g. the stage times of the compile benchmarks) are on the perf page only. The benchmarks
  of a group are selected by name pattern (e.g. `compile/*/O0-*`), so a new benchmark joins its plots on the next run
  of the script. Plots are matched by title, existing ones are updated.
- A plot holds at most 8 benchmarks and 8 measures (Bencher limit), which is why the compile benchmarks are split by
  optimization level and the 10 stages into front end and back end. The script fails, if a group outgrows the limit.
- Wide-ranging groups (instructions, compile wall times, stage times) use a logarithmic y-axis. The window is one year.
  Only the metric `value` is drawn: Bencher draws the `lower_value` and `upper_value` of the sampled measures (wall
  time, peak memory, stage times) as lines of their own otherwise. A plot with two measures (IR size) gets a y-axis
  per measure, one with more (stage times) a chart per measure.

A stage0 bump changes all compile-time numbers at once. The metadata in `results.json` (artifact of each nightly run)
contains the stage0 version, so that such steps in the graphs can be attributed. BMF has no metadata, so Bencher does not
show it.

## Future work

- Per-stage instruction counts with `callgrind --toggle-collect` on the stage entry functions, which would make the
  stage measures gateable.
- AArch64 runs, in case of architecture-specific regressions.
- A self-hosted runner with a fixed CPU frequency, to gate on wall time.
- More benchmarks, e.g. extracted from real-world Spice projects.

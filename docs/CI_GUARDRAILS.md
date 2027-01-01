# CI guardrails: sizes and benchmarks

The `ci` and `bench` workflows enforce loose size and performance budgets so that
accidental regressions fail CI. The budgets leave room for toolchain differences
and shared-runner noise. Adjust them only when an intentional change moves the
measured numbers, and update this page in the same change.

## Size budgets

`scripts/measure-size.sh` reports the CLI binary, the WASM module and the
`gzip -9` size of the WASM module. It can enforce byte ceilings through three
environment variables:

| Budget | Ceiling | Current local value |
|---|---:|---:|
| `BLOODOAS_MAX_BIN` | 2,000,000 bytes (2 MB) | 1,347,221 bytes (default build, macOS arm64) |
| `BLOODOAS_MAX_WASM` | 1,000,000 bytes (1 MB) | 625,935 bytes |
| `BLOODOAS_MAX_WASM_GZIP` | 400,000 bytes (400 KB) | 223,696 bytes |

The local binary value comes from `blood build -o bloodoas` with Blood 0.0.28,
matching the build command in `ci.yml`. The size-optimized release build
(`--opt s`) measures 1,032,362 bytes on the same machine. The WASM values come
from `scripts/build-wasm.sh` (`--lto full --opt z`), which writes identical copies
to `npm/dist/bloodoas.wasm` and `docs/bloodoas.wasm`. The gzip size uses
`gzip -9 -n` so the header timestamp and filename do not affect the result.

The ceilings are roughly 48 percent above the default binary, 60 percent above
the WASM module and 79 percent above its gzip size. The default Ubuntu build can
differ from macOS, so the binary budget is deliberately wider than the release
build table in [PERFORMANCE_NOTES.md](PERFORMANCE_NOTES.md). `ci.yml` builds the
WASM after the native binary, runs `scripts/measure-size.sh bloodoas` with these
ceilings, and exits nonzero on any breach.

`ci.yml` installs `clang` and `lld` so `wasm-ld` is available for the WASM build.
The script checks that both WASM copies match before reporting sizes.

### Local usage

```sh
blood build -o bloodoas
scripts/build-wasm.sh
BLOODOAS_MAX_BIN=2000000 \
BLOODOAS_MAX_WASM=1000000 \
BLOODOAS_MAX_WASM_GZIP=400000 \
scripts/measure-size.sh bloodoas
```

The script works on macOS and Linux and does not rely on BSD `stat`. Pass
explicit paths as `scripts/measure-size.sh BINARY WASM`, or set `BLOODOAS_BIN`,
`BLOODOAS_WASM` and `BLOODOAS_DOCS_WASM`. When a custom WASM path is given, the
script skips the `docs/bloodoas.wasm` copy check unless `BLOODOAS_DOCS_WASM` is
set. An empty budget variable disables that individual check.

After `blood build --opt s -o bloodoas` and `scripts/build-wasm.sh`, a tight local
check is:

```sh
BLOODOAS_MAX_BIN=1100000 BLOODOAS_MAX_WASM=700000 BLOODOAS_MAX_WASM_GZIP=250000 \
scripts/measure-size.sh bloodoas
```

To change a budget, measure the artifact on a clean `ci` run first, confirm the
growth is intentional, then update the `env` block in `.github/workflows/ci.yml`
and the table above.

## Benchmark thresholds

`bench.yml` is triggered manually with `workflow_dispatch`. After
`bench/run.sh bench/results.md` finishes, `scripts/check-bench.py` parses the
Stripe section of `bench/results.md` and fails when the BloodOAS row exceeds
either ceiling:

| Check | Ceiling | Current local value |
|---|---:|---:|
| BloodOAS Stripe median | 2,000 ms | 166.2 ms |
| BloodOAS Stripe peak RSS | 250 MB | 67.1 MB |

The local values come from the committed `bench/results.md` (Apple M1 Pro,
`--opt s` build, Blood 0.0.28). [SPEED.md](SPEED.md) records a wider observed
range on the same machine, with BloodOAS Stripe medians from 166 to 886 ms, and
[PERFORMANCE_NOTES.md](PERFORMANCE_NOTES.md) records peak RSS from 67.1 to
79.1 MB across recent builds. The 2,000 ms ceiling is about 2.3 times the top of
the documented median range and about 12 times the typical value. The 250 MB
RSS ceiling is about 3.7 times the current value and about 3.2 times the older
79.1 MB build. Both leave wide margin for slower, shared GitHub-hosted runners
and load spikes.

The check prints the measured median and RSS and the ceilings before passing or
failing. If `/usr/bin/time` is unavailable and the results table reports `n/a`
for RSS, the script prints that RSS was not measured and skips the RSS ceiling;
the median ceiling still applies. Petstore is not thresholded because its time
is dominated by process startup.

`bench.yml` passes both ceilings on the command line so the workflow shows the
values in the diff. The script defaults match those values.

### Local usage

```sh
python3 scripts/check-bench.py bench/results.md
python3 scripts/check-bench.py bench/results.md \
  --max-stripe-median-ms 2000 --max-stripe-rss-mb 250
```

To adjust a ceiling, rerun `bench/run.sh` on the slowest runner you care about,
confirm the regression is expected, then update the arguments in
`.github/workflows/bench.yml` and this page. The benchmark results upload step
runs even when the threshold check fails so the measured table remains
available as an artifact.

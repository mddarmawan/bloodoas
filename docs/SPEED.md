# Benchmark method

The numbers in the README and in [`bench/results.md`](../bench/results.md) are produced by
`bench/run.sh`. This page records exactly what was run, so anyone can reproduce or challenge
them.

## Environment

- **Date:** 2027-01-02
- **Machine:** Apple Silicon (macOS arm64, Darwin 27.3.1), 8 cores
- **Toolchain:** Blood 0.0.30, `blood build --opt s -o bench/tools/bloodoas` (matching release builds)

## Tools and commands

| Tool | Version | Where it came from | Timed command |
|---|---|---|---|
| bloodoas | 0.22.0 | built from this checkout with `--opt s` | `bloodoas check base rev` |
| oasdiff | 1.46.0 | `oasdiff_1.46.0_darwin_all.tar.gz` GitHub release | `oasdiff breaking base rev` |
| openapi-changes | 0.6.0 | `openapi-changes_0.6.0_darwin_arm64.tar.gz` GitHub release | `openapi-changes report base rev` |

`bench/fetch_tools.sh` downloads the pinned competitor binaries into `bench/tools/`.

## Inputs

| Pair | Files | Size | What changed |
|---|---|---:|---|
| Petstore fixture | `fixtures/base.yaml` vs `fixtures/revision.yaml` | 1,038 bytes, 4 operations | Two operations and one response removed (bloodoas reports 3 findings) |
| Stripe OpenAPI 3 | `stripe/openapi` `openapi/spec3.json` vs a copy with the first `GET` operation removed | 8,317,513 bytes, 431 paths | One operation removed |

The Stripe revision is generated deterministically by `bench/run.sh` from the downloaded
`stripe-base.json`; neither file is committed to the repository.

## Procedure

1. 3 warmup runs per tool, then 15 timed runs.
2. Wall time is measured with Python `time.perf_counter()` around `subprocess.run`, with stdout
   and stderr discarded. We report median, mean and minimum.
3. Peak RSS is one run wrapped in `/usr/bin/time -l` (macOS; `maximum resident set size` in
   bytes) or `/usr/bin/time -v` (Linux; kbytes).
4. Binary size is the size of the executable on disk.

## Caveats

- **Different rule sets.** `bloodoas` implements 72 rules and prints a text or JSON report;
  `oasdiff breaking` implements a much larger rule catalogue; `openapi-changes report` emits a JSON
  report from its own engine. The table compares the cost of loading and analyzing the same two
  documents with each tool's natural command, not identical work.
- **Numbers vary between runs.** Medians on this machine have ranged from 166 to 886 ms for
  BloodOAS, 1463 to 2365 ms for oasdiff and 674 to 1089 ms for openapi-changes on the Stripe spec,
  and from 3.2 to 6.3 ms for BloodOAS on the Petstore fixture. One 0.4.0 run had openapi-changes
  slightly ahead of BloodOAS on the Stripe spec (689 vs 722 ms). The 0.5.0 build added two rules
  and still got faster there because all schema checks now share one traversal of the operation
  list. The 0.6.0 build added `allOf` merging, 0.7.0 added path template matching plus caching of
  schema checks per operation, 0.8.0 changed only output handling, 0.9.0 added two rules, 0.10.0
  was a display-name and version rollover, 0.11.0 added the WebAssembly exports for the npm
  package, 0.12.0 adds `media-type-removed` and the playground, 0.12.1 cleans the npm package
  metadata and adds TypeScript declarations, 0.13.0 adds external `$ref` bundling, 0.13.1 changes
  only release publishing, 0.14.0 adds ten rules (23 total), 0.15.0 adds nested, array item and
  union schema traversal plus a memoized structural equality pass, 0.16.0 adds six rules (30 total)
  plus parameter `content` schema support, 0.17.0 adds six rules (36 total) for response header
  schemas, discriminator mappings and OAuth2 flows and scopes, plus response range coverage,
  0.18.0 adds three rules (39 total) for security credentials and endpoints and response header
  enums, 0.19.0 adds eleven rules (50 total), deterministic path pairing, bundled/inline ref
  rebasing, Windows x64 builds and the VS Code extension, 0.20.0 adds eight rules (58 total) plus
  borrowed-view schema traversal and size-optimized release/WASM builds, and 0.21.0 adds eight
  rules (66 total), `schemaVersion: 1` JSON reports, golden format tests and CI guardrails. Peak
  RSS on Stripe moved from 68.4 MB up to 79.1 MB during rule growth and dropped to 67.1 MB in
  0.20.0 (68.2 MB in 0.21.0, 68.1 MB in 0.22.0); release binaries built with `--opt s` are 0.90 MB
  in 0.22.0 after the Blood 0.0.30 toolchain upgrade, and WASM built with `--lto full --opt z` is
  550 KB (194 KB gzip). The 0.21.0 run was slower for all three tools (oasdiff 1950.6 ms,
  openapi-changes 1058.7 ms) while BloodOAS measured 238.1 ms; 0.22.0 adds six rules (72 total)
  and measures 200.7 ms on Stripe. Rerun `bench/run.sh` to see numbers for your machine and load.
- **Exit codes differ by design.** `bloodoas check` exits 1 when breaking changes reach `fail_on`
  (default `error`). `oasdiff breaking` exits 0 unless `--fail-on` is passed; `openapi-changes
  report` exits 0. Timings measure analysis, not failure policy.
- **Warm page cache.** Specs are read from disk on every run; warmups leave them in the OS page
  cache.
- **Only three tools.** `openapi-diff` (JVM) and `apibreak` (Node.js) are not included because they
  require a JVM or Node runtime to be installed. Their install footprint is the main difference;
  no time claim is made for them here.
- **One machine, one session.** Ratios are not a claim about every workload or dataset.

## Reproduce

```sh
bench/run.sh                 # builds bloodoas, fetches tools, downloads Stripe spec, writes bench/results.md
python3 bench/make_stats.py  # regenerates docs/pictures/stats-{light,dark}.svg from bench/results.md
```

Raw output from the run shown in the README:

```text
### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.22.0 | 3.7 | 3.7 | 3.4 | 2.1 | 0.90 | 1 |
| oasdiff | oasdiff version 1.46.0 | 12.9 | 13.4 | 12.1 | 22.1 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 28.6 | 28.7 | 27.5 | 37.1 | 56.34 | 0 |

### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.22.0 | 200.7 | 202.1 | 197.5 | 68.1 | 0.90 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1569.4 | 1560.6 | 1489.3 | 702.4 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 767.4 | 776.0 | 727.0 | 626.9 | 56.34 | 0 |
```

# Performance and size notes

Investigation and changes made on top of BloodOAS 0.19.0 (50 rules). These notes are the
supporting measurements for the optimizer, build flag and size tracking work. The public
benchmark method stays in [SPEED.md](SPEED.md); `README.md` and `bench/results.md` are unchanged.

## Environment

- Date: 2027-01-01
- Machine: Apple M1 Pro, macOS 27.3.1 arm64, 8 cores
- Toolchain: Blood 0.0.28
- Corpus: `bench/run.sh` input, `bench/corpus/stripe-base.json` (8,317,513 bytes, 431 paths)
  with the first `GET` operation removed as `stripe-revision.json`
- Timings use `subprocess` wall time with stdout and stderr discarded. Peak RSS comes from
  `/usr/bin/time -l`. Medians use 15 runs after 3 warmups for `bench/run.py`, 21 runs for the
  Stripe variant table and 41 runs for Petstore.

## Results

### Check performance and memory

| Build | Petstore median | Stripe median | Stripe min | Stripe peak RSS | Binary |
|---|---:|---:|---:|---:|---:|
| 0.19.0 baseline, default build | 3.7 ms | 549.0 ms | 546.1 ms | 79.1 MB | 1.24 MB |
| source changes, default build | 3.3 ms | 150.2 ms | 145.5 ms | 67.2 MB | 1.22 MB |
| source changes, `--opt s` build | 3.1 ms | 160.6 ms | 159.3 ms | 67.2 MB | 0.95 MB |

The baseline row is the 0.19.0 build measured with `bench/run.py` in this session. A separate
interleaved run on the same machine gave 548.7 ms median for the baseline and 150.1 ms for the
final default build on Stripe. Medians on this machine move by a few percent with load, so treat
differences under roughly 5 percent as noise.

The Stripe median dropped from about 549 to 150 ms, roughly 3.6x faster. Peak RSS fell from
79.1 to 67.2 MB. Petstore is dominated by process startup and stays in the 3 ms range.

Allocations measured by `blood profile --release --alloc` on the Stripe pair:

| Metric | 0.19.0 baseline | after changes |
|---|---:|---:|
| heap allocations | 7.68 M | 0.65 M |
| allocated bytes | 913.7 MiB | about 148 MiB |
| buffer copies | 2.83 M | 3 |

### Binary and WASM sizes

Desktop binary on macOS arm64 (host build, default compiler environment):

| Flags | Bytes | gzip -9 bytes | Stripe median |
|---|---:|---:|---:|
| default (`--opt 3`) | 1,281,136 | 613,336 | 150.1 ms |
| `--opt s` | 999,303 | 493,859 | 158.8 ms |
| `--opt z` | 869,767 | 455,973 | 173.9 ms |
| `--lto full` | 1,262,538 | 605,957 | 145.1 ms |
| `--lto full --opt s` | 965,474 | 475,693 | 154.9 ms |
| `--lto full --opt z` | 769,826 | 414,232 | 188.0 ms |

WASM build (`--emit cdylib --target wasm32-unknown-unknown`):

| Flags | Bytes | gzip -9 bytes | Check JSON median in Node |
|---|---:|---:|---:|
| 0.19.0 baseline (`--opt 3`) | 955,063 | 342,686 | 754.8 ms |
| current source, `--opt 3` | 928,392 | 326,116 | not timed |
| `--opt s` | 710,822 | 262,697 | 225.5 ms |
| `--opt z` | 606,287 | 224,813 | 229.9 ms |
| `--lto full --opt z` | 571,856 | 208,927 | 212.9 ms |

The WASM timing is `bloodoas_check_json` on the same Stripe pair through `npm/lib/index.js`,
median of 5 runs after 2 warmups in Node. The WASM build also carries the source speedup, so
the size-optimized build is faster than the old `--opt 3` build.

## What changed

### `schema.blood` and `check.blood`

`blood profile --release --lines --alloc` showed the baseline was allocator bound: 7.68 M
allocations and 2.83 M buffer copies for one Stripe check. Most of the cost was `Value` cloning
in schema traversal and pointer lookups, plus repeated linear scans of the 431-entry `paths` map.

Changes:

- Added read-only view helpers in `schema.blood`: `pointer_view`, `resolve_pointer_view`,
  `resolve_ref_node`, `node_ref_ptr`, `operation_view`. They mirror the existing pointer
  semantics (including `~0`/`~1` escaping, array indexes, `$$ref` chains and the 32-hop limit)
  without cloning intermediate maps or target nodes.
- Reworked `collect_schemas`, `collect_parameters`, `effective_properties`, `effective_required`
  and `items_schema_ptr` to traverse existing views directly and to resolve `$ref` only when a
  node actually has a `$$ref`. The public function signatures and returned pointers are the same.
- Reworked the schema equality walk to compare views, added node-based variants
  `effective_properties_at` and `effective_required_at`, and added a fast path for pointers
  under `/components/` and `/x-bloodoas-bundle/` when those top-level sections are equal.
- Replaced cloned `map_get` reads with borrowed `map_lookup` reads in `check.blood`, and updated
  the response, header, media type and root schema rules to use views from the operation they
  already looked up. Findings, subjects, pointers and rule ordering are unchanged.
- `bundle.blood` was not changed.

### Build flags

- `scripts/build-wasm.sh` now builds with `--lto full --opt z`. This is the smallest and
  fastest tested WASM configuration. `npm/dist/bloodoas.wasm` and `docs/bloodoas.wasm` were
  rebuilt and are byte-identical.
- `.github/workflows/release.yml` now builds release binaries with `--opt s` on Unix and
  Windows. This cuts the CLI binary by about 23 percent on macOS (1.22 MB to 0.95 MB) while
  keeping the improved check speed. `--lto full --opt s` is smaller and faster still, but full
  LTO needs `ld.lld` on Linux and was not verified on the Windows runner, so it is left as an
  option in the table above rather than adopted in the workflow.

## Compiler ceiling

`blood build --help` has no strip or size flag beyond `--opt`, `--lto`, `--symbols` and target
CPU selection. On macOS the 1.22 MB default binary still contains the runtime source location
and blame sections: `__blood_loc` (about 38 KB) and `__blood_blame` (about 39 KB), plus
`__cstring` (about 54 KB). Stripping after the fact did not remove these sections or shrink the
file; it only invalidated the code signature. `--symbols` grows the binary to about 1.83 MB.
`BLOOD_CPU=generic` does not affect these metadata sections. The practical size levers are
therefore `--opt s` or `--opt z` and LTO, recorded in the tables above.

## Tracking sizes

Run `scripts/measure-size.sh` after building `bloodoas` and rebuilding the WASM copies:

```sh
blood build --opt s -o bloodoas
scripts/build-wasm.sh
scripts/measure-size.sh bloodoas
```

The script prints binary, WASM and gzip sizes, checks that the two WASM copies match, and can
enforce byte budgets through `BLOODOAS_MAX_BIN`, `BLOODOAS_MAX_WASM` and
`BLOODOAS_MAX_WASM_GZIP`. Explicit paths can be passed as `scripts/measure-size.sh BINARY WASM`
or through `BLOODOAS_BIN`, `BLOODOAS_WASM` and `BLOODOAS_DOCS_WASM`. CI runs the script with
generous budgets (`BLOODOAS_MAX_BIN=2000000`, `BLOODOAS_MAX_WASM=1000000`,
`BLOODOAS_MAX_WASM_GZIP=400000`) after building the default binary and rebuilding WASM; see
[CI_GUARDRAILS.md](CI_GUARDRAILS.md) for the measured values and benchmark thresholds.

A tighter check for a size-optimized local build:

```sh
BLOODOAS_MAX_BIN=1100000 BLOODOAS_MAX_WASM=700000 BLOODOAS_MAX_WASM_GZIP=250000 \
  scripts/measure-size.sh bloodoas
```

## Validation

All commands pass after the changes:

```sh
blood check
blood lint
blood test
cd npm && npm test
```

`blood test` reports 131 passed, 0 failed. The npm smoke test passes against the rebuilt WASM.
Differential checks compared the old binary and WASM against the new ones for every fixture pair
across text, JSON, SARIF, Markdown and GitHub output formats plus `fix` output, and for the
Stripe pair in text and JSON. Outputs and exit codes matched in every case. The rebuilt WASM
matched the previous WASM's check and fix JSON for 21 fixture pairs including Stripe.

## Suggested README and SPEED wording

Numbers for the public tables can stay in the same format. Suggested updates for the maintainer
to apply while integrating:

- Binary size: replace 1.24 MB with 1.22 MB for the default build, or 0.95 MB for release
  builds using `--opt s`.
- WASM size: 955 KB (343 KB gzip) becomes 572 KB (209 KB gzip) after `scripts/build-wasm.sh`.
- Stripe row: bloodoas median about 150 ms, peak RSS about 67 MB. Petstore median about 3.3 ms.
- SPEED.md caveat paragraph: add a sentence that 0.19.0's follow-up schema traversal work moved
  schema scanning to borrowed views, cutting Stripe check time by about 3.6x and peak RSS from
  about 79 MB to 67 MB, and that release binaries now use `--opt s` (about 0.95 MB) while the
  WASM build uses `--lto full --opt z` (about 572 KB, 209 KB gzip).

## Blood 0.0.30 toolchain upgrade

Measured on 2027-01-02 on the environment above after moving `package.blood` and the locked
`yaml` dependency from Blood 0.0.28 to 0.0.30. No source files changed. Builds used the same
commands: default and `--opt s` native binaries, and `scripts/build-wasm.sh` for WASM
(`--lto full --opt z`).

| Artifact / metric | Blood 0.0.28 | Blood 0.0.30 | Change |
|---|---:|---:|---:|
| Native binary, default | 1,429,837 bytes | 1,213,021 bytes | -15.2% |
| Native binary, `--opt s` | 1,098,471 bytes | 915,095 bytes | -16.7% |
| WASM | 692,152 bytes | 524,657 bytes | -24.2% |
| WASM, gzip -9 | 242,258 bytes | 185,752 bytes | -23.3% |
| Petstore check median (41 runs) | 3.4 ms | 3.3 ms | within noise |
| Stripe check median (21 runs) | 195.7 ms | 194.1 ms | within noise |
| Stripe peak RSS (median of 5) | 67.9 MB | 67.7 MB | within noise |

Runs interleaved the two `--opt s` binaries after warmups. Stripe samples ranged from about 190
to 205 ms and peak RSS from 67.6 to 68.2 MB for both toolchains, so the timing and memory
differences are noise. Outputs matched byte for byte on all 26 fixture and Stripe pairs across
text, JSON, SARIF, GitHub and Markdown reports and `fix` YAML, and on the WASM `check_json`,
`fix_yaml` and `rules_json` exports. `blood test` passed 151 tests, `blood lint` reported 0
findings, and `cd npm && npm test` passed with the rebuilt WASM.

# bloodoas

**Catch breaking OpenAPI changes before your clients do — explain them, and fix them.**

`bloodoas` compares a base OpenAPI spec with a revision, reports changes that break existing
clients, and can write a backward-compatible revision for you. It is a single native binary
written in [Blood](https://github.com/anomalyco/blood), reads YAML or JSON, and never uploads
your specs anywhere.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/stats-dark.svg">
    <img src="docs/pictures/stats-light.svg" width="100%" alt="bloodoas checks the Petstore fixture in 4.0 ms and the 8.3 MB Stripe spec in 584 ms, uses 74.9 MB peak memory and ships as a 0.56 MB binary: 4.0x, 3.4x, 9.0x and 68x better than oasdiff.">
  </picture>
</p>

<p align="center">
  Measured on macOS arm64 against oasdiff 1.46.0 and openapi-changes 0.6.0 &nbsp;·&nbsp;
  <a href="docs/SPEED.md">Benchmark method</a> &nbsp;·&nbsp;
  <code>bench/run.sh</code> reproduces it
</p>

> **Status: early (0.2.0).** Five rules, `check` / `explain` / `fix` / `rules` commands, a policy
> file, 32 tests, and a reproducible benchmark against `oasdiff` and `openapi-changes`.
> See [Roadmap](#roadmap) for what is not here yet.

## Why another OpenAPI diff tool?

Mature tools already report breaking changes (`oasdiff`, `openapi-changes`, `openapi-diff`,
`apibreak`). `bloodoas` starts from the step after detection, and it is fast and tiny:

| Step | What `bloodoas` does |
|---|---|
| **Detect** | Focused rules with zero-config defaults and a repo-local policy file |
| **Explain** | `bloodoas explain <rule>` says what changed, why clients break and how to fix it, with an example |
| **Fix** | `bloodoas fix` rewrites the *revision* so it stays backward-compatible: restores removed operations, path parameters, responses and response properties, makes newly required request fields optional again, and reverts changed property types |
| **Stay offline** | One static binary, no runtime, no network calls, no telemetry |

## How it stacks up

Numbers below come from [`bench/results.md`](bench/results.md) (macOS arm64) or from each
project's own docs. Method, inputs and caveats: [`docs/SPEED.md`](docs/SPEED.md).

| | **bloodoas** | [oasdiff](https://github.com/oasdiff/oasdiff) 1.46.0 | [openapi-changes](https://github.com/pb33f/openapi-changes) 0.6.0 |
|---|---|---|---|
| **Written in / runtime** | **Blood · single native binary** | Go · single binary | Go · single binary |
| **Binary size** | **0.56 MB** | 37.9 MB | 56.3 MB |
| **Petstore fixture (median)** | **4.0 ms** | 15.8 ms | 34.9 ms |
| **Stripe spec, 8.3 MB (median)** | **584 ms** | 1959 ms | 871 ms |
| **Peak memory on Stripe** | **74.9 MB** | 670 MB | 646 MB |
| **Writes a backward-compatible revision** | **Yes — `bloodoas fix`** | No | No |
| **Per-rule explanation offline** | **Yes — `bloodoas explain`** | Hosted docs | Docs and rules file |
| **Policy file in your repo** | **`bloodoas.yaml`** | `.oasdiff.yaml` | `changes-rules.yaml` |
| **License** | Apache-2.0 | Apache-2.0 | Apache-2.0 |

The rule sets are not identical (5 focused rules here versus a much larger catalogue there); see
the caveats in [docs/SPEED.md](docs/SPEED.md). What sets `bloodoas` apart is the second half of
the job: it does not just flag a break, it explains why clients break and writes the fixed spec
for you.

## Benchmark

Measured with [`bench/run.sh`](bench/run.sh) on macOS arm64 (Apple Silicon), 15 runs after 3
warmups; peak RSS from `/usr/bin/time`. Raw output: [`bench/results.md`](bench/results.md);
method, inputs and caveats: [`docs/SPEED.md`](docs/SPEED.md). The cards at the top are generated
from the same results file by `python3 bench/make_stats.py`.

| Spec pair | bloodoas | oasdiff 1.46.0 | openapi-changes 0.6.0 |
|---|---:|---:|---:|
| Petstore fixture (1 KB, 4 operations) — median | **4.0 ms** | 15.8 ms | 34.9 ms |
| Stripe OpenAPI 3 (8.3 MB, 431 paths) — median | **584 ms** | 1959 ms | 871 ms |
| Stripe — peak RSS | **74.9 MB** | 670.5 MB | 645.5 MB |
| Binary size | **0.56 MB** | 37.88 MB | 56.34 MB |

The tools do not run identical rule sets: `oasdiff breaking` and `openapi-changes report`
implement different checks and output formats. The table compares the cost of loading and
analyzing the same two documents on one machine; reproduce it with `bench/run.sh`.

## Try it in 30 seconds

```sh
blood build -o bloodoas
./bloodoas check fixtures/base.yaml fixtures/revision.yaml
./bloodoas explain operation-removed
./bloodoas fix fixtures/base.yaml fixtures/revision.yaml -o fixed.yaml
./bloodoas check fixtures/base.yaml fixed.yaml   # clean again
```

```text
BREAKING  operation-removed  POST /pets
  Operation POST /pets was removed; clients that call it will get 404 or 405. Run `bloodoas fix` to restore it.
  details: bloodoas explain operation-removed

BREAKING  operation-removed  GET /pets/{id}
  Operation GET /pets/{id} was removed; clients that call it will get 404 or 405. Run `bloodoas fix` to restore it.
  details: bloodoas explain operation-removed

BREAKING  response-removed  DELETE /pets/{id} response 404
  Response '404' of DELETE /pets/{id} was removed; clients that handle it lose the documented contract. Run `bloodoas fix` to restore it.
  details: bloodoas explain response-removed

3 finding(s): 3 error(s), 0 warning(s)
result: failing (fail_on=error)            → exit 1
```

Schema rules work on `$ref` schemas, inline schemas and array items:

```sh
./bloodoas check fixtures/users-base.yaml fixtures/users-revision.yaml
# 6 findings: 2 required-request-field-added, 2 response-property-removed, 2 property-type-changed
```

## Commands

```text
bloodoas check <base> <revision> [--fail-on error|warn|never] [--config FILE] [--format text|json]
bloodoas fix <base> <revision> -o <out>      write a backward-compatible revision
bloodoas fix <base> <revision> --dry-run     show what would be fixed
bloodoas explain [<rule-id>]                 explain a rule, or list the rules
bloodoas rules [--json]                      list rules; JSON with --json
```

- Specs may be **YAML or JSON** (OpenAPI 3.x).
- Exit codes: `0` clean / fixed, `1` breaking changes found, `2` usage or parse error.
- `check --json` prints one compact JSON document. Schema findings include `field` and a JSON
  `pointer` into the revision:

  ```json
  {"ok":false,"fail_on":"error","summary":{"total":1,"errors":1,"warnings":0},
   "findings":[{"rule":"property-type-changed","severity":"error","path":"/users","method":"get",
                "response":"200","field":"id",
                "pointer":"/components/schemas/User/properties/id",
                "subject":"GET /users response 200 property 'id' type changed (string -> integer)",
                "message":"..."}]}
  ```

- `check` loads `./bloodoas.yaml` when present; `--config FILE` picks another file.

## Rules

| Rule | Severity | Reports | `fix` does |
|---|---|---|---|
| `operation-removed` | error | An operation (HTTP method on a path) from the base spec is missing in the revision | Restores the operation from the base spec, plus path-level `parameters` when the path item survived |
| `response-removed` | error | A documented response status code of an existing operation is missing in the revision | Restores the response entry from the base spec |
| `required-request-field-added` | error | A request body schema requires a property in the revision that was optional (or absent) in the base spec | Removes the property from the schema's `required` list, making it optional again |
| `response-property-removed` | error | A property of a response body schema in the base spec is missing from the revision | Copies the property definition back into the response schema and restores `required` membership |
| `property-type-changed` | error | A property present in both specs changed its `type` in a request or response body schema | Restores the base spec's `type` on the property schema |

Run `./bloodoas explain <rule-id>` for the full explanation and example.

Schema rules resolve local `$ref` chains and look through array `items` (so `GET /pets` returning
an array of `Pet` is checked like an object response). They inspect direct `properties` maps only:
schemas composed with `allOf`/`oneOf`/`anyOf`, external refs and nested object properties are not
checked yet, and matching is exact on path, lowercase method, media type and status code — which
keeps false positives low.

## Policy file

```yaml
# bloodoas.yaml — commit it next to your spec
fail_on: error        # error | warn | never

rules:
  operation-removed: error   # error | warn | off
  response-removed: error
  required-request-field-added: error
  response-property-removed: error
  property-type-changed: error
```

## Use it in your repository

- **GitHub Action** — see [`action.yml`](action.yml). It downloads the pinned release binary for
  the runner, runs `check`, and fails the job on breaking changes without uploading specs:

  ```yaml
  - uses: actions/checkout@v7
  - run: git fetch --depth=1 origin ${{ github.base_ref }}
  - uses: mddarmawan/bloodoas@v0.2.0
    with:
      base: origin/${{ github.base_ref }}:openapi.yaml
      revision: openapi.yaml
  ```

- **Binary** — `blood build -o bloodoas` produces a self-contained executable (about 0.6 MB on
  macOS arm64). Tagging `v*` runs the [release workflow](.github/workflows/release.yml), which
  builds `bloodoas-linux-x64`, `bloodoas-linux-arm64` and `bloodoas-macos-arm64` and attaches them
  to the GitHub release the action downloads.
- **WASM / npm** — the string-in/string-out entry points (`check_json`, `fix_yaml`) live in
  [`wasm.blood`](wasm.blood); publishing an npm package and browser playground is planned.

## Build and develop

Requirements: Blood `0.0.28` (pinned in `package.blood`) and Clang 16+.

```sh
blood check          # type/effect check
blood lint           # lint
blood test           # 32 tests: model round trips, pointers, rules, fixes, CLI on MemFs
blood build -o bloodoas
bench/run.sh         # reproducible benchmark (downloads oasdiff/openapi-changes/Stripe spec)
python3 bench/make_stats.py  # redraw docs/pictures/stats-{light,dark}.svg from bench/results.md
```

Project layout:

| Path | Role |
|---|---|
| `value.blood` | Document model, YAML/JSON parsing (pure-Blood `yaml` package) and YAML/JSON emission |
| `pointer.blood` | JSON Pointer helpers and local `$ref` resolution |
| `schema.blood` | Request/response schema discovery for an operation, common-operation matching |
| `rules.blood` | Rule metadata, severities, findings |
| `policy.blood` | `bloodoas.yaml` parsing and `fail_on` logic |
| `check.blood` | Rule checks and the auto-fix engine |
| `format.blood` | Text and JSON output |
| `cli.blood` | Argument parsing and `main` |
| `wasm.blood` | String-in/string-out entry for a future WASM/npm build |
| `fixtures/` | Petstore and Users base/broken/clean specs used by tests and demos |
| `bench/` | Benchmark harness (`run.sh`, `run.py`, `fetch_tools.sh`, `make_stats.py`, `results.md`) |
| `docs/` | Methodology ([`SPEED.md`](docs/SPEED.md)) and generated stat graphics (`pictures/`) |

## Roadmap

- **More rules**: parameter required/removed, enum values removed, nullable changed, request
  property removed, response code added variants, `allOf`/`oneOf` schema composition.
- **Sharper matching**: normalize path templates (`/pets/{id}` vs `/pets/{petId}`), resolve
  external `$ref`, compare bundled and unbundled specs as equal.
- **Workflow**: `bless` file for documented, expiring intentional breaks; SARIF output for PR
  annotations; GitHub inline annotations; PR summary comments.
- **Distribution**: npm/WASM package and playground, pre-commit hook, Windows binary.

Known limitations: `fix` emits YAML (valid for JSON inputs too) and does not preserve comments;
external `$ref`s are left unresolved.

## License

[Apache-2.0](LICENSE).

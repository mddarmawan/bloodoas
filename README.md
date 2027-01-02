# BloodOAS

[![npm](https://img.shields.io/npm/v/bloodoas)](https://www.npmjs.com/package/bloodoas)
[![release](https://img.shields.io/github/v/release/mddarmawan/bloodoas)](https://github.com/mddarmawan/bloodoas/releases)
[![ci](https://github.com/mddarmawan/bloodoas/actions/workflows/ci.yml/badge.svg)](https://github.com/mddarmawan/bloodoas/actions/workflows/ci.yml)

**Find breaking OpenAPI changes, see why they break clients, and get a fixed spec.**

BloodOAS compares a base OpenAPI spec with a revision, reports changes that break existing
clients, and can write a backward-compatible revision for you. It is a single native binary
written in [Blood](https://github.com/anomalyco/blood), reads YAML or JSON, and never uploads
your specs anywhere.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/stats-dark.svg">
    <img src="docs/pictures/stats-light.svg" width="100%" alt="BloodOAS checks the Petstore fixture in 3.7 ms and the 8.3 MB Stripe spec in 201 ms, uses 68.1 MB peak memory and ships as a 0.90 MB binary: 3.5x, 7.8x, 10.3x and 42x better than oasdiff.">
  </picture>
</p>

<p align="center">
  Measured on macOS arm64 against oasdiff 1.46.0 and openapi-changes 0.6.0 &nbsp;·&nbsp;
  <a href="docs/SPEED.md">Benchmark method</a> &nbsp;·&nbsp;
  <code>bench/run.sh</code> reproduces it
</p>

> **Status: early (0.22.0).** Seventy-two rules, `check` / `explain` / `fix` / `bless` / `rules`
> commands, specs from files or git refs, multi-file specs with external `$ref` bundling, `allOf`
> schema composition, path template normalization, a policy file, `bloodoas.bless.yaml` for
> accepted breaks with an expiry, text/JSON/SARIF/GitHub/Markdown output, PR comments from the
> GitHub Action, curl, Homebrew, PowerShell, Scoop, npm (WASM) and VS Code installs, a browser playground, 153 tests, and a
> reproducible benchmark against `oasdiff` and `openapi-changes`. See [Roadmap](#roadmap) for what
> is not here yet.

## Install

```sh
# curl installer: macOS arm64, Linux x64 and arm64
curl -fsSL https://raw.githubusercontent.com/mddarmawan/bloodoas/main/install.sh | sh

# npm (WASM build for Node.js and browsers: check, fix, explain, rules)
npx bloodoas check base.yaml openapi.yaml

# Homebrew tap: macOS arm64, Linux x64 and arm64
brew install mddarmawan/tap/bloodoas

# PowerShell installer (Windows x64): verifies SHA-256 and installs to %LOCALAPPDATA%\Programs\bloodoas\bin
pwsh -NoProfile -ExecutionPolicy Bypass -File .\install.ps1

# Scoop (Windows x64): manifest lives in this repository and is not in a bucket yet
scoop install https://raw.githubusercontent.com/mddarmawan/bloodoas/main/packaging/scoop/bloodoas.json
```

Scoop installs `bloodoas` from `packaging/scoop/bloodoas.json`. WinGet manifests for
`mddarmawan.BloodOAS` are drafted in `packaging/winget/` and are not yet in the `winget-pkgs`
community repository; see [`packaging/README.md`](packaging/README.md) for local validation and
publication status.

Try the [browser playground](https://mddarmawan.github.io/bloodoas/playground.html): paste two specs
and get findings plus a fixed revision, with everything running client-side in WebAssembly.

The npm package lives at [npmjs.com/package/bloodoas](https://www.npmjs.com/package/bloodoas). Release
binaries and the npm tarball are attached to each
[release](https://github.com/mddarmawan/bloodoas/releases/latest). Windows x64 binaries are
published as `bloodoas-windows-x64.exe` with an entry in `SHA256SUMS.txt`; see
[`docs/WINDOWS.md`](docs/WINDOWS.md) for Windows installation, usage and the PowerShell installer.
Releases published before the Windows build job was added do not include the Windows asset, so pass
`version` to the GitHub Action with a release that includes it. Building from source takes one
command: `blood build -o bloodoas` (on Windows use `blood build --target windows-x64 -o bloodoas-windows-x64.exe`).
The [demo repository](https://github.com/mddarmawan/bloodoas-demo) runs the GitHub Action next to
`oasdiff` and `openapi-changes` on real pull requests.

## VS Code diagnostics

The VS Code extension lives in [`editors/vscode/`](editors/vscode/README.md). It compares an open
or saved OpenAPI YAML/JSON file against the same path at a git base ref and publishes BloodOAS
findings in the Problems panel, with the rule id and message, approximate line locations, and an
**Output** channel named `BloodOAS`.

```sh
cd editors/vscode
code --extensionDevelopmentPath="$PWD" /path/to/your/api-repo
# or package and install
npm run package:vsix
code --install-extension bloodoas-vscode-0.22.0.vsix
```

The extension is tested and packaged by `.github/workflows/vscode-extension.yml`. Publishing to
the Visual Studio Marketplace and Open VSX is separate from CLI releases and documented in
[`editors/vscode/PUBLISHING.md`](editors/vscode/PUBLISHING.md).

The extension needs the native `bloodoas` CLI (0.22.0 or compatible) and `git` on `PATH`. The npm
WebAssembly CLI does not support git refs or policy/bless files. Settings: `bloodoas.path`
(default `bloodoas`), `bloodoas.failOn` (default `error`), `bloodoas.baseRef` (default `HEAD`).
Commands: **BloodOAS: Check Current File**, **BloodOAS: Fix Against Base Ref** (dry-run preview
and confirmation before rewriting the file as YAML), and **BloodOAS: Clear Diagnostics**. Checks
run on open, debounced save, settings change and manual command; new or untracked files show no
diagnostics. Locations are approximate because BloodOAS reports JSON Pointers rather than
line/column; see [`editors/vscode/README.md`](editors/vscode/README.md) for limitations and tests
(`cd editors/vscode && node --test`, with `BLOODOAS_BIN` set to include the real-CLI integration
test).

## What BloodOAS adds

Mature tools already report breaking changes (`oasdiff`, `openapi-changes`, `openapi-diff`,
`apibreak`). BloodOAS covers the step after detection, and it is fast and tiny:

| Step | What BloodOAS does |
|---|---|
| **Detect** | Focused rules with zero-config defaults and a repo-local policy file |
| **Explain** | `bloodoas explain <rule>` says what changed, why clients break and how to fix it, with an example |
| **Fix** | `bloodoas fix` rewrites the *revision* so it stays backward-compatible: restores removed operations, path parameters, responses, response headers, request bodies, properties, security schemes and security requirements, makes newly required request fields optional again, and reverts changed types, formats, constraints, enum restrictions and `additionalProperties` |
| **Stay offline** | One static binary, no runtime, no network calls, no telemetry |

## How it stacks up

Numbers below come from [`bench/results.md`](bench/results.md) (macOS arm64) or from each
project's own docs. Method, inputs and caveats: [`docs/SPEED.md`](docs/SPEED.md).

| | **BloodOAS** | [oasdiff](https://github.com/oasdiff/oasdiff) 1.46.0 | [openapi-changes](https://github.com/pb33f/openapi-changes) 0.6.0 |
|---|---|---|---|
| **Written in / runtime** | **Blood, single native binary** | Go, single binary | Go, single binary |
| **Binary size** | **0.90 MB** | 37.9 MB | 56.3 MB |
| **Petstore fixture (median)** | **3.7 ms** | 12.9 ms | 28.6 ms |
| **Stripe spec, 8.3 MB (median)** | **201 ms** | 1569 ms | 767 ms |
| **Peak memory on Stripe** | **68.1 MB** | 702 MB | 627 MB |
| **Writes a backward-compatible revision** | **Yes (`bloodoas fix`)** | No | No |
| **Per-rule explanation offline** | **Yes (`bloodoas explain`)** | Hosted docs | Docs and rules file |
| **Accept a break with reason + expiry** | **Yes (`bloodoas bless`)** | Ignore list | Rules file |
| **Policy file in your repo** | **`bloodoas.yaml`** | `.oasdiff.yaml` | `changes-rules.yaml` |
| **License** | Apache-2.0 | Apache-2.0 | Apache-2.0 |

The rule sets are not identical (72 focused rules here versus a much larger catalogue there);
see [`docs/RULE_COVERAGE.md`](docs/RULE_COVERAGE.md) for the full mapping and gap analysis
against oasdiff 1.46.0's checks, and the caveats in [docs/SPEED.md](docs/SPEED.md). After flagging
a break, BloodOAS explains why clients break and writes the fixed spec for you.

## Benchmark

Measured with [`bench/run.sh`](bench/run.sh) on macOS arm64 (Apple Silicon), 15 runs after 3
warmups; peak RSS from `/usr/bin/time`. Raw output: [`bench/results.md`](bench/results.md);
method, inputs and caveats: [`docs/SPEED.md`](docs/SPEED.md). The cards at the top are generated
from the same results file by `python3 bench/make_stats.py`.

| Spec pair | BloodOAS | oasdiff 1.46.0 | openapi-changes 0.6.0 |
|---|---:|---:|---:|
| Petstore fixture (1 KB, 4 operations), median | **3.7 ms** | 12.9 ms | 28.6 ms |
| Stripe OpenAPI 3 (8.3 MB, 431 paths), median | **200.7 ms** | 1569.4 ms | 767.4 ms |
| Stripe, peak RSS | **68.1 MB** | 702.4 MB | 626.9 MB |
| Binary size | **0.90 MB** | 37.88 MB | 56.34 MB |

The tools do not run identical rule sets: `oasdiff breaking` and `openapi-changes report`
implement different checks and output formats. The table compares the cost of loading and
analyzing the same two documents on one machine; reproduce it with `bench/run.sh`. Medians move
between runs: on this machine the Stripe figure has ranged from 166 to 886 ms for BloodOAS, 1463
to 2365 ms for oasdiff and 674 to 1089 ms for openapi-changes, and BloodOAS has ranged from 3.2
to 6.3 ms on the Petstore fixture. The 0.14.0 run was faster than the noisy 0.13.1 run on the
same machine. 0.15.0 adds nested, array item and union schema traversal plus a memoized
structural equality pass. 0.16.0 adds six rules and parameter content support, and 0.17.0 adds
six more rules for headers, discriminator mappings and OAuth2 flows plus response range coverage;
the binary grows to 1.10 MB and Stripe runs in 423 ms in that run. 0.18.0 adds three more rules
for security credentials and endpoints and response header enums; the binary grows to 1.11 MB and
Stripe runs in 417 ms in that run. 0.19.0 adds eleven rules, deterministic path pairing,
bundled ref rebasing, Windows x64 builds and the VS Code extension; the binary grows to 1.24 MB
and Stripe ran in 566 ms in that run, within the observed range. 0.20.0 adds borrowed-view schema
traversal, eight more rules (58 total), `--opt s` release builds and `--lto full --opt z` WASM:
Stripe drops to 166 ms, peak RSS to 67.1 MB, the release binary to 0.98 MB and the WASM to 626 KB
(225 KB gzip). Benchmark builds now use `--opt s` to match released binaries. 0.21.0 adds eight
more rules (66 total), `schemaVersion` in JSON reports, golden output tests and CI size/benchmark
guardrails; the 0.21.0 run was slower for all three tools (Stripe 238 ms, oasdiff 1951 ms,
openapi-changes 1059 ms), with BloodOAS still about 8x faster than oasdiff. 0.22.0 adds six
more rules (72 total), upgrades Blood to 0.0.30, adds Scoop and WinGet manifests, and returns to
3.7 ms on Petstore and 201 ms on Stripe; the binary drops to 0.90 MB and WASM to 550 KB
(194 KB gzip). Builds before 0.5.0 scanned each operation's schemas once per
rule; 0.5.0 consolidated that into one traversal, 0.6.0 added `allOf` merging, 0.7.0 cached the
schema checks per operation and built path matching tables once, and 0.12.0 added the media-type
rule, 0.13.0 adds external `$ref` bundling (a quick text scan on single-file specs), 0.13.1
changes only release publishing, 0.14.0 adds ten more rules (23 total) covering response
headers, required response properties, parameter schemas, formats, request constraints and request
body removal, 0.15.0 walks nested object and array item schemas, pairs `oneOf`/`anyOf` branches
and adds `union-branch-removed` (24 total), and 0.16.0 adds security scheme and requirement rules,
request enum restrictions, `additionalProperties` tightening and parameter `content` schema
support (30 total), and 0.17.0 adds six rules for response header schemas, discriminator mappings
and OAuth2 flows and scopes plus response range coverage (36 total), 0.18.0 adds scheme
credential and endpoint rules plus response header enum removal (39 total), and 0.19.0 adds
eleven rules (50 total) covering operation ids, parameter serialization and content types, root
schema types and enums, response property enum widening and loosened constraints, readOnly and
writeOnly visibility, widened response header enums and media type schema removal, plus
deterministic path pairing, bundled/inline ref rebasing, Windows x64 release binaries and the
VS Code extension. 0.20.0 adds eight body, header, union and nullable root rules (58 total),
borrowed-view schema traversal, `--opt s` release binaries and size-optimized WASM. 0.21.0 adds
eight parameter object, type-list and request-body enum rules (66 total), `schemaVersion: 1` JSON
reports, golden format tests, CI guardrails, and migration and adoption guides. 0.22.0 adds six
rules for const, dependentRequired, webhooks and callbacks (72 total), upgrades Blood to 0.0.30
for a smaller binary and WASM, expands differential public mutations, and adds Windows packaging
manifests. Rerun the benchmark on your own hardware before trusting a
ratio.

## Differential coverage

[`docs/DIFFERENTIAL.md`](docs/DIFFERENTIAL.md) compares BloodOAS with oasdiff 1.46.0 on the
checked-in fixtures and pinned public OpenAPI specs with deterministic revisions. It reports
matched breaking changes, oasdiff-only coverage gaps, and classified BloodOAS-only findings.
Reproduce it with `scripts/diff/run.sh`; it runs the normalization unit tests first and writes raw JSON output under
ignored `bench/diff-results/`. The 0.22.0 run covers 99 pairs (28 fixtures and 71 public pairs from
35 deterministic mutations across Petstore, OpenAI and Stripe): 171 matched change keys, 1
oasdiff-only key, 56 BloodOAS-only keys, and 0 findings marked `needs-review`.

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
bloodoas check <base> <revision> [--fail-on error|warn|never] [--config FILE] [--bless FILE]
                                 [--format text|json|sarif|github|markdown] [--artifact-uri URI]
bloodoas fix <base> <revision> -o <out>      write a backward-compatible revision
bloodoas fix <base> <revision> --dry-run     show what would be fixed
bloodoas explain [<rule-id>]                 explain a rule, or list the rules
bloodoas rules [--json]                      list rules; JSON with --json
bloodoas bless <rule> --subject TEXT --reason TEXT --until YYYY-MM-DD [--file FILE]
bloodoas bless --list [--file FILE]          list accepted breaking changes
```

- Specs may be **YAML or JSON** (OpenAPI 3.x), given as file paths or git refs:
  `bloodoas check origin/main:openapi.yaml openapi.yaml`. A ref input is read with `git show`,
  so CI can compare against the base branch without exporting a temporary file.
- Exit codes: `0` clean / fixed, `1` breaking changes found, `2` usage or parse error.
- Output formats:
  - `text` (default): human report for terminals and CI logs.
  - `json`: compact report with top-level `schemaVersion` (integer `1`), `ok`, `fail_on`, `summary`, `findings`, `accepted`; see [`docs/STABILITY.md`](docs/STABILITY.md) for the compatibility contract.
  - `sarif`: SARIF 2.1.0 for GitHub code scanning; each result carries the revision path as
    `artifactLocation.uri` plus `path`, `method`, `field` and `pointer` properties. For a git ref
    input the `ref:` prefix is stripped; `--artifact-uri URI` sets the URI explicitly.
  - `github`: workflow commands (`::error file=...,title=<rule>::...`) for inline PR annotations,
    using the same artifact URI as SARIF.
  - `markdown`: summary table for `$GITHUB_STEP_SUMMARY` or PR comments.
- `check --json` prints one compact JSON document. Schema findings include `field` and a JSON
  `pointer` into the revision:

  ```json
  {"schemaVersion":1,"ok":false,"fail_on":"error","summary":{"total":1,"errors":1,"warnings":0},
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
| `parameter-required-added` | error | A query, header or cookie parameter is required in the revision but was optional or absent in the base spec | Sets `required: false` on the parameter in the revision |
| `request-property-removed` | error | A property of a request body schema in the base spec is missing from the revision | Copies the property definition back into the request schema and restores `required` membership |
| `enum-values-removed` | error | An enum on a request or response property no longer allows one or more scalar values the base spec allowed | Adds the removed values back to the property's `enum` list, keeping values the revision added |
| `parameter-removed` | error | A query, header or cookie parameter from the base spec is missing from the operation in the revision | Copies the parameter from the base spec back into the operation's `parameters` list |
| `nullable-changed` | error | A request or response property allowed `null` in the base spec and no longer allows it in the revision | Restores nullability: `nullable: true` for OpenAPI 3.0 schemas, or the original type list for OpenAPI 3.1 schemas |
| `parameter-location-changed` | error | A request parameter keeps its name but moves to another location, such as query to header | Copies the base spec parameter back at its original location and leaves the new one in place |
| `request-body-required-added` | error | An operation's request body is required in the revision although the base spec marked it optional or had none | Sets `required: false` on the request body in the revision |
| `media-type-removed` | error | A request or response content map lists a media type (such as `application/xml`) in the base spec that is missing from the revision | Copies the removed media type entry, including its schema, back from the base spec into the revision's content map |
| `response-header-removed` | error | A response header documented in the base spec is missing from the revision | Copies the removed header definition back into the response's `headers` map |
| `response-property-required-removed` | error | A response property listed in the base schema's `required` list is optional in the revision while still documented | Adds the property back to the response schema's `required` list |
| `parameter-enum-values-removed` | error | An enum on a parameter schema no longer allows one or more values the base spec allowed | Adds the removed values back to the parameter schema's `enum` list, keeping values the revision added |
| `property-format-changed` | error | A request or response property's `format` changed, or a format was added where the base spec had none | Restores the base spec's `format` on the property, or removes it when the base spec had none |
| `request-property-constraint-tightened` | error | A request property gained or narrowed `pattern`, length, numeric, exclusive bound, `multipleOf`, array/object bounds or `uniqueItems` constraints | Restores the base constraint values and removes constraints that did not exist before |
| `parameter-type-changed` | error | The `type` of a parameter schema differs from the base spec | Restores the base spec's `type` on the parameter schema |
| `parameter-format-changed` | error | A parameter schema's `format` changed, or a format was added where the base spec had none | Restores the base spec's `format`, or removes it when the base spec had none |
| `parameter-constraint-tightened` | error | A parameter schema gained or narrowed `pattern`, length, numeric, exclusive bound, `multipleOf`, array/object bounds or `uniqueItems` constraints | Restores the base constraint values and removes constraints that did not exist before |
| `response-property-became-nullable` | error | A response property that could not be null in the base spec is nullable in the revision | Restores the base spec's `nullable` and `type` values on the response property |
| `request-body-removed` | error | An operation documented a request body in the base spec and the revision has none | Restores the removed request body, including its content and schema, from the base spec |
| `union-branch-removed` | error | A `oneOf` or `anyOf` schema lists a branch in the base spec that is missing from the revision | Appends the removed branch from the base spec back to the revision's `oneOf` or `anyOf` list |
| `security-scheme-removed` | error | A named security scheme in `components.securitySchemes` that is referenced by the base spec is missing from the revision | Restores the full security scheme definition from the base spec |
| `security-scheme-type-changed` | error | A referenced security scheme keeps its name but changes `type` | Restores the full security scheme definition from the base spec |
| `security-requirement-removed` | error | A global or operation-level security alternative is no longer accepted, or anonymous access is removed | Restores the previous global or operation-level `security` value from the base spec |
| `request-property-enum-added` | error | A request property had no `enum` in the base spec and gains one | Removes the added `enum` from the request property |
| `parameter-enum-added` | error | A parameter schema had no `enum` in the base spec and gains one | Removes the added `enum` from the parameter schema |
| `additional-properties-tightened` | error | A request body schema adds `additionalProperties: false` or a schema where extra properties were allowed | Restores the base `additionalProperties` value, or removes the key when the base spec had none |
| `response-header-type-changed` | error | A response header schema changes `type` | Restores the base `type` on the header schema |
| `response-header-format-changed` | error | A response header schema changes `format`, or gains one where the base spec had none | Restores the base `format`, or removes it when the base spec had none |
| `response-header-required-removed` | error | A response header marked `required: true` in the base spec is no longer required | Sets `required: true` on the header again |
| `discriminator-mapping-changed` | error | A `discriminator.mapping` entry is removed or points to a different schema | Restores the removed or changed mapping entry from the base spec |
| `security-scheme-flow-removed` | error | A referenced OAuth2 security scheme loses a flow defined in the base spec | Restores the removed flow definition from the base spec |
| `security-scheme-scope-removed` | error | An OAuth2 flow loses a scope defined in the base spec | Restores the removed scope entry from the base spec |
| `security-scheme-credentials-changed` | error | A referenced scheme changes `in` or `name` for `apiKey`, or `scheme` for `http` | Restores the changed field from the base scheme definition |
| `security-scheme-endpoint-changed` | error | An OAuth2 flow changes or removes `authorizationUrl`, `tokenUrl` or `refreshUrl`, or an OpenID Connect scheme changes `openIdConnectUrl` | Restores the changed or removed endpoint from the base spec |
| `response-header-enum-values-removed` | error | A response header schema enum no longer allows documented values | Adds the removed values back to the header schema enum, keeping new values |
| `operation-id-changed` | error | An operation's `operationId` changes, is removed, or is added where the base spec had none | Restores the base `operationId` on the operation, or removes it when the base spec had none |
| `parameter-serialization-changed` | error | A parameter's `style` or `explode` changes, including effective defaults when omitted | Restores the base `style` and `explode` values, or removes them when the base spec relied on the default |
| `schema-type-changed` | error | A request or response root schema type changes, or an array `items` root type changes | Restores the base schema at the changed root or items position |
| `schema-enum-values-removed` | error | A root schema, array item schema or union branch root enum no longer allows values the base spec allowed | Adds the removed values back to the schema's `enum` list, keeping values the revision added |
| `response-property-enum-widened` | error | A response property enum adds values the base spec did not document, or drops the enum restriction | Restores the base `enum` list on the response property, removing added values |
| `request-property-read-only-added` | error | A request property that was writable in the base spec gains `readOnly: true` | Restores the base `readOnly` value on the request property, or removes it when the base spec did not set it |
| `response-property-write-only-added` | error | A response property gains `writeOnly: true`, so servers no longer return it | Restores the base `writeOnly` value on the response property, or removes it when the base spec did not set it |
| `parameter-content-type-changed` | error | A parameter using `content` changes or drops a media type key present in the base spec | Restores the base `content` map, including its media type key and schema, on the parameter |
| `response-header-enum-widened` | error | A response header schema enum adds values the base spec did not document, or drops the enum restriction | Restores the base `enum` list on the response header schema, removing added values |
| `response-property-constraint-loosened` | error | A response property drops or widens `pattern`, length, numeric or exclusive bound constraints, loosens `multipleOf`, or drops array/object bounds or `uniqueItems` | Restores the base constraint values on the response property |
| `media-type-schema-removed` | error | A request or response media type entry that had a `schema` in the base spec no longer defines one | Restores the base spec's schema into the media type entry |
| `request-body-constraint-tightened` | error | A request body root, array item or union branch gains or narrows `pattern`, length, numeric, `multipleOf`, array or object bounds, or `uniqueItems` | Restores the base constraint values on that schema root |
| `response-body-constraint-loosened` | error | A response body root, array item or union branch drops or widens `pattern`, length, numeric, `multipleOf`, array or object bounds, or `uniqueItems` | Restores the base constraint values on that response schema root |
| `response-additional-properties-widened` | error | A response schema permits additional properties that the base spec forbade or constrained | Restores the base `additionalProperties` setting on the response schema |
| `response-header-constraint-loosened` | error | A response header schema drops or widens `pattern`, length, numeric, `multipleOf`, array or object bounds, or `uniqueItems` | Restores the base constraint values on the response header schema |
| `union-branch-added` | error | A response `oneOf` or `anyOf` union gains a branch the base spec did not define | Removes the added branch from the response union |
| `response-body-became-nullable` | error | A response body root or array item schema allows null where the base spec did not | Restores the base `nullable` and `type` values on the response body schema |
| `request-body-nullable-changed` | error | A request body root or array item schema no longer allows null | Restores the base `nullable` and `type` values on the request body schema |
| `parameter-nullable-changed` | error | A query, header or cookie parameter schema no longer allows null | Restores the base `nullable` and `type` values on the parameter schema |
| `parameter-property-required-added` | error | An object-valued query, header or cookie parameter now requires a schema property that was optional or absent in the base spec | Removes the property from the parameter schema `required` list |
| `parameter-property-removed` | error | A property documented on an object-valued parameter schema is missing from the revision | Restores the property from the base parameter schema, including required membership |
| `parameter-property-type-changed` | error | A property on an object-valued parameter schema changed `type`, including OpenAPI 3.1 type lists | Restores the base `type` value on the parameter property |
| `parameter-property-enum-values-removed` | error | A parameter object property enum lost allowed values | Merges the removed values back while keeping added values |
| `parameter-property-nullable-changed` | error | A parameter object property no longer allows null | Restores the base `nullable` setting and `type` |
| `type-list-narrowed` | error | An OpenAPI 3.1 request `type` list no longer accepts a non-null type allowed in the base spec | Restores the base `type` list |
| `type-list-widened` | error | An OpenAPI 3.1 response `type` list adds a non-null type not allowed in the base spec | Restores the base `type` list |
| `request-body-enum-added` | error | A request body root, array item root or union branch root gains an `enum` restriction where the base spec had none | Removes the added `enum` restriction |
| `const-changed` | error | A schema `const` value changes in a request or response body, property, array item root or union branch root, or a response schema drops `const` | Restores the base `const` value |
| `request-const-added` | error | A request body root, property, array item root or union branch root gains a `const` restriction where the base spec had none | Removes the added `const` restriction |
| `dependent-required-changed` | error | A request schema adds or strengthens `dependentRequired` dependencies, or a response schema weakens or removes dependencies declared in the base spec | Restores the base `dependentRequired` map |
| `webhook-removed` | error | A top-level OpenAPI `webhooks` entry from the base spec is missing in the revision | Copies the removed webhook definition back from the base spec |
| `webhook-operation-removed` | error | An HTTP method documented inside a retained webhook entry is missing in the revision | Copies the removed webhook operation back from the base spec |
| `callback-removed` | error | An operation callback name from the base spec is missing from the revision operation's `callbacks` map | Copies the removed callback definition back into the operation |

Run `./bloodoas explain <rule-id>` for the full explanation and example.

Schema rules resolve local `$ref` chains and look through array `items` (so `GET /pets` returning
an array of `Pet` is checked like an object response). Object schemas built with `allOf` are
merged, including `$ref` branches and nested `allOf`, so properties and `required` entries from
every branch are checked together. Nested object properties and array item properties are walked
recursively, so a required field added at `customer.email` or `items[].qty` is reported with its
full path in the subject. `oneOf` and `anyOf` branches are paired by their discriminator property
values when every branch carries a unique literal value, otherwise by the first shared property
with unique `const` or single-value enum values, and otherwise by index; matched branches are
checked recursively and missing branches are reported as `union-branch-removed`. Recursive
schemas are walked once per operation root so self-references terminate. Parameter rules merge path-item and operation parameters, with
the operation parameter winning when both define the same name and location. A parameter that
keeps its name but changes location is reported once as `parameter-location-changed` instead of a
removal plus a new required parameter. Paths pair by exact path first, then by normalized
template only when the remaining old and revision paths for that shape are unique; ambiguous
template collisions are left unpaired so matching never guesses between revision paths. A
unique rename such as `/pets/{id}` to `/pets/{petId}` stays paired. Operation ids, parameter
`style`/`explode` serialization (with OpenAPI defaults), root schema types, root schema enums
response property enum widening and loosened response constraints are checked as well.
`readOnly` and `writeOnly` changes are reported only in the breaking direction: `readOnly` added
to request properties and `writeOnly` added to response properties. Parameters using `content`
are checked for dropped or changed media type keys, response header enums are checked for removed
and widened values, and a surviving media type entry without its `schema` is reported as
`media-type-schema-removed`. Object-valued parameters get property-level checks for required
properties, removed properties, type changes, enum narrowing and lost nullability. OpenAPI 3.1
`type` lists are checked for request narrowing and response widening at body roots, properties,
array item roots, union branch roots and parameter roots, and request body root enum restrictions
are reported when an enum appears where the base spec had none. `const` changes are checked in
both directions with request-side `const` addition and response-side removal, `dependentRequired`
maps are compared in request and response directions, and OpenAPI `webhooks` and operation
`callbacks` are checked for removed entries and operations. Findings use the revision path, and
fixes write into the revision path. Enum rules compare string, integer and boolean values. Nullability
is recognized from `nullable: true` (OpenAPI 3.0) and from type lists that include `null`
(OpenAPI 3.1). Content maps are compared media type by media type, so dropping `application/xml`
or `text/plain` is reported as `media-type-removed`. External `$ref` files (`./common.yaml#/components/schemas/Pet`)
are loaded relative to the spec, or from the same git ref for `ref:path` inputs, rewritten to
local pointers under the `x-bloodoas-bundle` extension, and checked like local schemas; chained
files and `allOf` branches from other files work too; fixing a bundled spec against an inline
spec (or the reverse) rebases imported `$ref` pointers so restored nodes resolve in the target
document. Response headers, parameter schemas
(including `content` schemas), request body presence, response nullability, security schemes and
security requirements are checked as well. Security requirements are compared per global policy
and per operation override, treating requirement objects as AND of schemes and scopes and lists
as OR alternatives; a removed alternative, tightened scope set or removed anonymous access is
breaking. Request enum restrictions and tightened `additionalProperties` are reported for request
bodies only. Response headers are checked for removed headers, schema type, format and enum changes
and removed `required: true`. Discriminator mapping entries are checked for removal or redirect
on every schema pair. Referenced security schemes are checked for type, credential location
(`in`, `name`, `scheme`), OAuth2 flows, endpoints and scopes, and OpenID Connect URLs.
Response status matching is exact except that an exact base code such as `404` is treated as
still covered when the revision defines the matching range key `4XX`.

## Policy file

```yaml
# bloodoas.yaml: commit it next to your spec
fail_on: error        # error | warn | never

rules:
  operation-removed: error   # error | warn | off
  response-removed: error
  required-request-field-added: error
  response-property-removed: error
  property-type-changed: error
```

## Accepted breaking changes (`bless`)

Sometimes a break is intentional. Record it in the repo with a reason and an expiry date, and
`check` passes while showing it as accepted:

```sh
bloodoas bless operation-removed \
  --subject "POST /pets" \
  --reason "v2 rollout; clients migrate during Q1" \
  --until 2027-03-31
```

```yaml
# bloodoas.bless.yaml
bless:
  - rule: operation-removed
    subject: POST /pets
    reason: v2 rollout; clients migrate during Q1
    until: '2027-03-31'
```

- `check` loads `./bloodoas.bless.yaml` automatically (or `--bless FILE`); matching is exact on
  `rule` + `subject`, the same strings printed in the report.
- `until` is inclusive. Once the date passes, the finding is active again and the report adds
  `expired: N blessing(s) no longer apply; renew or remove them`.
- `bloodoas bless --list` shows the current entries; blessing the same rule + subject again
  replaces the old entry. `--json` reports accepted findings in a separate `accepted` array and
  counts them in `summary.accepted` / `summary.expired_blessings`.

## Use it in your repository

- **GitHub Action**: see [`action.yml`](action.yml). It downloads the pinned release binary for
  the runner, runs `check`, and fails the job on breaking changes without uploading specs:

  ```yaml
  - uses: actions/checkout@v7
  - run: git fetch --depth=1 origin ${{ github.base_ref }}
  - uses: mddarmawan/bloodoas@v0.22.0
    with:
      base: origin/${{ github.base_ref }}:openapi.yaml
      revision: openapi.yaml
  ```

  With `base` set to `origin/main:openapi.yaml`, BloodOAS reads the base spec with `git show`,
  so fetching the base ref is all the workflow needs. The action prints the text report, appends
  a Markdown summary to the run page (`$GITHUB_STEP_SUMMARY`), posts the same Markdown as a pull
  request comment when the event is a `pull_request` (grant `pull-requests: write`, or set
  `comment: false` to skip it), fails the job on breaking changes, and never uploads specs. For
  code scanning, write `--format sarif` to a `.sarif` file and upload it with GitHub's
  `upload-sarif` action; for inline PR annotations run `bloodoas check ... --format github`.

- **Binary**: `blood build -o bloodoas` produces a self-contained executable (around 1 MB on
  macOS arm64; release builds use `--opt s`). Tagging `v*` runs the
  [release workflow](.github/workflows/release.yml), which builds `bloodoas-linux-x64`,
  `bloodoas-linux-arm64`, `bloodoas-macos-arm64` and `bloodoas-windows-x64.exe` and attaches them
  to the GitHub release the action downloads.
- **WASM / npm**: the string-in/string-out entry points (`check_json`, `fix_yaml`) live in
  [`wasm.blood`](wasm.blood); the npm package and browser playground are live and rebuilt with
  `scripts/build-wasm.sh`.

## Pre-commit hook

With the [pre-commit](https://pre-commit.com) framework, compare the working spec against a local
ref before every commit:

```yaml
# .pre-commit-config.yaml
repos:
  - repo: local
    hooks:
      - id: bloodoas
        name: BloodOAS OpenAPI compatibility
        entry: bloodoas check origin/main:openapi.yaml openapi.yaml
        language: system
        pass_filenames: false
```

The hook needs `bloodoas` on PATH (a release binary or `blood build -o ...`) and the ref present
locally. Without the pre-commit framework, put the same command in `.git/hooks/pre-commit` and
make the file executable.

## Releasing

Push a version tag and the release workflow builds the binaries, writes `SHA256SUMS.txt`, packs the npm tarball, publishes the GitHub release and publishes the npm package through [npm Trusted Publishing](https://docs.npmjs.com/trusted-publishers) (OIDC). No long-lived `NPM_TOKEN` secret is used. The full procedure, including Homebrew, demo repo and VS Code extension steps, is in
[`docs/RELEASE_CHECKLIST.md`](docs/RELEASE_CHECKLIST.md); compatibility contracts are in
[`docs/STABILITY.md`](docs/STABILITY.md) and release history in [`CHANGELOG.md`](CHANGELOG.md).
The CLI release workflow does not publish the VS Code extension; use
[`editors/vscode/PUBLISHING.md`](editors/vscode/PUBLISHING.md) for Marketplace and Open VSX publishing.

```sh
git tag vX.Y.Z
git push origin vX.Y.Z
```

One-time setup on npmjs.com: package Settings > Trusted publishing > GitHub Actions with user `mddarmawan`, repository `bloodoas`, workflow filename `release.yml` and "Allow npm publish" enabled under allowed actions. The first publish must succeed within 2 days of creating the configuration. Once trusted publishing works, restrict token access under Settings > Publishing access ("Require two-factor authentication and disallow tokens"). npm automatically attaches provenance attestations to publishes made this way.

## Build and develop

Requirements: Blood `0.0.30` (pinned in `package.blood`) and Clang 16+. Non-Windows AArch64
targets (macOS arm64 and Linux arm64) need upstream Clang 18+ or Apple Clang 17+.

```sh
blood check          # type/effect check
blood lint           # lint
blood test           # 153 tests: model round trips, pointers, rules, fixes, bless, formats, CLI, git refs, bundling, nested and union schemas, security, headers, matching, remote refs, body/nullability roots, golden formats and wasm exports
scripts/build-wasm.sh # rebuild npm/dist/bloodoas.wasm
cd npm && npm test   # WASM API and JS CLI smoke tests
cd editors/vscode && npm run check && npm test  # VS Code extension (set BLOODOAS_BIN=../../bloodoas for integration test)
blood build -o bloodoas
bench/run.sh         # reproducible benchmark (downloads oasdiff/openapi-changes/Stripe spec)
python3 bench/make_stats.py  # redraw docs/pictures/stats-{light,dark}.svg from bench/results.md
scripts/diff/run.sh  # differential coverage against oasdiff, writes docs/DIFFERENTIAL.md
scripts/measure-size.sh # report binary/WASM sizes; optional BLOODOAS_MAX_* budgets
scripts/check-bench.py bench/results.md  # check benchmark ceilings
```

Project layout:

| Path | Role |
|---|---|
| `value.blood` | Document model, YAML/JSON parsing (pure-Blood `yaml` package) and YAML/JSON emission |
| `pointer.blood` | JSON Pointer helpers and local `$ref` resolution |
| `schema.blood` | Request/response schema discovery for an operation, common-operation matching |
| `bundle.blood` | External `$ref` bundling: file loading, pointer rewriting and the `x-bloodoas-bundle` map |
| `rules.blood` | Rule metadata, severities, findings |
| `policy.blood` | `bloodoas.yaml` parsing and `fail_on` logic |
| `bless.blood` | `bloodoas.bless.yaml` parsing, expiry check and finding filtering |
| `check.blood` | Rule checks and the auto-fix engine |
| `format.blood` | Text, JSON, SARIF, GitHub annotation and Markdown output |
| `cli.blood` | Argument parsing and `main` |
| `wasm.blood` | Buffer-based WASM entry points for the npm package and browser playground |
| `fixtures/` | Petstore, Users, Accounts, Billing, Composed, Rename, Shipping, Media, Catalog, Params, Nested, Union, Security, OAuth, Scheme, Constraints, Headers, Serialization, Roots, Visibility, Contract, Body rules, Param object, Type list and multi-file specs used by tests and demos |
| `bench/` | Benchmark harness (`run.sh`, `run.py`, `fetch_tools.sh`, `make_stats.py`, `results.md`) |
| `scripts/diff/` | Differential coverage harness against oasdiff (`run.sh`, `run.py`, `normalize.py`, `mutations.py`) and [`docs/DIFFERENTIAL.md`](docs/DIFFERENTIAL.md) |
| `scripts/measure-size.sh` | Binary/WASM size report and optional byte budgets |
| `scripts/check-bench.py` | Benchmark median/RSS threshold checker used by `bench.yml` |
| `npm/` | `bloodoas` npm package: WASM binary, JS API for Node.js and browsers, CLI, smoke tests |
| `install.sh` | curl installer with SHA-256 verification against the release checksums |
| `install.ps1` | PowerShell installer for Windows x64 with SHA-256 verification |
| `editors/vscode/` | VS Code extension with Problems panel diagnostics, check and fix commands |
| `packaging/` | Scoop and WinGet manifests, checksum update helper and packaging runbook |
| `scripts/build-wasm.sh` | Builds `npm/dist/bloodoas.wasm` for the npm package |
| `docs/` | Methodology ([`SPEED.md`](docs/SPEED.md)), [`DIFFERENTIAL.md`](docs/DIFFERENTIAL.md), [`RULE_COVERAGE.md`](docs/RULE_COVERAGE.md), [`PERFORMANCE_NOTES.md`](docs/PERFORMANCE_NOTES.md), [`CI_GUARDRAILS.md`](docs/CI_GUARDRAILS.md), [`STABILITY.md`](docs/STABILITY.md), [`RELEASE_CHECKLIST.md`](docs/RELEASE_CHECKLIST.md), [`WINDOWS.md`](docs/WINDOWS.md), [`MIGRATION_FROM_OASDIFF.md`](docs/MIGRATION_FROM_OASDIFF.md), [`ADOPTION.md`](docs/ADOPTION.md), generated stat graphics (`pictures/`) and the browser playground (`playground.html`, `bloodoas.wasm`) |
| `CHANGELOG.md` | Release history in Keep a Changelog format |

## Roadmap

- **More rules**: OAuth2 flow scope descriptions, cookie and path schema details, media type
  schema additions, and other long-tail rules tracked in [`docs/RULE_COVERAGE.md`](docs/RULE_COVERAGE.md).
- **Sharper matching**: fetch remote `http(s)$ref` files when explicitly allowed. Blocked on
  the Blood 0.0.30 stdlib lacking an HTTP/TLS client: HTTPS remains in the separate first-party
  `http`, `http.tls` and `tls` packages, which are unaudited and need extra packages and
  capabilities. Remote refs are skipped safely and left unresolved in this release.
- **Distribution**: Windows ARM64 binary, while Blood's Windows target remains experimental and
  its release archives stay x86-64-only.

Known limitations: `fix` emits YAML (valid for JSON inputs too) and does not preserve comments;
on multi-file specs `fix` writes one bundled YAML document carrying the referenced files under
`x-bloodoas-bundle`; remote `http(s)` `$ref` files are not fetched and remain unresolved because
the 0.0.30 stdlib has no HTTP/TLS client (HTTPS lives in unaudited `http.tls` and `tls`
packages); anchor fragments (`#name`) are not resolved; `oneOf`/`anyOf` branches are walked individually rather than merged; enum rules
ignore array and object values; path parameters are not covered by the parameter rules; when
several old or revision paths share one normalized template, the ambiguous group is left unpaired
and an unmatched base operation is reported as `operation-removed`; SARIF locations are file-level
(no line/column yet); `bless` matches `rule` + `subject` exactly, so pin the tool version when
subjects change format. Windows x64 is supported through the release build, PowerShell installer
and action; Windows ARM64 is not built.

## License

[Apache-2.0](LICENSE).

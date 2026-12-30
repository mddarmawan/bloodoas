# bloodoas

**Catch breaking OpenAPI changes before your clients do — explain them, and fix them.**

`bloodoas` compares a base OpenAPI spec with a revision, reports changes that break existing
clients, and can write a backward-compatible revision for you. It is a single native binary
written in [Blood](https://github.com/anomalyco/blood), reads YAML or JSON, and never uploads
your specs anywhere.

> **Status: early (0.1.0, first vertical slice).** Two rules, `check` / `explain` / `fix` / `rules`
> commands, a policy file and tests. See [Roadmap](#roadmap) for what is not here yet.

## Why another OpenAPI diff tool?

Mature tools already report breaking changes (`oasdiff`, `openapi-changes`, `openapi-diff`,
`apibreak`). `bloodoas` starts from the step after detection:

| Step | What `bloodoas` does |
|---|---|
| **Detect** | Focused rules with zero-config defaults and a repo-local policy file |
| **Explain** | `bloodoas explain <rule>` says what changed, why clients break and how to fix it, with an example |
| **Fix** | `bloodoas fix` rewrites the *revision* so it stays backward-compatible (restores removed operations, path parameters and responses) |
| **Stay offline** | One static binary, no runtime, no network calls, no telemetry |

Try it in 30 seconds from a checkout:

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
result: failing (fail_on=error)
```

## Commands

```text
bloodoas check <base> <revision> [--fail-on error|warn|never] [--config FILE] [--format text|json]
bloodoas fix <base> <revision> -o <out>      write a backward-compatible revision
bloodoas fix <base> <revision> --dry-run     show what would be restored
bloodoas explain [<rule-id>]                 explain a rule, or list the rules
bloodoas rules [--json]                      list rules; JSON with --json
```

- Specs may be **YAML or JSON** (OpenAPI 3.x).
- Exit codes: `0` clean / fixed, `1` breaking changes found, `2` usage or parse error.
- `check --json` prints one compact JSON document:

  ```json
  {"ok":false,"fail_on":"error","summary":{"total":1,"errors":1,"warnings":0},
   "findings":[{"rule":"operation-removed","severity":"error","path":"/pets","method":"post",
                "subject":"POST /pets","message":"..."}]}
  ```

- `check` loads `./bloodoas.yaml` when present; `--config FILE` picks another file.

## Rules

| Rule | Severity | Reports | `fix` restores |
|---|---|---|---|
| `operation-removed` | error | An operation (HTTP method on a path) from the base spec is missing in the revision | The operation from the base spec, plus path-level `parameters` when the path item survived |
| `response-removed` | error | A documented response status code of an existing operation is missing in the revision | The removed response entry from the base spec |

Run `./bloodoas explain <rule-id>` for the full explanation and example.

## Policy file

```yaml
# bloodoas.yaml — commit it next to your spec
fail_on: error        # error | warn | never

rules:
  operation-removed: error   # error | warn | off
  response-removed: error
```

## Use it in your repository

- **GitHub Action** — see [`action.yml`](action.yml). Reference it from a workflow:

  ```yaml
  - uses: actions/checkout@v7
  - run: git fetch --depth=1 origin ${{ github.base_ref }}
  - uses: mddarmawan/bloodoas@v0.1.0
    with:
      base: origin/${{ github.base_ref }}:openapi.yaml
      revision: openapi.yaml
  ```

  Note: `bloodoas` currently compares two files; with the action, check out both versions
  (or export the base spec) before running it.
- **Binary** — `blood build -o bloodoas` produces a self-contained executable (about 0.5 MB on
  macOS arm64). Release binaries, npm/WASM packages and pre-commit hooks are planned; the WASM
  entry points (`check_json`, `fix_yaml`) already exist in [`wasm.blood`](wasm.blood).

## Build and develop

Requirements: Blood `0.0.28` (pinned in `package.blood`) and Clang 16+.

```sh
blood check          # type/effect check
blood lint           # lint
blood test           # 24 tests, including fixture round trips and CLI tests on MemFs
blood build -o bloodoas
```

Project layout:

| File | Role |
|---|---|
| `value.blood` | Document model, YAML/JSON parsing (pure-Blood `yaml` package) and YAML/JSON emission |
| `rules.blood` | Rule metadata, severities, findings |
| `policy.blood` | `bloodoas.yaml` parsing and `fail_on` logic |
| `check.blood` | Rule checks and the auto-fix engine |
| `format.blood` | Text and JSON output |
| `cli.blood` | Argument parsing and `main` |
| `wasm.blood` | String-in/string-out entry for a future WASM/npm build |
| `fixtures/` | Base, broken and clean Petstore specs used by tests and demos |

## Roadmap

- **More rules**: required request field added, request/response property removed, type changed,
  enum narrowed, nullable change, parameter `in` changed, response code added/removed variants.
- **Sharper matching**: normalize path templates (`/pets/{id}` vs `/pets/{petId}`), resolve `$ref`,
  compare bundled and unbundled specs as equal.
- **Workflow**: `bless` file for documented, expiring intentional breaks; SARIF output for PR
  annotations; `--fix` suggestions inside findings; server/derived-spec checks for Blood's
  `@derive(http.Api)`.
- **Distribution & proof**: release binaries, npm/WASM playground, pre-commit hook, and a
  reproducible `bench/` comparing wall time, peak memory and binary size with `oasdiff`,
  `openapi-changes`, `openapi-diff` and `apibreak`.

Known limitations: operation matching is exact on path and lowercase method; `$ref` targets are
not resolved; `fix` emits YAML (valid for JSON inputs too) and does not preserve comments.

## License

[Apache-2.0](LICENSE).

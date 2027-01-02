# Stability and compatibility policy

Status: this document describes BloodOAS 0.22.0. BloodOAS is pre-1.0 and listed as early in the
README. Until 1.0, minor releases may add rules, commands, output formats and fields, and may
change contracts listed here when a release note calls it out. Patch releases fix defects without
changing the contracts below. Pin an exact version when your workflow depends on finding strings
or on accepted-break matching.

Version numbers are kept in sync across the files listed in
[Version alignment](#version-alignment).

## Rule IDs, severities and policy overrides

Rule IDs are the stable identifiers used by `--fail-on`, `bloodoas.yaml`, `bloodoas.bless.yaml`,
`explain`, SARIF `ruleId` and JSON `rule`. IDs use kebab-case and are listed by
`bloodoas rules --json`.

All 72 rules in 0.22.0 default to `error`. The `Severity` type also supports `warning`, and policy
can override any rule to `error`, `warn` or `off`. Compatibility rules:

- Adding a rule is a minor release change.
- Renaming or removing a rule ID is a breaking change. Before 1.0 it is called out in the
  changelog and release notes; after 1.0 it follows the deprecation policy below.
- Changing a rule's default severity or its meaning is called out in the changelog.
- Finding order is not a contract. Match findings by `rule` plus `path`, `method`, `response`,
  `field`, `pointer` or `subject` instead of array position.

Policy resolution:

- `bloodoas check` loads `./bloodoas.yaml` when present. `--config FILE` uses that file instead.
  A missing default file is not an error; a missing explicit `--config` file exits 2.
- `fail_on` accepts `error`, `warn` and `never`. The parser also accepts `err`, `warning`,
  `off` and `none`; outputs normalize to `error`, `warn` or `never`.
- `rules` maps a rule ID to `error`, `warn` or `off` using the same accepted level spellings.
  `off` drops the finding before output, exit-code and bless handling. `warn` replaces the
  finding's severity with `warning`. Unknown rule IDs in `rules` are parsed but have no effect.
  Unknown top-level keys are ignored.
- `--fail-on LEVEL` overrides only `fail_on`; rule overrides from the policy file still apply.
- `fail_on=error` fails on findings whose severity is `error`. `fail_on=warn` fails on `error`
  or `warning`. `fail_on=never` still prints findings and sets `ok` to true, and the process
  exits 0.
- Invalid policy YAML, a non-string level or a `rules` value that is not a mapping exits 2.

## Findings and output formats

A finding carries `rule`, `severity`, `path`, `old_path`, `method`, `response_code`, `field`,
`pointer`, `old_pointer`, `subject` and `message`. The JSON output omits the internal
`old_path` and `old_pointer` fields.

### Subject and message strings

`subject` is the human-readable location of the finding and is also the exact key used by
`bloodoas.bless.yaml`. `message` explains the break and usually ends with
``Run `bloodoas fix` to restore it.`` or a rule-specific fix hint. Use structured fields for
automation; treat `message` wording as informational. Changes to subject formats are treated as
breaking for bless files and are called out in release notes.

Current subject families (method is uppercase, field paths use dots, `[]` for array items and
`oneOf[label]`/`anyOf[label]` for union branches):

| Family | Subject pattern |
|---|---|
| Removed operation | `METHOD /path` |
| Removed response | `METHOD /path response CODE` |
| Required request field | `METHOD /path request field 'field' is now required` |
| Request property change | `METHOD /path request property 'field' removed`, `... enum restriction added: values`, `... is now readOnly`, `... tightens additionalProperties` |
| Request schema change | `METHOD /path request body schema tightens additionalProperties` |
| Request body change | `METHOD /path request body is now required`, `METHOD /path request body was removed` |
| Response property change | `METHOD /path response CODE property 'field' removed`, `... is no longer required`, `... is no longer nullable`, `... became nullable`, `... is now writeOnly`, `... type changed (old -> new)`, `... format changed (old -> new)`, `... enum removed values: values`, `... enum widened: values or restriction removed`, `... constraints tightened: changes`, `... constraints loosened: changes` |
| Request/response property change | `METHOD /path (request or response CODE) property 'field' type changed (old -> new)`, `... format changed (old -> new)`, `... enum removed values: values`, `... is no longer nullable` |
| Parameter change | `METHOD /path parameter 'name' (location) is now required`, `... was removed`, `... enum removed values: values`, `... enum restriction added: values`, `... type changed (old -> new)`, `... format changed (old -> new)`, `... constraints tightened: changes`, `... serialization changed: changes`, `... content type changed (old -> new)`; location change uses `METHOD /path parameter 'name' moved from old_location to new_location` |
| Media type change | `METHOD /path request media type 'type' removed`, `METHOD /path response CODE media type 'type' removed`, and matching `... schema removed` subjects |
| Response header change | `METHOD /path response CODE header 'name' removed`, `... type changed (old -> new)`, `... format changed (old -> new)`, `... enum removed values: values`, `... enum widened: values`, `... is no longer required` |
| Root/item schema change | `METHOD /path (request or response CODE) schema type changed (old -> new)`, `... schema items type changed (old -> new)`, `... schema enum removed values: values` |
| Union branch | `METHOD /path (request or response CODE) schema or property 'prefix' oneOf or anyOf branch 'label' removed` |
| Discriminator | `METHOD /path (request or response CODE) schema or property 'prefix' discriminator mapping 'key' removed or changed` |
| Operation id | `METHOD /path operationId added (value)`, `... removed (value)`, `... changed (old -> new)` |
| Security scheme | `security scheme 'name' removed`, `security scheme 'name' type changed (old -> new)`, `security scheme 'name' 'field' removed or changed (old -> new)`, `security scheme 'name' oauth2 flow 'flow' removed`, `... oauth2 flow 'flow' field removed or changed (old -> new)`, `... oauth2 flow 'flow' removed scope 'scope'` |
| Security requirements | `global security requirement removed: names`, `METHOD /path security requirement removed: names` |
| Additional properties | `METHOD /path request body schema tightens additionalProperties` or `METHOD /path request property 'prefix' tightens additionalProperties` |

Security scheme and global security findings have empty `path` and `method` in JSON. Enum values
and constraint changes are formatted as comma-separated lists; unset formats render as `none`
and unset constraints render as `(unset)` in affected subjects.

### JSON report

`bloodoas check --format json` and `bloodoas check --json` print one compact JSON document with a
trailing newline:

```json
{
  "schemaVersion": 1,
  "ok": false,
  "fail_on": "error",
  "summary": {
    "total": 1,
    "errors": 1,
    "warnings": 0,
    "accepted": 0,
    "expired_blessings": 0
  },
  "findings": [
    {
      "rule": "property-type-changed",
      "severity": "error",
      "path": "/users",
      "method": "get",
      "response": "200",
      "field": "id",
      "pointer": "/components/schemas/User/properties/id",
      "subject": "GET /users response 200 property 'id' type changed (string -> integer)",
      "message": "..."
    }
  ],
  "accepted": []
}
```

Contract details:

- `schemaVersion` is the JSON report schema version. It is the integer `1` in this release and
  is always the first top-level field. See
  [Machine-readable output versioning](#machine-readable-output-versioning).
- `ok` is false only when an active finding reaches `fail_on`. Accepted findings do not make
  `ok` false.
- `fail_on` is `error`, `warn` or `never`.
- `summary.total`, `errors` and `warnings` count active findings in `findings`. `summary.accepted`
  counts findings in `accepted`. `summary.expired_blessings` counts expired blessing entries that
  matched an active finding.
- `findings` and `accepted` use the same finding shape. `response`, `field` and `pointer` are
  omitted when empty. `severity` is `error` or `warning`. `method` is lowercase in JSON.
- `pointer` is an RFC 6901 JSON Pointer into the revision document.
- The WASM error report has a smaller shape:
  `{"schemaVersion":1,"ok":false,"error":"..."}` on parse or UTF-8 failure, with no `summary`
  or `findings`.

### SARIF

`bloodoas check --format sarif` emits SARIF 2.1.0. The root object has `$schema` set to
`https://json.schemastore.org/sarif-2.1.0.json`, `version` set to `2.1.0`, and one run in
`runs`.

- `runs[0].tool.driver` has `name: "bloodoas"`, `version` matching the release version,
  `informationUri: "https://github.com/mddarmawan/bloodoas"`, and `rules` containing the whole
  rule catalog. Each rule has `id`, `name`, `shortDescription.text`, `fullDescription.text`,
  `help.text` and `properties.severity` (the rule's default severity).
- Each result has `ruleId`, `level` (`error` or `warning`), `message.text` as
  `subject: message`, `locations[0].physicalLocation.artifactLocation.uri`, and `properties`
  with `path`, `method`, optional `response`, optional `field` and optional `pointer`.
- `artifactLocation.uri` is the revision argument by default. For a git ref input the `ref:`
  prefix is stripped, and `--artifact-uri URI` overrides it.
- SARIF includes active findings only; accepted and expired blessings are not represented.
  Locations are file-level, with no line or column.

### GitHub annotations

`bloodoas check --format github` prints one workflow command per active finding:

```text
::error file=openapi.yaml,title=operation-removed::POST /pets: Operation POST /pets was removed...
```

The level is the finding severity (`error` or `warning`), `file` is omitted when the artifact URI
is empty, and `title` is the rule ID. Property escaping covers `%`, `\n`, `\r`, `:` and `,`;
message data escapes `%`, `\n` and `\r`. No output is printed when there are no active findings.
Accepted and expired blessings are not included.

### Markdown

`bloodoas check --format markdown` prints a summary block for `$GITHUB_STEP_SUMMARY` or pull
request comments:

- Heading: `### bloodoas: no breaking changes` or
  `### bloodoas: N breaking change(s)`.
- Table header: `| Severity | Rule | Where | Details |`. Each row has the severity, rule ID in
  backticks, subject and message as table cells.
- Accepted line when present: ``Accepted via `bloodoas.bless.yaml`: N finding(s).``
- Expired line when present: `**Expired blessings:** N entry no longer applies. Renew or remove it.`
- Footer when findings or accepted entries exist:
  ``<sub>fail_on=LEVEL · result: failing|passing · run `bloodoas explain <rule>` for the full explanation</sub>``.

### Text

The default text report prints `BREAKING  rule  subject`, two-space-indented `message`,
`details: bloodoas explain rule`, and a blank line per finding. It ends with
`N finding(s): E error(s), W warning(s)`, a `bloodoas bless` hint, optional accepted and expired
lines, and `result: failing|passing (fail_on=LEVEL)`. The accepted and result lines are omitted
when there is nothing to report.

### Machine-readable output versioning

JSON check reports carry a top-level `schemaVersion` field with the integer value `1`. The
field covers `bloodoas check --format json`, `bloodoas check --json`, the npm
`checkJson()`/`check()` report and the WASM `bloodoas_check_json` output. Error objects returned
by `checkJson()` or the WASM export for parse or UTF-8 failures keep the same field and value:
`{"schemaVersion":1,"ok":false,"error":"..."}`.

The current top-level key order is `schemaVersion`, `ok`, `fail_on`, `summary`, `findings`,
`accepted`. Parse error objects use `schemaVersion`, `ok`, `error`. Consumers should read
fields by name rather than position, but the emitted order is stable for a given
`schemaVersion`.

Compatibility rules:

- Adding a field, such as a new finding property or summary counter, is backward-compatible and
  keeps the same `schemaVersion`. Consumers ignore unknown fields within a supported version.
- Renaming or removing a field, changing a field's type, or changing the meaning of `ok`,
  `fail_on` or severity values changes the report shape. It increments `schemaVersion` and is a
  breaking change.
- Consumers check `schemaVersion` before reading fields. A report with a `schemaVersion` they
  do not support should be rejected rather than parsed on a best-effort basis.
- The native CLI, npm and WASM builds share the report shape, so they share the same
  `schemaVersion`.
- SARIF keeps its own `version: "2.1.0"` and `$schema` fields. GitHub annotations and Markdown
  remain human-readable formats without a schema version.

## Fix output

`bloodoas fix` rewrites the revision and writes one YAML document to `-o OUT` (or `--out OUT`).
`--dry-run` prints the fixes without writing. Compatibility guarantees and limits:

- Output is YAML, including for JSON inputs. It is not valid JSON output, does not preserve
  comments, and does not promise preserved key order, quoting, indentation or flow style.
- The output is a complete spec, not a patch. `fix` does not modify the input files.
- For a multi-file spec, output is one bundled YAML document carrying referenced files under
  `x-bloodoas-bundle`. Fixing a bundled spec against an inline spec, or the reverse, rebases
  imported `$ref` pointers so restored nodes resolve.
- The semantic target is a spec that re-checks clean against the base spec with the same rules.
  Byte-for-byte output may differ between releases as rules and the YAML emitter change.
- When no fixes apply, `fix` does not write the output file and reports that no fixes are
  needed. When a spec cannot be parsed or `-o` is missing without `--dry-run`, it exits 2.
- The WASM `fix()` and `fix_yaml()` entry points return the same YAML string, or `""` when a
  spec cannot be parsed.

## Policy and accepted-break files

### `bloodoas.yaml`

The policy file is discovered in the current working directory as `bloodoas.yaml`, or selected
with `--config FILE`. It accepts `fail_on` and a `rules` mapping as described under
[Rule IDs, severities and policy overrides](#rule-ids-severities-and-policy-overrides). The
format is a YAML mapping. `bloodoas bless` does not read this file.

### `bloodoas.bless.yaml`

`check` loads `bloodoas.bless.yaml` from the current working directory unless `--bless FILE` is
given. The schema is:

```yaml
bless:
  - rule: operation-removed
    subject: POST /pets
    reason: v2 rollout; clients migrate during Q1
    until: '2027-03-31'
```

- Every entry needs string `rule`, `subject`, `reason` and `until` fields. `until` must be an ISO
  date (`YYYY-MM-DD`), otherwise loading exits 2.
- Matching is exact on `rule` plus `subject`, using the same strings printed in reports. There
  are no globs, regexes or rule-only matches. Subject format changes therefore break existing
  bless entries; pin the BloodOAS version when subjects matter.
- `until` is inclusive in UTC. A finding whose blessing has `until >= today` is accepted and
  removed from active `findings`; it appears in `accepted`. When `until < today`, the finding is
  active again and the entry counts as expired in `summary.expired_blessings`, text and Markdown
  reports. Expired entries that match no finding are not counted.
- `bloodoas bless <rule> --subject TEXT --reason TEXT --until YYYY-MM-DD [--file FILE]` validates
  the rule ID and date, replaces an existing entry with the same `rule` and `subject`, and
  rewrites the file. It writes `bloodoas.bless.yaml` by default. The rewrite emits the standard
  header and entries, so comments and unrelated formatting in the file are not preserved.
- `bloodoas bless --list [--file FILE]` lists entries and exits 0. `bless` does not accept
  `--json`; JSON reports come from `check --json`.

## CLI surface

Native commands and flags:

```text
bloodoas check <base> <revision> [--fail-on error|warn|never] [--config FILE] [--bless FILE]
                                 [--format text|json|sarif|github|markdown] [--artifact-uri URI]
bloodoas check ... --json          alias for --format json
bloodoas fix <base> <revision> -o <out> | --out <out>
bloodoas fix <base> <revision> --dry-run
bloodoas explain [<rule-id>|list]
bloodoas rules [--json]
bloodoas bless <rule> --subject TEXT --reason TEXT --until YYYY-MM-DD [--file FILE]
bloodoas bless --list [--file FILE]
bloodoas --help | -h | help
bloodoas --version | -V
```

Exit codes:

- `0`: clean check, fixed revision, successful `fix --dry-run`, `explain`, `rules`, `bless`,
  help or version.
- `1`: `check` only, when active findings reach `fail_on`.
- `2`: usage error, unknown command/option/rule, missing or invalid file, parse error, invalid
  policy or bless file, invalid date, or failed `git show`. Errors go to stderr prefixed with
  `bloodoas: `.

Input formats and resolution:

- Specs are YAML or JSON OpenAPI 3.x documents. The parser accepts YAML 1.2, which includes JSON.
  It does not fetch network resources or resolve anchor fragments (`#name`).
- An argument is read as a file path when that path exists. Otherwise, if it contains `:`, it is
  read as `<git-ref>:<path>` with `git show`; `git` must be on `PATH`. A missing path without
  `:` exits 2.
- Relative external `$ref` files resolve relative to the spec directory, or from the same git
  ref for `<ref>:<path>` inputs. External files are loaded recursively, rewritten to local
  pointers under `x-bloodoas-bundle` and checked like local schemas. Chained files and `allOf`
  branches from other files are supported.
- Remote `http://` and `https://` `$ref` values are left untouched and unresolved. They are
  never fetched.
- `x-bloodoas-bundle` is emitted by `fix` for multi-file inputs. Namespace keys such as `f1`, `f2`
  are assigned in traversal order; consumers should treat them as generated identifiers. The
  bundled document is valid input to later `check` and `fix` runs.
- The npm/WASM CLI is a subset: file paths only, `check` text/JSON, `fix`, `explain`, `rules`.
  It does not support git refs, policy, bless, SARIF, GitHub annotations or Markdown, and its
  `--format` accepts only `text` and `json`. It uses the same exit codes 0, 1 and 2.

## npm and WASM API

The published package is `bloodoas` (ESM, Node.js 18 or newer, no install scripts, no runtime
network calls). Package exports:

- `bloodoas`: Node entry exporting `check`, `checkJson`, `fix`, `rules`, `load`, `BloodOAS`,
  `fromBytes` and `version`.
- `bloodoas/browser`: browser entry exporting `load(url?)`, `BloodOAS`, `fromBytes` and
  `version`. `load` fetches and instantiates the WASM module.
- `BloodOAS` instances expose `checkJson(baseText, revisionText)`, `check(baseText, revisionText)`,
  `fix(baseText, revisionText)` and `rules()`.

Report and result contracts:

- `check()` returns the parsed report object with `schemaVersion`, `ok`, `fail_on`, `summary`
  (`total`, `errors`, `warnings`, `accepted`, `expired_blessings`), `findings` and `accepted`.
  The WASM build always uses the default policy (`fail_on: error`, no rule overrides) and does
  not read policy or bless files, so accepted is empty and blessing counters are 0.
- `checkJson()` returns the same JSON reported by `check --json`, or
  `{"schemaVersion":1,"ok":false,"error":"..."}` for parse or UTF-8 errors.
- `fix()` returns YAML text, or `""` when either spec cannot be parsed.
- `rules()` returns rule objects with `id`, `title`, `severity`, `what`, `why`, `fix` and
  `example`.
- Raw WASM exports `bloodoas_check_json`, `bloodoas_fix_yaml` and `bloodoas_rules_json` use the
  buffer protocol: write UTF-8 result bytes into the caller buffer and return the byte count, or
  return the negative required size when the buffer is too small. The JS wrapper handles
  retrying. Prefer the JS API; changes to the raw WASM ABI are documented as well.
- `package.json` declares `engines.node >= 18`, `type: module`, `sideEffects: false` and
  `publishConfig.access: public`.

## Version alignment

A release uses one `X.Y.Z` version. These files carry a copy that must be bumped together:

| File | What carries the version |
|---|---|
| `package.blood` | `Package.version` |
| `cli.blood` | usage header and `--version` output |
| `format.blood` | SARIF `runs[0].tool.driver.version` |
| `npm/package.json` | package version |
| `npm/lib/core.js` | exported `version` constant |
| `action.yml` | default `version` input (`vX.Y.Z`) |
| `editors/vscode/package.json` | extension version |
| `README.md`, `editors/vscode/README.md` | install examples and status text |
| `CHANGELOG.md` | release entry |

The npm tarball version, binary `--version`, SARIF driver version and action default are expected
to agree for a release. The VS Code extension is versioned with the project and requires a
compatible native CLI; the npm WASM CLI cannot back the extension because it lacks git ref
support.

## Blood toolchain pinning

BloodOAS pins Blood `0.0.30` in `package.blood` (`toolchain: "0.0.30"`). `package.lock` pins the
`yaml` dependency to Blood tag `v0.0.30` (commit
`c28f09053cb2fdabfd3bd6ee6aa8222ad3614309`). CI, the release workflow and the benchmark workflow
install Blood 0.0.30 explicitly, including the Windows installer from the `v0.0.30` tag. Blood
0.0.30 needs upstream Clang 18+ or Apple Clang 17+ on non-Windows AArch64 (Linux arm64 and macOS
arm64); x86-64 and Windows ARM64 keep the Clang 16+ floor. Windows release builds also pin LLVM
21.1.8 and its SHA-256 in `.github/workflows/release.yml`.

Upgrade policy:

- Bump the Blood toolchain in its own change after verifying `blood check`, `blood lint`,
  `blood test`, `scripts/build-wasm.sh`, `cd npm && npm test`, the benchmark and a Windows build.
- Update `package.blood`, `package.lock`, workflow install pins, `README.md`, `docs/WINDOWS.md`
  and any compiler-specific notes together. Rebuild both WASM copies and rerun smoke tests.
- Treat a toolchain upgrade as potentially behavior-changing: parser, emitter or stdlib changes
  can change findings, fix YAML or WASM output. Record user-visible changes in `CHANGELOG.md`.
- Remote `http(s)` `$ref` fetching stays out of scope until a pinned Blood toolchain provides the
  required audited HTTP/TLS support in `std`; Blood 0.0.30 still keeps HTTPS in the unaudited
  first-party `http.tls` and `tls` packages, and upgrading Blood does not by itself enable
  network fetches.

## Deprecation policy

Until 1.0, the project aims to keep contract changes predictable even though 0.x minor releases
may break compatibility:

- Additive changes (new rules, optional flags, new output fields, new docs) ship in minor
  releases. Defect fixes ship in patch releases and do not change documented contracts.
- Breaking changes ship in a minor release (or a major release after 1.0) and are listed under
  Changed or Removed in `CHANGELOG.md` with a migration note.
- Deprecated CLI flags, commands, rule IDs and output fields remain accepted for at least one
  subsequent minor release when practical, and are marked deprecated in the changelog and docs.
  Removal happens in a later minor release before 1.0, or in the next major release after 1.0.
- Rule ID renames keep the old name working as an alias for at least one minor release where
  feasible. Subject format changes that affect `bloodoas.bless.yaml` are called out explicitly
  and should include an upgrade note.
- JSON field changes follow the `schemaVersion` rules under
  [Machine-readable output versioning](#machine-readable-output-versioning). Removing a field
  or changing its shape without a version bump is a bug.
- There is no automated deprecation warning in the 0.22.0 CLI. Deprecations are announced in
  `CHANGELOG.md` and the affected docs. The project does not use git tags as mutable aliases:
  `vX.Y.Z` tags are immutable.

## Release checklist

The step-by-step commands live in [`docs/RELEASE_CHECKLIST.md`](RELEASE_CHECKLIST.md). Every
release covers:

- [ ] Update all version copies listed in [Version alignment](#version-alignment) and
      `CHANGELOG.md`.
- [ ] Run `blood check`, `blood lint` (0 findings), `blood test`, `blood build -o bloodoas`, and
      `cd npm && npm test`; rebuild WASM with `scripts/build-wasm.sh`.
- [ ] Verify from a clean clone of the release commit.
- [ ] Refresh the benchmark and stat cards, or record why unchanged.
- [ ] Run the VS Code extension checks, package the extension and bump its version when changed.
- [ ] Commit, tag `vX.Y.Z` and push the tag to trigger `.github/workflows/release.yml`.
- [ ] Watch the release workflow and verify release assets, SHA-256 checksums including
      `bloodoas-windows-x64.exe`, and npm provenance through trusted publishing.
- [ ] Update the Homebrew tap formula and the demo repository action ref.
- [ ] Publish or attach the VS Code extension when applicable, and publish the GitHub release
      notes.

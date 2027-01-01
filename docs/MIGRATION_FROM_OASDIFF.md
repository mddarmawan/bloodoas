# Migrating from oasdiff to BloodOAS

This guide maps an existing oasdiff setup to BloodOAS 0.20.0. The command examples were checked against this repository's CLI and fixtures. oasdiff examples follow the 1.46.0 documentation listed in [docs/RULE_COVERAGE.md](RULE_COVERAGE.md); check `oasdiff --help` if you run a newer release.

BloodOAS is a focused breaking-change checker: find the change, explain why clients break, and optionally rewrite the revision so it stays compatible. oasdiff covers a much larger changelog catalogue and has commands BloodOAS does not. Read [Differences that matter](#differences-that-matter) before switching CI over, and consider running both tools in parallel for a release cycle.

## Command mapping

| Task | oasdiff 1.46.0 | BloodOAS 0.20.0 |
|---|---|---|
| Find breaking changes | `oasdiff breaking base.yaml openapi.yaml` | `bloodoas check base.yaml openapi.yaml` |
| Fail on errors | `oasdiff breaking --fail-on ERR base.yaml openapi.yaml` | `bloodoas check --fail-on error base.yaml openapi.yaml` (also the default) |
| Fail on errors and warnings | `oasdiff breaking --fail-on WARN base.yaml openapi.yaml` | `bloodoas check --fail-on warn base.yaml openapi.yaml` |
| Report without failing | Run `oasdiff breaking` without `--fail-on` | `bloodoas check --fail-on never base.yaml openapi.yaml` |
| Compare against a git ref | `oasdiff breaking origin/main:openapi.yaml openapi.yaml` | `bloodoas check origin/main:openapi.yaml openapi.yaml` |
| Text report | Default `oasdiff breaking` output | `bloodoas check ... --format text` (default) |
| JSON report | `oasdiff breaking --format json ...` | `bloodoas check ... --format json` or `--json` |
| YAML report | `oasdiff breaking --format yaml ...` | No YAML report. Use JSON or SARIF. |
| GitHub annotations | `--format githubactions` | `--format github` |
| Markdown report | `--format markdown` | `--format markdown` (summary table for `$GITHUB_STEP_SUMMARY` or PR comments) |
| SARIF | Not emitted by oasdiff breaking | `--format sarif` (SARIF 2.1.0; file-level locations) |
| JUnit, HTML, single-line | `--format junit`, `html`, `singleline` | No equivalent |
| Changelog with non-breaking INFO entries | `oasdiff changelog base.yaml openapi.yaml` | No `changelog` command. BloodOAS reports error and warning findings only. |
| Full structural diff | `oasdiff diff`, `oasdiff summary` | No equivalent |
| Rule catalogue | `oasdiff checks changelog` | `bloodoas rules` or `bloodoas rules --json` |
| Explain one rule | Hosted docs or `oasdiff checks changelog` | `bloodoas explain <rule-id>` (offline, with example) |
| Fix the revision | No equivalent | `bloodoas fix base.yaml openapi.yaml -o fixed.yaml` |
| Single-spec validation | `oasdiff validate` | No equivalent; `check` compares two specs |
| Composed specs, globs, URLs, stdin | `--composed` globs, HTTP(S) URLs, `-` for stdin | Local files and `<git-ref>:<path>` only. External relative `$ref` files are bundled. Remote `http(s)` refs are never fetched. |

Short flag note: oasdiff accepts `-f` as well as `--format`. BloodOAS accepts only `--format` (plus the `--json` alias for `--format json`). BloodOAS `--format` accepts `text`, `json`, `sarif`, `github` and `markdown`.

Exit codes match the usual CI pattern:

- `0`: clean check, or the revision was fixed.
- `1`: active findings reach `fail_on`.
- `2`: usage, parse, policy, bless, git or file error.

BloodOAS fails on errors by default. oasdiff `breaking` exits 0 unless you pass `--fail-on`, so add `--fail-on` or `fail_on` in the policy file when switching, or keep `--fail-on` equivalent in the new job. See `docs/STABILITY.md` for the full CLI contract.

## Git refs and base handling

Both tools accept `<ref>:<path>` inputs. BloodOAS resolves them with `git show <ref>:<path>`, so `git` must be on `PATH` and the ref must exist locally. Relative external `$ref` files resolve from the same git ref.

```sh
# Compare the working tree spec with the fetched base branch.
git fetch --depth=1 origin main
bloodoas check origin/main:openapi.yaml openapi.yaml
```

There is no `--fetch` flag in BloodOAS. Fetch the base ref first, as in the GitHub Actions example below. A spec argument is read as a file path when that path exists; otherwise, if it contains `:`, BloodOAS treats it as `<ref>:<path>` and calls `git show`. A missing path without `:` exits 2.

If you currently compare temporary files exported with `git show`, you can pass the ref directly instead:

```sh
# Before
git show origin/main:openapi.yaml > /tmp/base.yaml
oasdiff breaking /tmp/base.yaml openapi.yaml

# After
bloodoas check origin/main:openapi.yaml openapi.yaml
```

BloodOAS does not read HTTP(S) URLs or stdin. It also has no `--prefix-base`, `--strip-prefix`, `--match-path` or composed-mode glob flags. Keep oasdiff for those workflows, or check one spec pair at a time.

## Configuration and policy mapping

oasdiff reads `.oasdiff.{json,yaml,yml,toml,hcl}` or legacy `oasdiff.*` from the working directory, or a file named with `--config` or `OASDIFF_CONFIG`. BloodOAS reads `./bloodoas.yaml` from the working directory, or `--config FILE`. A missing default file is not an error; a missing explicit `--config` file exits 2.

Typical `.oasdiff.yaml` settings and their BloodOAS equivalents:

| oasdiff setting | BloodOAS equivalent | Notes |
|---|---|---|
| `fail-on: ERR` | `fail_on: error` | `fail-on: WARN` maps to `fail_on: warn`. |
| No `fail-on` (always exit 0) | `fail_on: never` | `never` still prints findings and sets `ok` to true, with exit 0. |
| `severity-levels` file: `check-id err\|warn\|info\|none` | `rules:` mapping in `bloodoas.yaml`: `<bloodoas-rule>: error\|warn\|off` | oasdiff check IDs do not map one to one. Use [docs/RULE_COVERAGE.md](RULE_COVERAGE.md) and `bloodoas rules --json`. BloodOAS has no `info` output level; use `off` to silence a finding or keep it as `warn`. |
| `err-ignore`, `warn-ignore` | `bloodoas.bless.yaml` entries or `--bless FILE` | BloodOAS matching is exact on `rule` plus `subject`, with a reason and expiry date. See below. |
| `format: json` | CLI flag `--format json` | `bloodoas.yaml` accepts only `fail_on` and `rules`; unknown top-level keys are ignored. Put format flags in the command, action inputs or script. |
| `exclude-elements`, `exclude-extensions`, `attributes`, `lang` | No equivalent | BloodOAS compares the contract fields its rules read. It does not produce localized or annotated changelogs. |
| `flatten-allof`, `composed`, `allow-external-refs`, `--auto-upgrade` | No policy flags | BloodOAS merges `allOf` when checking schemas and bundles local external `$ref` files. It never fetches remote refs. |

Example `.oasdiff.yaml`:

```yaml
# .oasdiff.yaml
fail-on: ERR
err-ignore: ignore-err.txt
warn-ignore: ignore-warn.txt
```

Replacement `bloodoas.yaml`:

```yaml
# bloodoas.yaml
fail_on: error

rules:
  operation-removed: error
  response-removed: error
  request-property-removed: warn
  operation-id-changed: off
```

Policy rules from `docs/STABILITY.md` worth knowing:

- `fail_on` accepts `error`, `warn` or `never`; `err`, `warning`, `off` and `none` are also accepted spellings in the parser and are normalized in output.
- `--fail-on LEVEL` overrides only `fail_on`; rule overrides from `bloodoas.yaml` still apply.
- `rules` values accept `error`, `warn` or `off`. `off` drops the finding before output, exit-code and bless handling.
- Unknown rule IDs in `rules` are parsed but have no effect. Validate names with `bloodoas rules --json` rather than guessing.
- Invalid policy YAML, a non-string level or a non-mapping `rules` value exits 2.

Check a config explicitly before switching CI:

```sh
bloodoas check fixtures/base.yaml fixtures/revision.yaml --config bloodoas.yaml
```

`bloodoas check` exits 1 on the three fixture findings with the policy above because `fail_on: error` and three rules remain at `error`.

## Ignore files and bless entries

oasdiff ignores are human-readable lines passed with `--err-ignore` or `--warn-ignore` (or their config keys). A line names an endpoint or `components`, a description, and sometimes a date:

```text
# ignore-err.txt (oasdiff)
GET /api/{domain}/{project}/badges/security-score removed the success response with the status '200'
components removed the schema 'rules'
```

BloodOAS replaces ignore files with accepted entries in `bloodoas.bless.yaml`. Each entry has a rule ID, the exact reported subject, a reason and an ISO expiry date:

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

How matching works:

- `check` loads `./bloodoas.bless.yaml` automatically, or `--bless FILE` selects another file.
- Matching is exact on `rule` plus `subject`, using the strings printed in reports. There are no globs, regexes or rule-only entries.
- `until` is inclusive in UTC. Entries still active are removed from `findings` and listed in `accepted`. Expired entries reactivate the finding and add `expired: N blessing(s) no longer apply; renew or remove them`.
- `bloodoas bless` rewrites the file and replaces an existing entry with the same `rule` and `subject`. It writes a standard header, so comments and unrelated formatting are not preserved.
- `bloodoas bless --list` shows entries. `bless` does not accept `--json`; use `bloodoas check --json` for JSON output, which reports `accepted` and `summary.accepted` / `summary.expired_blessings`.
- Subject formats can change between minor releases. Pin the BloodOAS version if you depend on exact bless subjects.

To convert an ignore line, run the check and copy the `rule` and `subject` from its output:

```sh
bloodoas check base.yaml openapi.yaml --format json \
  | python3 -c 'import json,sys; [print(f["rule"], "|", f["subject"]) for f in json.load(sys.stdin)["findings"]]'

bloodoas bless <rule> --subject "<exact subject>" --reason "<ticket or policy>" --until 2027-03-31
```

oasdiff has a deprecation and sunset-date policy (`--deprecation-days-stable`, `--deprecation-days-beta`, stability levels and version bump checks). BloodOAS does not model those; it uses bless entries with reason and expiry for accepted breaks. If your ignores relied on oasdiff's sunset logic, review those entries manually before removing the old ignore files.

## Auto-fix workflow

BloodOAS can rewrite the revision so it re-checks clean against the base spec. oasdiff has no equivalent command.

```sh
# Preview the fixes.
bloodoas fix fixtures/base.yaml fixtures/revision.yaml --dry-run

# Write the fixed revision.
bloodoas fix fixtures/base.yaml fixtures/revision.yaml -o fixed.yaml

# Verify the result.
bloodoas check fixtures/base.yaml fixed.yaml
```

Verified output on the repository fixture:

```text
wrote fixed.yaml (3 fix(es) applied)
  fixed: operation-removed  POST /pets
  fixed: operation-removed  GET /pets/{id}
  fixed: response-removed  DELETE /pets/{id} response 404
```

What `fix` restores: removed operations and responses, removed parameters, responses, response headers, request bodies, properties, media type entries and schemas, security schemes, flows, scopes and requirements, sets requested fields optional again, reverts type, format, enum, constraint, nullability, serialization, content type and additionalProperties changes, and more. Run `bloodoas explain <rule>` for the fix attached to a specific rule.

Limits from `docs/STABILITY.md`:

- Output is one complete YAML document, including when the input was JSON. Comments and original formatting are not preserved.
- Input files are not modified. `fix` needs `-o OUT` or `--dry-run`.
- Multi-file specs are written as one bundled YAML document with referenced files under `x-bloodoas-bundle`.
- If no fixes apply, `fix` does not write the output file and prints `No fixes needed; the revision already passes every rule.`
- The semantic target is a revision that re-checks clean against the base spec with the same rules. Byte-for-byte output can change between releases.

## GitHub Action usage

oasdiff's action uses `base` and `revision` inputs, for example `oasdiff/oasdiff-action/breaking@v0` with `base: origin/${{ github.base_ref }}:openapi.yaml`. BloodOAS uses the same input names on `mddarmawan/bloodoas@v0.20.0`, plus `fail-on`, `config`, `comment`, `github-token` and `version`.

```yaml
name: openapi-compat
on: pull_request

jobs:
  bloodoas:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      pull-requests: write
    steps:
      - uses: actions/checkout@v7
      - run: git fetch --depth=1 origin ${{ github.base_ref }}
      - uses: mddarmawan/bloodoas@v0.20.0
        with:
          base: origin/${{ github.base_ref }}:openapi.yaml
          revision: openapi.yaml
```

Details from `action.yml`:

| Input | Required | Default | Meaning |
|---|---|---|---|
| `base` | yes | | Base spec path or `ref:path` |
| `revision` | yes | | Revised spec path |
| `fail-on` | no | `error` | Lowest level that fails the job: `error`, `warn` or `never` |
| `config` | no | `""` | Optional path to a `bloodoas.yaml` policy file |
| `comment` | no | `"true"` | Post the Markdown report as a PR comment on `pull_request` events |
| `github-token` | no | `""` | Token for the PR comment; defaults to `github.token`; needs `pull-requests: write` |
| `version` | no | `v0.20.0` | Release tag to download |

The action has no declared outputs. It downloads the release binary for the runner, runs `check`, appends the Markdown report to `$GITHUB_STEP_SUMMARY`, optionally comments on the PR with `gh pr comment`, and exits with the check status. It never uploads specs. Set `comment: false` if you do not want PR comments or do not grant `pull-requests: write`.

The action supports Linux x64, Linux arm64, macOS arm64 and Windows x64 runners. It exits 2 on unsupported runners (macOS Intel and Windows arm64 are not built). For Windows, use a release that includes `bloodoas-windows-x64.exe`. v0.20.0 includes it; older releases may not. See [docs/WINDOWS.md](WINDOWS.md).

For code scanning, run the CLI directly and upload SARIF:

```sh
bloodoas check origin/main:openapi.yaml openapi.yaml --format sarif > bloodoas.sarif
```

`--artifact-uri URI` overrides the `artifactLocation.uri` in SARIF and GitHub annotations. For a git ref input, BloodOAS strips the `ref:` prefix by default. SARIF locations are file-level, with no line or column.

## Pre-commit hook

oasdiff ships a pre-commit hook (`oasdiff-breaking`) that uses `breaking-files`. BloodOAS has no multi-file `breaking-files` equivalent, so define one local hook per spec in `.pre-commit-config.yaml`:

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

The hook needs `bloodoas` on `PATH` (a release binary or `blood build -o ...`) and `origin/main` present locally. Without the pre-commit framework, put the same command in `.git/hooks/pre-commit` and make the file executable. The command compares the saved working file with the ref; a new untracked file does not have a base version.

## npm, WASM and browser playground

The npm package is `bloodoas` (ESM, Node.js 18 or newer, no install scripts, no runtime network calls). It ships the WebAssembly build:

```sh
npx bloodoas check base.yaml openapi.yaml
npx bloodoas explain operation-removed
npx bloodoas fix base.yaml openapi.yaml -o fixed.yaml
npx bloodoas rules --json
```

The WASM CLI is a subset of the native binary. From `docs/STABILITY.md`:

- Supports file paths only, `check` with text or JSON, `fix`, `explain` and `rules`.
- Does not support git refs, `bloodoas.yaml` policy files, `bloodoas.bless.yaml`, SARIF, GitHub annotations or Markdown. `--format` accepts only `text` and `json`.
- Uses default policy (`fail_on: error`, no rule overrides). Exit codes are still 0, 1 and 2.

JavaScript API:

```js
import { check, fix, rules } from "bloodoas";

const report = check(baseText, revisionText);
if (!report.ok) {
  for (const f of report.findings) console.log(f.rule, f.subject);
}
const fixedYaml = fix(baseText, revisionText);
```

Browser entry: `import { load } from "bloodoas/browser"`, then `load(url)` and `bloodoas.check(baseText, revisionText)` / `bloodoas.fix(...)`. The browser playground at <https://mddarmawan.github.io/bloodoas/playground.html> runs the same WASM client-side; nothing is uploaded.

Use the native binary when you need git refs, policy, bless or CI report formats. The npm package metadata is in `npm/package.json` and `npm/README.md`.

## VS Code diagnostics

The extension in [`editors/vscode/`](../editors/vscode/README.md) compares the open or saved OpenAPI YAML/JSON file with the same path at a git base ref and publishes findings in the Problems panel.

- Requirements: VS Code 1.85+, native `bloodoas` 0.20.0 or compatible on `PATH` (or `bloodoas.path`), `git` on `PATH`, and a workspace inside a git repository.
- Settings: `bloodoas.path` (default `bloodoas`), `bloodoas.failOn` (default `error`), `bloodoas.baseRef` (default `HEAD`).
- Commands: **BloodOAS: Check Current File**, **BloodOAS: Fix Against Base Ref** (dry-run preview and confirmation before rewriting as YAML), **BloodOAS: Clear Diagnostics**.
- Checks run on open, debounced save, settings change and manual command. Findings accepted through `bloodoas.bless.yaml` are not shown as diagnostics. Each run is logged to the **Output** channel named `BloodOAS`.
- Limitations: locations are approximate and fall back to file-level when no key matches; only the active file is checked; new or untracked files show no diagnostics; the npm WASM CLI cannot back the extension because it lacks git ref support.
- Publishing status: the VS Code extension is packaged from `editors/vscode` and is not listed on the Visual Studio Marketplace or Open VSX as of this document. Packaging and publish commands are in [`editors/vscode/PUBLISHING.md`](../editors/vscode/PUBLISHING.md) and [`docs/ADOPTION.md`](ADOPTION.md).

## Differences that matter

### Rule set size is not comparable

BloodOAS 0.21.0 ships 66 focused rules. Each rule has an offline explanation (`what`, `why`, `fix`, example) and an auto-fix path in `bloodoas fix`. All 66 default to `error`; policy can set a rule to `warn` or `off`.

oasdiff 1.46.0 has 815 checks in `oasdiff checks changelog`: 635 hand-written plus 180 generated bound checks. By default, 375 are `ERR`, 24 are `WARN` and 416 are `INFO`. `oasdiff checks validate` is a separate single-spec rule set and is not part of that number.

The counts measure different things. oasdiff expands bounds into generated per-scope and per-direction checks and splits many changes into separate IDs. One BloodOAS rule can cover dozens of oasdiff checks, and one oasdiff check family can cover only part of a BloodOAS rule. [docs/RULE_COVERAGE.md](RULE_COVERAGE.md) maps every BloodOAS rule to oasdiff 1.46.0 check IDs and lists the remaining gaps. It is a 0.19.0 snapshot with 50 rules; the 0.20.0 note at the top lists the eight recommended gaps added in 0.20.0 (`request-body-constraint-tightened`, `response-body-constraint-loosened`, `response-additional-properties-widened`, `response-header-constraint-loosened`, `union-branch-added`, `response-body-became-nullable`, `request-body-nullable-changed`, `parameter-nullable-changed`) and the extension of constraint rules with array/object bounds and `uniqueItems`. The remaining recommendations stay on the backlog.

### Measured differential coverage

[docs/DIFFERENTIAL.md](DIFFERENTIAL.md) compares both tools on the checked-in fixtures and pinned Petstore, OpenAI and Stripe revisions. It is generated by `scripts/diff/run.sh` and is a point-in-time measurement, not a guarantee for every spec.

Published 0.21.0 numbers:

- 78 spec pairs: 26 fixture pairs and 52 public-spec mutation pairs from 20 deterministic mutations; 0 pair errors.
- 189 BloodOAS findings and 147 oasdiff breaking findings.
- 134 matched change keys; 134 BloodOAS findings and 146 oasdiff findings were matched.
- 1 oasdiff-only change key remains: a request root changing from object to array, where BloodOAS reports `schema-type-changed` and oasdiff also reports the old properties as removed.
- 55 BloodOAS-only change keys (55 raw findings): 43 classified as `oasdiff-non-breaking`, 12 as `bloodoas-extra-rule` and 0 as `needs-review`.
- Public specs alone: 52 pairs, 52 BloodOAS findings, 35 oasdiff findings, 35 matched keys, 0 oasdiff-only keys and 17 BloodOAS-only keys.

Read the counts by change key, not raw finding count. One BloodOAS finding can match several oasdiff findings that share a key (for example several enum values removed from one property), and a parameter location change expands into two keys. `oasdiff-only` rows are real gaps to review for your API; `BloodOAS-only` rows are split into severity/policy differences, extra BloodOAS rules and unexplained cases worth reviewing. The report is a point-in-time measurement on this corpus and should be rerun on your own specs. Re-run the harness on your own specs before deciding the switch is safe.

### Intentional differences

These are design choices, not missing detection:

- **Path template renames are paired when unambiguous.** BloodOAS pairs exact paths first, then unique normalized template matches, so `/pets/{id}` becomes `/pets/{petId}` without reporting a removed operation and a new one. Ambiguous template collisions are left unpaired rather than guessed. Parameter rules intentionally exclude path parameters. oasdiff also matches renamed path parameters by default, but its path parameter checks and severities differ.
- **Response ranges are covered.** An exact base response code such as `404` is treated as still documented when the revision defines the matching range key `4XX`.
- **Response header, parameter content and security checks go further in places.** BloodOAS checks response header type, format, enum removal/widening, required removal and constraint loosening; parameter `content` media type changes; `style`/`explode` serialization; OAuth2 flow removal and scopes; and referenced security scheme credentials and endpoints. oasdiff 1.46.0 documents some of these as known limitations (for example parameter `content`, callbacks and response header object schema properties) or reports some changes as `INFO`.
- **Policy choices differ.** BloodOAS reports as errors several changes oasdiff lists as `WARN` or `INFO`: optional response property removal, non-success response status removal, response enum narrowing, operation removal without deprecation or sunset handling, operationId changes, discriminator mapping changes, OAuth scope removal, format changes, request property or parameter removal, and security component removal. Lower or disable rules in `bloodoas.yaml` if your API treats those as non-breaking. BloodOAS has no deprecation/sunset-date model, stability levels or version-bump policy.
- **BloodOAS does not generate a changelog.** It reports breaking findings only; there are no informational entries for additions or non-breaking edits.
- **Scope limits.** BloodOAS compares `paths` operations and referenced components. It does not check webhooks (oasdiff does), callbacks, tags or info metadata, unreferenced component cleanup, single-spec validation, `discriminator.propertyName`, or `unevaluatedProperties`. Remote `http(s)` `$ref` files are never fetched, anchor fragments (`#name`) are not resolved, and SARIF has file-level locations.

See the caveats in [docs/RULE_COVERAGE.md](RULE_COVERAGE.md) and the method and benchmark caveats in [docs/SPEED.md](SPEED.md) before quoting coverage or speed ratios.

## Migration checklist

- [ ] **Inventory current oasdiff usage.** List configured checks, severity overrides, ignore files and CI flags. `oasdiff checks changelog` prints the 815 check catalogue; inspect `.oasdiff.yaml` and any `err-ignore`, `warn-ignore` and `severity-levels` files. Record which checks you fail on (`--fail-on ERR` or `WARN`) and which are informational.

  ```sh
  oasdiff checks changelog > oasdiff-checks.txt
  grep -RIn "err-ignore\|warn-ignore\|severity-levels\|fail-on" .oasdiff.yaml .oasdiff.yml 2>/dev/null || true
  ```

- [ ] **Run the differential on your specs.** For the repository corpus, reproduce the published report without overwriting the checked-in copy:

  ```sh
  scripts/diff/run.sh --report /tmp/DIFFERENTIAL.md
  ```

  For your own base and revision pair, run both tools directly and compare findings. The harness corpus is fixed in `scripts/diff/run.py`; for other specs, use the two commands below and review the outputs side by side.

  ```sh
  bloodoas check base.yaml openapi.yaml --format json > bloodoas.json
  oasdiff breaking base.yaml openapi.yaml --format json > oasdiff.json
  ```

  Record oasdiff-only findings and decide for each whether BloodOAS has an equivalent rule, a policy difference or a real gap. The checklist is done when every breaking change in your last N API diffs is accounted for by a BloodOAS rule or an accepted risk.

- [ ] **Decide rule levels.** Create `bloodoas.yaml` with `fail_on` and `rules` that match your team's contract policy. Validate rule IDs with `bloodoas rules --json` and test with `--config`.

  ```yaml
  fail_on: error
  rules:
    operation-removed: error
    response-removed: error
    request-property-removed: warn
    operation-id-changed: off
  ```

  ```sh
  bloodoas check base.yaml openapi.yaml --config bloodoas.yaml
  ```

- [ ] **Convert intentional breaks to bless entries.** For each finding you previously ignored, add an entry with the exact rule and subject, a reason and an expiry date. Prefer `bloodoas bless` so the YAML is written consistently.

  ```sh
  bloodoas bless operation-removed \
    --subject "POST /pets" \
    --reason "v2 rollout; existing ignore converted from oasdiff" \
    --until 2027-03-31
  bloodoas bless --list
  bloodoas check base.yaml openapi.yaml
  ```

  Confirm accepted findings appear under `accepted` in `bloodoas check --format json` and in the text/Markdown reports. Renew or remove entries before `until` passes.

- [ ] **Switch the CI job.** Replace the oasdiff action or step with `mddarmawan/bloodoas@v0.20.0` or a pinned CLI download, keep the `git fetch` for the base branch, and set `fail-on`, `config` and `comment` inputs. Grant `pull-requests: write` only if you keep PR comments. Run the job on a branch that introduces a known break and confirm it fails for the expected reason.

  ```yaml
  - uses: actions/checkout@v7
  - run: git fetch --depth=1 origin ${{ github.base_ref }}
  - uses: mddarmawan/bloodoas@v0.20.0
    with:
      base: origin/${{ github.base_ref }}:openapi.yaml
      revision: openapi.yaml
      config: bloodoas.yaml
  ```

- [ ] **Remove the old ignore files and config.** Delete `err-ignore`, `warn-ignore`, `severity-levels` and `.oasdiff.yaml` only after the BloodOAS job has run through a normal PR cycle and every accepted break has a `bloodoas.bless.yaml` entry or a `rules` override. Keep the old job in a non-blocking state for one release if you need rollback. If you still need `changelog`, composed specs, validation or structured diff output, keep oasdiff for those commands rather than replacing it wholesale.

- [ ] **Update local workflow.** Add the pre-commit hook if you used oasdiff's, and point editor users at the VS Code extension or `bloodoas check` from the CLI. Pin the BloodOAS version in CI and local hooks; subjects and rule defaults can change in minor releases before 1.0. See [docs/STABILITY.md](STABILITY.md) for compatibility guarantees.

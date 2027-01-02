# Adoption and launch playbook

This playbook holds launch copy and distribution steps for BloodOAS 0.22.0. Nothing below has been posted or published by this document. Publishing needs the account credentials listed in the checklist and in [`editors/vscode/PUBLISHING.md`](../editors/vscode/PUBLISHING.md).

Status snapshot checked on 2027-01-01:

| Channel | Status | Evidence or next step |
|---|---|---|
| npm package `bloodoas` | Version `0.22.0` is latest; publishing hardening complete | Publishing access requires 2FA and disallows tokens; old tokens revoked. Trusted Publishing (OIDC) remains the release path. |
| GitHub release `v0.22.0` | Published with four binaries, npm tarball and `SHA256SUMS.txt` | Assets include `bloodoas-windows-x64.exe`. |
| Browser playground | Live | <https://mddarmawan.github.io/bloodoas/playground.html> returned 200. |
| Visual Studio Marketplace extension | **Live and validated** | Published 2027-01-02 with OIDC Trusted Publishing, version `0.22.0`: <https://marketplace.visualstudio.com/items?itemName=mddarmawan.bloodoas-vscode> |
| Open VSX extension | Deferred | Open VSX/Eclipse account creation was under maintenance; revisit later. Workflow skips Open VSX until `OVSX_PAT` or trusted publishing is configured. |
| GitHub Action Marketplace listing | **Live** | <https://github.com/marketplace/actions/bloodoas> |
| Awesome lists and directories | Partially submitted | APIs.guru handled by adding the `openapi3` repo topic. Awesome API DevTools PR [#295](https://github.com/yosriady/awesome-api-devtools/pull/295) is open. OpenAPI.Tools, Awesome REST and Awesome Integration require waiting until the project is older or has more adoption. |

## Visual Studio Marketplace listing

Status: ready to publish from `editors/vscode` version `0.22.0`.

### Listing copy

**Short description**

Catch breaking OpenAPI changes in VS Code against a git base ref.

**Long description**

BloodOAS compares an OpenAPI 3.x YAML or JSON file with the same path at a git base ref and reports breaking changes in the Problems panel. Each diagnostic carries the BloodOAS rule ID and message, with an approximate location in the document. All checking runs locally through the native `bloodoas` CLI; nothing is uploaded.

Features:

- Problems panel diagnostics for OpenAPI 3.x YAML and JSON files, comparing the saved file with the same path at `HEAD` or your configured base ref.
- Rule ID as the diagnostic code and `BloodOAS` as the source, with the full message from `bloodoas check`.
- **BloodOAS: Check Current File** runs a check immediately for the active editor.
- **BloodOAS: Fix Against Base Ref** runs `bloodoas fix --dry-run`, asks for confirmation, then rewrites the file with compatibility fixes as YAML.
- **BloodOAS: Clear Diagnostics** clears diagnostics and pending checks.
- Output channel named **BloodOAS** with run details, skip reasons, summaries and errors.
- Reads `bloodoas.yaml` policy and `bloodoas.bless.yaml` accepted breaks from the repository root, so accepted findings stay out of the Problems panel.
- Runs on open, debounced save (300 ms), settings changes and manual command.

Settings:

| Setting | Default | Description |
|---|---|---|
| `bloodoas.path` | `bloodoas` | Path to the BloodOAS executable. Bare names are looked up on `PATH`; relative paths resolve from the git repository root. |
| `bloodoas.failOn` | `error` | Passed to `bloodoas check --fail-on error\|warn\|never`. Diagnostics are still reported when set to `never`. |
| `bloodoas.baseRef` | `HEAD` | Git ref to compare against, for example `HEAD`, `origin/main` or a tag. |

Commands:

- **BloodOAS: Check Current File**
- **BloodOAS: Fix Against Base Ref**
- **BloodOAS: Clear Diagnostics**

Requirements:

- VS Code 1.85 or newer.
- Native `bloodoas` 0.22.0 or compatible on `PATH`, or `bloodoas.path` set to its absolute path. The npm WebAssembly CLI does not support git refs, policy files or bless files and cannot back this extension.
- `git` on `PATH`.
- A workspace folder inside a git repository with the file committed at the base ref.

Limitations to state in the listing:

- Locations are approximate because BloodOAS reports JSON Pointers rather than line/column data. When no key matches, the diagnostic falls back to the start of the file.
- Checks compare the saved file on disk with the git base ref. New or untracked files show no diagnostics.
- Only the active file is checked. Edits to external `$ref` files trigger a check of the main spec on its next save or manual check.
- Fixing a JSON file converts it to YAML. Comments, key order and formatting can change. Multi-file specs are written as one bundled YAML document with `x-bloodoas-bundle`.

Links for the listing body: <https://github.com/mddarmawan/bloodoas>, [`editors/vscode/README.md`](../editors/vscode/README.md) and [`editors/vscode/PUBLISHING.md`](../editors/vscode/PUBLISHING.md).

### Category, keywords and assets

- Category in `editors/vscode/package.json`: `Linters`, `Programming Languages`.
- Keywords in `editors/vscode/package.json`: `openapi`, `swagger`, `breaking-changes`, `bloodoas`, `yaml`, `json`.
- Publisher: `mddarmawan`. Extension ID: `mddarmawan.bloodoas-vscode`.
- License: Apache-2.0. Repository, homepage and issue URL are already set in `package.json`.
- Icon: `editors/vscode/package.json` has no `icon` field and the directory has no icon image. The extension can be packaged without one. Before publishing, add a 128x128 PNG (for example `editors/vscode/icon.png`), add `"icon": "icon.png"` to `package.json`, and repackage if you want a custom Marketplace icon. Keep that change in a separate extension commit.
- Screenshots: none are checked in. Capture the Problems panel and the Output channel from the Extension Development Host if you want gallery images. The README and CHANGELOG are packaged and shown by the Marketplace automatically.
- Do not edit `package.json` or add assets in the same change that updates this playbook unless you are intentionally packaging a new extension version.

### Publish commands and required token

From `editors/vscode/PUBLISHING.md`, with the current version `0.22.0`:

```sh
cd /path/to/bloodoas
blood build -o bloodoas
cd editors/vscode
npm run check
BLOODOAS_BIN="$PWD/../../bloodoas" npm test
npm run package:vsix
npx --yes @vscode/vsce ls --no-dependencies
unzip -l bloodoas-vscode-0.22.0.vsix
rm -f bloodoas-vscode-*.vsix   # only after the listing is verified; keep the VSIX for upload until then
```

Use the version from `editors/vscode/package.json`, currently `0.22.0`. The VSIX contains plain JavaScript with no runtime dependencies beyond VS Code and Node built-ins.

Required account setup (manual step):

1. Confirm the Visual Studio Marketplace publisher `mddarmawan` exists at <https://marketplace.visualstudio.com/manage>. Create it there if missing.
2. For the first release, open the publisher page, choose **New extension > Visual Studio Code**, upload `bloodoas-vscode-0.22.0.vsix` and submit for review. Manual upload needs no PAT.
3. For automated publishing, configure OIDC Trusted Publishing on the publisher page: Trusted Publishing > Create policy for owner `mddarmawan`, repository `bloodoas`, workflow filename `vscode-extension.yml`. Do not create a global Azure DevOps PAT; those are retired on January 27, 2027. The policy starts Inactive and expires if unused for 2 days.

For CI publishing, configure Marketplace Trusted Publishing for `mddarmawan/bloodoas` workflow `vscode-extension.yml` (no PAT secret). For Open VSX, add `OVSX_PAT` for the first release, then register Open VSX trusted publishing and remove it. Dispatch `vscode-extension` on `main` with `publish` enabled; the workflow only publishes on that manual dispatch. An interrupted publish can be retried with `--skip-duplicate` only when the same version is already present.

Verify:

```sh
code --install-extension mddarmawan.bloodoas-vscode
```

Open <https://marketplace.visualstudio.com/items?itemName=mddarmawan.bloodoas-vscode> and confirm the version and README render. Remove local VSIX files before committing.

## Open VSX publishing summary

Open VSX publishing is manual and separate from the GitHub workflow.

Required account and token (manual step):

1. Sign in at <https://open-vsx.org> with GitHub and confirm you own the namespace `mddarmawan`, or create it at <https://open-vsx.org/user-settings/namespaces> (or with `npx --yes ovsx create-namespace mddarmawan -p "$OVSX_PAT"` if the token allows namespace creation). The namespace must match `publisher` in `package.json`.
2. Create an access token at <https://open-vsx.org/user-settings/tokens>.
3. Read the token into `OVSX_PAT` without echoing it, then verify it can publish to the namespace:

```sh
read -rs OVSX_PAT && export OVSX_PAT
npx --yes ovsx verify-pat mddarmawan -p "$OVSX_PAT"
```

Publish from `editors/vscode` after packaging:

```sh
npm run package:vsix
npx --yes ovsx publish -p "$OVSX_PAT" bloodoas-vscode-0.22.0.vsix
```

To let `ovsx` package the current directory instead of reusing the VSIX, run `npx --yes ovsx publish --no-dependencies -p "$OVSX_PAT"`. Add `--skip-duplicate` only for an idempotent retry of an existing version. Never commit `OVSX_PAT` or write it into `package.json`, docs or workflows. For CI publishing, add the token as the GitHub repository secret `OVSX_PAT` and dispatch `vscode-extension` with `publish=true`; the workflow publishes to Open VSX when the secret is present and skips it with a notice otherwise.

Verify at <https://open-vsx.org/extension/mddarmawan/bloodoas-vscode> and with `code --install-extension mddarmawan.bloodoas-vscode` in a VS Code-compatible editor that uses Open VSX.

## GitHub Action Marketplace listing

### action.yml reference

The action is a composite action in [`action.yml`](../action.yml). Metadata:

- Name: `BloodOAS`
- Description: catch breaking OpenAPI changes, explain them, and show how to restore compatibility.
- Branding: icon `shield`, color `purple`.
- Runner support: Linux x64, Linux arm64, macOS arm64 and Windows x64. Unsupported runners exit 2. macOS Intel and Windows arm64 are not built.

Inputs:

| Input | Required | Default | Description |
|---|---|---|---|
| `base` | yes | | Base OpenAPI spec as a file path or `ref:path`, for example `origin/main:openapi.yaml` |
| `revision` | yes | | Revised OpenAPI spec path |
| `fail-on` | no | `error` | Lowest level that fails the job: `error`, `warn` or `never` |
| `config` | no | `""` | Optional path to a `bloodoas.yaml` policy file |
| `comment` | no | `"true"` | Post the Markdown report as a pull request comment on `pull_request` events |
| `github-token` | no | `""` | Token for the optional PR comment; needs `pull-requests` write; defaults to `github.token` |
| `version` | no | `v0.22.0` | bloodoas release tag to download |

Outputs: none are declared in `action.yml`. The job result comes from the `check` exit code, the `$GITHUB_STEP_SUMMARY` report and the optional PR comment. There are no step outputs to consume downstream.

Behavior to mention in the listing:

- Downloads the pinned release asset for the runner from `https://github.com/<repo>/releases/download/<version>/<asset>`.
- Runs `bloodoas check <base> <revision> --fail-on <fail-on>`, adding `--config <config>` when `config` is set.
- Appends the Markdown report to `$GITHUB_STEP_SUMMARY`.
- Posts the same Markdown as a pull request comment on `pull_request` events when `comment` is `true` and `gh` is available. Grant `pull-requests: write`, or set `comment: false`.
- Never uploads specs. The runner downloads the binary and analyzes specs locally.
- Supports Windows runners through `bloodoas-windows-x64.exe`.

### Listing copy

**Title:** BloodOAS

**Short description:** Catch breaking OpenAPI changes, explain them, and show how to restore compatibility.

**Long description:**

BloodOAS checks a revised OpenAPI spec against a base file or git ref in a pull request. It downloads the pinned BloodOAS binary for the runner, prints a text report, writes a Markdown summary to the Actions run page, optionally comments on the pull request, and fails the job when breaking changes reach `fail-on`. Specs are never uploaded.

- 72 focused breaking-change rules with offline explanations and `bloodoas fix`.
- Compares against a git ref such as `origin/main:openapi.yaml` without exporting temporary files. Fetch the base branch before the action runs.
- Optional `bloodoas.yaml` policy file for `fail_on` and per-rule `error`, `warn` or `off` levels.
- Accepts intentional breaks through `bloodoas.bless.yaml` with a reason and expiry date.
- Output formats for local or custom steps: text, JSON, SARIF, GitHub annotations and Markdown.
- Runs on Linux x64/arm64, macOS arm64 and Windows x64.
- Single native binary, Apache-2.0, no runtime or network calls during analysis.

Usage:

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
      - uses: mddarmawan/bloodoas@v0.22.0
        with:
          base: origin/${{ github.base_ref }}:openapi.yaml
          revision: openapi.yaml
```

Set `comment: false` to skip PR comments and omit `pull-requests: write`. For code scanning, run the CLI with `--format sarif` in a custom step and upload it with GitHub's `upload-sarif` action. See [`action.yml`](../action.yml), [`README.md`](../README.md) and [`docs/MIGRATION_FROM_OASDIFF.md`](MIGRATION_FROM_OASDIFF.md).

Suggested GitHub Marketplace category: Continuous integration (choose the final category in GitHub's publishing UI).

### Release and tag prerequisites

- The repository must be public and `action.yml` must be on the default branch.
- A release tag `vX.Y.Z` must exist with the binary assets the action downloads: `bloodoas-linux-x64`, `bloodoas-linux-arm64`, `bloodoas-macos-arm64`, `bloodoas-windows-x64.exe` and `SHA256SUMS.txt`.
- `v0.22.0` includes all four binaries. Releases published before the Windows build job was added do not include `bloodoas-windows-x64.exe`, so Windows jobs must pass a `version` with that asset. See [`docs/WINDOWS.md`](WINDOWS.md).
- The action does not verify `SHA256SUMS.txt` itself. It trusts the GitHub release download; SHA-256 verification is available in `install.sh` and `install.ps1`.
- Publishing the Action to the GitHub Marketplace is a manual step in GitHub's release/action UI with an account that has admin access to `mddarmawan/bloodoas`. After publishing, verify <https://github.com/marketplace/actions/bloodoas> and the "Use latest version" snippet.

### Version pin guidance

- Pin workflows to an immutable release tag: `uses: mddarmawan/bloodoas@vX.Y.Z`. The project treats `vX.Y.Z` tags as immutable (see [`docs/STABILITY.md`](STABILITY.md)).
- Keep `uses` and the `version` input aligned when you need a specific release, for example `uses: mddarmawan/bloodoas@v0.22.0` with `version: v0.22.0`. If `version` is omitted, the action default applies, which is `v0.22.0` for this release.
- Prefer pinning both `uses` and `version` in regulated CI so a future change to the action default cannot move your job to another binary unexpectedly.
- Avoid `@main` in production workflows. Update the default `version` input in `action.yml` as part of the release checklist, not as an ad hoc edit.
- Windows jobs must use a release that includes `bloodoas-windows-x64.exe`; passing an older `version` without the Windows asset fails the download.

## Awesome lists and directories

URLs and repository metadata were checked on 2027-01-01 with GitHub API and HTTP requests. None of these submissions has been made. Follow each project's contribution rules and avoid mass submissions; several lists explicitly reject self-promotion or mass campaigns.

| List or directory | URL | Suggested section | Submission text | Notes and submission method |
|---|---|---|---|---|
| OpenAPI.Tools | <https://github.com/apisyouwonthate/openapi.tools> (site: <https://openapi.tools/categories/breaking-changes>) | Breaking Changes | `BloodOAS - OpenAPI breaking-change checker with 72 focused rules, offline explanations, and a fix command that rewrites the revision to stay backward-compatible; single native binary, npm/WASM, GitHub Action and VS Code diagnostics.` | Add `src/content/tools/bloodoas.md` in an individual PR using the repository template: `categories: [breaking-changes]`, `languages: { blood: true, cli: true }`, `link`, `repo`, and `oasVersions` with `v3: true` and `v3_1: true`. Guidelines ask for evidence of real-world use (downloads, stars or other adoption) and a released, testable tool; expect review to be easier after adoption grows. |
| APIs.guru awesome-openapi3 | <https://github.com/APIs-guru/awesome-openapi3> (site: <https://apis.guru/awesome-openapi3/>) | OpenAPI 3.x tools, tagged `openapi3` | `BloodOAS - Find breaking OpenAPI changes, explain why clients break, and get a backward-compatible revision; native binary, npm/WASM, GitHub Action and VS Code diagnostics.` | README says the best way to be added is to tag the GitHub repository with the topic `openapi3`; PRs are only for visual/functional changes or projects not hosted on GitHub. Add the topic and wait for the directory sync. |
| Awesome API DevTools | <https://github.com/yosriady/awesome-api-devtools> | API Specification Tools | `- [BloodOAS](https://github.com/mddarmawan/bloodoas): Find breaking OpenAPI changes, explain why clients break, and write a backward-compatible revision.` | README asks for a one-sentence summary in a pull request. Add the line in the API Specification Tools list next to Spectral, Optic and RateMyOpenAPI. Repository default branch is `master`. |
| Awesome Integration | <https://github.com/stn1slv/awesome-integration> | API Design | `- [BloodOAS](https://github.com/mddarmawan/bloodoas) - Find breaking OpenAPI changes, explain why clients break, and write a backward-compatible revision; native binary, npm/WASM and GitHub Action.` | Section already lists oasdiff and OpenAPI Diff. Contributing guidelines ask for projects at least 6 months old and generally 250 GitHub stars, discourage self-promotion and mass submissions, and auto-check repo age and stars. The repository is new and had 0 stars when checked; wait or let a third party submit after adoption. |
| Awesome REST | <https://github.com/marmelab/awesome-rest> | Testing > Validating (alternative: Miscellaneous) | `- [BloodOAS](https://github.com/mddarmawan/bloodoas) - Check OpenAPI 3.x revisions against a base spec for breaking changes, explain findings and generate a compatible revision.` | Open a pull request adding the entry under Testing > Validating. The list has no dedicated breaking-changes section; keep the entry one line and match its style. |

## Launch post drafts

These drafts are not posted. They use the 0.22.0 benchmark numbers from [`docs/SPEED.md`](SPEED.md) and differential numbers from [`docs/DIFFERENTIAL.md`](DIFFERENTIAL.md). The Visual Studio Marketplace listing is live at <https://marketplace.visualstudio.com/items?itemName=mddarmawan.bloodoas-vscode> and the GitHub Action is live at <https://github.com/marketplace/actions/bloodoas>; Open VSX is deferred while its site/account flow is under maintenance. Check each community's self-promotion rules before posting.

### Hacker News

**Title:** Show HN: BloodOAS, an OpenAPI breaking-change checker with a fix command

**Body:**

I built BloodOAS, an OpenAPI 3.x breaking-change checker shipped as a single native binary. It compares a base and revision, reports 72 focused rules, explains each rule offline with `bloodoas explain <rule>`, and can rewrite the revision to stay backward-compatible with `bloodoas fix`.

It runs on macOS arm64, Linux x64/arm64 and Windows x64, with an npm/WASM package, a browser playground that runs entirely client-side, a GitHub Action and a VS Code diagnostics extension on the [Visual Studio Marketplace](https://marketplace.visualstudio.com/items?itemName=mddarmawan.bloodoas-vscode) (Open VSX pending).

0.22.0 benchmark on macOS arm64, 15 runs on one machine:

- Petstore fixture: 3.7 ms median vs oasdiff 1.46.0 at 12.9 ms
- 8.3 MB Stripe spec: 200.7 ms vs oasdiff 1569.4 ms and openapi-changes 767.4 ms
- Peak RSS on Stripe: 68.1 MB vs oasdiff 702.4 MB
- Binary size: 0.90 MB vs 37.9 MB; WASM is 550 KB (194 KB gzip)

Those are not identical rule sets, so treat the ratios as load-and-check cost, not a feature-for-feature comparison. Method, variance and caveats: https://github.com/mddarmawan/bloodoas/blob/main/docs/SPEED.md

Coverage is narrower than oasdiff's 815 changelog checks. `docs/RULE_COVERAGE.md` maps the 72 rules and lists the gaps, including the remaining high-signal ones. `docs/DIFFERENTIAL.md` compares both tools on 99 fixture and public-spec pairs: 171 matched change keys, 1 oasdiff-only key (a request root object-to-array change), and 56 BloodOAS-only keys (43 severity/policy differences, 13 BloodOAS-only rules, 0 needs review).

Feedback is welcome, especially from teams using oasdiff. The migration guide maps commands, config, ignores to `bloodoas.bless.yaml`, GitHub Actions and pre-commit: https://github.com/mddarmawan/bloodoas/blob/main/docs/MIGRATION_FROM_OASDIFF.md

### Reddit

Suggested subreddits: r/api or r/webdev. Check each community's rules on self-promotion and link posts first.

**Title:** BloodOAS 0.22.0: find breaking OpenAPI changes, explain them, and get a fixed spec

**Body:**

I released BloodOAS 0.22.0, a breaking-change checker for OpenAPI 3.x specs. It compares a base and revision, reports 72 focused rules with an offline explanation for each, and can rewrite the revision so it stays backward-compatible. It also has policy levels in `bloodoas.yaml` and accepted breaks with a reason and expiry in `bloodoas.bless.yaml`.

It is a single native binary for macOS arm64, Linux x64/arm64 and Windows x64, plus an npm/WASM package, browser playground, GitHub Action and VS Code extension on the [Visual Studio Marketplace](https://marketplace.visualstudio.com/items?itemName=mddarmawan.bloodoas-vscode).

On the 0.22.0 benchmark (macOS arm64, one machine): 3.7 ms on the Petstore fixture vs oasdiff 1.46.0 at 12.9 ms, 200.7 ms on the 8.3 MB Stripe spec vs oasdiff 1569.4 ms, 68.1 MB peak RSS vs 702.4 MB, and a 0.90 MB binary vs 37.9 MB. Rule sets differ, so read the method before comparing: docs/SPEED.md.

Coverage is intentionally narrower than oasdiff's 815 changelog checks. The mapping and differential report cover 99 spec pairs and list remaining gaps and policy differences: docs/RULE_COVERAGE.md and docs/DIFFERENTIAL.md. I also wrote a migration guide for oasdiff users: docs/MIGRATION_FROM_OASDIFF.md.

Repo: https://github.com/mddarmawan/bloodoas. I would value feedback on missing rules and on the oasdiff migration path.

### X

Draft thread, three posts:

1. BloodOAS 0.22.0 is out: 72 focused OpenAPI breaking-change rules, offline explanations, and a `fix` command that rewrites the revision to stay compatible. Single 0.90 MB native binary, 550 KB WASM (194 KB gzip), Windows x64, macOS arm64, Linux x64/arm64, npm, browser playground.
2. 0.22.0 benchmark on macOS arm64 (one machine): Petstore 3.7 ms vs oasdiff 12.9 ms; 8.3 MB Stripe spec 200.7 ms vs 1569.4 ms; peak RSS 68.1 MB vs 702.4 MB. Rule sets differ; method and variance: https://github.com/mddarmawan/bloodoas/blob/main/docs/SPEED.md
3. Coverage: 99 spec pairs, 171 matched keys, 1 oasdiff-only, 56 BloodOAS-only in the differential; gaps: docs/RULE_COVERAGE.md + docs/DIFFERENTIAL.md. Repo: https://github.com/mddarmawan/bloodoas. VS Code extension: https://marketplace.visualstudio.com/items?itemName=mddarmawan.bloodoas-vscode (Open VSX pending).

### Dev.to

**Title:** Catching breaking OpenAPI changes with BloodOAS 0.22.0

**Tags:** `openapi`, `api`, `devtools`, `webassembly`

**Body:**

BloodOAS is an OpenAPI 3.x breaking-change checker written in Blood and shipped as a single native binary. I released 0.22.0 with 72 focused rules, offline rule explanations, policy overrides, accepted breaks with expiry dates, and a `fix` command that rewrites the revision to stay compatible.

Why another checker? Mature tools already report breaking changes. BloodOAS focuses on the step after detection: `bloodoas check` prints the rule, subject and message; `bloodoas explain <rule>` explains why clients break and how to fix the contract; `bloodoas fix` applies deterministic fixes to the revision. It stays offline and ships as one executable.

Install or try it:

```sh
curl -fsSL https://raw.githubusercontent.com/mddarmawan/bloodoas/main/install.sh | sh
npx bloodoas check base.yaml openapi.yaml
bloodoas check origin/main:openapi.yaml openapi.yaml
bloodoas fix base.yaml openapi.yaml -o fixed.yaml
```

The 0.22.0 benchmark on macOS arm64 (15 runs, one machine) measured 3.7 ms for the Petstore fixture vs oasdiff 1.46.0 at 12.9 ms, and 200.7 ms for the 8.3 MB Stripe spec vs oasdiff 1569.4 ms. Peak RSS on Stripe was 68.1 MB vs 702.4 MB, the native binary is 0.90 MB vs 37.9 MB, and the WASM build is 550 KB (194 KB gzip). These are not identical rule sets, so the ratios describe the cost of loading and checking the same documents, not feature parity. Method and variance are in docs/SPEED.md.

What about coverage? BloodOAS has 72 broader rules; oasdiff 1.46.0 has 815 changelog checks, many generated per scope and direction and many reported at INFO level. BloodOAS reports breaking conditions (error and warning) and has no changelog command. docs/RULE_COVERAGE.md maps every rule and lists gaps. docs/DIFFERENTIAL.md compares both tools on 99 fixture and public-spec pairs: 171 matched change keys, 1 oasdiff-only key, and 56 BloodOAS-only keys (43 severity/policy differences, 13 extra rules, 0 needs review). The report is a point-in-time measurement on that corpus; rerun the harness on your own specs.

The 0.22.0 release includes native binaries for macOS arm64, Linux x64/arm64 and Windows x64, an npm/WASM package, a browser playground, a GitHub Action and a VS Code diagnostics extension on the Visual Studio Marketplace. Open VSX remains deferred while its account flow is under maintenance.

If you use oasdiff today, the migration guide maps commands, output formats, `.oasdiff.yaml`, ignore files to `bloodoas.bless.yaml`, pre-commit, GitHub Actions and editor setup: docs/MIGRATION_FROM_OASDIFF.md. Project and issues: https://github.com/mddarmawan/bloodoas.

## Launch checklist

### Pre-launch checks (no credentials)

- [ ] `blood check`, `blood lint` (0 findings) and `blood test` pass on the release commit.
- [ ] `cd npm && npm test` passes.
- [ ] `cd editors/vscode && npm run check` passes, and `BLOODOAS_BIN="$PWD/../../bloodoas" npm test` passes with no skipped tests.
- [ ] `npm run package:vsix` produces `bloodoas-vscode-0.22.0.vsix`; `npx --yes @vscode/vsce ls --no-dependencies` shows only runtime files, README, CHANGELOG and LICENSE. Remove local VSIX files before committing.
- [ ] `npm view bloodoas version` reports `0.22.0`; `npm view bloodoas@0.22.0 dist.attestations --json` shows provenance.
- [ ] GitHub release `v0.22.0` contains `bloodoas-linux-x64`, `bloodoas-linux-arm64`, `bloodoas-macos-arm64`, `bloodoas-windows-x64.exe`, `bloodoas-0.22.0.tgz` and `SHA256SUMS.txt`.
- [ ] The browser playground loads the rebuilt WASM.
- [ ] The demo repository workflow compares BloodOAS with oasdiff and openapi-changes on a recent PR and passes with the pinned action version.
- [ ] `docs/SPEED.md` and `docs/DIFFERENTIAL.md` match the current benchmark and differential run, or the release notes explain why they are unchanged.
- [ ] The README, `docs/STABILITY.md`, `docs/WINDOWS.md` and `editors/vscode/README.md` reference the same version and requirements.

### Manual steps needing credentials or accounts

- [ ] **Manual (Visual Studio Marketplace publisher and Microsoft account):** confirm publisher `mddarmawan` exists, upload the VSIX manually or configure GitHub Actions OIDC Trusted Publishing for `mddarmawan/bloodoas` workflow `vscode-extension.yml`, dispatch `vscode-extension` with `publish=true` (no PAT secret needed), install `mddarmawan.bloodoas-vscode` from the Marketplace, and verify the listing URL.
- [ ] **Manual (Open VSX account and token `OVSX_PAT`):** confirm namespace `mddarmawan`, run `npx --yes ovsx verify-pat mddarmawan -p "$OVSX_PAT"`, publish `bloodoas-vscode-0.22.0.vsix` with `npx --yes ovsx publish -p "$OVSX_PAT" bloodoas-vscode-0.22.0.vsix`, and verify the Open VSX listing URL.
- [ ] **Manual (GitHub account with admin access to `mddarmawan/bloodoas`):** publish the action to GitHub Marketplace from the release/action UI, verify <https://github.com/marketplace/actions/bloodoas>, and check the pinned `uses:` example.
- [ ] **Manual (GitHub account):** verify the repository has the topics `openapi`, `openapi3`, `breaking-changes`, `openapi-specification` and `blood-lang` (or equivalent); the `openapi3` topic is the submission path for APIs.guru awesome-openapi3.
- [ ] **Manual (GitHub account):** open individual pull requests for OpenAPI.Tools (`src/content/tools/bloodoas.md`), Awesome API DevTools and Awesome REST after checking each contribution guide. Do not submit to Awesome Integration until it meets the age and star guidance, and do not mass-submit.
- [ ] **Manual (GitHub credentials for future releases):** bump every version copy per `docs/RELEASE_CHECKLIST.md`, update the Homebrew tap formula, bump the demo repository action ref, attach the VSIX to the GitHub release if you distribute it there, and confirm npm Trusted Publishing remains configured. Do not move published tags.
- [ ] **Manual (Hacker News, Reddit, X and Dev.to accounts):** review each draft, replace the "publishing pending" wording only if the Marketplace/Open VSX listings are live, check community rules, and post. Do not claim external listings that are not live.

### Post-launch metrics

Track these weekly for the first month and monthly afterward:

- **npm downloads:** `curl -s https://api.npmjs.org/downloads/point/last-week/bloodoas`. Watch week-over-week trend and compare with GitHub release asset downloads.
- **GitHub stars, forks and watchers:** repository page or `gh api repos/mddarmawan/bloodoas --jq '{stars: .stargazers_count, forks: .forks_count, issues: .open_issues_count}'`.
- **Issues and discussions:** count new issues, time to first response, bug reports from oasdiff migrants, rule-gap requests and stale issues. Check whether reported gaps already appear in `docs/RULE_COVERAGE.md` or `docs/DIFFERENTIAL.md`.
- **Release asset downloads:** `gh api repos/mddarmawan/bloodoas/releases/tags/v0.22.0 --jq '.assets[] | [.name, .download_count]'`. Watch Linux vs macOS vs Windows and whether Windows download errors point to older action versions.
- **VS Code installs:** Marketplace install counts in the publisher management page and Open VSX download counts after publishing. Watch for crashes, path lookup problems and reports about approximate locations.
- **Action adoption:** searches for `uses: mddarmawan/bloodoas` in public workflows, Action Marketplace installs after listing, and GitHub issue templates asking for CI examples.
- **Demo repository forks and traffic:** forks, stars, pull request activity and workflow runs on `mddarmawan/bloodoas-demo`. Forks signal teams copying the compare workflow.
- **CI adoption signals:** pull requests pointing at `docs/MIGRATION_FROM_OASDIFF.md`, issues mentioning oasdiff, mentions of `bloodoas check` or `bloodoas bless`, and inbound PRs to the rule set.
- **Docs and playground health:** 404s on links in README and docs, playground load failures, and stale version mentions across `README.md`, `docs/` and `editors/vscode/`.
- **Benchmark and differential drift:** rerun `bench/run.sh` and `scripts/diff/run.sh` on a quiet machine before quoting numbers again, or after a release changes rule count or traversal.

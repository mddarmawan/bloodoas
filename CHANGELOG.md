# Changelog

All notable changes to BloodOAS are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/). Releases use
`vX.Y.Z` git tags. Compatibility expectations are described in
[`docs/STABILITY.md`](docs/STABILITY.md).

Publishing note: `0.11.0` and `0.13.1` through `0.19.0` are published on npm. The git tags and
release assets exist for `0.12.0`, `0.12.1` and `0.13.0`, but those versions were not published
to npm; `0.13.1` is the first release published from CI with npm Trusted Publishing (OIDC).

## [Unreleased]

## [0.20.0] - 2027-01-01

### Added

- Add eight rules (58 total): `request-body-constraint-tightened`,
  `response-body-constraint-loosened`, `response-additional-properties-widened`,
  `response-header-constraint-loosened`, `union-branch-added`, `response-body-became-nullable`,
  `request-body-nullable-changed` and `parameter-nullable-changed`.
- Extend existing constraint rules with `minItems`, `maxItems`, `minProperties`,
  `maxProperties` and `uniqueItems`.
- Add differential coverage harness `scripts/diff/` and measured report `docs/DIFFERENTIAL.md`
  against oasdiff 1.46.0 on fixtures and pinned Petstore, OpenAI and Stripe specs.
- Add oasdiff rule coverage inventory in `docs/RULE_COVERAGE.md`.
- Add `scripts/measure-size.sh` for binary/WASM size tracking with optional byte budgets.
- Add VS Code extension packaging script, `editors/vscode/PUBLISHING.md` and
  `.github/workflows/vscode-extension.yml`.

### Changed

- Optimize schema traversal and checks with borrowed views: Stripe check time drops from about
  549 ms to 166 ms and peak RSS from about 79 MB to 67 MB.
- Build released CLI binaries with `--opt s` (0.98 MB on macOS arm64) and WASM with
  `--lto full --opt z` (626 KB, 225 KB gzip). `bench/run.sh` now builds with `--opt s` to match
  released binaries.
- Refresh benchmark results, stat cards and documentation for 0.20.0.

### Docs

- Add `CHANGELOG.md`, `docs/STABILITY.md` and `docs/RELEASE_CHECKLIST.md` with release history,
  stability and compatibility contracts, and the release procedure.
- Add `docs/PERFORMANCE_NOTES.md` with profiling method and size/performance measurements.

## [0.19.0] - 2027-01-01

### Added

- Add eleven rules (50 total): `operation-id-changed`, `parameter-serialization-changed`,
  `schema-type-changed`, `schema-enum-values-removed`, `response-property-enum-widened`,
  `request-property-read-only-added`, `response-property-write-only-added`,
  `parameter-content-type-changed`, `response-header-enum-widened`,
  `response-property-constraint-loosened` and `media-type-schema-removed`.
- Add Windows x64 native distribution: `bloodoas-windows-x64.exe` in the release workflow,
  `SHA256SUMS.txt` entry, `install.ps1`, Windows runner support in `action.yml` and
  [`docs/WINDOWS.md`](docs/WINDOWS.md).
- Add the VS Code diagnostics extension in `editors/vscode/` with Problems panel diagnostics,
  check, fix and clear commands, settings and Node tests.
- Add unit tests for offline remote `$ref` handling; `http(s)` refs are left unresolved and
  never fetched.
- Rebuild the npm and playground WASM modules for 50 rules.

### Changed

- Refresh benchmark results, stat cards and documentation for 0.19.0.

### Fixed

- Pair paths deterministically: exact paths first, then unique normalized template matches;
  ambiguous template collisions are left unpaired instead of guessing.
- Rebase imported `$ref` pointers when `fix` restores nodes from a bundled spec into an inline
  spec, or the reverse.

### Docs

- Document the 0.19.0 rules, path matching, Windows support, VS Code extension and benchmark
  results in `README.md`, `docs/SPEED.md`, `docs/WINDOWS.md` and `AGENTS.md`.

## [0.18.0] - 2027-01-01

### Added

- Add three rules (39 total): `security-scheme-credentials-changed`,
  `security-scheme-endpoint-changed` and `response-header-enum-values-removed`.
- Check `in`, `name` and `scheme` credential fields, OAuth2 flow endpoints and OpenID Connect
  URLs on referenced security schemes.
- Rebuild the npm and playground WASM modules for 39 rules.

### Docs

- Document the 0.18.0 rules and refreshed benchmark results in `README.md` and
  `docs/SPEED.md`.

## [0.17.0] - 2027-01-01

### Added

- Add six rules (36 total): `response-header-type-changed`,
  `response-header-format-changed`, `response-header-required-removed`,
  `discriminator-mapping-changed`, `security-scheme-flow-removed` and
  `security-scheme-scope-removed`.
- Treat an exact base response code such as `404` as covered when the revision defines the
  matching range key `4XX`.
- Rebuild the npm and playground WASM modules for 36 rules.

### Docs

- Document the 0.17.0 rules, response range matching and refreshed benchmark results in
  `README.md` and `docs/SPEED.md`.

## [0.16.0] - 2027-01-01

### Added

- Add six rules (30 total): `security-scheme-removed`, `security-scheme-type-changed`,
  `security-requirement-removed`, `request-property-enum-added`, `parameter-enum-added` and
  `additional-properties-tightened`.
- Add parameter `content` schema support for parameter checks and fixes.
- Rebuild the npm and playground WASM modules for 30 rules.

### Docs

- Document the 0.16.0 rules and refreshed benchmark results in `README.md` and
  `docs/SPEED.md`.

## [0.15.0] - 2027-01-01

### Added

- Add `union-branch-removed` (24 total).
- Walk nested object properties and array item properties recursively.
- Pair `oneOf`/`anyOf` branches by discriminator literal, shared property with unique `const` or
  single-value enum, or index; check matched branches recursively.
- Walk recursive schemas once per operation root so self-references terminate.
- Add a memoized structural equality pass for schema comparison.
- Rebuild the npm and playground WASM modules for 24 rules.

### Docs

- Document nested and union schema coverage and refreshed benchmark results in `README.md` and
  `docs/SPEED.md`; widen the observed benchmark ranges in `docs/SPEED.md`.

## [0.14.0] - 2027-01-01

### Added

- Add ten rules (23 total): `response-header-removed`,
  `response-property-required-removed`, `parameter-enum-values-removed`,
  `property-format-changed`, `request-property-constraint-tightened`,
  `parameter-type-changed`, `parameter-format-changed`,
  `parameter-constraint-tightened`, `response-property-became-nullable` and
  `request-body-removed`.
- Add Catalog and Params fixtures and tests for the new rule families.
- Rebuild the npm and playground WASM modules for 23 rules.

### Docs

- Document the 0.14.0 rules and refreshed benchmark results in `README.md` and
  `docs/SPEED.md`.

## [0.13.1] - 2027-01-01

### Changed

- Publish the npm package from the release workflow with npm Trusted Publishing (OIDC, Node 24,
  `setup-node` v6) instead of an optional `NPM_TOKEN` secret, and add
  `publishConfig.access: public` to `npm/package.json`.
- The first OIDC-published npm release is `0.13.1`.

### Docs

- Document npm trusted publishing setup and provenance in `README.md` and `npm/README.md`.
- Refresh benchmark numbers and stat cards for 0.13.1.

## [0.13.0] - 2027-01-01

### Added

- Add external `$ref` bundling in `bundle.blood`: load relative external files, rewrite them to
  local `#/x-bloodoas-bundle/fN/...` pointers and attach referenced documents under the
  `x-bloodoas-bundle` extension.
- Support chained external files, external refs inside `allOf` branches and multi-file specs read
  from git refs; check and fix bundled documents like local schemas.
- Add multi-file fixtures, CLI and check tests; CI dogfoods the multi-file fixture fix.
- Bump npm package and core version metadata to 0.13.0. Tagged in git but not published to
  npm.

### Docs

- Document external `$ref` bundling and refreshed benchmark results in `README.md` and
  `docs/SPEED.md`.

## [0.12.1] - 2027-01-01

### Added

- Add TypeScript declarations (`npm/lib/index.d.ts`, `npm/lib/browser.d.ts`), wire `types`
  exports in `npm/package.json`, mark the package side-effect free and add the package author.
- Make `install.sh` resolve the latest release when no version is specified instead of using a
  hardcoded default version.

### Changed

- Trim URL strings from the npm CLI help output. Tagged in git but not published to npm.

### Docs

- Refresh benchmark numbers and stat cards for 0.12.1; update `README.md` and `docs/SPEED.md`.

## [0.12.0] - 2027-01-01

### Added

- Add `media-type-removed` (13 total) with an auto-fix that restores removed request and
  response media type entries, including their schemas.
- Add the browser playground (`docs/playground.html`, `docs/bloodoas.wasm`) and copy the built
  WASM module into `docs/` from `scripts/build-wasm.sh`.
- Add memory and binary bars to the stat cards and a manual `workflow_dispatch` benchmark
  workflow (`.github/workflows/bench.yml`).
- Rebuild the npm WASM module for 13 rules and bump the npm package to 0.12.0.

### Changed

- The text report prints a `bloodoas bless` hint after findings.
- Add an optional npm publish job to the release workflow when an `NPM_TOKEN` secret is set.
  Tagged in git but not published to npm; the optional `NPM_TOKEN` publish path did not produce
  an npm release for this version.

### Docs

- Document the playground, `media-type-removed`, status badges and refreshed benchmark results
  in `README.md` and `docs/SPEED.md`.

## [0.11.0] - 2026-12-31

### Added

- Add the `bloodoas` WebAssembly/npm package: WASM core, JavaScript API for Node.js and
  browsers, CLI for `check`, `fix`, `explain` and `rules`, smoke tests and
  `scripts/build-wasm.sh`.
- Add buffer-based WASM exports `bloodoas_check_json`, `bloodoas_fix_yaml` and
  `bloodoas_rules_json`, returning the byte count written or the negative required buffer size.
- Add `install.sh` with SHA-256 verification against `SHA256SUMS.txt` for macOS arm64 and Linux
  x64/arm64.
- Publish `SHA256SUMS.txt` and the packed npm tarball from the release workflow; run the npm
  smoke tests in CI. Published on npm as `0.11.0`.

### Docs

- Document the curl, npm and Homebrew install channels and refreshed benchmark results in
  `README.md`; update `docs/SPEED.md` and `AGENTS.md`.

## Earlier releases

Git tags `v0.3.0` through `v0.10.0` exist in the repository history. See `git log` for those
changes.

[Unreleased]: https://github.com/mddarmawan/bloodoas/compare/v0.19.0...HEAD
[0.19.0]: https://github.com/mddarmawan/bloodoas/releases/tag/v0.19.0
[0.18.0]: https://github.com/mddarmawan/bloodoas/releases/tag/v0.18.0
[0.17.0]: https://github.com/mddarmawan/bloodoas/releases/tag/v0.17.0
[0.16.0]: https://github.com/mddarmawan/bloodoas/releases/tag/v0.16.0
[0.15.0]: https://github.com/mddarmawan/bloodoas/releases/tag/v0.15.0
[0.14.0]: https://github.com/mddarmawan/bloodoas/releases/tag/v0.14.0
[0.13.1]: https://github.com/mddarmawan/bloodoas/releases/tag/v0.13.1
[0.13.0]: https://github.com/mddarmawan/bloodoas/releases/tag/v0.13.0
[0.12.1]: https://github.com/mddarmawan/bloodoas/releases/tag/v0.12.1
[0.12.0]: https://github.com/mddarmawan/bloodoas/releases/tag/v0.12.0
[0.11.0]: https://github.com/mddarmawan/bloodoas/releases/tag/v0.11.0

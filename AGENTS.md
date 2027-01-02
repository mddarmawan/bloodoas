This is a Blood package (`package.blood` + `.blood` files).
Toolchain: Blood 0.0.30 (pinned in `package.blood`). It needs Clang 16+ on x86-64 and Windows ARM64, and upstream Clang 18+ or Apple Clang 17+ on non-Windows AArch64.

Run `blood guide` for syntax/laws, `blood guide std` for typed stdlib signatures, and `blood guide list` for all topics.
Run `blood check`, `blood lint` and `blood test` after edits. `blood test` runs the sibling `*_tests.blood` files.

Layout:
- `value.blood`: document model, YAML/JSON parsing (via `yaml`) and emission.
- `pointer.blood`: JSON Pointer helpers and local `$ref` resolution.
- `bundle.blood`: external `$ref` bundling into the `x-bloodoas-bundle` map.
- `schema.blood`: request/response schema discovery, `allOf` property and parameter helpers, common-operation matching.
- `rules.blood`: rule catalog, severities, findings.
- `policy.blood`: `bloodoas.yaml` parsing.
- `bless.blood`: `bloodoas.bless.yaml` parsing, expiry checks and finding filtering.
- `check.blood`: rule checks and the auto-fix engine.
- `format.blood`: text, JSON, SARIF, GitHub annotation and Markdown output.
- `cli.blood`: argument parsing, file and git-ref spec loading, and the `main` entry.
- `wasm.blood`: buffer-based `@export` functions for the npm/WASM build.
- `*_tests.blood`: module-aligned tests (value, pointer, bless, check, cli, wasm, matching, remote refs).
- `fixtures/`: Petstore, Users, Accounts, Billing, Composed, Rename, Shipping, Media, Catalog, Params, Nested, Union, Security, OAuth, Scheme, Constraints, Headers, Serialization, Roots, Visibility, Contract, Body rules and Multi specs.
- `bench/`: benchmark harness (`run.sh`, `run.py`, `fetch_tools.sh`, `make_stats.py`, `results.md`).
- `npm/`: `bloodoas` npm package (WASM core, JS API, CLI, TypeScript types); rebuild wasm with `scripts/build-wasm.sh`.
- `docs/`: benchmark method, stat SVG sources (`pictures/`) and the browser playground (`playground.html`, `bloodoas.wasm`).
- `install.sh`: curl installer with SHA-256 verification.
- `editors/vscode/`: VS Code extension (diagnostics, check and fix commands, node tests, `PUBLISHING.md`).
- `scripts/diff/`: differential coverage harness against oasdiff (`run.sh`, `run.py`, `normalize.py`, `mutations.py`).
- `scripts/measure-size.sh`: binary/WASM size report with optional byte budgets.
- `docs/`: `SPEED.md`, `DIFFERENTIAL.md`, `RULE_COVERAGE.md`, `PERFORMANCE_NOTES.md`, `STABILITY.md`, `RELEASE_CHECKLIST.md`, `WINDOWS.md`, stat graphics and playground.
- `.github/workflows/`: `ci.yml`, `release.yml` (Unix and Windows binaries, npm tarball, OIDC npm publish), `bench.yml`, `vscode-extension.yml`.

Commands:
- `blood check`, `blood lint`, `blood test`
- `blood build -o bloodoas`
- `cd npm && npm test`
- `./bench/run.sh && python3 bench/make_stats.py`

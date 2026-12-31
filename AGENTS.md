This is a Blood package (`package.blood` + `.blood` files).

Run `blood guide` for syntax/laws, `blood guide std` for typed stdlib signatures, and `blood guide list` for all topics.
Run `blood check`, `blood lint` and `blood test` after edits.

Layout:
- `value.blood`: document model, YAML/JSON parsing (via `yaml`) and emission.
- `pointer.blood`: JSON Pointer helpers and local `$ref` resolution.
- `schema.blood`: request/response schema discovery for operations.
- `rules.blood`: rule metadata, severities, findings.
- `policy.blood`: `bloodoas.yaml` parsing.
- `check.blood`: rule checks and the auto-fix engine.
- `format.blood`: text and JSON output.
- `cli.blood`: argument parsing and the `main` entry.
- `wasm.blood`: string-in/string-out entry for a future WASM/npm build.
- `fixtures/`: Petstore and Users base/broken/clean OpenAPI specs used by tests and demos.
- `bench/`: benchmark harness (`run.sh`, `run.py`, `fetch_tools.sh`, `results.md`).
- `npm/`: `bloodoas` npm package (WASM core, JS API, CLI); rebuild with `scripts/build-wasm.sh`.
- `install.sh`: curl installer with SHA-256 verification.

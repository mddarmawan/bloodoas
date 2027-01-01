# BloodOAS for VS Code

Editor diagnostics for [BloodOAS](https://github.com/mddarmawan/bloodoas). Open or save an
OpenAPI 3.x YAML or JSON file inside a git repository, and the extension compares it with the
same path at your git base ref. Breaking changes show up in the Problems panel with the rule id
and message from BloodOAS.

This extension shells out to the native `bloodoas` CLI. The npm WebAssembly CLI does not read
git refs or policy files, so it cannot back the extension.

## Requirements

- VS Code 1.85 or newer.
- The native BloodOAS 0.20.0 (or compatible) executable on `PATH`, or `bloodoas.path` set to its
  absolute path. Build it from a checkout with `blood build -o bloodoas` or install a release
  binary from the BloodOAS repository.
- `git` on `PATH`.
- A workspace folder that is inside a git repository.

## Run from source

```sh
code --extensionDevelopmentPath=/path/to/bloodoas/editors/vscode /path/to/your/api-repo
```

Open an `openapi.yaml` or `openapi.json` that is committed at the base ref, then save it to
trigger a check.

## Package and install

```sh
cd editors/vscode
npm run package:vsix
code --install-extension bloodoas-vscode-0.20.0.vsix
```

`npm run package:vsix` runs `npx --yes @vscode/vsce package --no-dependencies` and writes the
VSIX to this directory. See
[PUBLISHING.md](https://github.com/mddarmawan/bloodoas/blob/main/editors/vscode/PUBLISHING.md)
for release, Visual Studio Marketplace and Open VSX steps.

The package contains plain JavaScript and has no runtime dependencies beyond VS Code and Node
built-ins.

## Settings

| Setting | Default | Description |
| --- | --- | --- |
| `bloodoas.path` | `bloodoas` | Path to the BloodOAS executable. Bare names are looked up on `PATH`. Relative paths resolve from the git repository root. |
| `bloodoas.failOn` | `error` | Passed to `bloodoas check --fail-on error\|warn\|never`. Diagnostics are still reported when this is `never`; the setting only changes the CLI exit code and the report's `ok` field. |
| `bloodoas.baseRef` | `HEAD` | Git ref to compare against, for example `HEAD`, `origin/main`, or a tag. |

The extension passes `bloodoas.failOn` through to the CLI and treats exit code 1 as "findings
reported", not as a tool failure. Exit code 2 or an unparsable report is logged and shown as a
warning.

## Commands

- **BloodOAS: Check Current File** runs a check immediately for the active editor, or use it from
  the editor context menu.
- **BloodOAS: Fix Against Base Ref** runs `bloodoas fix` in `--dry-run` mode first, asks for
  confirmation in a modal dialog, then rewrites the file with the fixes. Save the file first; the
  command refuses to overwrite unsaved changes.
- **BloodOAS: Clear Diagnostics** clears all BloodOAS diagnostics and pending checks.

## Behavior

On activation, open, save (debounced 300 ms) and after settings changes, the extension does the
following for YAML and JSON files:

1. Checks that the document has a top-level `openapi: 3.x` key. Other YAML and JSON files are
   skipped quietly.
2. Finds the git root from the workspace folder and builds the repository-relative path.
3. Checks that the base ref exists and that the file exists at `<baseRef>:<path>`. New or
   untracked files have no base version, so their diagnostics are cleared and the output channel
   notes that the file is new.
4. Runs `bloodoas check <baseRef>:<rel-path> <rel-path> --format json --fail-on <failOn>` from the
   git root. Running from the root means `bloodoas.yaml` and `bloodoas.bless.yaml` at the root are
   picked up, and external `$ref` files resolve the same way as in CI.
5. Parses the JSON report and publishes one diagnostic per active finding. `error` findings use
   `DiagnosticSeverity.Error`, `warning` findings use `DiagnosticSeverity.Warning`. The message is
   `<rule-id>: <message>`, the diagnostic code is the rule id, and the source is `BloodOAS`.
   Findings accepted through `bloodoas.bless.yaml` are not published as diagnostics and are
   counted in the output log instead.

Locations are approximate. The extension searches the current document for the finding's JSON
Pointer, with a fallback to the property field, parent pointer, operation path and method. It
highlights the matching key when it finds one, otherwise the start of the file. JSON documents use
a small scanner that understands compact and pretty layouts. YAML handles block mappings, quoted
keys, numeric response keys and sequence items, including indentless sequences.

Each run, skip reason, summary and error is appended to the **Output** panel channel named
**BloodOAS**. If the CLI is missing, the extension logs a warning once, shows a warning with an
**Open Settings** button, and clears diagnostics for that file. Missing base refs, invalid refs
and git failures get similar one-time warnings with actionable buttons. The output channel keeps
the full detail.

## Development and tests

The pure logic lives in `lib/core.js` (argument building, JSON report parsing, pointer and key
location, diagnostic shaping) and `lib/runner.js` (git and CLI orchestration). Neither module
imports `vscode`, so the tests run with plain Node.js 18 or newer:

```sh
cd editors/vscode
node --check extension.js
node --check lib/core.js
node --check lib/runner.js
node --test
```

The integration test runs against a real binary and a temporary git repository. Enable it by
pointing `BLOODOAS_BIN` at a native `bloodoas` build; it is skipped otherwise:

```sh
blood build -o /tmp/bloodoas
BLOODOAS_BIN=/tmp/bloodoas node --test
```

## Limitations

- Diagnostics are file-level when no key matches. Line mapping is approximate and does not
  understand YAML anchors, aliases, flow-style mappings across multiple lines, or block scalar
  contents.
- Checks run on open, save and explicit command. They do not run on every keystroke, and they
  compare the saved file on disk with the committed base ref. Uncommitted edits at the base ref are
  not considered.
- New or untracked files produce no diagnostics instead of comparing against an empty spec.
- Only the active file is checked. Multi-file specs with external `$ref` files are checked through
  the main spec; edits to referenced files do not trigger a check for the main spec until it is
  saved or checked manually.
- `Fix Against Base Ref` writes YAML, as `bloodoas fix` does. Comments, key order, and formatting
  can change, and fixing a JSON file converts it to YAML. Multi-file specs are written as one
  bundled YAML document with `x-bloodoas-bundle`, matching the CLI.
- The npm WebAssembly build of BloodOAS does not support git refs, policy files, or bless files.
  Use the native binary.

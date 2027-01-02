# Publishing BloodOAS for VS Code

This runbook covers local packaging, testing in the Extension Development Host, and publishing
the extension to Visual Studio Marketplace and Open VSX. No token is needed to run checks, tests
or local packaging.

The `vscode-extension` workflow in `.github/workflows/vscode-extension.yml` runs checks, builds
the native CLI, runs the integration test, packages the VSIX and uploads it as an artifact. It
publishes to Visual Studio Marketplace and Open VSX only when a maintainer manually dispatches it on `main`
with the `publish` input enabled. Marketplace publishing uses OIDC Trusted Publishing with
`id-token: write` and needs a Trusted Publishing policy configured on the publisher page. Open
VSX uses the `OVSX_PAT` secret for the first publish (or trusted publishing after it is
registered) and is skipped with a notice when neither is configured.

## Accounts and credentials

| Target | Publisher or namespace | Credential | Where to store it |
| --- | --- | --- | --- |
| Visual Studio Marketplace | `mddarmawan` | GitHub Actions OIDC trusted publishing (no PAT); manual upload or local sign-in for interactive publishing | Marketplace trusted publishing policy for `mddarmawan/bloodoas`, workflow `vscode-extension.yml` |
| Open VSX | `mddarmawan` | Open VSX access token | password manager, shell variable `OVSX_PAT`, or GitHub Actions secret `OVSX_PAT` |

Never commit a token or put one in `package.json`, `README.md` or a workflow file. Prefer reading
the token into an environment variable instead of typing it on a command line.

## Local checks and packaging

From the repository root, run:

```sh
cd editors/vscode
npm run check
npm test
```

Without `BLOODOAS_BIN`, `npm test` runs 33 tests and skips the real-CLI integration test. To run
all tests, build the native CLI from the repository root and point `BLOODOAS_BIN` at it:

```sh
cd /path/to/bloodoas
blood build -o bloodoas
cd editors/vscode
BLOODOAS_BIN="$PWD/../../bloodoas" npm test
```

With `BLOODOAS_BIN` set, all 33 tests pass and none are skipped.

Package the VSIX:

```sh
npm run package:vsix
```

The script runs `npx --yes @vscode/vsce package --no-dependencies` and writes
`bloodoas-vscode-<version>.vsix` (currently `bloodoas-vscode-0.22.0.vsix`, about 22 KB). Inspect
the contents before publishing:

```sh
npx --yes @vscode/vsce ls --no-dependencies
unzip -l bloodoas-vscode-0.22.0.vsix
```

The package should contain `extension.js`, `lib/core.js`, `lib/runner.js`, `package.json`,
`README.md`, `CHANGELOG.md` and `LICENSE`. It should not contain `test/`, `node_modules/`,
`PUBLISHING.md` or generated `.vsix` files. Remove generated VSIX files before committing:

```sh
rm -f bloodoas-vscode-*.vsix
```

The extension version in `editors/vscode/package.json` must match `version` in the root
`package.blood` for coordinated releases. From the repository root, check both before packaging:

```sh
node -p "require('./editors/vscode/package.json').version"
grep -m1 'version:' package.blood
```

Both currently report `0.22.0`. The VSIX has no runtime dependencies and needs the native
`bloodoas` CLI on `PATH` or configured through `bloodoas.path` when installed.

## Test in the Extension Development Host

Build the CLI and launch a new VS Code window with the extension loaded from source:

```sh
cd /path/to/bloodoas
blood build -o bloodoas
code --extensionDevelopmentPath="$PWD/editors/vscode" /path/to/your/api-repo
```

In the new window, open a committed `openapi.yaml` or `openapi.json` inside a git repository,
edit it to introduce a breaking change, save it, and check that the Problems panel shows the
rule id and message. Open the **Output** panel channel named **BloodOAS** to see run details. If
VS Code was launched from the desktop, set `bloodoas.path` to the absolute path of the built
`bloodoas` binary because the GUI process may not inherit your shell `PATH`.

Exercise the three commands from the Command Palette or editor context menu:

- **BloodOAS: Check Current File**
- **BloodOAS: Fix Against Base Ref** (dry-run preview, confirmation dialog, then rewrite)
- **BloodOAS: Clear Diagnostics**

Test the packaged VSIX with:

```sh
cd editors/vscode
npm run package:vsix
code --install-extension bloodoas-vscode-0.22.0.vsix
```

After publishing, install from the gallery with
`code --install-extension mddarmawan.bloodoas-vscode` and repeat a quick check.

## Version alignment with BloodOAS releases

The extension version tracks the root BloodOAS release. Both `package.blood` and
`editors/vscode/package.json` are currently `0.22.0`, and the extension README states that it
needs native BloodOAS 0.22.0 or compatible.

For a coordinated release:

1. Bump the root `package.blood` version and `editors/vscode/package.json` `version` to the same
   value in the same release change.
2. Update version references in `editors/vscode/README.md` (Requirements and install example)
   and anywhere the root README names the extension version or VSIX filename.
3. Add a `CHANGELOG.md` entry for the new version (see below).
4. Run `npm run check`, run `npm test` with `BLOODOAS_BIN` set, and run `npm run package:vsix`.
5. Merge, then push the root release tag (`git tag vX.Y.Z && git push origin vX.Y.Z`). The
   existing `release.yml` workflow builds CLI binaries, writes `SHA256SUMS.txt`, publishes the
   GitHub release and publishes npm. It does not publish the VS Code extension.
6. Wait for the root release assets, then publish the extension to Visual Studio Marketplace and
   Open VSX with the same version. Publishing after the root release ensures users can download
   the matching `bloodoas` CLI.

If the extension needs an independent fix between core releases, bump the extension patch or
minor version only, document the minimum CLI version in `editors/vscode/README.md`, and publish
that extension version. Do not change `package.blood` for an extension-only release.

## Changelog notes

Keep release notes in `editors/vscode/CHANGELOG.md`. The file is packaged in the VSIX and Visual
Studio Marketplace shows it as the changelog. For each version, add a heading with the version
that matches `package.json` and describe user-visible changes, new settings or commands, fixes,
and any change to the minimum BloodOAS CLI version. The current entry is:

```markdown
## 0.22.0

- Initial release.
- Adds Problems panel diagnostics ...
- Adds the commands ...
```

Also mention the extension in the GitHub release notes and root README release summary when a
BloodOAS release includes extension changes. Do not rewrite older entries.

## Publish to Visual Studio Marketplace

### One-time setup

1. Confirm the publisher `mddarmawan` exists at
   <https://marketplace.visualstudio.com/manage>. Create it there first if it does not exist. The
   published extension id is `mddarmawan.bloodoas-vscode`.
2. Global Azure DevOps PATs (All accessible organizations) are retired on January 27, 2027 and
   should not be used for new automation. Configure GitHub Actions OIDC Trusted Publishing on the
   publisher page instead: Trusted Publishing > Create policy with owner `mddarmawan`, repository
   `bloodoas`, workflow filename `vscode-extension.yml`. Policies start Inactive and expire if
   unused for 2 days. The publish job uses `id-token: write` and `vsce publish --oidc`; no PAT
   secret is stored. For a one-off manual publish, upload the VSIX on the publisher page or use
   `vsce login` with an interactive Microsoft account if your `vsce` version supports it.
### Publish commands

The recommended path is manual VSIX upload or the GitHub Actions workflow with OIDC.

Manual upload: open <https://marketplace.visualstudio.com/manage/publishers/mddarmawan>, choose
**New extension > Visual Studio Code**, upload the packaged VSIX and submit for review. This needs
no PAT and works for the first release.

CI publish with OIDC:

1. On the publisher page, open **Trusted Publishing** and create a GitHub Actions policy for
   owner `mddarmawan`, repository `bloodoas`, workflow filename `vscode-extension.yml`.
2. Open Actions > `vscode-extension` > Run workflow on `main`, enable `publish`, and run it.
3. The publish job requests an OIDC token (`id-token: write`) and runs
   `npx --yes @vscode/vsce@4 publish --no-dependencies --packagePath ../../dist/bloodoas-vscode-*.vsix --oidc`.
   A policy starts Inactive and expires if unused for 2 days, so trigger the workflow promptly
   after creating it.

Local PAT-based `vsce publish` commands still exist in older docs, but global Azure DevOps PATs
(All accessible organizations) are retired on January 27, 2027. Do not add `VSCE_PAT` secrets
for new automation.

If a publish is interrupted and the version is already present, add `--skip-duplicate` for an
idempotent retry (supported by `vsce` publish commands). Without it, publishing an existing
version fails, which is the expected signal to bump the version first.

Verify the result by installing
`code --install-extension mddarmawan.bloodoas-vscode` and opening
<https://marketplace.visualstudio.com/items?itemName=mddarmawan.bloodoas-vscode>.

### Publish from the workflow

The `publish` job in `.github/workflows/vscode-extension.yml` runs only for a manual
`workflow_dispatch` on `main` with the `publish` input set to true. It downloads the VSIX built
by the `test` job and runs `vsce publish --oidc` (OIDC Trusted Publishing, no PAT) and
`ovsx publish` with `OVSX_PAT` when set. Push and pull request runs never publish.

To use it:

1. On <https://marketplace.visualstudio.com/manage/publishers/mddarmawan>, open Trusted
   Publishing and create a GitHub Actions policy for owner `mddarmawan`, repository `bloodoas`,
   workflow filename `vscode-extension.yml`. Policies start Inactive and expire if unused for 2
   days, so publish promptly after creating it.
2. For Open VSX, add the `OVSX_PAT` repository secret for the first publish token (Open VSX
   requires an existing active version before trusted publishing can be registered; after the
   first release, register the GitHub Actions trusted publisher for namespace `mddarmawan` and
   remove the secret).
3. Open Actions > `vscode-extension` > Run workflow, select `main`, enable `publish`, and run it.
4. Check the workflow log and both listings after it completes.

## Publish to Open VSX

### One-time setup

1. Sign in at <https://open-vsx.org> with GitHub and confirm you own the namespace `mddarmawan`.
   Create it at <https://open-vsx.org/user-settings/namespaces> or with
   `npx --yes ovsx create-namespace mddarmawan -p "$OVSX_PAT"` if the token can create
   namespaces. The namespace must match the `publisher` field in `package.json`.
2. Create an access token at <https://open-vsx.org/user-settings/tokens>.
3. Verify the token can publish to the namespace:

   ```sh
   read -rs OVSX_PAT && export OVSX_PAT
   npx --yes ovsx verify-pat mddarmawan -p "$OVSX_PAT"
   ```

### Publish commands

From `editors/vscode` after packaging:

```sh
npm run package:vsix
npx --yes ovsx publish -p "$OVSX_PAT" bloodoas-vscode-0.22.0.vsix
```

To let `ovsx` package the current directory instead of reusing the VSIX, run
`npx --yes ovsx publish --no-dependencies -p "$OVSX_PAT"`. Add `--skip-duplicate` only for an
idempotent retry of a version that already exists.

Verify the result at
<https://open-vsx.org/extension/mddarmawan/bloodoas-vscode>. Open VSX publishing is not automated
in the GitHub workflow; run these commands manually or add a separate trusted publishing job
after the namespace and token ownership are confirmed.

## Required manual actions and credentials

- [ ] Version in `editors/vscode/package.json` matches root `package.blood` for the release, or
      the extension-only version is intentional and documented.
- [ ] `editors/vscode/CHANGELOG.md` has an entry for the version being published.
- [ ] `editors/vscode/README.md` and root README version references are current.
- [ ] `npm run check` passes.
- [ ] `npm test` passes with `BLOODOAS_BIN` set (33 tests, 0 skipped).
- [ ] `npm run package:vsix` succeeds and the VSIX contains only runtime files, README,
      CHANGELOG and LICENSE.
- [ ] Visual Studio Marketplace publisher `mddarmawan` exists and either the VSIX is uploaded
      manually or a Trusted Publishing policy exists for `mddarmawan/bloodoas`, workflow
      `vscode-extension.yml` (no PAT secret).
- [ ] Open VSX namespace `mddarmawan` is owned and the first publish has `OVSX_PAT` available
      (afterwards register trusted publishing and remove the secret); the token is not stored in
      the repository.
- [ ] Root release tag `vX.Y.Z` and `release.yml` run are complete if this is a coordinated
      release.
- [ ] The published Marketplace and Open VSX versions are verified, and the local VSIX is
      removed before committing.
- [ ] Tokens are rotated or renewed before their expiry date.

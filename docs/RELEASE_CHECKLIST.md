# Release checklist

Step-by-step checklist for cutting a BloodOAS release `vX.Y.Z` from the repository root.
Compatibility expectations behind these steps are in [`docs/STABILITY.md`](STABILITY.md).

## 0. Before you start

- [ ] Confirm the target version `X.Y.Z` and that `main` is clean and up to date.
- [ ] Install Blood 0.0.30 (`blood --version`), Clang 16+ (upstream Clang 18+ or Apple Clang 17+
      on non-Windows AArch64), Node.js 18+ (Node 24 in the publish job), Python 3, git and `gh`.
      For the WASM build, install `llvm` and `lld` or make wasm32 clang and `wasm-ld` available.
- [ ] Put Blood on `PATH` if the installer placed it in `~/.blood/bin`:

      export PATH="$HOME/.blood/bin:$PATH"

## 1. Update version files and docs

Bump every copy of the version and check for stale references:

- [ ] `package.blood`: `Package.version`
- [ ] `cli.blood`: usage header and `--version` output
- [ ] `format.blood`: SARIF driver `version`
- [ ] `format_golden_tests.blood`: SARIF driver `version` literal in the golden test
- [ ] `npm/package.json`: `version`
- [ ] `npm/lib/core.js`: exported `version`
- [ ] `action.yml`: default `version` input (`vX.Y.Z`)
- [ ] `editors/vscode/package.json`: extension `version`
- [ ] `README.md`: status line, action example, VSIX filename, extension requirement, rule and
      test counts, benchmark numbers
- [ ] `editors/vscode/README.md`: native CLI requirement and VSIX filename
- [ ] `docs/WINDOWS.md`: action version references and Windows notes
- [ ] `docs/STABILITY.md`: current version status, rule count and any changed contracts
- [ ] `CHANGELOG.md`: add `## [X.Y.Z] - YYYY-MM-DD` with Added, Changed, Fixed, Docs (and
      Security when relevant), and update the compare links
- [ ] `docs/SPEED.md`: date, machine, tool versions and raw output if the benchmark changed

Search for the previous version before committing:

```sh
grep -RIn --exclude-dir=.git --exclude='*.wasm' --exclude='results.md' --exclude='*.svg' '0\.19\.0' .
```

## 2. Run checks, tests and builds

- [ ] Run the Blood checks and full test suite:

```sh
blood check
blood lint
blood test
blood build -o bloodoas
./bloodoas --version
```

Expect `blood lint` to report `0 lint findings`. `blood test` currently reports 153 tests; update
this count in `README.md` if tests were added.

- [ ] Run the CI dogfood commands or rely on the clean clone in step 4:

```sh
./bloodoas check fixtures/base.yaml fixtures/base.yaml
./bloodoas check HEAD:fixtures/base.yaml HEAD:fixtures/base.yaml
./bloodoas fix fixtures/billing-base.yaml fixtures/billing-revision.yaml -o /tmp/billing-fixed.yaml
./bloodoas check fixtures/billing-base.yaml /tmp/billing-fixed.yaml
./bloodoas fix fixtures/multi/base/openapi.yaml fixtures/multi/revision/openapi.yaml -o /tmp/multi-fixed.yaml
./bloodoas check fixtures/multi/base/openapi.yaml /tmp/multi-fixed.yaml
```

- [ ] Rebuild the WASM package and playground module, then run the npm smoke tests:

```sh
scripts/build-wasm.sh
cmp npm/dist/bloodoas.wasm docs/bloodoas.wasm
cd npm && npm test && cd ..
```

`scripts/build-wasm.sh` writes both `npm/dist/bloodoas.wasm` and `docs/bloodoas.wasm`.

- [ ] Run the VS Code extension checks, including the real-CLI integration test:

```sh
blood build -o /tmp/bloodoas
cd editors/vscode
npm run check
node --test
BLOODOAS_BIN=/tmp/bloodoas node --test
cd ../..
```

- [ ] If rules, finding counts or fixture behavior changed, update smoke test expectations in
      `npm/test/smoke.mjs` and test fixtures, then rerun the tests.

## 3. Refresh the benchmark

- [ ] Check out a quiet machine or note the run conditions, then rebuild benchmark results and
      stat cards:

```sh
./bench/run.sh
python3 bench/make_stats.py
```

`bench/run.sh` builds `bench/tools/bloodoas`, fetches the pinned competitor binaries and Stripe
spec, and writes `bench/results.md`. `python3 bench/make_stats.py` redraws
`docs/pictures/stats-light.svg` and `stats-dark.svg`. The `bench` GitHub workflow is also
available through `workflow_dispatch` and uploads the `bench-results` artifact.

- [ ] Update `README.md` benchmark tables and the version notes in `docs/SPEED.md` and
      `docs/SPEED.md`'s raw output block to match `bench/results.md`. Rerun the benchmark if a
      result looks like an outlier.

## 4. Commit, then verify from a clean clone

- [ ] Commit the version bumps, WASM rebuild, docs, changelog and benchmark updates with a
      conventional message such as `chore(release): prepare X.Y.Z`.
- [ ] Clone the release commit into a fresh directory and rerun the checks there. This catches
      untracked files and local environment assumptions:

```sh
clean=$(mktemp -d)
git clone --branch "$(git branch --show-current)" "$(git rev-parse --show-toplevel)" "$clean/bloodoas"
cd "$clean/bloodoas"
export PATH="$HOME/.blood/bin:$PATH"
blood check
blood lint
blood test
blood build -o bloodoas
./bloodoas --version
cd npm && npm test && cd ..
```

## 5. Tag, push and watch the release workflow

- [ ] Push the release commit and tag. Pushing the tag requires your GitHub credentials and
      triggers `.github/workflows/release.yml`.

```sh
git push origin HEAD
git tag vX.Y.Z
git push origin vX.Y.Z
```

Manual step (GitHub credentials): watch the `release` workflow finish. The workflow builds
`bloodoas-linux-x64`, `bloodoas-linux-arm64`, `bloodoas-macos-arm64` and
`bloodoas-windows-x64.exe`, runs the Windows smoke test, writes `SHA256SUMS.txt`, packs
`bloodoas-X.Y.Z.tgz`, creates the GitHub release and runs the OIDC npm publish job.

```sh
gh run list --workflow release.yml --limit 5
gh run watch "$(gh run list --workflow release.yml --limit 1 --json databaseId --jq '.[0].databaseId')"
gh release view "vX.Y.Z"
```

If a job fails, fix forward. Do not move an already published tag; cut `X.Y.(Z+1)` unless the
release has no assets or npm publish and you have deliberately decided to recreate the tag.

## 6. Verify release assets and Windows checksums

- [ ] Download the release assets and verify every checksum. On macOS use `shasum`; on Linux use
      `sha256sum -c SHA256SUMS.txt`.

```sh
rel=$(mktemp -d)
gh release download "vX.Y.Z" --dir "$rel"
ls -l "$rel"
cat "$rel/SHA256SUMS.txt"
(cd "$rel" && shasum -a 256 -c SHA256SUMS.txt)
```

- [ ] Confirm all four binaries, the npm tarball and `SHA256SUMS.txt` are present, including the
      Windows asset and its checksum entry:

```sh
test -f "$rel/bloodoas-windows-x64.exe"
grep 'bloodoas-windows-x64.exe' "$rel/SHA256SUMS.txt"
grep 'bloodoas-X.Y.Z.tgz' "$rel/SHA256SUMS.txt"
```

Manual step (Windows, optional): run `install.ps1 -Version X.Y.Z` on Windows and verify
`bloodoas.exe --version`. The workflow already runs `--version` and a clean `check` smoke test
on `windows-latest`.

## 7. Verify npm publish and provenance

The publish itself is automated by `release.yml` using npm Trusted Publishing (OIDC). No
`NPM_TOKEN` is stored. Manual step (npmjs.com credentials): confirm the trusted publisher is
configured under package Settings > Trusted publishing for GitHub Actions user `mddarmawan`,
repository `bloodoas`, workflow `release.yml`, with "Allow npm publish" enabled. The first
publish must succeed within 2 days of creating that configuration.

- [ ] Verify the published version, tag commit and provenance attestation:

```sh
git rev-parse "vX.Y.Z^{commit}"
npm view "bloodoas@X.Y.Z" version gitHead dist.integrity --json
npm view "bloodoas@X.Y.Z" dist.attestations --json
npm view bloodoas versions --json
```

The `gitHead` value must match the tag commit and `dist.attestations.provenance` must be
present (the 0.19.0 check returned `predicateType: "https://slsa.dev/provenance/v1"`). The
verification commands used for 0.22.0 were:

```sh
npm view bloodoas@0.22.0 version gitHead dist.integrity --json
npm view bloodoas@0.22.0 dist.attestations --json
```

Historical note: `0.12.0`, `0.12.1` and `0.13.0` were tagged in git but never published to npm;
`0.13.1` is the first OIDC-published release. Do not backfill those versions.

## 8. Update the Homebrew tap

Manual step (GitHub credentials, external repository): update
`mddarmawan/homebrew-tap/Formula/bloodoas.rb`. The formula currently tracks macOS arm64, Linux
x64 and Linux arm64.

- [ ] Copy the three asset hashes from the release `SHA256SUMS.txt`:

```sh
grep -E 'bloodoas-(macos-arm64|linux-x64|linux-arm64)$' "$rel/SHA256SUMS.txt"
```

- [ ] Edit `Formula/bloodoas.rb`: bump `version "X.Y.Z"`, the three download URLs
      (`.../releases/download/vX.Y.Z/...`) and the three `sha256` values.
- [ ] Validate, commit and push the tap:

```sh
ruby -c Formula/bloodoas.rb
git diff
git add Formula/bloodoas.rb
git commit -m "feat(bloodoas): update formula to X.Y.Z"
git push origin main
brew update && brew upgrade mddarmawan/tap/bloodoas
brew test mddarmawan/tap/bloodoas
```

## 9. Bump the demo repository action ref

Manual step (GitHub credentials, external repository): update
`mddarmawan/bloodoas-demo/.github/workflows/compare.yaml`.

- [ ] Change `uses: mddarmawan/bloodoas@vX.Y.Z` (currently `@v0.22.0`) and commit:

```sh
git diff .github/workflows/compare.yaml
git add .github/workflows/compare.yaml
git commit -m "chore: update BloodOAS action to vX.Y.Z"
git push origin HEAD
```

- [ ] Check the demo workflow run succeeds and still compares BloodOAS with `oasdiff` and
      `openapi-changes` on the next pull request.

## 10. VS Code extension packaging and publishing

- [ ] The extension version was bumped in step 1. After the native binary and release are
      verified, package the extension and install it locally:

```sh
cd editors/vscode
npm run check
node --test
npx @vscode/vsce package
code --install-extension "bloodoas-vscode-X.Y.Z.vsix"
cd ../..
```

Manual step (GitHub credentials): attach the VSIX to the GitHub release if you distribute it
there:

```sh
gh release upload "vX.Y.Z" "editors/vscode/bloodoas-vscode-X.Y.Z.vsix"
```

Manual step (Visual Studio Marketplace credentials): publish with `npx @vscode/vsce publish`
from `editors/vscode/` using your Marketplace publisher account/token. Marketplace publishing is
not automated by `release.yml`; login or a personal access token is required.

## 11. Final smoke checks

- [ ] Test the curl installer against the new tag:

```sh
bin=$(mktemp -d)
BLOODOAS_VERSION=X.Y.Z sh install.sh --dir "$bin"
"$bin/bloodoas" --version
```

- [ ] Confirm the GitHub Action downloads `vX.Y.Z` by default (`action.yml`) and that the demo
      repository passes with it.
- [ ] Confirm the browser playground loads the rebuilt `docs/bloodoas.wasm` once Pages updates,
      if Pages deployment is part of the release.
- [ ] Check `CHANGELOG.md`, `docs/STABILITY.md`, `docs/RELEASE_CHECKLIST.md` and the release page
      reference the same version and no stale previous-version text remains in user-facing docs.

# Windows packaging manifests

Scoop and WinGet manifests for BloodOAS on Windows x64, plus a small script to keep them in sync with each release. Both channels install the same standalone binary, `bloodoas-windows-x64.exe`, from the GitHub release.

Nothing in this directory has been published to a Scoop bucket or to the WinGet community repository. Those steps need a maintainer account and are listed under [Manual steps not done yet](#manual-steps-not-done-yet).

## Files

| File | Purpose |
|---|---|
| `scoop/bloodoas.json` | Scoop manifest for 0.21.0. Can be installed directly from its raw GitHub URL. |
| `winget/mddarmawan.BloodOAS.yaml` | WinGet version manifest (`PackageIdentifier`, `PackageVersion`, default locale). |
| `winget/mddarmawan.BloodOAS.installer.yaml` | WinGet installer manifest (`InstallerType: portable`, URL, SHA-256, commands). |
| `winget/mddarmawan.BloodOAS.locale.en-US.yaml` | WinGet default locale manifest (publisher, license, descriptions, tags, release notes URL). |
| `update-checksums.py` | Python standard library script that updates version, URL and SHA-256 in all four manifests from a release version and `SHA256SUMS.txt`. |

## Current status

| Channel | Command | Status |
|---|---|---|
| Scoop, direct from this repository | `scoop install https://raw.githubusercontent.com/mddarmawan/bloodoas/main/packaging/scoop/bloodoas.json` | Manifest is valid and ready to use from `main` after merge. Not yet run through Scoop on Windows. |
| Scoop bucket | `scoop install bloodoas` | Not available. No Scoop bucket has been created or submitted. |
| WinGet | `winget install --id mddarmawan.BloodOAS` | Not available. The manifest has not been submitted to `microsoft/winget-pkgs`. |
| WinGet local manifest | `winget install --manifest packaging\winget` | Works only on Windows after enabling local manifest files. Not yet run with `winget validate` or `winget install` on Windows. |

## Release values verified for 0.21.0

Checked against the GitHub release on 2027-01-02 with `gh release view v0.21.0 -R mddarmawan/bloodoas` and `gh release download v0.21.0 -R mddarmawan/bloodoas -p SHA256SUMS.txt`.

| Field | Value |
|---|---|
| Tag | `v0.21.0` |
| Release date | `2027-01-01` |
| Asset | `bloodoas-windows-x64.exe` |
| Size | 1,202,688 bytes |
| Installer URL | `https://github.com/mddarmawan/bloodoas/releases/download/v0.21.0/bloodoas-windows-x64.exe` |
| SHA-256 | `10a675e4f1eaefbb13282c3bb96cb0613f857255ac157d154439e6350e2681a5` |
| Checksums URL | `https://github.com/mddarmawan/bloodoas/releases/download/v0.21.0/SHA256SUMS.txt` |

The SHA-256 was taken from the release `SHA256SUMS.txt` and confirmed by downloading the asset and hashing it locally with `shasum -a 256`.

## Scoop

### Install

On Windows with Scoop installed:

```powershell
scoop install https://raw.githubusercontent.com/mddarmawan/bloodoas/main/packaging/scoop/bloodoas.json
bloodoas --version
```

From a local checkout, pass the manifest path instead:

```powershell
scoop install .\packaging\scoop\bloodoas.json
```

### Manifest choices

- `version`, the 64bit download URL and `hash` are pinned to `v0.21.0`. The hash is lower-case hex, which is the convention in the official Scoop buckets.
- `bin` is `[["bloodoas-windows-x64.exe", "bloodoas"]]`. The download keeps the release asset filename and Scoop exposes it as `bloodoas` through a shim.
- `license` is `Apache-2.0` and `homepage` points at the repository.
- `checkver` uses `{"github": "https://github.com/mddarmawan/bloodoas"}`, which reads the latest GitHub release tag.
- `autoupdate` rewrites the download URL with `$version` and reads the hash from `$baseurl/SHA256SUMS.txt`. Scoop matches the `bloodoas-windows-x64.exe` line in that file by filename.

### Validation

Done on macOS without Scoop installed:

- `python3 -m json.tool packaging/scoop/bloodoas.json` and `jq empty packaging/scoop/bloodoas.json` parse the file.
- The manifest validates with 0 errors against the official [Scoop schema](https://github.com/ScoopInstaller/Scoop/blob/master/schema.json) using Python `jsonschema` (Draft 7).

Not done here, because it needs Windows with Scoop installed:

```powershell
scoop install https://raw.githubusercontent.com/mddarmawan/bloodoas/main/packaging/scoop/bloodoas.json
bloodoas --version
bloodoas check .\fixtures\base.yaml .\fixtures\base.yaml
scoop uninstall bloodoas
```

## WinGet

### Status and install

The three files in `winget/` form a complete multi-file manifest for `mddarmawan.BloodOAS` version `0.21.0`, but they exist only in this repository. `winget install --id mddarmawan.BloodOAS` will keep failing until the manifest is submitted to `microsoft/winget-pkgs` and accepted.

After publication, the install command will be:

```powershell
winget install --id mddarmawan.BloodOAS --source winget
```

To test the local manifest on Windows before submitting:

```powershell
winget settings --enable LocalManifestFiles
winget validate --manifest packaging\winget
winget install --manifest packaging\winget
bloodoas --version
winget uninstall --id mddarmawan.BloodOAS
```

WinGet does not refresh PATH for an already open shell, so open a new terminal if `bloodoas` is not found right after install.

### Manifest choices

- `PackageIdentifier` is `mddarmawan.BloodOAS` and `Publisher` is `mddarmawan`, matching the GitHub owner and repository.
- `ManifestVersion` is `1.28.0`. At the time of writing, the `winget-pkgs` authoring instructions recommend 1.28.0 and also accept 1.12.0. Every file starts with a `# yaml-language-server: $schema=...` comment that matches its `ManifestType` and `ManifestVersion`.
- File names follow the multi-file layout expected by `winget-pkgs`: `<PackageIdentifier>.yaml`, `<PackageIdentifier>.installer.yaml` and `<PackageIdentifier>.locale.en-US.yaml`. The locale file is the default locale manifest (`ManifestType: defaultLocale`).
- `InstallerType: portable` fits because `bloodoas-windows-x64.exe` is a standalone console executable. The PowerShell installer in this repository only verifies and copies it, and there is no setup program, MSI or archive. `InstallerType: exe` would make WinGet look for installer switches for a setup binary.
- `Commands: [bloodoas]` exposes the portable executable as `bloodoas`.
- `Architecture: x64` because the release workflow builds Windows x64 only. There is no x86 or arm64 entry.
- `Scope` is omitted. WinGet manages the install location for portable packages and creates the command link from `Commands`; this matches other portable CLI manifests such as `MikeFarah.yq` and `jqlang.jq`.
- The installer URL is the version-specific release asset and `InstallerSha256` is upper-case hex, the convention used in `winget-pkgs`.
- The default locale file includes `Publisher`, `PublisherUrl`, `PublisherSupportUrl`, `Author`, `PackageName`, `PackageUrl`, `License: Apache-2.0`, `LicenseUrl`, `ShortDescription`, `Description`, `Moniker: bloodoas`, six tags and `ReleaseNotesUrl`. `Copyright` is omitted because the repository `LICENSE` keeps the Apache placeholder text and does not name a copyright holder.

### Signature and SmartScreen

`bloodoas-windows-x64.exe` in v0.21.0 is unsigned. Its PE security directory is empty (no Authenticode certificate table). Windows SmartScreen can warn on first run, and the `winget-pkgs` installer scan can flag unsigned binaries or produce antivirus false positives. Signing the binary needs a code-signing certificate and a change to `.github/workflows/release.yml`, which is outside this directory.

### Validation

Done on macOS without `winget` installed:

- All three YAML files parse with PyYAML and Ruby Psych.
- Each file validates with 0 errors against the official 1.28.0 JSON schemas from [microsoft/winget-cli](https://github.com/microsoft/winget-cli/tree/master/schemas/JSON/manifests/v1.28.0) using Python `jsonschema` (Draft 7). YAML dates were normalized to ISO strings before validation.
- `python3 packaging/update-checksums.py 0.21.0 SHA256SUMS.txt --check --date 2027-01-01` passes.
- The URL responds with the asset and its SHA-256 matches `SHA256SUMS.txt`.

Not done here, because `winget` and `wingetcreate` are Windows tools:

- `winget validate --manifest packaging\winget`
- `winget install --manifest packaging\winget` followed by `bloodoas --version`
- The `winget-pkgs` pull request validation pipeline (URL check, hash check, installer scan, unattended install, metadata and icon checks)

Run those before submitting. The `winget-pkgs` bot also runs them automatically on the pull request.

### Submitting to winget-pkgs (manual step, not done)

1. Fork `microsoft/winget-pkgs` on GitHub and sign the CLA when the bot asks.
2. Copy the three files into `manifests/m/mddarmawan/BloodOAS/0.21.0/` with their existing names:
   - `mddarmawan.BloodOAS.yaml`
   - `mddarmawan.BloodOAS.installer.yaml`
   - `mddarmawan.BloodOAS.locale.en-US.yaml`
3. Run `winget validate --manifest <folder>` and `winget install --manifest <folder>` on Windows against that folder.
4. Commit, push and open one pull request for this single package version. No pull request has been opened by this change.

An alternative is the WingetCreate tool on Windows with a GitHub token:

```powershell
wingetcreate submit --prtitle "New package: mddarmawan.BloodOAS version 0.21.0" .\packaging\winget
```

That command is listed for reference; it was not run here.

## Updating manifests for a new release

After the release workflow publishes tag `vX.Y.Z`, run this from the repository root:

```sh
gh release download "vX.Y.Z" -R mddarmawan/bloodoas -p SHA256SUMS.txt -O /tmp/SHA256SUMS.txt
python3 packaging/update-checksums.py X.Y.Z /tmp/SHA256SUMS.txt --date YYYY-MM-DD
```

The checksums argument can also be the release URL or standard input:

```sh
python3 packaging/update-checksums.py X.Y.Z https://github.com/mddarmawan/bloodoas/releases/download/vX.Y.Z/SHA256SUMS.txt
gh release download "vX.Y.Z" -R mddarmawan/bloodoas -p SHA256SUMS.txt -O - | python3 packaging/update-checksums.py X.Y.Z -
```

`--date` sets the WinGet `ReleaseDate`. Without it, the script writes today's date in UTC.

The script updates:

| File | Fields |
|---|---|
| `scoop/bloodoas.json` | `version`, `architecture.64bit.url`, `architecture.64bit.hash` |
| `winget/mddarmawan.BloodOAS.yaml` | `PackageVersion` |
| `winget/mddarmawan.BloodOAS.installer.yaml` | `PackageVersion`, `ReleaseDate` (when writing or when `--date` is passed), `InstallerUrl`, `InstallerSha256` (upper-case) |
| `winget/mddarmawan.BloodOAS.locale.en-US.yaml` | `PackageVersion`, the tag in `ReleaseNotesUrl` |

`checkver` and `autoupdate` in the Scoop manifest use `$version`, so they do not need edits. The script rejects versions that are not shaped like `X.Y.Z`, invalid dates, and checksum files without a `bloodoas-windows-x64.exe` line. It does not commit, push or touch files outside `packaging/`.

Verify after updating:

```sh
python3 packaging/update-checksums.py X.Y.Z /tmp/SHA256SUMS.txt --check --date YYYY-MM-DD
python3 -m json.tool packaging/scoop/bloodoas.json > /dev/null
git diff packaging/
```

`--check` compares version, URL and SHA-256 without writing files, and exits 1 when a manifest is out of date. Pass `--date` if you also want `ReleaseDate` compared; otherwise the date field is left alone in check mode.

Then re-run the Windows checks from the sections above. For WinGet, a new release is a new PR to `winget-pkgs` under `manifests/m/mddarmawan/BloodOAS/X.Y.Z/` (or `wingetcreate update mddarmawan.BloodOAS -u <installer-url> -v X.Y.Z --submit` with a token). For Scoop, update the copy of `bloodoas.json` in the bucket repository if one exists.

## Manual steps not done yet

These need accounts, Windows or external repositories, and were deliberately not performed:

- [ ] **WinGet submission, not done.** No PR to `microsoft/winget-pkgs` was opened, no fork exists, and the CLA was not signed. `winget install --id mddarmawan.BloodOAS` does not work yet.
- [ ] **Scoop bucket, not done.** No bucket repository (for example `mddarmawan/scoop-bucket`) was created and no manifest was submitted to an existing bucket. Only installing from the raw manifest URL in this repository works without a bucket.
- [ ] **Windows validation, not done.** `scoop install`, `winget validate`, `winget install --manifest` and `wingetcreate` were not run because this work was done on macOS.
- [ ] **Code signing, not done.** The Windows binary has no Authenticode signature. Signing needs a certificate and a workflow change.
- [ ] **Links in main docs, not done.** `README.md`, `docs/WINDOWS.md` and `docs/RELEASE_CHECKLIST.md` were not edited because this change is limited to `packaging/`. Suggested wording is below.

## Suggested wording for main docs

For `README.md`, in the Install code block after the Homebrew line:

```sh
# Scoop (Windows x64): manifest lives in this repository and is not in a bucket yet
scoop install https://raw.githubusercontent.com/mddarmawan/bloodoas/main/packaging/scoop/bloodoas.json
```

For the paragraph that follows the Install block:

> Scoop installs `bloodoas` from `packaging/scoop/bloodoas.json`. WinGet manifests for
> `mddarmawan.BloodOAS` are drafted in `packaging/winget/` and are not yet in the `winget-pkgs`
> community repository; see [`packaging/README.md`](packaging/README.md) for local validation and
> publication status.

For `docs/WINDOWS.md`, under `## Install` before `### PowerShell installer`:

````markdown
### Scoop

With [Scoop](https://scoop.sh) installed, install the manifest from this repository:

```powershell
scoop install https://raw.githubusercontent.com/mddarmawan/bloodoas/main/packaging/scoop/bloodoas.json
bloodoas --version
```

There is no Scoop bucket yet. WinGet manifests live in `packaging/winget/` and are not yet in
`winget-pkgs`; see [`packaging/README.md`](../packaging/README.md) for status and manual test
commands.
````

For `docs/RELEASE_CHECKLIST.md`, after the Homebrew tap step:

```markdown
## Update the Windows package manifests

Manual step (no external account needed): regenerate the Scoop and WinGet manifests after the
release is published, then commit them.

- [ ] Run `python3 packaging/update-checksums.py X.Y.Z <SHA256SUMS.txt> --date YYYY-MM-DD` and
      verify with `--check`.
- [ ] If the WinGet package is in `winget-pkgs`, open a PR for the new version. If a Scoop bucket
      exists, update `bloodoas.json` there. See `packaging/README.md`.
```

# BloodOAS on Windows

BloodOAS ships a native Windows x64 binary, `bloodoas-windows-x64.exe`. The release workflow
builds it on `windows-latest` with Blood 0.0.28 and publishes it next to the Linux and macOS
binaries, with its SHA-256 entry in `SHA256SUMS.txt`.

Windows support covers x64 only. ARM64 Windows and 32-bit Windows are not built.

Releases published before the Windows build job was added do not include
`bloodoas-windows-x64.exe`. Check the assets on the release page, or pass an explicit version to
the installer and the GitHub Action.

## Install

### PowerShell installer

Download `install.ps1` from this repository, then run it:

```powershell
Invoke-WebRequest https://raw.githubusercontent.com/mddarmawan/bloodoas/main/install.ps1 -OutFile install.ps1
pwsh -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

The script resolves the latest release, downloads `bloodoas-windows-x64.exe` and
`SHA256SUMS.txt`, verifies the SHA-256 and installs `bloodoas.exe` to
`%LOCALAPPDATA%\Programs\bloodoas\bin`. Pass `-Version` or `-Dir` to pin a release or change
the target directory:

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Version <X.Y.Z> -Dir "$env:LOCALAPPDATA\Programs\bloodoas\bin"
```

The environment variables `BLOODOAS_VERSION`, `BLOODOAS_INSTALL_DIR` and `BLOODOAS_REPO` work
as they do in `install.sh`. The installer does not edit your PATH. Add the install directory
when it is not on PATH:

```powershell
$env:Path = "$env:LOCALAPPDATA\Programs\bloodoas\bin;$env:Path"
```

### Manual download

Download `bloodoas-windows-x64.exe` and `SHA256SUMS.txt` from the release page, then compare
the file hash with the matching line before running the binary:

```powershell
(Get-FileHash .\bloodoas-windows-x64.exe -Algorithm SHA256).Hash.ToLower()
Select-String -Path .\SHA256SUMS.txt -Pattern 'bloodoas-windows-x64\.exe'
```

Rename the binary to `bloodoas.exe` if you want the shorter command name.

## Usage

Commands, flags, exit codes and output formats are the same as on macOS and Linux:

```powershell
bloodoas check base.yaml openapi.yaml
bloodoas check origin/main:openapi.yaml openapi.yaml
bloodoas explain operation-removed
bloodoas fix base.yaml openapi.yaml -o openapi-fixed.yaml
bloodoas bless operation-removed --subject "POST /pets" --reason "v2 rollout" --until 2027-03-31
```

`bloodoas.yaml`, `bloodoas.bless.yaml` and relative `$ref` files resolve from the current
directory. Git ref inputs such as `origin/main:openapi.yaml` call `git show`, so `git` must be
on PATH for those inputs.

## GitHub Actions on Windows runners

`action.yml` uses the same composite step on every runner. Under the runner's `bash` shell on
Windows, `uname -s` reports `MINGW*`, `MSYS*` or `CYGWIN*`, so the action downloads
`bloodoas-windows-x64.exe` to `$RUNNER_TEMP` and runs it directly.

```yaml
jobs:
  oas:
    runs-on: windows-latest
    permissions:
      contents: read
      pull-requests: write
    steps:
      - uses: actions/checkout@v7
      - run: git fetch --depth=1 origin ${{ github.base_ref }}
      - uses: mddarmawan/bloodoas@v0.18.0
        with:
          base: origin/${{ github.base_ref }}:openapi.yaml
          revision: openapi.yaml
          version: "vX.Y.Z" # a release that includes bloodoas-windows-x64.exe
```

The action default for `version` is `v0.18.0`, which was published before the Windows asset
existed. Pass `version` with a release that includes `bloodoas-windows-x64.exe` until a newer
release becomes the default.

## Build from source on Windows

The release job on `windows-latest` installs Blood 0.0.28 and builds with:

```powershell
$env:BLOOD_CPU = 'generic'
blood build --target windows-x64 -o bloodoas-windows-x64.exe
.\bloodoas-windows-x64.exe --version
.\bloodoas-windows-x64.exe check fixtures/base.yaml fixtures/base.yaml
```

`BLOOD_CPU=generic` targets baseline x86-64 without AVX2. Omit it to use Blood's default
x86-64-v3 code generation.

Build requirements:

| Requirement | Notes |
|---|---|
| Blood 0.0.28 | Upstream publishes `blood-0.0.28-windows-x86_64.zip` (SHA-256 `096ab95093b94792736121437f43f5eed7a240d14030196c126db79dd1f6aa0b`). Install it with `tools/install/install.ps1` from the `v0.0.28` tag. Windows cannot auto-download a pinned toolchain, so install 0.0.28 explicitly when `package.blood` pins it. |
| LLVM | `clang.exe` and `lld-link.exe`, Clang 16 or newer. The release job downloads LLVM 21.1.8 (`clang+llvm-21.1.8-x86_64-pc-windows-msvc.tar.xz`, SHA-256 `749d22f565fcd5718dbed06512572d0e5353b502c03fe1f7f17ee8b8aca21a47`), sets `BLOOD_CC` to its `clang.exe` and puts its `bin` directory on PATH. |
| Visual Studio Build Tools | Desktop C++ workload and a Windows 10 or 11 SDK for the UCRT and import libraries. The release job enters the x64 developer shell with `vswhere` and `Enter-VsDevShell`. |

Upstream marks the Windows target experimental in Blood 0.0.x. The release workflow builds the
binary and runs `--version` plus a clean `check` smoke test on `windows-latest`; `blood check`,
`blood lint` and `blood test` are run on Linux and are not part of the Windows CI job. If you
only need the JavaScript API on Windows, the npm package runs the WebAssembly build in Node.js
and browsers without the native binary.

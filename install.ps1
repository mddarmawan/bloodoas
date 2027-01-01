#Requires -Version 5.1
<#
.SYNOPSIS
    BloodOAS installer for Windows x64: downloads a release binary, verifies it against
    SHA256SUMS.txt and installs it as bloodoas.exe.

.DESCRIPTION
    Defaults to %LOCALAPPDATA%\Programs\bloodoas\bin; override with -Dir or BLOODOAS_INSTALL_DIR.
    BLOODOAS_VERSION, BLOODOAS_REPO and BLOODOAS_INSTALL_DIR mirror install.sh.

.EXAMPLE
    pwsh -File install.ps1

.EXAMPLE
    pwsh -File install.ps1 -Version X.Y.Z -Dir C:\tools\bin
#>
[CmdletBinding()]
param(
    [string]$Version = $env:BLOODOAS_VERSION,
    [string]$Dir = $env:BLOODOAS_INSTALL_DIR,
    [string]$Repo = $env:BLOODOAS_REPO,
    [Alias('h')]
    [switch]$Help
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Say {
    param([string]$Message)
    Write-Host $Message
}

function Die {
    param([string]$Message)
    [Console]::Error.WriteLine("bloodoas-install: $Message")
    exit 1
}

if ($Help) {
    Say 'usage: install.ps1 [-Version X.Y.Z] [-Dir DIR] [-Repo OWNER/REPO]'
    exit 0
}

if ([string]::IsNullOrWhiteSpace($Repo)) {
    $Repo = 'mddarmawan/bloodoas'
}
if ([string]::IsNullOrWhiteSpace($Dir)) {
    $localAppData = [Environment]::GetFolderPath('LocalApplicationData')
    if ([string]::IsNullOrWhiteSpace($localAppData)) {
        $localAppData = Join-Path $env:USERPROFILE 'AppData\Local'
    }
    $Dir = Join-Path $localAppData 'Programs\bloodoas\bin'
}
if ($PSVersionTable.PSVersion.Major -lt 6) {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
}

if (-not [string]::IsNullOrWhiteSpace($Version)) {
    $Version = $Version.Trim()
    if ($Version -ieq 'latest') {
        $Version = ''
    } elseif ($Version.StartsWith('v') -or $Version.StartsWith('V')) {
        $Version = $Version.Substring(1)
    }
}

if ([string]::IsNullOrWhiteSpace($Version)) {
    $headers = @{
        'User-Agent' = 'bloodoas-install'
        'Accept'     = 'application/vnd.github+json'
    }
    if (-not [string]::IsNullOrWhiteSpace($env:GITHUB_TOKEN)) {
        $headers['Authorization'] = "Bearer $($env:GITHUB_TOKEN)"
    }
    try {
        $release = Invoke-RestMethod -Uri "https://api.github.com/repos/$Repo/releases/latest" -Headers $headers -UseBasicParsing
        $tag = [string]$release.tag_name
    } catch {
        Die "could not resolve the latest release; pass -Version X.Y.Z ($($_.Exception.Message))"
    }
    if ([string]::IsNullOrWhiteSpace($tag)) {
        Die 'could not resolve the latest release; pass -Version X.Y.Z'
    }
    $Version = $tag.TrimStart('v')
}

$asset = 'bloodoas-windows-x64.exe'
$base = "https://github.com/$Repo/releases/download/v$Version"
$tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("bloodoas-install-" + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $tmp | Out-Null

try {
    Say "Downloading bloodoas $Version ($asset)..."
    $sumsPath = Join-Path $tmp 'SHA256SUMS.txt'
    $assetPath = Join-Path $tmp $asset
    try {
        Invoke-WebRequest -Uri "$base/SHA256SUMS.txt" -OutFile $sumsPath -UseBasicParsing
        Invoke-WebRequest -Uri "$base/$asset" -OutFile $assetPath -UseBasicParsing
    } catch {
        Die "download failed for v$Version; the release may not publish $asset ($($_.Exception.Message))"
    }

    $expected = $null
    foreach ($line in (Get-Content -LiteralPath $sumsPath)) {
        if ($line -match '^\s*([0-9a-fA-F]{64})\s+\*?(.+?)\s*$') {
            if ($Matches[2] -eq $asset) {
                $expected = $Matches[1].ToLowerInvariant()
                break
            }
        }
    }
    if ([string]::IsNullOrWhiteSpace($expected)) {
        Die "$asset is missing from SHA256SUMS.txt for v$Version"
    }

    $actual = (Get-FileHash -LiteralPath $assetPath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $expected) {
        Die "SHA-256 mismatch for $asset"
    }

    New-Item -ItemType Directory -Force -Path $Dir | Out-Null
    $dest = Join-Path $Dir 'bloodoas.exe'
    Copy-Item -LiteralPath $assetPath -Destination $dest -Force
    Say "Installed bloodoas $Version to $dest"

    $onPath = $false
    if (-not [string]::IsNullOrWhiteSpace($env:Path)) {
        foreach ($entry in ($env:Path -split ';')) {
            if ($entry.Trim().TrimEnd('\') -ieq $Dir.TrimEnd('\')) {
                $onPath = $true
                break
            }
        }
    }
    if (-not $onPath) {
        Say "Add $Dir to your PATH: `$env:Path = `"$Dir;`$env:Path`""
    }
} finally {
    Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
}

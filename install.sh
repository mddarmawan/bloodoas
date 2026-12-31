#!/bin/sh
# BloodOAS installer: downloads a release binary, verifies it against SHA256SUMS.txt and installs
# it as `bloodoas`. Defaults to $HOME/.local/bin; override with --dir or BLOODOAS_INSTALL_DIR.
set -eu

VERSION="${BLOODOAS_VERSION:-}"
REPO="${BLOODOAS_REPO:-mddarmawan/bloodoas}"
DIR="${BLOODOAS_INSTALL_DIR:-$HOME/.local/bin}"

say() { printf '%s\n' "$*"; }
die() { printf 'bloodoas-install: %s\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || die "$1 is required"; }

while [ $# -gt 0 ]; do
  case "$1" in
    --version) [ $# -ge 2 ] || die "--version needs a value"; VERSION="${2#v}"; shift 2 ;;
    --dir) [ $# -ge 2 ] || die "--dir needs a path"; DIR="$2"; shift 2 ;;
    -h|--help) say "usage: install.sh [--version X.Y.Z] [--dir DIR]"; exit 0 ;;
    *) die "unknown option: $1 (run with --help)" ;;
  esac
done

os=$(uname -s)
arch=$(uname -m)
case "$os-$arch" in
  Darwin-arm64) asset="bloodoas-macos-arm64" ;;
  Linux-x86_64) asset="bloodoas-linux-x64" ;;
  Linux-aarch64|Linux-arm64) asset="bloodoas-linux-arm64" ;;
  *) die "no prebuilt binary for $os $arch; build from source at https://github.com/$REPO" ;;
esac

need curl
need mktemp
if [ -z "$VERSION" ]; then
  latest_url=$(curl -q --proto '=https' --tlsv1.2 -fsSLI --max-time 30 -o /dev/null -w '%{url_effective}' "https://github.com/$REPO/releases/latest" 2>/dev/null) || die "could not resolve the latest release; pass --version X.Y.Z"
  VERSION="${latest_url##*/}"
  VERSION="${VERSION#v}"
  [ -n "$VERSION" ] || die "could not resolve the latest release; pass --version X.Y.Z"
fi
base="https://github.com/$REPO/releases/download/v$VERSION"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT INT TERM

say "Downloading bloodoas $VERSION ($asset)..."
curl -q --proto '=https' --tlsv1.2 -fsSL "$base/$asset" -o "$tmp/$asset"
curl -q --proto '=https' --tlsv1.2 -fsSL "$base/SHA256SUMS.txt" -o "$tmp/SHA256SUMS.txt"

expected=$(awk -v name="$asset" '$2 == name { print $1; exit }' "$tmp/SHA256SUMS.txt")
[ -n "$expected" ] || die "$asset is missing from SHA256SUMS.txt for v$VERSION"
if command -v sha256sum >/dev/null 2>&1; then
  actual=$(sha256sum "$tmp/$asset" | awk '{print $1}')
else
  actual=$(shasum -a 256 "$tmp/$asset" | awk '{print $1}')
fi
[ "$actual" = "$expected" ] || die "SHA-256 mismatch for $asset"

mkdir -p "$DIR"
cp "$tmp/$asset" "$DIR/bloodoas"
chmod 0755 "$DIR/bloodoas"
say "Installed bloodoas $VERSION to $DIR/bloodoas"
case ":${PATH:-}:" in
  *":$DIR:"*) ;;
  *) say "Add $DIR to your PATH: export PATH=\"$DIR:\$PATH\"" ;;
esac

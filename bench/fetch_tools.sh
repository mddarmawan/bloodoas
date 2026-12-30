#!/usr/bin/env bash
# Download the competitor binaries used by bench/run.sh into bench/tools/.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p tools
os=$(uname -s)
arch=$(uname -m)
case "$os-$arch" in
  Darwin-arm64)
    oas_asset="oasdiff_1.46.0_darwin_all.tar.gz"
    oc_asset="openapi-changes_0.6.0_darwin_arm64.tar.gz"
    ;;
  Linux-x86_64)
    oas_asset="oasdiff_1.46.0_linux_amd64.tar.gz"
    oc_asset="openapi-changes_0.6.0_linux_x86_64.tar.gz"
    ;;
  Linux-aarch64)
    oas_asset="oasdiff_1.46.0_linux_arm64.tar.gz"
    oc_asset="openapi-changes_0.6.0_linux_arm64.tar.gz"
    ;;
  *) echo "bench: no prebuilt tools for $os-$arch (install oasdiff / openapi-changes on PATH)" >&2; exit 1 ;;
esac
if [ ! -x tools/oasdiff ]; then
  curl -fsSL "https://github.com/oasdiff/oasdiff/releases/download/v1.46.0/$oas_asset" -o tools/oas.tar.gz
  tar -xzf tools/oas.tar.gz -C tools oasdiff
  rm -f tools/oas.tar.gz tools/LICENSE
fi
if [ ! -x tools/openapi-changes ]; then
  curl -fsSL "https://github.com/pb33f/openapi-changes/releases/download/v0.6.0/$oc_asset" -o tools/oc.tar.gz
  tar -xzf tools/oc.tar.gz -C tools openapi-changes
  rm -f tools/oc.tar.gz tools/LICENSE tools/README.md
fi

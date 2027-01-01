#!/usr/bin/env bash
# Build npm/dist/bloodoas.wasm from wasm.blood. Needs a wasm32 clang, wasm-ld and Blood 0.0.28.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ -d /opt/homebrew/opt/llvm/bin ]; then
  export PATH="/opt/homebrew/opt/llvm/bin:/opt/homebrew/opt/lld/bin:$PATH"
  export BLOOD_CC="${BLOOD_CC:-/opt/homebrew/opt/llvm/bin/clang}"
  export BLOOD_WASM_LD="${BLOOD_WASM_LD:-/opt/homebrew/opt/lld/bin/wasm-ld}"
fi

mkdir -p npm/dist
blood build --lto full --opt z --emit cdylib --target wasm32-unknown-unknown -o npm/dist/bloodoas.wasm
cp npm/dist/bloodoas.wasm docs/bloodoas.wasm
echo "built npm/dist/bloodoas.wasm and docs/bloodoas.wasm ($(wc -c < npm/dist/bloodoas.wasm | tr -d ' ') bytes, $(gzip -c npm/dist/bloodoas.wasm | wc -c | tr -d ' ') bytes gzip)"

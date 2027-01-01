#!/usr/bin/env bash
# Report BloodOAS CLI and WASM sizes, optionally enforcing byte budgets.
# Usage: scripts/measure-size.sh [BINARY]
# Budgets (optional, bytes): BLOODOAS_MAX_BIN, BLOODOAS_MAX_WASM, BLOODOAS_MAX_WASM_GZIP
set -euo pipefail
cd "$(dirname "$0")/.."

bin="${1:-bloodoas}"
wasm="npm/dist/bloodoas.wasm"
docs_wasm="docs/bloodoas.wasm"

if [ ! -f "$bin" ]; then
  echo "measure-size: $bin not found; build first (blood build --opt s -o $bin)" >&2
  exit 2
fi
for f in "$wasm" "$docs_wasm"; do
  if [ ! -f "$f" ]; then
    echo "measure-size: $f not found; run scripts/build-wasm.sh" >&2
    exit 2
  fi
done
if ! cmp -s "$wasm" "$docs_wasm"; then
  echo "measure-size: $wasm and $docs_wasm differ; rerun scripts/build-wasm.sh" >&2
  exit 1
fi

size_of() {
  if stat -f%z "$1" >/dev/null 2>&1; then
    stat -f%z "$1"
  else
    stat -c%s "$1"
  fi
}

mib() {
  awk -v n="$1" 'BEGIN { printf "%.2f", n / 1048576 }'
}

bin_bytes=$(size_of "$bin")
wasm_bytes=$(size_of "$wasm")
wasm_gz_bytes=$(gzip -9 -c "$wasm" | wc -c | tr -d ' ')

printf "%-10s %12s %10s %12s\n" "artifact" "bytes" "MiB" "gzip -9"
printf "%-10s %12s %10s %12s\n" "binary" "$bin_bytes" "$(mib "$bin_bytes")" "-"
printf "%-10s %12s %10s %12s\n" "wasm" "$wasm_bytes" "$(mib "$wasm_bytes")" "$wasm_gz_bytes"

status=0
check_budget() {
  local label="$1" value="$2" budget="${3:-}"
  if [ -n "$budget" ] && [ "$value" -gt "$budget" ]; then
    echo "measure-size: $label is $value bytes, over budget $budget" >&2
    status=1
  fi
}
check_budget "binary" "$bin_bytes" "${BLOODOAS_MAX_BIN:-}"
check_budget "wasm" "$wasm_bytes" "${BLOODOAS_MAX_WASM:-}"
check_budget "wasm gzip -9" "$wasm_gz_bytes" "${BLOODOAS_MAX_WASM_GZIP:-}"
exit "$status"

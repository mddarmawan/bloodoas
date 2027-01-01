#!/usr/bin/env bash
# Report BloodOAS CLI and WASM sizes, optionally enforcing byte budgets.
# Usage: scripts/measure-size.sh [BINARY [WASM]]
# Env overrides: BLOODOAS_BIN, BLOODOAS_WASM, BLOODOAS_DOCS_WASM
# Budgets (optional, bytes): BLOODOAS_MAX_BIN, BLOODOAS_MAX_WASM, BLOODOAS_MAX_WASM_GZIP
set -euo pipefail

orig_pwd="$PWD"
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"

resolve_path() {
  case "$1" in
    /*) printf '%s\n' "$1" ;;
    *) printf '%s\n' "$orig_pwd/$1" ;;
  esac
}

bin_input="${1:-${BLOODOAS_BIN:-}}"
if [ -n "$bin_input" ]; then
  bin="$(resolve_path "$bin_input")"
else
  bin="$root/bloodoas"
fi

wasm_input="${2:-${BLOODOAS_WASM:-}}"
if [ -n "$wasm_input" ]; then
  wasm="$(resolve_path "$wasm_input")"
else
  wasm="$root/npm/dist/bloodoas.wasm"
fi

docs_input="${BLOODOAS_DOCS_WASM:-}"
if [ -n "$docs_input" ]; then
  docs_wasm="$(resolve_path "$docs_input")"
  check_docs=1
elif [ -z "$wasm_input" ]; then
  docs_wasm="$root/docs/bloodoas.wasm"
  check_docs=1
else
  docs_wasm=""
  check_docs=0
fi

if [ ! -f "$bin" ]; then
  echo "measure-size: $bin not found; build first (blood build -o bloodoas)" >&2
  exit 2
fi
if [ ! -f "$wasm" ]; then
  echo "measure-size: $wasm not found; run scripts/build-wasm.sh" >&2
  exit 2
fi
if [ "$check_docs" -eq 1 ]; then
  if [ ! -f "$docs_wasm" ]; then
    echo "measure-size: $docs_wasm not found; run scripts/build-wasm.sh" >&2
    exit 2
  fi
  if ! cmp -s "$wasm" "$docs_wasm"; then
    echo "measure-size: $wasm and $docs_wasm differ; rerun scripts/build-wasm.sh" >&2
    exit 1
  fi
fi

size_of() {
  wc -c < "$1" | tr -d '[:space:]'
}

mib() {
  awk -v n="$1" 'BEGIN { printf "%.2f", n / 1048576 }'
}

validate_budget() {
  local name="$1" value="$2"
  case "$value" in
    '') ;;
    *[!0-9]*)
      echo "measure-size: $name must be a non-negative integer number of bytes (got '$value')" >&2
      exit 2
      ;;
  esac
}

validate_budget BLOODOAS_MAX_BIN "${BLOODOAS_MAX_BIN:-}"
validate_budget BLOODOAS_MAX_WASM "${BLOODOAS_MAX_WASM:-}"
validate_budget BLOODOAS_MAX_WASM_GZIP "${BLOODOAS_MAX_WASM_GZIP:-}"

bin_bytes=$(size_of "$bin")
wasm_bytes=$(size_of "$wasm")
wasm_gz_bytes=$(gzip -9 -n -c "$wasm" | wc -c | tr -d '[:space:]')

printf "%-10s %12s %10s %12s\n" "artifact" "bytes" "MiB" "gzip -9"
printf "%-10s %12s %10s %12s\n" "binary" "$bin_bytes" "$(mib "$bin_bytes")" "-"
printf "%-10s %12s %10s %12s\n" "wasm" "$wasm_bytes" "$(mib "$wasm_bytes")" "$wasm_gz_bytes"

status=0
check_budget() {
  local label="$1" value="$2" budget="${3:-}"
  if [ -z "$budget" ]; then
    return 0
  fi
  if [ "$value" -gt "$budget" ]; then
    echo "measure-size: FAIL $label is $value bytes, over budget $budget" >&2
    status=1
  else
    echo "measure-size: ok $label $value bytes (budget $budget)"
  fi
}
check_budget "binary" "$bin_bytes" "${BLOODOAS_MAX_BIN:-}"
check_budget "wasm" "$wasm_bytes" "${BLOODOAS_MAX_WASM:-}"
check_budget "wasm gzip -9" "$wasm_gz_bytes" "${BLOODOAS_MAX_WASM_GZIP:-}"
exit "$status"

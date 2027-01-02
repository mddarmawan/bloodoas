#!/usr/bin/env bash
# Rebuild BloodOAS, ensure oasdiff, fetch pinned specs, write docs/DIFFERENTIAL.md.
set -euo pipefail
root="$(cd "$(dirname "$0")/../.." && pwd)"
if ! command -v blood >/dev/null 2>&1; then
  export PATH="$HOME/.blood/bin:$PATH"
fi
python3 "$root/scripts/diff/test_normalize.py"
exec python3 "$root/scripts/diff/run.py" "$@"

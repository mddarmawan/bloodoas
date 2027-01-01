#!/usr/bin/env bash
# Build bloodoas, fetch competitors, download the Stripe spec and write bench/results.md.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"
mkdir -p bench/tools bench/corpus

echo "Building bloodoas..." >&2
blood build --opt s -o bench/tools/bloodoas >&2

echo "Fetching competitor binaries..." >&2
bench/fetch_tools.sh

if [ ! -f bench/corpus/stripe-base.json ]; then
  echo "Downloading Stripe OpenAPI spec..." >&2
  curl -fsSL --max-time 180 \
    https://raw.githubusercontent.com/stripe/openapi/master/openapi/spec3.json \
    -o bench/corpus/stripe-base.json
fi
if [ ! -f bench/corpus/stripe-revision.json ]; then
  python3 - <<'PY'
import copy
import json

base = json.load(open("bench/corpus/stripe-base.json"))
rev = copy.deepcopy(base)
for path in list(rev["paths"]):
    item = rev["paths"][path]
    if isinstance(item, dict) and "get" in item:
        del item["get"]
        break
json.dump(rev, open("bench/corpus/stripe-revision.json", "w"))
PY
fi

out="${1:-bench/results.md}"
{
  echo "# bloodoas benchmark"
  echo
  echo "Measured with \`bench/run.sh\` on $(uname -sm), $(date -u +%Y-%m-%d)."
  echo "Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by \`/usr/bin/time\`."
  echo "Commands: \`bloodoas check base rev\`, \`oasdiff breaking base rev\`, \`openapi-changes report base rev\`."
  echo
  python3 bench/run.py \
    --label "Petstore fixture ($(wc -c < fixtures/base.yaml | tr -d ' ') bytes, 4 operations)" \
    --base fixtures/base.yaml --revision fixtures/revision.yaml
  echo
  python3 bench/run.py \
    --label "Stripe OpenAPI 3 ($(wc -c < bench/corpus/stripe-base.json | tr -d ' ') bytes, 431 paths, one operation removed)" \
    --base bench/corpus/stripe-base.json --revision bench/corpus/stripe-revision.json
} > "$out"
cat "$out"

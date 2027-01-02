# Differential coverage suite

`scripts/diff/` compares BloodOAS against oasdiff 1.46.0 on the same base/revision
spec pairs and writes [`docs/DIFFERENTIAL.md`](../../docs/DIFFERENTIAL.md).

## Run

```sh
export PATH="$HOME/.blood/bin:$PATH"
scripts/diff/run.sh
```

If `blood` is already on `PATH`, `scripts/diff/run.sh` uses it as-is; otherwise
it adds `$HOME/.blood/bin`. The script first runs the normalization unit tests
(`python3 scripts/diff/test_normalize.py`), then invokes the harness.

Equivalent direct invocation:

```sh
python3 scripts/diff/test_normalize.py
python3 scripts/diff/run.py
```

Options:

- `--skip-build`: reuse an existing `bench/tools/bloodoas`.
- `--bloodoas PATH`: use a specific BloodOAS binary instead of building.
- `--report PATH`: write the markdown report somewhere other than `docs/DIFFERENTIAL.md`.

The default run needs `blood` on `PATH`, Python 3.8+ (standard library only), and
network access only when caches are missing. It:

1. builds BloodOAS into `bench/tools/bloodoas`;
2. reuses `bench/tools/oasdiff` if it reports 1.46.0, otherwise downloads the
   pinned oasdiff 1.46.0 release asset used by `bench/fetch_tools.sh`;
3. caches pinned public JSON specs under `bench/corpus/diff/specs/<id>/base.json`
   with SHA-256 verification and regenerates deterministic revisions under
   `bench/corpus/diff/specs/<id>/revisions/<variant>.json`;
4. runs `bloodoas check BASE REV --format json` and
   `oasdiff breaking BASE REV --format json` on every fixture and public-spec
   mutation pair;
5. normalizes findings into `(scope, family, target)` change keys (see
   `normalize.py`), classifies BloodOAS-only findings, and writes:
   - `docs/DIFFERENTIAL.md` (committed report);
   - `bench/diff-results/results.json` (aggregate and per-pair structured data);
   - `bench/diff-results/raw/<pair>.bloodoas.json` and `.oasdiff.json` (raw tool output);
   - `bench/diff-results/DIFFERENTIAL.md` (copy of the generated report).

`bench/diff-results/` is ignored by `bench/.gitignore`; `bench/corpus/` and
`bench/tools/` are already ignored by the root `.gitignore`. Re-running does not
require a clean working tree beyond those ignored download/output directories.

## Corpus

Fixture pairs are auto-discovered from `fixtures/*-base.yaml` with matching
`*-revision.yaml`, plus `fixtures/base.yaml` vs `fixtures/revision.yaml` and the
two multi-file pairs (`fixtures/multi/base/openapi.yaml` vs
`fixtures/multi/revision/openapi.yaml`, and the inline copies).

Public specs are pinned by commit and SHA-256 in `run.py`:

- Swagger Petstore (OpenAPI Generator sample), small JSON OpenAPI 3.0.0 spec.
- OpenAI API, medium/large OpenAPI 3.1 JSON spec.
- Stripe API, large OpenAPI 3.0 JSON spec (same upstream family as `bench/run.sh`).

Each public base gets the deterministic mutations in `mutations.py`:

- `op-removed`, `response-property-removed`, `response-enum-removed`,
  `response-type-changed`, `request-required-added`, `parameter-required-added`;
- `security-scheme-removed`, `response-header-removed`,
  `response-union-branch-removed`, `nested-response-property-removed`,
  `parameter-serialization-changed`, `request-property-enum-added`,
  `request-additional-properties-tightened`, `request-body-constraint-tightened`,
  `response-body-constraint-loosened`, `request-property-read-only-added`,
  `response-property-write-only-added`, `response-header-type-changed`,
  `request-media-type-removed`, `response-content-schema-removed`;
- 0.21 families: `parameter-property-required-added`,
  `parameter-property-removed`, `parameter-property-type-changed`,
  `parameter-property-enum-values-removed`,
  `parameter-property-nullable-changed`, `type-list-narrowed`,
  `type-list-widened`, `request-body-enum-added`;
- batch 6 families: `const-added`, `const-changed`,
  `dependent-required-added`, `dependent-required-changed`,
  `webhook-removed`, `webhook-operation-removed`, `callback-removed`.

Mutations discover their target dynamically in document order, resolve and clone
local `$ref` targets before editing, and validate every generated revision before
writing it. A mutation that has no applicable target in a spec is recorded as not
applicable instead of fabricating a revision. Exact URLs, commit hashes, sizes,
SHA-256 digests, revision descriptions, applicability, and per-mutation counts
are recorded in `docs/DIFFERENTIAL.md` on each run.

## Matching and classification

Both tools report text-heavy findings, so `normalize.py` extracts comparable
`(scope, family, target)` keys:

- `scope` is `METHOD /normalized/path` (path parameter names erased) or `global`.
- `family` is a BloodOAS rule name; oasdiff rule ids are mapped to equivalent
  families where they exist.
- `target` identifies the changed property path, parameter name/location,
  response status, media type, response header, schema root, discriminator
  mapping, or security scheme/flow/scope/field.

Property path normalization strips oasdiff `allOf[...]`/`oneOf[...]` qualifiers,
converts BloodOAS dotted paths and `[]` array markers (`customer.email`,
`items[]` -> `customer/email`, `items/items`), and accepts oasdiff's root-array
`items/` prefix and array-item `items` aliases. `parameter-location-changed`
expands to a removal key plus a required-addition key to match oasdiff's split
output. Security requirement removal is compared by scheme because BloodOAS
reports global removal once while oasdiff reports inherited endpoint removal.
OpenAPI 3.1 type-list changes map onto `type-list-narrowed` and
`type-list-widened`, including oasdiff scalar-type IDs whose text carries a
comma-separated type list. Header-specific parameter property IDs map onto the
parameter-property families. Const, dependentRequired, webhook, and callback
checks map onto the matching BloodOAS rule families and targets. Oasdiff's
empty-property const findings for array items and union branches match through
nested-root aliases. Callback removal is a BloodOAS-only extra rule because
oasdiff 1.46.0 has no active callback checks.

A finding counts as matched when any of its keys is present on the other side.
Multiple oasdiff findings with the same key (for example several enum values or
several constraints on one property) collapse onto one BloodOAS finding, so raw
matched finding counts can exceed matched change-key counts.

Unmatched oasdiff findings are reported as coverage gaps grouped by oasdiff rule
id. Unmatched BloodOAS findings are classified as:

- `oasdiff-non-breaking`: oasdiff has an equivalent check at info/compatible
  level or intentionally only breaks on a narrower case;
- `bloodoas-extra-rule`: no equivalent oasdiff breaking check;
- `needs-review`: unexpected and worth investigating.

`test_normalize.py` covers the oasdiff-to-BloodOAS mappings for the 0.20.0 body,
header, union and nullability rules, the 0.21.0 parameter-object property,
type-list and request-body enum families, and the batch 6 const,
dependentRequired, webhook, and callback families, including nested-root const
aliases. It also checks response body constraint findings whose oasdiff text
omits the status code and verifies that genuinely different changes still
remain unmatched.

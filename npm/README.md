# bloodoas (npm)

WebAssembly build of [BloodOAS](https://github.com/mddarmawan/bloodoas): catch breaking OpenAPI
changes, explain them, and get a fixed spec. It runs the same Blood core as the native
binary in Node.js and in browsers, with no network calls and no install scripts.

```sh
npx bloodoas check base.yaml openapi.yaml
npx bloodoas explain operation-removed
npx bloodoas fix base.yaml openapi.yaml -o fixed.yaml
```

## CLI

```text
bloodoas check <base> <revision> [--fail-on error|warn|never] [--json]
bloodoas fix <base> <revision> -o <out>
bloodoas fix <base> <revision> --dry-run
bloodoas explain [<rule-id>]
bloodoas rules [--json]
```

Exit codes: `0` clean or fixed, `1` breaking changes found, `2` usage or parse error.

This WASM build supports `check` (text and JSON), `fix`, `explain` and `rules`. The native binary
adds git ref inputs (`origin/main:openapi.yaml`), `bloodoas.yaml` policy files,
`bloodoas.bless.yaml` accepted breaks, and SARIF, GitHub annotation and Markdown output. See the
[main README](https://github.com/mddarmawan/bloodoas#install) for those.

## JavaScript API

### Node.js

```js
import { check, fix, rules } from "bloodoas";

const report = check(baseText, revisionText);
if (!report.ok) {
  console.log(`${report.summary.errors} breaking change(s)`);
  for (const f of report.findings) console.log(f.subject);
  const fixed = fix(baseText, revisionText);
}
```

### Browser

```js
import { load } from "bloodoas/browser";

const bloodoas = await load("/bloodoas.wasm"); // or new URL("bloodoas/dist/bloodoas.wasm", import.meta.url)
const report = bloodoas.check(baseText, revisionText);
const fixed = bloodoas.fix(baseText, revisionText);
const allRules = bloodoas.rules();
```

The wasm file is `dist/bloodoas.wasm` inside the package. Nothing leaves the page or process.

## API

| Function | Returns |
|---|---|
| `check(baseText, revisionText)` | Report object: `ok`, `fail_on`, `summary` (`total`, `errors`, `warnings`, `accepted`, `expired_blessings`), `findings`, `accepted` |
| `checkJson(baseText, revisionText)` | The same report as a JSON string |
| `fix(baseText, revisionText)` | YAML text of a backward-compatible revision, or `""` when a spec cannot be parsed |
| `rules()` | Array of rule objects: `id`, `title`, `severity`, `what`, `why`, `fix`, `example` |
| `version` | Package version |

## Build from source

```sh
# from a checkout of github.com/mddarmawan/bloodoas
brew install llvm lld            # macOS; provides wasm32 clang and wasm-ld
scripts/build-wasm.sh            # writes npm/dist/bloodoas.wasm
cd npm && npm test
```

## Publishing

Releases are published from the main repository's `release.yml` workflow with npm Trusted Publishing (OIDC) and automatic provenance. No long-lived npm token is stored in the repository.

## License

Apache-2.0.

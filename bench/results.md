# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2026-12-31.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.11.0 | 3.5 | 3.8 | 3.1 | 2.2 | 0.86 | 1 |
| oasdiff | oasdiff version 1.46.0 | 13.0 | 13.1 | 12.2 | 22.0 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 29.5 | 29.6 | 27.9 | 36.9 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.11.0 | 405.5 | 405.8 | 401.3 | 67.7 | 0.86 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1507.5 | 1513.7 | 1481.6 | 611.1 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 687.8 | 688.1 | 666.4 | 629.4 | 56.34 | 0 |


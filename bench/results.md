# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2026-12-31.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.4.0 | 4.0 | 3.9 | 3.2 | 2.2 | 0.84 | 1 |
| oasdiff | oasdiff version 1.46.0 | 13.5 | 13.4 | 12.6 | 21.2 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 29.2 | 29.2 | 28.2 | 36.8 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.4.0 | 722.1 | 722.5 | 719.2 | 75.2 | 0.84 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1508.3 | 1513.9 | 1496.5 | 599.3 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 689.0 | 690.3 | 668.8 | 627.7 | 56.34 | 0 |


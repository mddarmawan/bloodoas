# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2026-12-31.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.9.0 | 4.1 | 4.0 | 2.9 | 2.1 | 0.88 | 1 |
| oasdiff | oasdiff version 1.46.0 | 12.7 | 12.9 | 12.0 | 21.2 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 29.0 | 29.0 | 28.3 | 36.9 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.9.0 | 399.5 | 401.3 | 397.5 | 68.1 | 0.88 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1470.7 | 1468.7 | 1441.7 | 531.5 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 679.5 | 680.1 | 667.7 | 629.1 | 56.34 | 0 |


# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2026-12-31.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.10.0 | 3.5 | 3.8 | 3.0 | 2.1 | 0.88 | 1 |
| oasdiff | oasdiff version 1.46.0 | 13.2 | 13.4 | 12.3 | 22.4 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 29.8 | 29.8 | 28.5 | 36.9 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.10.0 | 406.4 | 406.6 | 403.0 | 67.5 | 0.88 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1503.4 | 1505.7 | 1471.7 | 599.0 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 698.1 | 701.1 | 672.2 | 628.8 | 56.34 | 0 |


# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2026-12-31.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.8.0 | 3.4 | 3.5 | 3.0 | 2.2 | 0.86 | 1 |
| oasdiff | oasdiff version 1.46.0 | 13.0 | 12.9 | 12.0 | 20.7 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 28.9 | 29.3 | 28.3 | 36.8 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.8.0 | 387.5 | 387.4 | 384.1 | 67.7 | 0.86 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1466.0 | 1488.6 | 1439.7 | 610.0 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 700.8 | 702.1 | 684.3 | 628.0 | 56.34 | 0 |


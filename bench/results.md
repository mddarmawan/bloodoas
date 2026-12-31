# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2026-12-31.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.3.0 | 4.9 | 5.1 | 4.3 | 2.0 | 0.59 | 1 |
| oasdiff | oasdiff version 1.46.0 | 20.5 | 33.7 | 15.9 | 20.4 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 36.1 | 36.9 | 34.6 | 37.3 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.3.0 | 589.8 | 598.8 | 573.7 | 75.2 | 0.59 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1921.5 | 1934.3 | 1875.9 | 598.6 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 878.0 | 902.1 | 837.6 | 625.7 | 56.34 | 0 |


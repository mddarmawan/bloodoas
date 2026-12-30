# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2026-12-30.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.2.0 | 4.0 | 4.2 | 3.6 | 1.9 | 0.56 | 1 |
| oasdiff | oasdiff version 1.46.0 | 15.8 | 15.8 | 14.8 | 21.3 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 34.9 | 35.0 | 33.8 | 37.4 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.2.0 | 584.3 | 610.4 | 568.1 | 74.9 | 0.56 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1958.7 | 1960.6 | 1870.1 | 670.5 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 870.7 | 908.0 | 838.7 | 645.5 | 56.34 | 0 |


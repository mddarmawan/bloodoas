# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2026-12-31.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.7.0 | 4.5 | 4.7 | 3.7 | 2.2 | 0.86 | 1 |
| oasdiff | oasdiff version 1.46.0 | 17.8 | 18.3 | 15.8 | 20.8 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 35.5 | 35.6 | 33.7 | 37.0 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.7.0 | 476.9 | 478.7 | 470.5 | 68.0 | 0.86 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1844.7 | 1857.1 | 1816.9 | 598.7 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 1014.1 | 1051.7 | 969.7 | 628.4 | 56.34 | 0 |


# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2027-01-01.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.13.0 | 4.2 | 4.3 | 3.9 | 2.1 | 0.89 | 1 |
| oasdiff | oasdiff version 1.46.0 | 16.1 | 16.0 | 14.7 | 20.7 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 35.6 | 38.6 | 33.9 | 37.0 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.13.0 | 578.4 | 577.6 | 570.8 | 68.4 | 0.89 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1857.8 | 1863.2 | 1824.0 | 587.7 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 841.9 | 842.0 | 825.8 | 634.1 | 56.34 | 0 |


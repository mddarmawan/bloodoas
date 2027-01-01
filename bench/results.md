# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2027-01-01.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.20.0 | 3.8 | 3.8 | 3.0 | 2.3 | 0.98 | 1 |
| oasdiff | oasdiff version 1.46.0 | 13.1 | 13.2 | 11.8 | 21.0 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 29.3 | 29.5 | 28.4 | 36.7 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.20.0 | 166.2 | 166.7 | 164.5 | 67.1 | 0.98 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1495.2 | 1496.8 | 1477.0 | 627.2 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 686.5 | 701.2 | 661.4 | 639.0 | 56.34 | 0 |


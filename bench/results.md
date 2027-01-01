# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2027-01-01.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.15.0 | 3.2 | 3.3 | 3.0 | 2.3 | 1.02 | 1 |
| oasdiff | oasdiff version 1.46.0 | 12.8 | 12.9 | 12.0 | 20.5 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 28.0 | 28.3 | 27.1 | 36.1 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.15.0 | 354.6 | 355.3 | 351.1 | 77.0 | 1.02 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1464.9 | 1467.7 | 1440.3 | 621.0 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 679.7 | 699.1 | 662.2 | 649.9 | 56.34 | 0 |


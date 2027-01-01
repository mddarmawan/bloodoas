# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2027-01-01.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.19.0 | 4.9 | 4.8 | 3.7 | 2.5 | 1.24 | 1 |
| oasdiff | oasdiff version 1.46.0 | 14.1 | 14.6 | 12.7 | 21.5 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 29.8 | 30.6 | 28.2 | 36.3 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.19.0 | 565.7 | 565.7 | 560.5 | 79.1 | 1.24 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1515.1 | 1555.5 | 1497.6 | 599.8 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 771.7 | 785.7 | 697.4 | 653.7 | 56.34 | 0 |


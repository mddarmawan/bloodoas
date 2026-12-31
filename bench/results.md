# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2026-12-31.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.5.0 | 3.9 | 4.2 | 3.3 | 2.2 | 0.86 | 1 |
| oasdiff | oasdiff version 1.46.0 | 13.0 | 13.0 | 12.1 | 21.3 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 29.0 | 29.2 | 27.8 | 36.5 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.5.0 | 538.9 | 543.5 | 534.4 | 75.2 | 0.86 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1510.3 | 1531.8 | 1462.6 | 611.7 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 693.5 | 700.6 | 672.4 | 629.2 | 56.34 | 0 |


# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2026-12-31.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.6.0 | 4.6 | 4.9 | 4.0 | 2.1 | 0.86 | 1 |
| oasdiff | oasdiff version 1.46.0 | 14.4 | 14.7 | 13.6 | 22.6 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 32.4 | 32.5 | 30.4 | 37.0 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.6.0 | 619.7 | 618.5 | 611.0 | 75.2 | 0.86 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1539.2 | 1603.9 | 1484.6 | 599.5 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 675.5 | 676.5 | 662.2 | 629.0 | 56.34 | 0 |


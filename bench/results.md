# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2027-01-02.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.22.0 | 3.7 | 3.7 | 3.4 | 2.1 | 0.90 | 1 |
| oasdiff | oasdiff version 1.46.0 | 12.9 | 13.4 | 12.1 | 22.1 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 28.6 | 28.7 | 27.5 | 37.1 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.22.0 | 200.7 | 202.1 | 197.5 | 68.1 | 0.90 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1569.4 | 1560.6 | 1489.3 | 702.4 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 767.4 | 776.0 | 727.0 | 626.9 | 56.34 | 0 |


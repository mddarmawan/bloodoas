# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2027-01-01.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.14.0 | 4.0 | 4.1 | 3.4 | 2.2 | 0.99 | 1 |
| oasdiff | oasdiff version 1.46.0 | 13.0 | 13.1 | 12.3 | 21.0 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 29.6 | 29.7 | 28.3 | 37.2 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.14.0 | 624.7 | 624.5 | 621.4 | 68.4 | 0.99 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1504.2 | 1504.9 | 1477.9 | 598.2 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 690.1 | 689.7 | 675.1 | 626.5 | 56.34 | 0 |


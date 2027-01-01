# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2027-01-01.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.21.0 | 5.4 | 5.1 | 4.1 | 2.3 | 1.05 | 1 |
| oasdiff | oasdiff version 1.46.0 | 16.4 | 16.4 | 14.8 | 20.8 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 36.8 | 36.5 | 33.1 | 36.5 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.21.0 | 238.1 | 238.8 | 232.4 | 68.2 | 1.05 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1950.6 | 2041.9 | 1880.0 | 713.1 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 1058.7 | 1069.1 | 1008.8 | 635.9 | 56.34 | 0 |


# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2027-01-01.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.17.0 | 4.2 | 4.9 | 3.5 | 2.3 | 1.10 | 1 |
| oasdiff | oasdiff version 1.46.0 | 13.9 | 14.0 | 12.6 | 21.7 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 29.7 | 29.8 | 29.2 | 36.1 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.17.0 | 423.3 | 425.3 | 418.0 | 78.9 | 1.10 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1525.0 | 1523.8 | 1500.4 | 671.0 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 714.3 | 713.9 | 693.4 | 628.8 | 56.34 | 0 |


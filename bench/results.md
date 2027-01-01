# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2027-01-01.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.16.0 | 4.9 | 4.9 | 3.6 | 2.3 | 1.06 | 1 |
| oasdiff | oasdiff version 1.46.0 | 13.2 | 13.2 | 12.5 | 21.0 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 29.0 | 29.0 | 27.9 | 37.0 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.16.0 | 404.3 | 430.3 | 397.5 | 78.5 | 1.06 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1516.7 | 1522.0 | 1483.1 | 714.4 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 718.7 | 727.9 | 692.3 | 628.2 | 56.34 | 0 |


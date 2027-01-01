# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2027-01-01.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.18.0 | 3.8 | 4.0 | 3.3 | 2.4 | 1.11 | 1 |
| oasdiff | oasdiff version 1.46.0 | 13.4 | 13.1 | 12.0 | 21.1 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 29.2 | 29.2 | 27.9 | 36.8 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.18.0 | 416.8 | 417.2 | 413.5 | 79.0 | 1.11 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1511.8 | 1507.0 | 1453.3 | 621.1 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 693.8 | 693.9 | 681.1 | 628.9 | 56.34 | 0 |


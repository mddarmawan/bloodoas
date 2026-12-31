# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2026-12-31.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.12.0 | 6.0 | 5.9 | 4.2 | 2.2 | 0.88 | 1 |
| oasdiff | oasdiff version 1.46.0 | 18.5 | 19.0 | 14.3 | 21.6 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 38.1 | 37.9 | 35.5 | 36.7 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.12.0 | 628.7 | 670.4 | 551.3 | 68.4 | 0.88 | 1 |
| oasdiff | oasdiff version 1.46.0 | 2220.1 | 2230.2 | 1993.2 | 670.5 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 1056.2 | 1052.0 | 985.6 | 628.0 | 56.34 | 0 |


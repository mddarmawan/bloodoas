# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2027-01-01.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.13.1 | 6.3 | 6.2 | 4.2 | 2.1 | 0.89 | 1 |
| oasdiff | oasdiff version 1.46.0 | 21.0 | 21.1 | 18.1 | 20.9 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 42.9 | 43.4 | 38.0 | 36.9 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.13.1 | 638.7 | 642.2 | 581.0 | 68.5 | 0.89 | 1 |
| oasdiff | oasdiff version 1.46.0 | 2365.3 | 2338.1 | 1888.3 | 599.2 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 1089.2 | 1086.0 | 1021.1 | 629.8 | 56.34 | 0 |


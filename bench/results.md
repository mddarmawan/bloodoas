# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2027-01-01.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.19.0 | 4.2 | 4.2 | 3.2 | 2.5 | 1.17 | 1 |
| oasdiff | oasdiff version 1.46.0 | 13.2 | 13.2 | 12.3 | 21.1 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 29.1 | 29.2 | 28.2 | 37.0 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.19.0 | 507.8 | 514.2 | 503.1 | 78.8 | 1.17 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1509.6 | 1505.5 | 1477.6 | 590.9 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 697.6 | 696.1 | 672.5 | 629.2 | 56.34 | 0 |


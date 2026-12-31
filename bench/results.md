# bloodoas benchmark

Measured with `bench/run.sh` on Darwin arm64, 2026-12-31.
Wall time is the median of 15 runs after 3 warmups; peak RSS is one run measured by `/usr/bin/time`.
Commands: `bloodoas check base rev`, `oasdiff breaking base rev`, `openapi-changes report base rev`.

### Petstore fixture (1038 bytes, 4 operations)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.12.1 | 3.5 | 3.8 | 3.0 | 2.2 | 0.88 | 1 |
| oasdiff | oasdiff version 1.46.0 | 13.4 | 13.5 | 12.4 | 20.9 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 29.6 | 29.6 | 28.3 | 37.0 | 56.34 | 0 |


### Stripe OpenAPI 3 (8317513 bytes, 431 paths, one operation removed)

| Tool | Version | Median ms | Mean ms | Min ms | Peak RSS MB | Binary MB | Exit |
|---|---|---:|---:|---:|---:|---:|---:|
| bloodoas | bloodoas 0.12.1 | 444.6 | 444.7 | 441.7 | 68.5 | 0.88 | 1 |
| oasdiff | oasdiff version 1.46.0 | 1515.1 | 1514.8 | 1493.1 | 590.3 | 37.88 | 0 |
| openapi-changes | 0.6.0 | 692.7 | 691.7 | 672.1 | 628.2 | 56.34 | 0 |


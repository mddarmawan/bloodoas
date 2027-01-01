# Changelog

## 0.19.0

- Initial release.
- Adds Problems panel diagnostics for OpenAPI 3.x YAML and JSON files, comparing the saved file
  against the same path at a git base ref through the native `bloodoas` CLI.
- Adds the commands **BloodOAS: Check Current File**, **BloodOAS: Fix Against Base Ref** and
  **BloodOAS: Clear Diagnostics**, plus the `bloodoas.path`, `bloodoas.failOn` and
  `bloodoas.baseRef` settings.

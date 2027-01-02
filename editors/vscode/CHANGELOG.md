# Changelog

## 0.22.0

- Align extension version and compatibility notes with BloodOAS 0.22.0.
- Follow toolchain upgrade to Blood 0.0.30; no extension behavior changes.

## 0.21.0

- Align extension version and compatibility notes with BloodOAS 0.21.0.
- Add reproducible VSIX packaging script and publishing runbook.

## 0.20.0

- Track BloodOAS 0.20.0 performance and rule updates; no extension behavior changes.

## 0.19.0

- Initial release.
- Adds Problems panel diagnostics for OpenAPI 3.x YAML and JSON files, comparing the saved file
  against the same path at a git base ref through the native `bloodoas` CLI.
- Adds the commands **BloodOAS: Check Current File**, **BloodOAS: Fix Against Base Ref** and
  **BloodOAS: Clear Diagnostics**, plus the `bloodoas.path`, `bloodoas.failOn` and
  `bloodoas.baseRef` settings.

"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { execFileSync } = require("node:child_process");
const { checkDocument, runFixCommand, resolveGitContext } = require("../lib/runner");
const { buildDiagnosticData } = require("../lib/core");

const BLOODOAS_BIN = process.env.BLOODOAS_BIN;
const skip =
  !BLOODOAS_BIN || !fs.existsSync(BLOODOAS_BIN)
    ? "set BLOODOAS_BIN to the native bloodoas executable to run integration tests"
    : false;

const BASE_SPEC = `openapi: 3.1.0
info:
  title: Demo API
  version: 1.0.0
paths:
  /users:
    get:
      responses:
        "200":
          description: ok
          content:
            application/json:
              schema:
                type: object
                properties:
                  id:
                    type: string
                  name:
                    type: string
`;

const REVISION_SPEC = `openapi: 3.1.0
info:
  title: Demo API
  version: 1.0.0
paths:
  /users:
    get:
      responses:
        "200":
          description: ok
          content:
            application/json:
              schema:
                type: object
                properties:
                  id:
                    type: integer
`;

function git(cwd, args) {
  return execFileSync("git", args, {
    cwd,
    encoding: "utf8",
    stdio: ["ignore", "pipe", "pipe"],
  });
}

test("real CLI checks and fixes a spec in a temporary git repository", { skip }, async () => {
  const repo = fs.mkdtempSync(path.join(os.tmpdir(), "bloodoas-vscode-"));
  try {
    git(repo, ["init", "-q"]);
    fs.mkdirSync(path.join(repo, "api"));
    const specPath = path.join(repo, "api", "openapi.yaml");
    fs.writeFileSync(specPath, BASE_SPEC);
    git(repo, ["add", "api/openapi.yaml"]);
    git(repo, [
      "-c",
      "user.name=BloodOAS Test",
      "-c",
      "user.email=test@example.com",
      "commit",
      "-q",
      "-m",
      "initial spec",
    ]);

    fs.writeFileSync(specPath, REVISION_SPEC);
    const revisionText = fs.readFileSync(specPath, "utf8");

    const result = await checkDocument({
      cliPath: BLOODOAS_BIN,
      filePath: specPath,
      workspaceDir: repo,
      documentText: revisionText,
      baseRef: "HEAD",
      failOn: "error",
    });
    assert.equal(result.status, "ok");
    assert.equal(result.exitCode, 1);
    assert.equal(result.relativePath, "api/openapi.yaml");
    assert.ok(result.report.findings.length >= 2);
    const rules = new Set(result.report.findings.map((finding) => finding.rule));
    assert.ok(rules.has("property-type-changed"));
    assert.ok(rules.has("response-property-removed"));
    assert.equal(result.report.summary.errors, result.report.findings.length);

    const diagnostics = buildDiagnosticData(result.report, revisionText);
    assert.equal(diagnostics.length, result.report.findings.length);
    assert.ok(diagnostics.some((item) => item.range.start.line > 0));
    assert.ok(
      diagnostics.some((item) => item.message.startsWith("property-type-changed: ")),
      "diagnostic messages carry the rule id and message"
    );

    const neverResult = await checkDocument({
      cliPath: BLOODOAS_BIN,
      filePath: specPath,
      workspaceDir: repo,
      documentText: revisionText,
      baseRef: "HEAD",
      failOn: "never",
    });
    assert.equal(neverResult.status, "ok");
    assert.equal(neverResult.exitCode, 0);
    assert.ok(neverResult.report.findings.length >= 2);

    const untrackedPath = path.join(repo, "api", "new.yaml");
    fs.writeFileSync(untrackedPath, BASE_SPEC);
    const untracked = await checkDocument({
      cliPath: BLOODOAS_BIN,
      filePath: untrackedPath,
      workspaceDir: repo,
      documentText: BASE_SPEC,
      baseRef: "HEAD",
      failOn: "error",
    });
    assert.equal(untracked.status, "not-in-base");

    const context = await resolveGitContext({
      filePath: specPath,
      workspaceDir: repo,
    });
    assert.equal(context.ok, true);

    const dryRun = await runFixCommand({
      cliPath: BLOODOAS_BIN,
      gitRoot: context.gitRoot,
      baseRef: "HEAD",
      relativePath: context.relativePath,
      dryRun: true,
    });
    assert.equal(dryRun.status, "ok");
    assert.match(dryRun.stdout, /would fix:/);

    const applied = await runFixCommand({
      cliPath: BLOODOAS_BIN,
      gitRoot: context.gitRoot,
      baseRef: "HEAD",
      relativePath: context.relativePath,
      outPath: specPath,
      dryRun: false,
    });
    assert.equal(applied.status, "ok");
    assert.match(applied.stdout, /wrote .*openapi\.yaml \(2 fix\(es\) applied\)/);

    const fixedText = fs.readFileSync(specPath, "utf8");
    const fixed = await checkDocument({
      cliPath: BLOODOAS_BIN,
      filePath: specPath,
      workspaceDir: repo,
      documentText: fixedText,
      baseRef: "HEAD",
      failOn: "error",
    });
    assert.equal(fixed.status, "ok");
    assert.equal(fixed.exitCode, 0);
    assert.equal(fixed.report.summary.total, 0);
  } finally {
    fs.rmSync(repo, { recursive: true, force: true });
  }
});

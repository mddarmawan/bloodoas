"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const {
  resolveGitContext,
  verifyBaseVersion,
  runCheck,
  checkDocument,
  runFixCommand,
} = require("../lib/runner");

const OPENAPI_TEXT = "openapi: 3.1.0\ninfo:\n  title: Demo\n  version: 1.0.0\npaths: {}\n";

function makeExec(routes) {
  const calls = [];
  async function execFile(file, args, options) {
    calls.push({ file, args: [...args], options });
    for (const route of routes) {
      if (route.match(file, args, options)) {
        return typeof route.result === "function"
          ? route.result(file, args, options)
          : route.result;
      }
    }
    return { code: 1, stdout: "", stderr: `unexpected command: ${file} ${args.join(" ")}` };
  }
  execFile.calls = calls;
  return execFile;
}

function route(match, result) {
  return { match, result };
}

function sampleReport(findings) {
  return JSON.stringify({
    ok: true,
    fail_on: "never",
    summary: {
      total: findings.length,
      errors: findings.length,
      warnings: 0,
      accepted: 0,
      expired_blessings: 0,
    },
    findings,
    accepted: [],
  });
}

const FINDING = {
  rule: "property-type-changed",
  severity: "error",
  path: "/users",
  method: "get",
  response: "200",
  field: "id",
  pointer: "/components/schemas/User/properties/id",
  subject: "GET /users response 200 property 'id' type changed (string -> integer)",
  message: "Property 'id' changed type.",
};

function gitSuccessRoutes(cliResult) {
  return [
    route(
      (file, args) => file === "git" && args.join(" ") === "rev-parse --show-toplevel",
      { code: 0, stdout: "/repo\n", stderr: "" }
    ),
    route(
      (file, args) => file === "git" && args[0] === "rev-parse" && args[1] === "--verify",
      { code: 0, stdout: "abc123\n", stderr: "" }
    ),
    route(
      (file, args) => file === "git" && args[0] === "cat-file",
      { code: 0, stdout: "", stderr: "" }
    ),
    route(
      (file) => file !== "git",
      typeof cliResult === "function" ? cliResult : () => cliResult
    ),
  ];
}

test("checkDocument runs git and bloodoas from the repository root and parses findings", async () => {
  const execFile = makeExec(
    gitSuccessRoutes({
      code: 1,
      stdout: sampleReport([FINDING]),
      stderr: "",
    })
  );
  const result = await checkDocument({
    cliPath: "/usr/local/bin/bloodoas",
    filePath: "/repo/api/openapi.yaml",
    workspaceDir: "/repo",
    documentText: OPENAPI_TEXT,
    baseRef: "HEAD",
    failOn: "error",
    execFile,
  });
  assert.equal(result.status, "ok");
  assert.equal(result.exitCode, 1);
  assert.equal(result.relativePath, "api/openapi.yaml");
  assert.equal(result.gitRoot, "/repo");
  assert.equal(result.report.findings.length, 1);
  assert.equal(result.report.findings[0].rule, "property-type-changed");
  assert.deepEqual(result.args, [
    "check",
    "HEAD:api/openapi.yaml",
    "api/openapi.yaml",
    "--format",
    "json",
    "--fail-on",
    "error",
  ]);

  const cliCall = execFile.calls.find((call) => call.file === "/usr/local/bin/bloodoas");
  assert.ok(cliCall);
  assert.equal(cliCall.options.cwd, "/repo");
  assert.deepEqual(cliCall.args, result.args);
  assert.equal(typeof cliCall.options.maxBuffer, "number");

  const topCall = execFile.calls.find((call) => call.args.includes("--show-toplevel"));
  assert.equal(topCall.options.cwd, "/repo");
  const catCall = execFile.calls.find((call) => call.args[0] === "cat-file");
  assert.deepEqual(catCall.args, ["cat-file", "-e", "HEAD:api/openapi.yaml"]);
});

test("checkDocument passes fail-on never and parses a clean exit code", async () => {
  const execFile = makeExec(
    gitSuccessRoutes({ code: 0, stdout: sampleReport([]), stderr: "" })
  );
  const result = await checkDocument({
    cliPath: "/usr/local/bin/bloodoas",
    filePath: "/repo/openapi.yaml",
    workspaceDir: "/repo",
    documentText: OPENAPI_TEXT,
    baseRef: "origin/main",
    failOn: "never",
    execFile,
  });
  assert.equal(result.status, "ok");
  assert.equal(result.exitCode, 0);
  assert.equal(result.report.findings.length, 0);
  assert.deepEqual(result.args.slice(1, 3), ["origin/main:openapi.yaml", "openapi.yaml"]);
  assert.equal(result.args[result.args.indexOf("--fail-on") + 1], "never");
});

test("new or untracked files are skipped when the base ref has no copy", async () => {
  const execFile = makeExec([
    route(
      (file, args) => file === "git" && args.join(" ") === "rev-parse --show-toplevel",
      { code: 0, stdout: "/repo\n", stderr: "" }
    ),
    route(
      (file, args) => file === "git" && args[0] === "rev-parse" && args[1] === "--verify",
      { code: 0, stdout: "abc123\n", stderr: "" }
    ),
    route(
      (file, args) => file === "git" && args[0] === "cat-file",
      { code: 128, stdout: "", stderr: "fatal: path 'new.yaml' does not exist in 'HEAD'" }
    ),
    route(
      (file) => file === "/usr/local/bin/bloodoas",
      () => {
        throw new Error("bloodoas should not be called for a file missing from the base ref");
      }
    ),
  ]);
  const result = await checkDocument({
    cliPath: "/usr/local/bin/bloodoas",
    filePath: "/repo/new.yaml",
    workspaceDir: "/repo",
    documentText: OPENAPI_TEXT,
    execFile,
  });
  assert.equal(result.status, "not-in-base");
  assert.equal(result.relativePath, "new.yaml");
  assert.equal(
    execFile.calls.some((call) => call.file === "/usr/local/bin/bloodoas"),
    false
  );
});

test("missing base ref is reported before reading the file from git", async () => {
  const execFile = makeExec([
    route(
      (file, args) => file === "git" && args.join(" ") === "rev-parse --show-toplevel",
      { code: 0, stdout: "/repo\n", stderr: "" }
    ),
    route(
      (file, args) => file === "git" && args[0] === "rev-parse" && args[1] === "--verify",
      { code: 1, stdout: "", stderr: "" }
    ),
    route(
      (file) => file === "/usr/local/bin/bloodoas",
      () => {
        throw new Error("bloodoas should not run when the base ref is missing");
      }
    ),
  ]);
  const result = await checkDocument({
    cliPath: "/usr/local/bin/bloodoas",
    filePath: "/repo/openapi.yaml",
    workspaceDir: "/repo",
    documentText: OPENAPI_TEXT,
    baseRef: "origin/missing",
    execFile,
  });
  assert.equal(result.status, "missing-base-ref");
  assert.equal(result.gitRoot, "/repo");
  assert.equal(execFile.calls.some((call) => call.args[0] === "cat-file"), false);
});

test("files in non-git folders and outside the repository are skipped", async () => {
  const noRepo = makeExec([
    route(
      (file, args) => file === "git" && args.join(" ") === "rev-parse --show-toplevel",
      { code: 128, stdout: "", stderr: "fatal: not a git repository" }
    ),
  ]);
  const repoResult = await checkDocument({
    filePath: "/tmp/openapi.yaml",
    workspaceDir: "/tmp",
    documentText: OPENAPI_TEXT,
    execFile: noRepo,
  });
  assert.equal(repoResult.status, "not-a-git-repo");

  const outside = makeExec([
    route(
      (file, args) => file === "git" && args.join(" ") === "rev-parse --show-toplevel",
      { code: 0, stdout: "/repo\n", stderr: "" }
    ),
  ]);
  const outsideResult = await resolveGitContext({
    filePath: "/other/openapi.yaml",
    workspaceDir: "/repo",
    execFile: outside,
  });
  assert.equal(outsideResult.ok, false);
  assert.equal(outsideResult.status, "outside-repo");
  assert.equal(outsideResult.gitRoot, "/repo");
});

test("non-OpenAPI documents and invalid failOn skip before calling git or the CLI", async () => {
  const execFile = makeExec([]);
  const notOpenApi = await checkDocument({
    filePath: "/repo/notes.yaml",
    workspaceDir: "/repo",
    documentText: "name: notes\n",
    execFile,
  });
  assert.equal(notOpenApi.status, "not-openapi");
  assert.equal(execFile.calls.length, 0);

  const badFailOn = await checkDocument({
    filePath: "/repo/openapi.yaml",
    workspaceDir: "/repo",
    documentText: OPENAPI_TEXT,
    failOn: "sometimes",
    execFile,
  });
  assert.equal(badFailOn.status, "invalid-arguments");
  assert.equal(execFile.calls.length, 0);
});

test("missing CLI is reported as missing-cli with the configured path", async () => {
  const enoent = Object.assign(new Error("spawn bloodoas ENOENT"), { code: "ENOENT" });
  const execFile = makeExec(
    gitSuccessRoutes({ code: null, stdout: "", stderr: "", error: enoent })
  );
  const result = await checkDocument({
    cliPath: "bloodoas",
    filePath: "/repo/openapi.yaml",
    workspaceDir: "/repo",
    documentText: OPENAPI_TEXT,
    execFile,
  });
  assert.equal(result.status, "missing-cli");
  assert.equal(result.cliPath, "bloodoas");
});

test("CLI usage errors and unparsable stdout are surfaced", async () => {
  const usageExec = makeExec(
    gitSuccessRoutes({ code: 2, stdout: "", stderr: "bloodoas: unknown option: --wat\n" })
  );
  const usage = await checkDocument({
    filePath: "/repo/openapi.yaml",
    workspaceDir: "/repo",
    documentText: OPENAPI_TEXT,
    execFile: usageExec,
  });
  assert.equal(usage.status, "cli-error");
  assert.equal(usage.exitCode, 2);
  assert.equal(usage.message, "bloodoas: unknown option: --wat");

  const parseExec = makeExec(
    gitSuccessRoutes({ code: 0, stdout: "not json at all", stderr: "" })
  );
  const parseFailure = await checkDocument({
    filePath: "/repo/openapi.yaml",
    workspaceDir: "/repo",
    documentText: OPENAPI_TEXT,
    execFile: parseExec,
  });
  assert.equal(parseFailure.status, "parse-error");
  assert.match(parseFailure.error, /invalid JSON/);
});

test("spawn errors other than ENOENT are surfaced as spawn-error", async () => {
  const eacces = Object.assign(new Error("spawn bloodoas EACCES"), { code: "EACCES" });
  const execFile = makeExec(
    gitSuccessRoutes({ code: null, stdout: "", stderr: "", error: eacces })
  );
  const result = await runCheck({
    cliPath: "bloodoas",
    gitRoot: "/repo",
    baseRef: "HEAD",
    relativePath: "openapi.yaml",
    failOn: "error",
    execFile,
  });
  assert.equal(result.status, "spawn-error");
  assert.equal(result.error.code, "EACCES");
});

test("runCheck rejects invalid arguments without spawning", async () => {
  const execFile = makeExec([]);
  const result = await runCheck({
    cliPath: "bloodoas",
    gitRoot: "/repo",
    baseRef: "HEAD",
    relativePath: "openapi.yaml",
    failOn: "bad",
    execFile,
  });
  assert.equal(result.status, "invalid-arguments");
  assert.equal(execFile.calls.length, 0);
});

test("verifyBaseVersion validates the ref and base file", async () => {
  const badRef = await verifyBaseVersion({
    gitRoot: "/repo",
    baseRef: "--help",
    relativePath: "openapi.yaml",
    execFile: makeExec([]),
  });
  assert.equal(badRef.ok, false);
  assert.equal(badRef.status, "invalid-base-ref");

  const ok = await verifyBaseVersion({
    gitRoot: "/repo",
    baseRef: "HEAD",
    relativePath: "api/openapi.yaml",
    execFile: makeExec([
      route(
        (file, args) => file === "git" && args[0] === "rev-parse" && args[1] === "--verify",
        { code: 0, stdout: "abc123\n", stderr: "" }
      ),
      route(
        (file, args) => file === "git" && args[0] === "cat-file",
        { code: 0, stdout: "", stderr: "" }
      ),
    ]),
  });
  assert.equal(ok.ok, true);
});

test("runFixCommand builds dry-run and write invocations", async () => {
  const dryExec = makeExec([
    route(
      (file) => file === "bloodoas",
      {
        code: 0,
        stdout:
          "would fix: property-type-changed  GET /users response 200 property 'id' type changed (restore type)\n" +
          "1 fix(es) available; run without --dry-run and pass -o OUT to write the fixed spec.\n",
        stderr: "",
      }
    ),
  ]);
  const dry = await runFixCommand({
    cliPath: "bloodoas",
    gitRoot: "/repo",
    baseRef: "HEAD",
    relativePath: "api/openapi.yaml",
    dryRun: true,
    execFile: dryExec,
  });
  assert.equal(dry.status, "ok");
  assert.deepEqual(dry.args, ["fix", "HEAD:api/openapi.yaml", "api/openapi.yaml", "--dry-run"]);
  assert.equal(dryExec.calls[0].options.cwd, "/repo");
  assert.match(dry.stdout, /would fix:/);

  const applyExec = makeExec([
    route(
      (file) => file === "bloodoas",
      { code: 0, stdout: "wrote /repo/api/openapi.yaml (1 fix(es) applied)\n", stderr: "" }
    ),
  ]);
  const applied = await runFixCommand({
    cliPath: "bloodoas",
    gitRoot: "/repo",
    baseRef: "origin/main",
    relativePath: "api/openapi.yaml",
    outPath: "/repo/api/openapi.yaml",
    dryRun: false,
    execFile: applyExec,
  });
  assert.equal(applied.status, "ok");
  assert.deepEqual(applied.args, [
    "fix",
    "origin/main:api/openapi.yaml",
    "api/openapi.yaml",
    "-o",
    "/repo/api/openapi.yaml",
  ]);

  const missingOut = await runFixCommand({
    cliPath: "bloodoas",
    gitRoot: "/repo",
    baseRef: "HEAD",
    relativePath: "api/openapi.yaml",
    dryRun: false,
    execFile: makeExec([]),
  });
  assert.equal(missingOut.status, "invalid-arguments");
});

test("runFixCommand reports missing CLI and CLI errors", async () => {
  const enoent = Object.assign(new Error("spawn bloodoas ENOENT"), { code: "ENOENT" });
  const missingExec = makeExec([
    route(
      (file) => file === "bloodoas",
      { code: null, stdout: "", stderr: "", error: enoent }
    ),
  ]);
  const missing = await runFixCommand({
    cliPath: "bloodoas",
    gitRoot: "/repo",
    baseRef: "HEAD",
    relativePath: "openapi.yaml",
    dryRun: true,
    execFile: missingExec,
  });
  assert.equal(missing.status, "missing-cli");

  const errorExec = makeExec([
    route(
      (file) => file === "bloodoas",
      { code: 2, stdout: "", stderr: "bloodoas: git show HEAD:openapi.yaml failed\n" }
    ),
  ]);
  const failed = await runFixCommand({
    cliPath: "bloodoas",
    gitRoot: "/repo",
    baseRef: "HEAD",
    relativePath: "openapi.yaml",
    dryRun: true,
    execFile: errorExec,
  });
  assert.equal(failed.status, "cli-error");
  assert.equal(failed.exitCode, 2);
  assert.match(failed.message, /git show/);
});

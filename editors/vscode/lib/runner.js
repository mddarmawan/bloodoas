"use strict";

// CLI and git orchestration for BloodOAS. Uses only Node built-ins and never imports "vscode",
// so the full check flow can be exercised from `node --test` (or a small script) directly.

const fs = require("node:fs");
const path = require("node:path");
const { execFile: nodeExecFile } = require("node:child_process");
const {
  buildCheckArgs,
  buildFixArgs,
  parseJsonReport,
  looksLikeOpenApi,
  validateBaseRef,
  toPosixPath,
  parseFailOn,
} = require("./core");

const MAX_BUFFER = 16 * 1024 * 1024;

function defaultExecFile(file, args, options) {
  return new Promise((resolve) => {
    nodeExecFile(file, args, options, (error, stdout, stderr) => {
      const out = stdout == null ? "" : String(stdout);
      const err = stderr == null ? "" : String(stderr);
      if (!error) {
        resolve({ code: 0, stdout: out, stderr: err });
        return;
      }
      if (typeof error.code === "number") {
        resolve({ code: error.code, stdout: out, stderr: err });
        return;
      }
      resolve({ code: null, stdout: out, stderr: err, error });
    });
  });
}

function invoke(file, args, { cwd, execFile, env } = {}) {
  const runner = execFile || defaultExecFile;
  return runner(file, args, {
    cwd,
    env: env ? { ...process.env, ...env } : process.env,
    encoding: "utf8",
    maxBuffer: MAX_BUFFER,
    windowsHide: true,
  });
}

function firstLine(text) {
  if (typeof text !== "string") return "";
  const line = text.split(/\r?\n/).find((part) => part.trim() !== "");
  return line ? line.trim() : "";
}

async function resolveGitContext({ filePath, workspaceDir, execFile } = {}) {
  if (typeof filePath !== "string" || filePath === "" || typeof workspaceDir !== "string" || workspaceDir === "") {
    return { ok: false, status: "invalid-path" };
  }
  const result = await invoke("git", ["rev-parse", "--show-toplevel"], {
    cwd: workspaceDir,
    execFile,
  });
  if (result.error) {
    const status = result.error.code === "ENOENT" ? "git-missing" : "git-error";
    return { ok: false, status, detail: result.error.message || String(result.error) };
  }
  if (result.code !== 0) {
    return { ok: false, status: "not-a-git-repo", detail: firstLine(result.stderr) };
  }
  let gitRoot = path.resolve(result.stdout.trim());
  try {
    gitRoot = fs.realpathSync(gitRoot);
  } catch (err) {
    // Keep the path git reported when it cannot be canonicalized.
  }
  let absoluteFile = path.resolve(filePath);
  try {
    absoluteFile = fs.realpathSync(absoluteFile);
  } catch (err) {
    // Missing or unreadable files still compare lexically.
  }
  const relative = path.relative(gitRoot, absoluteFile);
  if (
    relative === "" ||
    relative === "." ||
    relative === ".." ||
    relative.startsWith(".." + path.sep) ||
    path.isAbsolute(relative)
  ) {
    return { ok: false, status: "outside-repo", gitRoot };
  }
  return { ok: true, gitRoot, relativePath: toPosixPath(relative) };
}

async function verifyBaseVersion({ gitRoot, baseRef = "HEAD", relativePath, execFile } = {}) {
  const refError = validateBaseRef(baseRef);
  if (refError) {
    return { ok: false, status: "invalid-base-ref", detail: refError };
  }
  const rev = await invoke("git", ["rev-parse", "--verify", "--quiet", `${baseRef}^{commit}`], {
    cwd: gitRoot,
    execFile,
  });
  if (rev.error) {
    const status = rev.error.code === "ENOENT" ? "git-missing" : "git-error";
    return { ok: false, status, detail: rev.error.message || String(rev.error) };
  }
  if (rev.code !== 0 || rev.stdout.trim() === "") {
    return { ok: false, status: "missing-base-ref", detail: firstLine(rev.stderr) };
  }
  const exists = await invoke("git", ["cat-file", "-e", `${baseRef}:${relativePath}`], {
    cwd: gitRoot,
    execFile,
  });
  if (exists.error) {
    const status = exists.error.code === "ENOENT" ? "git-missing" : "git-error";
    return { ok: false, status, detail: exists.error.message || String(exists.error) };
  }
  if (exists.code !== 0) {
    return { ok: false, status: "not-in-base" };
  }
  return { ok: true };
}

async function runCheck({ cliPath = "bloodoas", gitRoot, baseRef = "HEAD", relativePath, failOn = "error", execFile } = {}) {
  let args;
  try {
    args = buildCheckArgs({ baseRef, relativePath, failOn });
  } catch (err) {
    return { status: "invalid-arguments", error: err.message, args: [] };
  }
  const result = await invoke(cliPath, args, { cwd: gitRoot, execFile });
  if (result.error) {
    if (result.error.code === "ENOENT") {
      return { status: "missing-cli", cliPath, args };
    }
    return { status: "spawn-error", cliPath, args, error: result.error };
  }
  if (result.code === 0 || result.code === 1) {
    try {
      const report = parseJsonReport(result.stdout);
      return {
        status: "ok",
        report,
        exitCode: result.code,
        args,
        stderr: result.stderr,
      };
    } catch (err) {
      return {
        status: "parse-error",
        error: err.message,
        exitCode: result.code,
        args,
        stdout: result.stdout,
        stderr: result.stderr,
      };
    }
  }
  return {
    status: "cli-error",
    exitCode: result.code,
    args,
    stdout: result.stdout.trim(),
    stderr: result.stderr.trim(),
    message: firstLine(result.stderr) || `bloodoas exited with code ${result.code}`,
  };
}

// End-to-end check for one file: git context -> base version exists -> CLI -> parsed report.
// `documentText` is optional; when given, non-OpenAPI documents are skipped before any git call.
async function checkDocument({
  cliPath = "bloodoas",
  filePath,
  workspaceDir,
  documentText,
  baseRef = "HEAD",
  failOn = "error",
  execFile,
} = {}) {
  if (typeof documentText === "string" && !looksLikeOpenApi(documentText)) {
    return { status: "not-openapi" };
  }
  const level = parseFailOn(failOn);
  if (!level) {
    return { status: "invalid-arguments", error: `unknown failOn value '${failOn}'` };
  }
  const context = await resolveGitContext({ filePath, workspaceDir, execFile });
  if (!context.ok) {
    return { status: context.status, detail: context.detail };
  }
  const base = await verifyBaseVersion({
    gitRoot: context.gitRoot,
    baseRef,
    relativePath: context.relativePath,
    execFile,
  });
  if (!base.ok) {
    return {
      status: base.status,
      detail: base.detail,
      gitRoot: context.gitRoot,
      relativePath: context.relativePath,
      baseRef,
    };
  }
  const check = await runCheck({
    cliPath,
    gitRoot: context.gitRoot,
    baseRef,
    relativePath: context.relativePath,
    failOn: level,
    execFile,
  });
  return {
    ...check,
    gitRoot: context.gitRoot,
    relativePath: context.relativePath,
    baseRef,
  };
}

async function runFixCommand({
  cliPath = "bloodoas",
  gitRoot,
  baseRef = "HEAD",
  relativePath,
  outPath,
  dryRun = false,
  execFile,
} = {}) {
  let args;
  try {
    args = buildFixArgs({ baseRef, relativePath, outPath, dryRun });
  } catch (err) {
    return { status: "invalid-arguments", error: err.message, args: [] };
  }
  const result = await invoke(cliPath, args, { cwd: gitRoot, execFile });
  if (result.error) {
    if (result.error.code === "ENOENT") {
      return { status: "missing-cli", cliPath, args };
    }
    return { status: "spawn-error", cliPath, args, error: result.error };
  }
  if (result.code === 0) {
    return {
      status: "ok",
      exitCode: 0,
      args,
      stdout: result.stdout,
      stderr: result.stderr,
    };
  }
  return {
    status: "cli-error",
    exitCode: result.code,
    args,
    stdout: result.stdout.trim(),
    stderr: result.stderr.trim(),
    message: firstLine(result.stderr) || `bloodoas exited with code ${result.code}`,
  };
}

module.exports = {
  defaultExecFile,
  resolveGitContext,
  verifyBaseVersion,
  runCheck,
  checkDocument,
  runFixCommand,
};

import assert from "node:assert/strict";
import { execFileSync, spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { check, checkJson, fix, rules, version, fromBytes } from "../lib/index.js";

const here = dirname(fileURLToPath(import.meta.url));

const base = [
  "openapi: 3.0.3",
  "info:",
  "  title: Demo",
  "  version: 1.0.0",
  "paths:",
  "  /pets:",
  "    get:",
  "      responses:",
  "        '200':",
  "          description: ok",
  "        '404':",
  "          description: not found",
  "    post:",
  "      responses:",
  "        '201':",
  "          description: created",
].join("\n");

const revision = [
  "openapi: 3.0.3",
  "info:",
  "  title: Demo",
  "  version: 1.1.0",
  "paths:",
  "  /pets:",
  "    get:",
  "      responses:",
  "        '200':",
  "          description: ok",
].join("\n");

// JS API
const report = check(base, revision);
assert.equal(report.ok, false);
assert.equal(report.findings.length, 2);
assert.deepEqual(report.findings.map((f) => f.rule), ["operation-removed", "response-removed"]);
assert.match(checkJson(base, revision), /"rule":"operation-removed"/);

const fixed = fix(base, revision);
assert.equal(fixed.length > 0, true);
assert.equal(check(base, fixed).ok, true);

const allRules = rules();
assert.equal(allRules.length, 72);
assert.equal(allRules.some((r) => r.id === "nullable-changed"), true);
assert.equal(allRules.some((r) => r.id === "request-body-removed"), true);

const invalid = JSON.parse(checkJson("a: [", base));
assert.equal(invalid.ok, false);
assert.match(invalid.error, /base spec/);
assert.match(version, /^0\.\d+\.\d+$/);

// CLI
const dir = mkdtempSync(join(tmpdir(), "bloodoas-npm-"));
const baseFile = join(dir, "base.yaml");
const revFile = join(dir, "revision.yaml");
const fixedFile = join(dir, "fixed.yaml");
writeFileSync(baseFile, base);
writeFileSync(revFile, revision);
const bin = join(here, "..", "bin", "bloodoas.js");

const checkRun = spawnSync(process.execPath, [bin, "check", baseFile, revFile], { encoding: "utf8" });
assert.equal(checkRun.status, 1);
assert.match(checkRun.stdout, /BREAKING {2}operation-removed {2}POST \/pets/);
assert.match(checkRun.stdout, /2 finding\(s\): 2 error\(s\), 0 warning\(s\)/);

const neverRun = spawnSync(process.execPath, [bin, "check", baseFile, revFile, "--fail-on", "never"], { encoding: "utf8" });
assert.equal(neverRun.status, 0);
assert.match(neverRun.stdout, /result: passing \(fail_on=never\)/);

const jsonRun = spawnSync(process.execPath, [bin, "check", baseFile, revFile, "--json"], { encoding: "utf8" });
assert.equal(jsonRun.status, 1);
assert.equal(JSON.parse(jsonRun.stdout).findings.length, 2);

const fixRun = spawnSync(process.execPath, [bin, "fix", baseFile, revFile, "-o", fixedFile], { encoding: "utf8" });
assert.equal(fixRun.status, 0);
assert.equal(existsSync(fixedFile), true);
assert.match(fixRun.stdout, /2 fix\(es\) applied/);

const cleanRun = spawnSync(process.execPath, [bin, "check", baseFile, fixedFile], { encoding: "utf8" });
assert.equal(cleanRun.status, 0);
assert.match(cleanRun.stdout, /No breaking changes found\./);

const rulesRun = spawnSync(process.execPath, [bin, "rules", "--json"], { encoding: "utf8" });
assert.equal(rulesRun.status, 0);
assert.equal(JSON.parse(rulesRun.stdout).length, 72);

const explainRun = spawnSync(process.execPath, [bin, "explain", "enum-values-removed"], { encoding: "utf8" });
assert.equal(explainRun.status, 0);
assert.match(explainRun.stdout, /Enum values removed/);

const versionRun = spawnSync(process.execPath, [bin, "--version"], { encoding: "utf8" });
assert.equal(versionRun.status, 0);
assert.equal(versionRun.stdout.trim(), `bloodoas ${version}`);

const wasmBytes = readFileSync(new URL("../dist/bloodoas.wasm", import.meta.url));
const fromBytesApi = await fromBytes(wasmBytes);
assert.equal(fromBytesApi.check(base, revision).findings.length, 2);
assert.equal(fromBytesApi.rules().length, 72);

console.log("ok: wasm API and CLI smoke tests passed");

#!/usr/bin/env node
import { readFileSync, writeFileSync } from "node:fs";
import { load, version } from "../lib/index.js";

const USAGE = [
  `BloodOAS ${version} (wasm build): catch breaking OpenAPI changes before your clients do.`,
  "",
  "Usage:",
  "  bloodoas check <base> <revision> [--fail-on error|warn|never] [--json]",
  "  bloodoas fix <base> <revision> -o <out>",
  "  bloodoas fix <base> <revision> --dry-run",
  "  bloodoas explain [<rule-id>]",
  "  bloodoas rules [--json]",
  "  bloodoas --version | --help",
  "",
  "This npm build runs the same core as the native binary in WebAssembly.",
  "Git ref inputs, policy and bless files, SARIF and GitHub annotations live in the native binary:",
  "https://github.com/mddarmawan/bloodoas#install",
].join("\n");

class CliError extends Error {}

function readText(path) {
  try {
    return readFileSync(path, "utf8");
  } catch (err) {
    throw new CliError(`cannot read ${path}: ${err.message}`);
  }
}

function parseLevel(text, flag) {
  const value = String(text).toLowerCase();
  if (value === "error" || value === "err") return "error";
  if (value === "warn" || value === "warning") return "warn";
  if (value === "never" || value === "off" || value === "none") return "never";
  throw new CliError(`unknown ${flag} level '${text}' (use error, warn or never)`);
}

function levelLabel(level) {
  if (level === "error") return "error";
  if (level === "warn") return "warn";
  return "never";
}

function isFailing(report, failOn) {
  const errors = report.summary?.errors ?? 0;
  const warnings = report.summary?.warnings ?? 0;
  if (failOn === "never") return false;
  if (failOn === "warn") return errors + warnings > 0;
  return errors > 0;
}

function renderText(report, failOn) {
  const lines = [];
  const findings = report.findings ?? [];
  if (findings.length === 0) {
    lines.push("No breaking changes found.");
  } else {
    for (const f of findings) {
      const tag = f.severity === "error" ? "BREAKING" : "WARNING ";
      lines.push(`${tag}  ${f.rule}  ${f.subject}`);
      lines.push(`  ${f.message}`);
      lines.push(`  details: bloodoas explain ${f.rule}`);
      lines.push("");
    }
    const errors = report.summary?.errors ?? 0;
    const warnings = report.summary?.warnings ?? 0;
    lines.push(`${findings.length} finding(s): ${errors} error(s), ${warnings} warning(s)`);
  }
  if (findings.length > 0) {
    const result = isFailing(report, failOn) ? "failing" : "passing";
    lines.push(`result: ${result} (fail_on=${levelLabel(failOn)})`);
  }
  return lines.join("\n") + "\n";
}

function cmdCheck(args) {
  let format = "text";
  let failOn = "error";
  const positional = [];
  for (let i = 1; i < args.length; i++) {
    const a = args[i];
    if (a === "--json") {
      format = "json";
    } else if (a === "--format") {
      i += 1;
      if (i >= args.length) throw new CliError("--format needs a value: text or json");
      format = args[i];
    } else if (a === "--fail-on") {
      i += 1;
      if (i >= args.length) throw new CliError("--fail-on needs a value: error, warn or never");
      failOn = parseLevel(args[i], "--fail-on");
    } else if (a === "-h" || a === "--help") {
      process.stdout.write(USAGE + "\n");
      return 0;
    } else if (a.startsWith("-")) {
      throw new CliError(`unknown option: ${a}`);
    } else {
      positional.push(a);
    }
  }
  if (positional.length !== 2) {
    throw new CliError("check needs two specs: bloodoas check <base> <revision>");
  }
  if (format !== "text" && format !== "json") {
    throw new CliError(`format '${format}' is only available in the native binary (this wasm build supports text and json)`);
  }
  const baseText = readText(positional[0]);
  const revText = readText(positional[1]);
  const report = load().check(baseText, revText);
  const failing = isFailing(report, failOn);
  if (format === "json") {
    const out = { ...report, ok: !failing, fail_on: levelLabel(failOn) };
    process.stdout.write(JSON.stringify(out) + "\n");
  } else {
    process.stdout.write(renderText(report, failOn));
  }
  return failing ? 1 : 0;
}

function cmdFix(args) {
  let out = "";
  let dryRun = false;
  const positional = [];
  for (let i = 1; i < args.length; i++) {
    const a = args[i];
    if (a === "-o" || a === "--out") {
      i += 1;
      if (i >= args.length) throw new CliError("-o needs an output path");
      out = args[i];
    } else if (a === "--dry-run") {
      dryRun = true;
    } else if (a === "-h" || a === "--help") {
      process.stdout.write(USAGE + "\n");
      return 0;
    } else if (a.startsWith("-")) {
      throw new CliError(`unknown option: ${a}`);
    } else {
      positional.push(a);
    }
  }
  if (positional.length !== 2) {
    throw new CliError("fix needs two specs: bloodoas fix <base> <revision> -o <out>");
  }
  if (!dryRun && !out) {
    throw new CliError("fix needs -o OUT (write the fixed spec) or --dry-run");
  }
  const baseText = readText(positional[0]);
  const revText = readText(positional[1]);
  const api = load();
  const report = api.check(baseText, revText);
  const count = report.findings?.length ?? 0;
  if (count === 0) {
    process.stdout.write("No fixes needed; the revision already passes every rule.\n");
    return 0;
  }
  if (dryRun) {
    const lines = report.findings.map((f) => `would fix: ${f.rule}  ${f.subject}`);
    lines.push(`${count} fix(es) available; run without --dry-run and pass -o OUT to write the fixed spec.`);
    process.stdout.write(lines.join("\n") + "\n");
    return 0;
  }
  const fixed = api.fix(baseText, revText);
  if (!fixed) throw new CliError("could not parse one of the specs");
  try {
    writeFileSync(out, fixed);
  } catch (err) {
    throw new CliError(`cannot write ${out}: ${err.message}`);
  }
  const lines = [`wrote ${out} (${count} fix(es) applied)`];
  for (const f of report.findings) lines.push(`  fixed: ${f.rule}  ${f.subject}`);
  process.stdout.write(lines.join("\n") + "\n");
  return 0;
}

function renderRulesText(rulesList) {
  const lines = rulesList.map((r) => `${r.id}  ${r.severity}  ${r.title}`);
  lines.push("");
  lines.push("Run `bloodoas explain <rule-id>` for the full explanation and example.");
  return lines.join("\n") + "\n";
}

function renderExplain(info) {
  const lines = [`${info.id}: ${info.title} (${info.severity})`, ""];
  const section = (title, body) => {
    lines.push(title);
    for (const ln of String(body).split("\n")) lines.push(`  ${ln}`);
    lines.push("");
  };
  section("What it reports:", info.what);
  section("Why clients break:", info.why);
  section("How to fix:", info.fix);
  section("Example:", info.example);
  return lines.join("\n");
}

function cmdRules(args) {
  const json = args.includes("--json");
  for (const a of args.slice(1)) {
    if (a === "-h" || a === "--help") {
      process.stdout.write(USAGE + "\n");
      return 0;
    }
    if (a !== "--json") throw new CliError(`unknown argument for rules: ${a}`);
  }
  const rulesList = load().rules();
  if (json) {
    process.stdout.write(JSON.stringify(rulesList) + "\n");
  } else {
    process.stdout.write(renderRulesText(rulesList));
  }
  return 0;
}

function cmdExplain(args) {
  const rulesList = load().rules();
  if (args.length <= 1 || args[1] === "list") {
    process.stdout.write(renderRulesText(rulesList) + "\n");
    return 0;
  }
  if (args.length > 2) throw new CliError("explain takes at most one rule id");
  const id = args[1];
  const info = rulesList.find((r) => r.id === id);
  if (!info) throw new CliError(`unknown rule '${id}' (run \`bloodoas explain\` for the list)`);
  process.stdout.write(renderExplain(info));
  return 0;
}

function main(argv) {
  try {
    const cmd = argv[0];
    if (!cmd || cmd === "-h" || cmd === "--help" || cmd === "help") {
      process.stdout.write(USAGE + "\n");
      return 0;
    }
    if (cmd === "-V" || cmd === "--version") {
      process.stdout.write(`bloodoas ${version}\n`);
      return 0;
    }
    if (cmd === "check") return cmdCheck(argv);
    if (cmd === "fix") return cmdFix(argv);
    if (cmd === "rules") return cmdRules(argv);
    if (cmd === "explain") return cmdExplain(argv);
    throw new CliError(`unknown command '${cmd}' (run \`bloodoas --help\`)`);
  } catch (err) {
    if (err instanceof CliError) {
      process.stderr.write(`bloodoas: ${err.message}\n`);
      return 2;
    }
    process.stderr.write(`bloodoas: ${err && err.message ? err.message : err}\n`);
    return 2;
  }
}

process.exitCode = main(process.argv.slice(2));

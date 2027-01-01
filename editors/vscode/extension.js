"use strict";

const path = require("node:path");
const vscode = require("vscode");
const {
  normalizeFailOn,
  looksLikeOpenApi,
  buildDiagnosticData,
  countWouldFix,
} = require("./lib/core");
const {
  resolveGitContext,
  verifyBaseVersion,
  checkDocument,
  runFixCommand,
} = require("./lib/runner");

const OUTPUT_CHANNEL = "BloodOAS";
const DIAGNOSTIC_COLLECTION = "bloodoas";
const SAVE_DEBOUNCE_MS = 300;
const SUPPORTED_EXTENSIONS = new Set([".yaml", ".yml", ".json"]);

function activate(context) {
  const output = vscode.window.createOutputChannel(OUTPUT_CHANNEL);
  const diagnostics = vscode.languages.createDiagnosticCollection(DIAGNOSTIC_COLLECTION);

  const timers = new Map();
  const generations = new Map();
  const loggedOnce = new Set();
  const warnedOnce = new Set();
  let clearEpoch = 0;

  function log(line) {
    output.appendLine(line);
  }

  function logOnce(key, line) {
    if (loggedOnce.has(key)) return;
    loggedOnce.add(key);
    log(line);
  }

  function showWarningOnce(key, message, actionLabel, command, commandArg) {
    if (warnedOnce.has(key)) return;
    warnedOnce.add(key);
    const thenable = actionLabel
      ? vscode.window.showWarningMessage(message, actionLabel)
      : vscode.window.showWarningMessage(message);
    if (actionLabel && command) {
      Promise.resolve(thenable).then((choice) => {
        if (choice !== actionLabel) return;
        if (typeof commandArg === "undefined") {
          vscode.commands.executeCommand(command);
        } else {
          vscode.commands.executeCommand(command, commandArg);
        }
      });
    }
  }

  function displayPath(uri) {
    try {
      return vscode.workspace.asRelativePath(uri, false);
    } catch (err) {
      return uri.fsPath;
    }
  }

  function getSettings() {
    const config = vscode.workspace.getConfiguration("bloodoas");
    const rawPath = config.get("path", "bloodoas");
    const cliPath = typeof rawPath === "string" && rawPath.trim() !== "" ? rawPath.trim() : "bloodoas";
    const failOn = normalizeFailOn(config.get("failOn", "error"));
    const rawBaseRef = config.get("baseRef", "HEAD");
    const baseRef =
      typeof rawBaseRef === "string" && rawBaseRef.trim() !== "" ? rawBaseRef.trim() : "HEAD";
    return { cliPath, failOn, baseRef };
  }

  function isSupportedDocument(document) {
    if (!document || !document.uri || document.uri.scheme !== "file") return false;
    if (document.languageId === "yaml" || document.languageId === "json") return true;
    return SUPPORTED_EXTENSIONS.has(path.extname(document.uri.fsPath).toLowerCase());
  }

  function cancelTimer(document) {
    const key = document.uri.toString();
    const timer = timers.get(key);
    if (timer) {
      clearTimeout(timer);
      timers.delete(key);
    }
  }

  function handleMissingCli(cliPath, manual) {
    const logKey = `missing-cli:${cliPath}`;
    const firstLog = !loggedOnce.has(logKey);
    if (firstLog) {
      loggedOnce.add(logKey);
      log(`WARNING: BloodOAS CLI not found: '${cliPath}'.`);
      log(
        'Install BloodOAS (https://github.com/mddarmawan/bloodoas) or set "bloodoas.path" to the executable path in Settings.'
      );
    }
    const warnKey = `missing-cli:${cliPath}`;
    if (!warnedOnce.has(warnKey) || manual) {
      warnedOnce.add(warnKey);
      vscode.window
        .showWarningMessage(
          `BloodOAS CLI not found at "${cliPath}". Install BloodOAS or set bloodoas.path to its executable.`,
          "Open Settings"
        )
        .then((choice) => {
          if (choice === "Open Settings") {
            vscode.commands.executeCommand("workbench.action.openSettings", "bloodoas.path");
          }
        });
    }
  }

  function setDiagnostics(document, reportData) {
    const items = reportData.map((item) => {
      const lineCount = Math.max(1, document.lineCount);
      const lineNumber = Math.min(Math.max(0, item.range.start.line), lineCount - 1);
      const line = document.lineAt(lineNumber);
      const startCharacter = Math.min(Math.max(0, item.range.start.character), line.text.length);
      const endCharacter = Math.min(
        Math.max(startCharacter, item.range.end.character),
        line.text.length
      );
      const range = new vscode.Range(lineNumber, startCharacter, lineNumber, endCharacter);
      const severity =
        item.severity === "warning"
          ? vscode.DiagnosticSeverity.Warning
          : vscode.DiagnosticSeverity.Error;
      const diagnostic = new vscode.Diagnostic(range, item.message, severity);
      diagnostic.source = "BloodOAS";
      diagnostic.code = item.code;
      return diagnostic;
    });
    diagnostics.set(document.uri, items);
  }

  async function checkTextDocument(document, { manual = false, reason = "auto" } = {}) {
    if (!document || !isSupportedDocument(document)) {
      if (manual) {
        vscode.window.showInformationMessage("BloodOAS: open a YAML or JSON OpenAPI file first.");
      }
      return;
    }
    const uri = document.uri;
    const label = displayPath(uri);
    const text = document.getText();
    if (!looksLikeOpenApi(text)) {
      diagnostics.delete(uri);
      if (manual) {
        log(`Skipping ${label}: no top-level openapi 3.x key.`);
        vscode.window.showInformationMessage(
          "BloodOAS: this file does not look like an OpenAPI 3.x document."
        );
      }
      return;
    }
    const folder = vscode.workspace.getWorkspaceFolder(uri);
    if (!folder) {
      diagnostics.delete(uri);
      if (manual) {
        vscode.window.showWarningMessage(
          "BloodOAS: open this file inside a workspace folder to compare it with a git ref."
        );
      } else {
        logOnce(
          `no-folder:${uri.fsPath}`,
          `Skipping ${label}: file is not inside a workspace folder.`
        );
      }
      return;
    }

    const settings = getSettings();
    const uriKey = uri.toString();
    const generation = (generations.get(uriKey) || 0) + 1;
    generations.set(uriKey, generation);
    const epoch = clearEpoch;
    log(
      `Checking ${label} against ${settings.baseRef} (fail-on: ${settings.failOn}, reason: ${reason})...`
    );

    let result;
    try {
      result = await checkDocument({
        cliPath: settings.cliPath,
        filePath: uri.fsPath,
        workspaceDir: folder.uri.fsPath,
        documentText: text,
        baseRef: settings.baseRef,
        failOn: settings.failOn,
      });
    } catch (err) {
      result = { status: "runner-error", error: err };
    }

    if (epoch !== clearEpoch || generations.get(uriKey) !== generation) return;

    const relativeLabel = result.relativePath || label;

    switch (result.status) {
      case "not-openapi":
        diagnostics.delete(uri);
        return;
      case "not-a-git-repo":
      case "outside-repo": {
        diagnostics.delete(uri);
        const message =
          result.status === "not-a-git-repo"
            ? `Skipping ${label}: ${folder.uri.fsPath} is not inside a git repository.`
            : `Skipping ${label}: file is outside the git repository root.`;
        logOnce(`${result.status}:${folder.uri.fsPath}`, message);
        if (manual) {
          showWarningOnce(
            `manual:${result.status}:${folder.uri.fsPath}`,
            "BloodOAS: this file is not inside a git repository.",
            "Show Output",
            "bloodoas.showOutput"
          );
        }
        return;
      }
      case "git-missing": {
        diagnostics.delete(uri);
        logOnce(
          "git-missing",
          `Could not run git: ${result.detail || "git was not found on PATH"}. BloodOAS needs git to read the base ref.`
        );
        showWarningOnce(
          "git-missing",
          "BloodOAS: git was not found. Install git so the extension can compare against a base ref."
        );
        return;
      }
      case "invalid-base-ref": {
        diagnostics.delete(uri);
        log(`Invalid bloodoas.baseRef '${settings.baseRef}': ${result.detail || "invalid ref"}.`);
        showWarningOnce(
          `invalid-base-ref:${settings.baseRef}`,
          `BloodOAS: invalid base ref "${settings.baseRef}". ${result.detail || "Use a git ref such as HEAD or origin/main."}`,
          "Open Settings",
          "workbench.action.openSettings",
          "bloodoas.baseRef"
        );
        return;
      }
      case "missing-base-ref": {
        diagnostics.delete(uri);
        log(
          `Base ref '${settings.baseRef}' was not found in ${result.gitRoot}. Set bloodoas.baseRef to an existing ref such as HEAD or origin/main.`
        );
        showWarningOnce(
          `missing-base-ref:${folder.uri.fsPath}:${settings.baseRef}`,
          `BloodOAS: base ref "${settings.baseRef}" was not found. Set bloodoas.baseRef to an existing git ref.`,
          "Open Settings",
          "workbench.action.openSettings",
          "bloodoas.baseRef"
        );
        return;
      }
      case "not-in-base": {
        diagnostics.delete(uri);
        log(
          `No version of ${relativeLabel} at ${settings.baseRef}; treating it as a new file (no diagnostics).`
        );
        if (manual) {
          vscode.window.showInformationMessage(
            `BloodOAS: ${relativeLabel} has no version at ${settings.baseRef}, so there is nothing to compare.`
          );
        }
        return;
      }
      case "missing-cli": {
        diagnostics.delete(uri);
        handleMissingCli(settings.cliPath, manual);
        return;
      }
      case "invalid-arguments": {
        diagnostics.delete(uri);
        log(`BloodOAS settings error: ${result.error}`);
        showWarningOnce(
          `invalid-arguments:${result.error}`,
          `BloodOAS: ${result.error}`
        );
        return;
      }
      case "parse-error": {
        diagnostics.delete(uri);
        const snippet = String(result.stdout || "")
          .trim()
          .slice(0, 400);
        log(`BloodOAS returned output that is not a valid JSON report for ${relativeLabel}: ${result.error}`);
        if (snippet) log(`stdout: ${snippet}`);
        if (result.stderr && result.stderr.trim()) log(`stderr: ${result.stderr.trim()}`);
        showWarningOnce(
          `parse-error:${relativeLabel}:${result.error}`,
          `BloodOAS check failed for ${relativeLabel}: could not parse JSON output. See the BloodOAS output channel.`,
          "Show Output",
          "bloodoas.showOutput"
        );
        return;
      }
      case "cli-error": {
        diagnostics.delete(uri);
        log(
          `BloodOAS exited with code ${result.exitCode} for ${relativeLabel}: ${result.message}`
        );
        if (result.stderr && result.stderr !== result.message) log(`stderr: ${result.stderr}`);
        showWarningOnce(
          `cli-error:${relativeLabel}:${result.message}`,
          `BloodOAS check failed for ${relativeLabel}: ${result.message}`,
          "Show Output",
          "bloodoas.showOutput"
        );
        return;
      }
      case "spawn-error":
      case "runner-error": {
        diagnostics.delete(uri);
        const detail =
          result.error && result.error.message ? result.error.message : String(result.error);
        log(`BloodOAS failed to run for ${relativeLabel}: ${detail}`);
        showWarningOnce(
          `runner-error:${relativeLabel}:${detail}`,
          `BloodOAS could not run for ${relativeLabel}: ${detail}`,
          "Show Output",
          "bloodoas.showOutput"
        );
        return;
      }
      case "ok":
        break;
      default: {
        diagnostics.delete(uri);
        log(`BloodOAS finished with unexpected status '${result.status}' for ${relativeLabel}.`);
        return;
      }
    }

    const report = result.report;
    const data = buildDiagnosticData(report, document.getText());
    setDiagnostics(document, data);

    const summary = report.summary;
    if (summary.total === 0) {
      log(`${relativeLabel}: no breaking changes.`);
    } else {
      const acceptedPart = summary.accepted > 0 ? `, ${summary.accepted} accepted` : "";
      log(
        `${relativeLabel}: ${summary.errors} error(s), ${summary.warnings} warning(s)${acceptedPart}.`
      );
    }
    if (summary.expiredBlessings > 0) {
      log(
        `WARNING: ${summary.expiredBlessings} blessing(s) expired; accepted findings are active again.`
      );
    }
    if (result.exitCode === 1) {
      log("bloodoas exited with code 1 because findings match bloodoas.failOn; findings were parsed normally.");
    }
    if (manual) {
      if (summary.total === 0) {
        vscode.window.showInformationMessage(
          `BloodOAS: no breaking changes in ${relativeLabel} against ${settings.baseRef}.`
        );
      } else {
        vscode.window.showInformationMessage(
          `BloodOAS: ${summary.errors} error(s), ${summary.warnings} warning(s) in ${relativeLabel} against ${settings.baseRef}.`
        );
      }
    }
  }

  function scheduleCheck(document, delay, options) {
    if (!document || !isSupportedDocument(document)) return;
    const key = document.uri.toString();
    const existing = timers.get(key);
    if (existing) clearTimeout(existing);
    const timer = setTimeout(() => {
      timers.delete(key);
      checkTextDocument(document, options).catch((err) => {
        log(`Unexpected BloodOAS error: ${err && err.stack ? err.stack : err}`);
      });
    }, Math.max(0, delay));
    timers.set(key, timer);
  }

  async function manualCheck() {
    const editor = vscode.window.activeTextEditor;
    if (!editor) {
      vscode.window.showInformationMessage("BloodOAS: open a YAML or JSON OpenAPI file first.");
      return;
    }
    cancelTimer(editor.document);
    await checkTextDocument(editor.document, { manual: true, reason: "manual" });
  }

  function clearDiagnostics() {
    clearEpoch++;
    for (const timer of timers.values()) clearTimeout(timer);
    timers.clear();
    diagnostics.clear();
    log("Cleared BloodOAS diagnostics.");
  }

  async function fixCurrentFile() {
    const editor = vscode.window.activeTextEditor;
    if (!editor) {
      vscode.window.showInformationMessage("BloodOAS: open a YAML or JSON OpenAPI file first.");
      return;
    }
    const document = editor.document;
    if (!isSupportedDocument(document)) {
      vscode.window.showInformationMessage("BloodOAS: open a YAML or JSON OpenAPI file first.");
      return;
    }
    const label = displayPath(document.uri);
    if (!looksLikeOpenApi(document.getText())) {
      log(`Skipping ${label}: no top-level openapi 3.x key.`);
      vscode.window.showInformationMessage(
        "BloodOAS: this file does not look like an OpenAPI 3.x document."
      );
      return;
    }
    if (document.isDirty) {
      vscode.window.showWarningMessage(
        "BloodOAS: save the file before running Fix against the base ref."
      );
      return;
    }
    const folder = vscode.workspace.getWorkspaceFolder(document.uri);
    if (!folder) {
      vscode.window.showWarningMessage(
        "BloodOAS: open this file inside a workspace folder to compare it with a git ref."
      );
      return;
    }
    const settings = getSettings();
    const context = await resolveGitContext({
      filePath: document.uri.fsPath,
      workspaceDir: folder.uri.fsPath,
    });
    if (!context.ok) {
      if (context.status === "not-a-git-repo" || context.status === "outside-repo") {
        log(`Cannot fix ${label}: file is not inside a git repository.`);
        vscode.window.showWarningMessage("BloodOAS: this file is not inside a git repository.");
      } else if (context.status === "git-missing") {
        log(`Could not run git: ${context.detail || "git was not found on PATH"}.`);
        vscode.window.showWarningMessage("BloodOAS: git was not found on PATH.");
      } else {
        log(`Cannot fix ${label}: ${context.detail || context.status}.`);
        vscode.window.showWarningMessage(`BloodOAS: could not inspect git (${context.status}).`);
      }
      return;
    }
    const base = await verifyBaseVersion({
      gitRoot: context.gitRoot,
      baseRef: settings.baseRef,
      relativePath: context.relativePath,
    });
    if (!base.ok) {
      if (base.status === "not-in-base") {
        log(
          `No version of ${context.relativePath} at ${settings.baseRef}; nothing to fix.`
        );
        vscode.window.showInformationMessage(
          `BloodOAS: ${context.relativePath} has no version at ${settings.baseRef}, nothing to fix.`
        );
      } else if (base.status === "missing-base-ref") {
        log(`Base ref '${settings.baseRef}' was not found in ${context.gitRoot}.`);
        showWarningOnce(
          `missing-base-ref:${folder.uri.fsPath}:${settings.baseRef}`,
          `BloodOAS: base ref "${settings.baseRef}" was not found. Set bloodoas.baseRef to an existing git ref.`,
          "Open Settings",
          "workbench.action.openSettings",
          "bloodoas.baseRef"
        );
      } else if (base.status === "invalid-base-ref") {
        log(`Invalid bloodoas.baseRef '${settings.baseRef}': ${base.detail || "invalid ref"}.`);
        showWarningOnce(
          `invalid-base-ref:${settings.baseRef}`,
          `BloodOAS: invalid base ref "${settings.baseRef}".`,
          "Open Settings",
          "workbench.action.openSettings",
          "bloodoas.baseRef"
        );
      } else {
        log(`Cannot fix ${label}: ${base.detail || base.status}.`);
        vscode.window.showWarningMessage(`BloodOAS: git failed (${base.status}).`);
      }
      return;
    }

    log(`Previewing fixes for ${context.relativePath} against ${settings.baseRef}...`);
    const dryRun = await runFixCommand({
      cliPath: settings.cliPath,
      gitRoot: context.gitRoot,
      baseRef: settings.baseRef,
      relativePath: context.relativePath,
      dryRun: true,
    });
    if (dryRun.status === "missing-cli") {
      handleMissingCli(settings.cliPath, true);
      return;
    }
    if (dryRun.status !== "ok") {
      const detail =
        dryRun.message ||
        (dryRun.error && dryRun.error.message) ||
        dryRun.error ||
        dryRun.status;
      log(`BloodOAS fix preview failed for ${context.relativePath}: ${detail}`);
      if (dryRun.stderr) log(`stderr: ${dryRun.stderr}`);
      vscode.window
        .showWarningMessage(
          `BloodOAS fix preview failed for ${context.relativePath}: ${detail}`,
          "Show Output"
        )
        .then((choice) => {
          if (choice === "Show Output") vscode.commands.executeCommand("bloodoas.showOutput");
        });
      return;
    }
    for (const line of dryRun.stdout.split(/\r?\n/)) {
      if (line.trim() !== "") log(line);
    }
    const fixCount = countWouldFix(dryRun.stdout);
    if (fixCount === 0) {
      if (!/no fixes needed/i.test(dryRun.stdout)) {
        log("No automatic fixes are available.");
      }
      vscode.window.showInformationMessage("BloodOAS: no fixes needed.");
      return;
    }

    const choice = await vscode.window.showWarningMessage(
      `BloodOAS can apply ${fixCount} fix(es) to ${context.relativePath} by rewriting it as YAML. Comments and formatting may be lost.`,
      { modal: true },
      "Apply Fixes"
    );
    if (choice !== "Apply Fixes") {
      log("Fix cancelled.");
      return;
    }

    log(`Applying ${fixCount} fix(es) to ${context.relativePath}...`);
    const applied = await runFixCommand({
      cliPath: settings.cliPath,
      gitRoot: context.gitRoot,
      baseRef: settings.baseRef,
      relativePath: context.relativePath,
      outPath: document.uri.fsPath,
      dryRun: false,
    });
    if (applied.status !== "ok") {
      const detail =
        applied.message ||
        (applied.error && applied.error.message) ||
        applied.error ||
        applied.status;
      log(`BloodOAS fix failed for ${context.relativePath}: ${detail}`);
      if (applied.stderr) log(`stderr: ${applied.stderr}`);
      vscode.window
        .showWarningMessage(
          `BloodOAS fix failed for ${context.relativePath}: ${detail}`,
          "Show Output"
        )
        .then((choice) => {
          if (choice === "Show Output") vscode.commands.executeCommand("bloodoas.showOutput");
        });
      return;
    }
    for (const line of applied.stdout.split(/\r?\n/)) {
      if (line.trim() !== "") log(line);
    }
    diagnostics.delete(document.uri);
    vscode.window.showInformationMessage(
      `BloodOAS: applied ${fixCount} fix(es) to ${context.relativePath}.`
    );
  }

  context.subscriptions.push(
    output,
    diagnostics,
    vscode.commands.registerCommand("bloodoas.check", () => manualCheck()),
    vscode.commands.registerCommand("bloodoas.showOutput", () => output.show(true)),
    vscode.commands.registerCommand("bloodoas.clearDiagnostics", () => clearDiagnostics()),
    vscode.commands.registerCommand("bloodoas.fix", () => fixCurrentFile()),
    vscode.workspace.onDidOpenTextDocument((document) =>
      scheduleCheck(document, 0, { reason: "open" })
    ),
    vscode.workspace.onDidSaveTextDocument((document) =>
      scheduleCheck(document, SAVE_DEBOUNCE_MS, { reason: "save" })
    ),
    vscode.workspace.onDidCloseTextDocument((document) => {
      cancelTimer(document);
      diagnostics.delete(document.uri);
      generations.delete(document.uri.toString());
    }),
    vscode.workspace.onDidChangeConfiguration((event) => {
      if (!event.affectsConfiguration("bloodoas")) return;
      for (const set of [loggedOnce, warnedOnce]) {
        for (const key of [...set]) {
          if (
            key.startsWith("missing-cli:") ||
            key.startsWith("missing-base-ref:") ||
            key.startsWith("invalid-base-ref:") ||
            key.startsWith("git-missing")
          ) {
            set.delete(key);
          }
        }
      }
      for (const document of vscode.workspace.textDocuments) {
        if (isSupportedDocument(document)) scheduleCheck(document, 200, { reason: "config" });
      }
    }),
    {
      dispose() {
        for (const timer of timers.values()) clearTimeout(timer);
        timers.clear();
      },
    }
  );

  log("BloodOAS extension activated.");
  for (const document of vscode.workspace.textDocuments) {
    if (isSupportedDocument(document)) {
      scheduleCheck(document, 0, { reason: "open" });
    }
  }
}

function deactivate() {}

module.exports = { activate, deactivate };

"use strict";

// Pure helpers shared by the VS Code extension and its tests. Nothing in this file imports
// "vscode" or touches the filesystem, so it can run under plain `node --test`.

const FAIL_ON_ALIASES = new Map([
  ["error", "error"],
  ["err", "error"],
  ["warn", "warn"],
  ["warning", "warn"],
  ["never", "never"],
  ["off", "never"],
  ["none", "never"],
]);

function parseFailOn(value) {
  if (typeof value !== "string") return null;
  return FAIL_ON_ALIASES.get(value.trim().toLowerCase()) || null;
}

function normalizeFailOn(value) {
  return parseFailOn(value) || "error";
}

function validateBaseRef(baseRef) {
  if (typeof baseRef !== "string" || baseRef.trim() === "") {
    return "base ref must not be empty";
  }
  if (baseRef !== baseRef.trim()) {
    return "base ref must not have leading or trailing whitespace";
  }
  if (baseRef.startsWith("-")) {
    return "base ref must not start with '-'";
  }
  if (/[\s:]/.test(baseRef)) {
    return "base ref must not contain whitespace or ':'";
  }
  if (/[\0\r\n]/.test(baseRef)) {
    return "base ref must be a single line";
  }
  return null;
}

function toPosixPath(value) {
  return String(value).replace(/\\/g, "/");
}

function buildCheckArgs({ baseRef = "HEAD", relativePath, failOn = "error" } = {}) {
  const refError = validateBaseRef(baseRef);
  if (refError) throw new Error(refError);
  if (typeof relativePath !== "string" || relativePath.trim() === "") {
    throw new Error("relative path must not be empty");
  }
  const level = parseFailOn(failOn);
  if (!level) {
    throw new Error(`unknown failOn value '${failOn}' (use error, warn or never)`);
  }
  const rel = toPosixPath(relativePath);
  return ["check", `${baseRef}:${rel}`, rel, "--format", "json", "--fail-on", level];
}

function buildFixArgs({ baseRef = "HEAD", relativePath, outPath, dryRun = false } = {}) {
  const refError = validateBaseRef(baseRef);
  if (refError) throw new Error(refError);
  if (typeof relativePath !== "string" || relativePath.trim() === "") {
    throw new Error("relative path must not be empty");
  }
  const rel = toPosixPath(relativePath);
  const args = ["fix", `${baseRef}:${rel}`, rel];
  if (dryRun) {
    args.push("--dry-run");
  } else {
    if (typeof outPath !== "string" || outPath === "") {
      throw new Error("fix needs an output path when dryRun is false");
    }
    args.push("-o", outPath);
  }
  return args;
}

function numberOr(value, fallback) {
  return typeof value === "number" && Number.isFinite(value) ? value : fallback;
}

function normalizeFinding(raw, index) {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    throw new Error(`finding #${index + 1} is not an object`);
  }
  const rule = typeof raw.rule === "string" ? raw.rule : "";
  if (rule === "") {
    throw new Error(`finding #${index + 1} is missing a rule id`);
  }
  const severityText = typeof raw.severity === "string" ? raw.severity.toLowerCase() : "";
  return {
    rule,
    severity: severityText === "warning" || severityText === "warn" ? "warning" : "error",
    path: typeof raw.path === "string" ? raw.path : "",
    method: typeof raw.method === "string" ? raw.method : "",
    response: typeof raw.response === "string" ? raw.response : "",
    field: typeof raw.field === "string" ? raw.field : "",
    pointer: typeof raw.pointer === "string" ? raw.pointer : "",
    subject: typeof raw.subject === "string" ? raw.subject : "",
    message: typeof raw.message === "string" ? raw.message : "",
  };
}

function parseJsonReport(stdout) {
  if (typeof stdout !== "string") {
    throw new Error("BloodOAS produced no output");
  }
  const text = stdout.replace(/^\uFEFF/, "").trim();
  if (text === "") {
    throw new Error("BloodOAS produced no output");
  }
  let raw;
  try {
    raw = JSON.parse(text);
  } catch (err) {
    throw new Error(`BloodOAS returned invalid JSON: ${err.message}`);
  }
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    throw new Error("BloodOAS JSON report must be an object");
  }
  if (!Array.isArray(raw.findings)) {
    throw new Error("BloodOAS JSON report is missing a findings array");
  }
  const findings = raw.findings.map((finding, index) => normalizeFinding(finding, index));
  const acceptedRaw = Array.isArray(raw.accepted) ? raw.accepted : [];
  const accepted = acceptedRaw.map((finding, index) => normalizeFinding(finding, index));
  const summaryRaw = raw.summary && typeof raw.summary === "object" ? raw.summary : {};
  const errors = findings.filter((finding) => finding.severity === "error").length;
  const warnings = findings.filter((finding) => finding.severity === "warning").length;
  const summary = {
    total: numberOr(summaryRaw.total, findings.length),
    errors: numberOr(summaryRaw.errors, errors),
    warnings: numberOr(summaryRaw.warnings, warnings),
    accepted: numberOr(summaryRaw.accepted, accepted.length),
    expiredBlessings: numberOr(summaryRaw.expired_blessings, 0),
  };
  return {
    ok: Boolean(raw.ok),
    failOn: typeof raw.fail_on === "string" ? raw.fail_on : null,
    summary,
    findings,
    accepted,
  };
}

function countWouldFix(stdout) {
  if (typeof stdout !== "string") return 0;
  return stdout
    .split(/\r?\n/)
    .filter((line) => line.startsWith("would fix:")).length;
}

function looksLikeOpenApi(text) {
  if (typeof text !== "string") return false;
  const body = text.charCodeAt(0) === 0xfeff ? text.slice(1) : text;
  return /^[ \t]*["']?openapi["']?[ \t]*:[ \t]*["']?3\.\d+/m.test(body);
}

function escapePointerSegment(segment) {
  return String(segment).replace(/~/g, "~0").replace(/\//g, "~1");
}

function pointerToSegments(pointer) {
  if (typeof pointer !== "string" || pointer === "") return [];
  const raw = pointer.startsWith("/") ? pointer.slice(1) : pointer;
  if (raw === "") return [""];
  return raw.split("/").map((part) => part.replace(/~1/g, "/").replace(/~0/g, "~"));
}

function computeLineStarts(text) {
  const starts = [0];
  for (let i = 0; i < text.length; i++) {
    if (text[i] === "\n") starts.push(i + 1);
  }
  return starts;
}

function offsetToPosition(lineStarts, offset) {
  let lo = 0;
  let hi = lineStarts.length - 1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (lineStarts[mid] <= offset) lo = mid;
    else hi = mid - 1;
  }
  return { line: lo, character: offset - lineStarts[lo] };
}

// Small JSON scanner that records the source position of a JSON Pointer's deepest existing
// key (or array item). It is not a validator; malformed input simply yields the closest prefix.
function locateInJson(text, segments) {
  const target = segments.map(String);
  if (target.length === 0) return { line: 0, character: 0, length: 1 };
  const lineStarts = computeLineStarts(text);
  const len = text.length;
  let i = 0;
  let best = null;
  const escapeMap = { '"': '"', "\\": "\\", "/": "/", b: "\b", f: "\f", n: "\n", r: "\r", t: "\t" };

  function skipWhitespace() {
    while (i < len) {
      const ch = text[i];
      if (ch === " " || ch === "\t" || ch === "\n" || ch === "\r") i++;
      else break;
    }
  }

  function parseString() {
    const start = i;
    i++;
    let value = "";
    while (i < len) {
      const ch = text[i];
      if (ch === '"') {
        i++;
        return { value, start, end: i };
      }
      if (ch === "\\") {
        i++;
        if (i >= len) break;
        const esc = text[i];
        if (esc === "u") {
          const hex = text.slice(i + 1, i + 5);
          if (/^[0-9a-fA-F]{4}$/.test(hex)) {
            value += String.fromCharCode(parseInt(hex, 16));
            i += 5;
          } else {
            i++;
          }
        } else {
          value += Object.prototype.hasOwnProperty.call(escapeMap, esc) ? escapeMap[esc] : esc;
          i++;
        }
      } else {
        value += ch;
        i++;
      }
    }
    return { value, start, end: i };
  }

  function matchesPrefix(path) {
    if (path.length > target.length) return false;
    for (let k = 0; k < path.length; k++) {
      if (path[k] !== target[k]) return false;
    }
    return true;
  }

  function record(path, offset, length) {
    if (!matchesPrefix(path)) return;
    const pos = offsetToPosition(lineStarts, offset);
    best = { line: pos.line, character: pos.character, length: Math.max(1, length) };
  }

  function parseValue(path) {
    skipWhitespace();
    if (i >= len) return;
    const ch = text[i];
    if (ch === "{") {
      i++;
      skipWhitespace();
      if (text[i] === "}") {
        i++;
        return;
      }
      while (i < len) {
        skipWhitespace();
        if (text[i] !== '"') return;
        const keyStart = i;
        const key = parseString();
        const nextPath = path.concat(key.value);
        record(nextPath, keyStart, key.end - keyStart);
        skipWhitespace();
        if (text[i] === ":") i++;
        parseValue(nextPath);
        skipWhitespace();
        if (text[i] === ",") {
          i++;
          continue;
        }
        if (text[i] === "}") {
          i++;
          return;
        }
        return;
      }
      return;
    }
    if (ch === "[") {
      i++;
      skipWhitespace();
      if (text[i] === "]") {
        i++;
        return;
      }
      let index = 0;
      while (i < len) {
        skipWhitespace();
        const nextPath = path.concat(String(index));
        if (nextPath.length === target.length && matchesPrefix(nextPath)) {
          record(nextPath, i, 1);
        }
        parseValue(nextPath);
        skipWhitespace();
        index++;
        if (text[i] === ",") {
          i++;
          continue;
        }
        if (text[i] === "]") {
          i++;
          return;
        }
        return;
      }
      return;
    }
    if (ch === '"') {
      if (path.length === target.length && matchesPrefix(path)) {
        const str = parseString();
        record(path, str.start, str.end - str.start);
      } else {
        parseString();
      }
      return;
    }
    const start = i;
    while (i < len && !/[\s,\]}]/.test(text[i])) i++;
    if (i === start) i++;
  }

  parseValue([]);
  return best;
}

function escapeRegExp(value) {
  return String(value).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function leadingIndent(line) {
  const match = /^[ \t]*/.exec(line);
  return match ? match[0].length : 0;
}

function isBlankOrComment(line) {
  const trimmed = line.trim();
  return trimmed === "" || trimmed.startsWith("#");
}

function isDashLine(line) {
  return /^[ \t]*-(?:[ \t]+|$)/.test(line);
}

function nextMeaningfulLine(lines, startLine) {
  for (let line = startLine; line < lines.length; line++) {
    if (!isBlankOrComment(lines[line])) return line;
  }
  return -1;
}

function matchKeyLine(line, key) {
  if (isBlankOrComment(line)) return null;
  const leading = leadingIndent(line);
  const rest = line.slice(leading);
  const dash = /^-[ \t]+/.exec(rest);
  const dashLen = dash ? dash[0].length : 0;
  const content = rest.slice(dashLen);
  const escaped = escapeRegExp(key);
  const patterns = [
    { re: new RegExp(`^"${escaped}"[ \\t]*:`), length: key.length + 2 },
    { re: new RegExp(`^'${escaped}'[ \\t]*:`), length: key.length + 2 },
    { re: new RegExp(`^${escaped}[ \\t]*:`), length: key.length },
  ];
  for (const pattern of patterns) {
    if (pattern.re.test(content)) {
      return {
        indent: leading + dashLen,
        column: leading + dashLen,
        length: pattern.length,
      };
    }
  }
  return null;
}

function findKeyLine(lines, key, startLine, parentIndent) {
  for (let line = startLine; line < lines.length; line++) {
    const text = lines[line];
    if (isBlankOrComment(text)) continue;
    const leading = leadingIndent(text);
    const hit = matchKeyLine(text, key);
    if (hit && hit.indent > parentIndent) {
      return { line, ...hit };
    }
    if (leading <= parentIndent) {
      // A dash line at the parent indent can be the current array item whose inline key we
      // were just looking at; anything below the parent block ends the search.
      const currentItemLine =
        line === startLine && isDashLine(text) && leading === parentIndent;
      if (!currentItemLine) return null;
    }
  }
  return null;
}

function findArrayItem(lines, startLine, parentIndent, index) {
  if (!Number.isSafeInteger(index) || index < 0) return null;
  let dashIndent = null;
  let count = 0;
  for (let line = startLine; line < lines.length; line++) {
    const text = lines[line];
    if (isBlankOrComment(text)) continue;
    const leading = leadingIndent(text);
    const dash = /^([ \t]*)-(?:[ \t]+|$)/.exec(text);
    if (dash) {
      const indent = dash[1].length;
      if (dashIndent === null) {
        if (indent < parentIndent) return null;
        dashIndent = indent;
      } else if (indent < dashIndent) {
        return null;
      }
      if (indent === dashIndent) {
        if (count === index) {
          return { line, dashIndent: indent, dashLen: dash[0].length };
        }
        count++;
      }
      continue;
    }
    if (dashIndent !== null) {
      if (leading <= dashIndent) return null;
      continue;
    }
    return null;
  }
  return null;
}

function locateInYaml(text, segments) {
  if (segments.length === 0) return { line: 0, character: 0, length: 1 };
  const lines = text.split(/\r?\n/);
  let cursorLine = 0;
  let parentIndent = -1;
  let lastMatch = null;

  function consumeKey(hit) {
    lastMatch = { line: hit.line, character: hit.column, length: Math.max(1, hit.length) };
    cursorLine = hit.line + 1;
    parentIndent = hit.indent;
  }

  for (const segment of segments) {
    if (/^\d+$/.test(segment)) {
      const nextLine = nextMeaningfulLine(lines, cursorLine);
      const looksLikeSequence =
        nextLine >= 0 && isDashLine(lines[nextLine]) && leadingIndent(lines[nextLine]) >= parentIndent;
      if (looksLikeSequence) {
        const item = findArrayItem(lines, cursorLine, parentIndent, Number(segment));
        if (!item) return lastMatch;
        lastMatch = {
          line: item.line,
          character: item.dashIndent,
          length: Math.max(1, item.dashLen),
        };
        cursorLine = item.line;
        parentIndent = item.dashIndent;
        continue;
      }
      const keyHit = findKeyLine(lines, segment, cursorLine, parentIndent);
      if (keyHit) {
        consumeKey(keyHit);
        continue;
      }
      const item = findArrayItem(lines, cursorLine, parentIndent, Number(segment));
      if (!item) return lastMatch;
      lastMatch = {
        line: item.line,
        character: item.dashIndent,
        length: Math.max(1, item.dashLen),
      };
      cursorLine = item.line;
      parentIndent = item.dashIndent;
      continue;
    }
    const hit = findKeyLine(lines, segment, cursorLine, parentIndent);
    if (!hit) return lastMatch;
    consumeKey(hit);
  }
  return lastMatch;
}

function locatePointer(text, pointer) {
  if (typeof text !== "string") return null;
  const segments = pointerToSegments(pointer);
  if (segments.length === 0) return { line: 0, character: 0, length: 1 };
  const body = text.charCodeAt(0) === 0xfeff ? text.slice(1) : text;
  if (/^[ \t\r\n]*[\[{]/.test(body)) {
    const jsonHit = locateInJson(body, segments);
    if (jsonHit) return jsonHit;
  }
  return locateInYaml(body, segments);
}

function candidatePointers(finding) {
  const out = [];
  const seen = new Set();
  const add = (pointer) => {
    if (typeof pointer !== "string" || pointer === "" || seen.has(pointer)) return;
    seen.add(pointer);
    out.push(pointer);
  };
  const pointer = typeof finding.pointer === "string" ? finding.pointer : "";
  const field = typeof finding.field === "string" ? finding.field : "";
  const segments = pointerToSegments(pointer);
  const lastSegment = segments.length > 0 ? segments[segments.length - 1] : "";
  const fieldDiffers = field !== "" && field !== lastSegment;
  if (pointer && fieldDiffers) {
    add(`${pointer}/properties/${escapePointerSegment(field)}`);
  }
  add(pointer);
  if (pointer && fieldDiffers) {
    add(`${pointer}/${escapePointerSegment(field)}`);
  }
  for (let length = segments.length - 1; length > 0; length--) {
    add("/" + segments.slice(0, length).map(escapePointerSegment).join("/"));
  }
  if (finding.path && finding.method) {
    const operation = `/paths/${escapePointerSegment(finding.path)}/${escapePointerSegment(
      String(finding.method).toLowerCase()
    )}`;
    add(operation);
    if (finding.response) {
      add(`${operation}/responses/${escapePointerSegment(String(finding.response))}`);
    }
  }
  if (finding.path) {
    add(`/paths/${escapePointerSegment(finding.path)}`);
  }
  return out;
}

function locateFinding(text, finding) {
  const candidates = candidatePointers(finding || {});
  for (const pointer of candidates) {
    const hit = locatePointer(text, pointer);
    if (hit) return hit;
  }
  return { line: 0, character: 0, length: 1 };
}

function buildDiagnosticData(report, documentText) {
  const findings = report && Array.isArray(report.findings) ? report.findings : [];
  const text = typeof documentText === "string" ? documentText : "";
  return findings.map((finding) => {
    const location = locateFinding(text, finding);
    const messageBody =
      finding.message || finding.subject || finding.rule || "Breaking OpenAPI change";
    const startCharacter = Math.max(0, location.character || 0);
    const length = Math.max(1, location.length || 1);
    return {
      message: `${finding.rule}: ${messageBody}`,
      severity: finding.severity === "warning" ? "warning" : "error",
      code: finding.rule,
      subject: finding.subject || "",
      pointer: finding.pointer || "",
      range: {
        start: { line: Math.max(0, location.line || 0), character: startCharacter },
        end: { line: Math.max(0, location.line || 0), character: startCharacter + length },
      },
    };
  });
}

module.exports = {
  parseFailOn,
  normalizeFailOn,
  validateBaseRef,
  toPosixPath,
  buildCheckArgs,
  buildFixArgs,
  parseJsonReport,
  countWouldFix,
  looksLikeOpenApi,
  escapePointerSegment,
  pointerToSegments,
  locatePointer,
  candidatePointers,
  locateFinding,
  buildDiagnosticData,
};

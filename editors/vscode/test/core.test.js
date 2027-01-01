"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const {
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
  candidatePointers,
  locatePointer,
  locateFinding,
  buildDiagnosticData,
} = require("../lib/core");

const YAML = [
  "openapi: 3.1.0",
  "info:",
  "  title: Demo",
  "  version: 1.0.0",
  "paths:",
  "  /users:",
  "    get:",
  "      responses:",
  '        "200":',
  "          description: ok",
  "          content:",
  "            application/json:",
  "              schema:",
  "                type: object",
  "                properties:",
  "                  id:",
  "                    type: string",
  "  /pets:",
  "    get:",
  "      parameters:",
  "        - name: limit",
  "          in: query",
  "          schema:",
  "            type: integer",
  "        - name: offset",
  "          in: query",
  "          schema:",
  "            type: integer",
  "        - name: q",
  "          in: query",
  "          schema:",
  "            type: string",
  "components:",
  "  schemas:",
  "    User:",
  "      type: object",
  "      required:",
  "        - id",
  "      properties:",
  "        id:",
  "          type: string",
  "        email:",
  "          type: string",
  "",
].join("\n");

function lineAfter(lines, marker, needle) {
  const start = lines.indexOf(marker);
  assert.ok(start >= 0, `marker not found: ${marker}`);
  for (let i = start; i < lines.length; i++) {
    if (lines[i] === needle) return i;
  }
  assert.fail(`needle not found after ${marker}: ${needle}`);
}

test("failOn aliases parse and normalize", () => {
  assert.equal(parseFailOn("error"), "error");
  assert.equal(parseFailOn("WARN"), "warn");
  assert.equal(parseFailOn("warning"), "warn");
  assert.equal(parseFailOn("never"), "never");
  assert.equal(parseFailOn("off"), "never");
  assert.equal(parseFailOn("bogus"), null);
  assert.equal(parseFailOn(undefined), null);
  assert.equal(normalizeFailOn("bogus"), "error");
  assert.equal(normalizeFailOn("warn"), "warn");
});

test("base ref validation rejects unsafe or empty refs", () => {
  assert.equal(validateBaseRef("HEAD"), null);
  assert.equal(validateBaseRef("origin/main"), null);
  assert.equal(validateBaseRef("v0.18.0"), null);
  assert.match(validateBaseRef(""), /empty/);
  assert.match(validateBaseRef(" HEAD"), /whitespace/);
  assert.match(validateBaseRef("--help"), /start with/);
  assert.match(validateBaseRef("HEAD:openapi.yaml"), /whitespace or ':'/);
  assert.match(validateBaseRef("HEAD\nnext"), /whitespace/);
});

test("buildCheckArgs uses git ref, relative path, JSON format and fail-on", () => {
  assert.deepEqual(buildCheckArgs({ baseRef: "HEAD", relativePath: "api/openapi.yaml" }), [
    "check",
    "HEAD:api/openapi.yaml",
    "api/openapi.yaml",
    "--format",
    "json",
    "--fail-on",
    "error",
  ]);
  assert.deepEqual(
    buildCheckArgs({ baseRef: "origin/main", relativePath: "openapi.yaml", failOn: "never" }),
    [
      "check",
      "origin/main:openapi.yaml",
      "openapi.yaml",
      "--format",
      "json",
      "--fail-on",
      "never",
    ]
  );
  assert.deepEqual(
    buildCheckArgs({ baseRef: "HEAD", relativePath: "api\\openapi.yaml", failOn: "warn" }),
    ["check", "HEAD:api/openapi.yaml", "api/openapi.yaml", "--format", "json", "--fail-on", "warn"]
  );
  assert.throws(() => buildCheckArgs({ baseRef: "HEAD", relativePath: "" }), /relative path/);
  assert.throws(
    () => buildCheckArgs({ baseRef: "HEAD", relativePath: "a.yaml", failOn: "sometimes" }),
    /unknown failOn/
  );
  assert.throws(() => buildCheckArgs({ baseRef: "--bad", relativePath: "a.yaml" }), /start with/);
});

test("buildFixArgs builds dry-run and write commands", () => {
  assert.deepEqual(
    buildFixArgs({ baseRef: "HEAD", relativePath: "api/openapi.yaml", dryRun: true }),
    ["fix", "HEAD:api/openapi.yaml", "api/openapi.yaml", "--dry-run"]
  );
  assert.deepEqual(
    buildFixArgs({
      baseRef: "HEAD",
      relativePath: "api/openapi.yaml",
      outPath: "/repo/api/openapi.yaml",
    }),
    ["fix", "HEAD:api/openapi.yaml", "api/openapi.yaml", "-o", "/repo/api/openapi.yaml"]
  );
  assert.throws(
    () => buildFixArgs({ baseRef: "HEAD", relativePath: "a.yaml", dryRun: false }),
    /output path/
  );
});

test("parseJsonReport parses the 0.18 JSON shape and normalizes fields", () => {
  const report = parseJsonReport(
    JSON.stringify({
      ok: false,
      fail_on: "never",
      summary: { total: 2, errors: 1, warnings: 1, accepted: 1, expired_blessings: 2 },
      findings: [
        {
          rule: "property-type-changed",
          severity: "error",
          path: "/users",
          method: "get",
          response: "200",
          field: "id",
          pointer: "/components/schemas/User/properties/id",
          subject: "GET /users response 200 property 'id' type changed",
          message: "Property 'id' changed type.",
        },
        {
          rule: "operation-removed",
          severity: "warning",
          path: "/old",
          method: "delete",
          subject: "DELETE /old removed",
          message: "Operation removed.",
        },
      ],
      accepted: [
        {
          rule: "response-removed",
          severity: "error",
          path: "/users",
          method: "get",
          response: "404",
          subject: "accepted",
          message: "accepted finding",
        },
      ],
    })
  );
  assert.equal(report.ok, false);
  assert.equal(report.failOn, "never");
  assert.deepEqual(report.summary, {
    total: 2,
    errors: 1,
    warnings: 1,
    accepted: 1,
    expiredBlessings: 2,
  });
  assert.equal(report.findings.length, 2);
  assert.equal(report.findings[0].severity, "error");
  assert.equal(report.findings[0].response, "200");
  assert.equal(report.findings[0].pointer, "/components/schemas/User/properties/id");
  assert.equal(report.findings[1].severity, "warning");
  assert.equal(report.findings[1].response, "");
  assert.equal(report.findings[1].field, "");
  assert.equal(report.accepted.length, 1);
  assert.equal(report.accepted[0].rule, "response-removed");
});

test("parseJsonReport fills summary counts when missing and accepts empty findings", () => {
  const report = parseJsonReport(
    JSON.stringify({
      ok: true,
      findings: [{ rule: "r", severity: "warning", message: "m" }],
    })
  );
  assert.equal(report.summary.total, 1);
  assert.equal(report.summary.errors, 0);
  assert.equal(report.summary.warnings, 1);
  assert.equal(report.summary.accepted, 0);
  assert.equal(report.summary.expiredBlessings, 0);
  assert.equal(report.findings[0].severity, "warning");
  assert.equal(report.failOn, null);
});

test("parseJsonReport rejects malformed reports", () => {
  assert.throws(() => parseJsonReport(""), /no output/);
  assert.throws(() => parseJsonReport("   \n"), /no output/);
  assert.throws(() => parseJsonReport("not json"), /invalid JSON/);
  assert.throws(() => parseJsonReport("[]"), /must be an object/);
  assert.throws(() => parseJsonReport('{"ok":true}'), /findings array/);
  assert.throws(() => parseJsonReport('{"findings":[{"severity":"error"}]}'), /rule id/);
  assert.throws(() => parseJsonReport('{"findings":[null]}'), /not an object/);
});

test("countWouldFix counts dry-run fix lines", () => {
  assert.equal(countWouldFix(""), 0);
  assert.equal(countWouldFix("No fixes needed; the revision already passes every rule.\n"), 0);
  assert.equal(
    countWouldFix(
      [
        "would fix: property-type-changed  GET /users response 200 property 'id' type changed (restore type)",
        "would fix: response-property-removed  GET /users response 200 property 'email' removed (restore property)",
        "2 fix(es) available; run without --dry-run and pass -o OUT to write the fixed spec.",
      ].join("\n")
    ),
    2
  );
});

test("looksLikeOpenApi detects YAML and JSON OpenAPI 3.x documents", () => {
  assert.equal(looksLikeOpenApi(YAML), true);
  assert.equal(looksLikeOpenApi('{\n  "openapi": "3.0.3",\n  "paths": {}\n}'), true);
  assert.equal(looksLikeOpenApi("\uFEFFopenapi: 3.1.0\npaths: {}\n"), true);
  assert.equal(looksLikeOpenApi("openapi: 2.0.0\npaths: {}\n"), false);
  assert.equal(looksLikeOpenApi("swagger: '2.0'\npaths: {}\n"), false);
  assert.equal(looksLikeOpenApi("name: not a spec\n"), false);
  assert.equal(looksLikeOpenApi(""), false);
  assert.equal(looksLikeOpenApi(null), false);
});

test("pointer escaping and parsing round-trip", () => {
  assert.equal(escapePointerSegment("/pets/{petId}"), "~1pets~1{petId}");
  assert.equal(escapePointerSegment("a~b/c"), "a~0b~1c");
  assert.deepEqual(pointerToSegments("/paths/~1users/get/responses/200"), [
    "paths",
    "/users",
    "get",
    "responses",
    "200",
  ]);
  assert.deepEqual(pointerToSegments("/a~0b/c~1d"), ["a~b", "c/d"]);
  assert.deepEqual(pointerToSegments(""), []);
  assert.deepEqual(pointerToSegments("/"), [""]);
});

test("locatePointer maps YAML schema and operation pointers to lines", () => {
  const lines = YAML.split("\n");
  const userPropertiesLine = lineAfter(lines, "    User:", "      properties:");
  const userIdLine = lineAfter(lines, "    User:", "        id:");
  const userEmailLine = lineAfter(lines, "    User:", "        email:");
  const responseIdLine = lineAfter(lines, "        \"200\":", "                  id:");
  const responsesLine = lineAfter(lines, "  /users:", "      responses:");
  const qTypeLine = lineAfter(lines, "        - name: q", "            type: string");

  const userId = locatePointer(YAML, "/components/schemas/User/properties/id");
  assert.deepEqual(userId, { line: userIdLine, character: 8, length: 2 });

  const responseId = locatePointer(
    YAML,
    "/paths/~1users/get/responses/200/content/application~1json/schema/properties/id"
  );
  assert.equal(responseId.line, responseIdLine);
  assert.equal(responseId.character, 18);

  const qType = locatePointer(YAML, "/paths/~1pets/get/parameters/2/schema/type");
  assert.equal(qType.line, qTypeLine);
  assert.equal(qType.character, 12);
  assert.equal(qType.length, 4);

  const email = locatePointer(YAML, "/components/schemas/User/properties/email");
  assert.equal(email.line, userEmailLine);

  // A removed property resolves to its deepest existing parent key instead of failing.
  const removed = locatePointer(YAML, "/components/schemas/User/properties/age");
  assert.ok(removed);
  assert.equal(removed.line, userPropertiesLine);

  // A removed response resolves to the responses key instead of a later path.
  const removedResponse = locatePointer(YAML, "/paths/~1users/get/responses/404");
  assert.ok(removedResponse);
  assert.equal(removedResponse.line, responsesLine);

  assert.equal(locatePointer(YAML, "/definitely/not/here/first"), null);
  assert.equal(locateFinding(YAML, { path: "", method: "" }).line, 0);
  assert.equal(userId.line, userIdLine);
});

test("locateFinding augments the pointer with the finding field when present", () => {
  const lines = YAML.split("\n");
  const userEmailLine = lineAfter(lines, "    User:", "        email:");
  const email = locateFinding(YAML, {
    pointer: "/components/schemas/User",
    field: "email",
    path: "/users",
    method: "get",
  });
  assert.equal(email.line, userEmailLine);
  assert.equal(email.character, 8);

  const qSchemaLine = lineAfter(lines, "        - name: q", "          schema:");
  const parameterSchema = locateFinding(YAML, {
    pointer: "/paths/~1pets/get/parameters/2/schema",
    field: "q",
    path: "/pets",
    method: "get",
  });
  assert.equal(parameterSchema.line, qSchemaLine);
});

test("candidatePointers orders field-qualified, direct, parent and operation pointers", () => {
  const candidates = candidatePointers({
    pointer: "/components/schemas/User",
    field: "email",
    path: "/users",
    method: "get",
    response: "200",
  });
  assert.equal(candidates[0], "/components/schemas/User/properties/email");
  assert.equal(candidates[1], "/components/schemas/User");
  assert.ok(candidates.includes("/components/schemas"));
  assert.ok(candidates.includes("/paths/~1users/get"));
  assert.ok(candidates.includes("/paths/~1users/get/responses/200"));

  const direct = candidatePointers({
    pointer: "/components/schemas/User/properties/id",
    field: "id",
  });
  assert.equal(direct[0], "/components/schemas/User/properties/id");
  assert.equal(new Set(direct).size, direct.length);
});

test("YAML arrays work with indented and indentless sequence items", () => {
  const indentless = [
    "openapi: 3.1.0",
    "paths:",
    "  /items:",
    "    get:",
    "      parameters:",
    "      - name: a",
    "        schema:",
    "          type: integer",
    "      - name: b",
    "        schema:",
    "          type: string",
    "",
  ].join("\n");
  const lines = indentless.split("\n");
  const hit = locatePointer(indentless, "/paths/~1items/get/parameters/1/schema/type");
  assert.equal(hit.line, lineAfter(lines, "      - name: b", "          type: string"));
  const outOfRange = locatePointer(indentless, "/paths/~1items/get/parameters/9/schema/type");
  assert.ok(outOfRange);
  assert.equal(outOfRange.line, lines.indexOf("      parameters:"));
});

test("JSON documents locate keys in pretty and compact forms", () => {
  const doc = {
    openapi: "3.1.0",
    paths: {
      "/pets": {
        get: {
          parameters: [
            { name: "limit", schema: { type: "integer" } },
            { name: "offset", schema: { type: "integer" } },
            { name: "q", schema: { type: "string" } },
          ],
        },
      },
    },
    components: {
      schemas: {
        User: {
          type: "object",
          properties: {
            id: { type: "string" },
            email: { type: "string" },
          },
        },
      },
    },
  };

  const pretty = JSON.stringify(doc, null, 2);
  const prettyLines = pretty.split("\n");
  const prettyId = locatePointer(pretty, "/components/schemas/User/properties/id");
  assert.ok(prettyId.line > 0);
  assert.match(prettyLines[prettyId.line], /"id":/);
  assert.equal(prettyLines[prettyId.line].indexOf('"id":'), prettyId.character);
  assert.equal(prettyId.length, 4);

  const thirdType = locatePointer(pretty, "/paths/~1pets/get/parameters/2/schema/type");
  assert.match(prettyLines[thirdType.line], /"type": "string"/);
  assert.ok(thirdType.line > prettyLines.findIndex((line) => line.includes('"q"')));

  const compact = JSON.stringify(doc);
  const compactId = locatePointer(compact, "/components/schemas/User/properties/id");
  assert.equal(compactId.line, 0);
  assert.equal(compactId.character, compact.indexOf('"id":'));
  assert.equal(compactId.length, 4);

  // Removed key falls back to the deepest existing parent key.
  const removed = locatePointer(pretty, "/components/schemas/User/properties/age");
  assert.ok(removed);
  assert.match(prettyLines[removed.line], /"properties":/);
});

test("locatePointer handles unquoted numeric response keys in YAML", () => {
  const yaml = [
    "paths:",
    "  /users:",
    "    get:",
    "      responses:",
    "        200:",
    "          description: ok",
    "",
  ].join("\n");
  const lines = yaml.split("\n");
  const hit = locatePointer(yaml, "/paths/~1users/get/responses/200/description");
  assert.equal(hit.line, lines.indexOf("          description: ok"));
});

test("buildDiagnosticData maps errors and warnings with rule id and message", () => {
  const report = parseJsonReport(
    JSON.stringify({
      ok: false,
      fail_on: "error",
      summary: { total: 2, errors: 1, warnings: 1, accepted: 0, expired_blessings: 0 },
      findings: [
        {
          rule: "property-type-changed",
          severity: "error",
          path: "/users",
          method: "get",
          response: "200",
          field: "id",
          pointer: "/components/schemas/User/properties/id",
          subject: "GET /users response 200 property 'id' type changed",
          message: "Property 'id' changed type from string to integer.",
        },
        {
          rule: "parameter-required-added",
          severity: "warning",
          path: "/users",
          method: "get",
          field: "email",
          pointer: "/components/schemas/User",
          subject: "GET /users parameter 'email' is now required",
          message: "Parameter 'email' is required now.",
        },
      ],
      accepted: [],
    })
  );
  const lines = YAML.split("\n");
  const userIdLine = lineAfter(lines, "    User:", "        id:");
  const userEmailLine = lineAfter(lines, "    User:", "        email:");

  const data = buildDiagnosticData(report, YAML);
  assert.equal(data.length, 2);
  assert.equal(
    data[0].message,
    "property-type-changed: Property 'id' changed type from string to integer."
  );
  assert.equal(data[0].severity, "error");
  assert.equal(data[0].code, "property-type-changed");
  assert.equal(data[0].range.start.line, userIdLine);
  assert.equal(data[0].range.start.character, 8);
  assert.equal(data[0].range.end.line, userIdLine);
  assert.equal(data[0].range.end.character, 10);

  assert.equal(
    data[1].message,
    "parameter-required-added: Parameter 'email' is required now."
  );
  assert.equal(data[1].severity, "warning");
  assert.equal(data[1].code, "parameter-required-added");
  assert.equal(data[1].range.start.line, userEmailLine);
});

test("buildDiagnosticData falls back to line 0 when nothing matches", () => {
  const report = parseJsonReport(
    JSON.stringify({
      ok: false,
      findings: [
        {
          rule: "operation-removed",
          severity: "error",
          subject: "DELETE /old removed",
          message: "Operation removed.",
        },
      ],
    })
  );
  const data = buildDiagnosticData(report, "openapi: 3.1.0\npaths: {}\n");
  assert.equal(data.length, 1);
  assert.deepEqual(data[0].range, {
    start: { line: 0, character: 0 },
    end: { line: 0, character: 1 },
  });
  assert.equal(data[0].message, "operation-removed: Operation removed.");
  assert.deepEqual(buildDiagnosticData({}, YAML), []);
});

test("toPosixPath converts separators", () => {
  assert.equal(toPosixPath("api\\openapi.yaml"), "api/openapi.yaml");
  assert.equal(toPosixPath("api/openapi.yaml"), "api/openapi.yaml");
});

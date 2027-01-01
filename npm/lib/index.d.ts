export interface Finding {
  rule: string;
  severity: "error" | "warning";
  path: string;
  method: string;
  response?: string;
  field?: string;
  pointer?: string;
  subject: string;
  message: string;
}

export interface Summary {
  total: number;
  errors: number;
  warnings: number;
  accepted: number;
  expired_blessings: number;
}

export interface Report {
  schemaVersion: 1;
  ok: boolean;
  fail_on: "error" | "warn" | "never";
  summary: Summary;
  findings: Finding[];
  accepted: Finding[];
  error?: string;
}

export interface RuleInfo {
  id: string;
  title: string;
  severity: "error" | "warning";
  what: string;
  why: string;
  fix: string;
  example: string;
}

export declare const version: string;

export declare class BloodOAS {
  constructor(exports: WebAssembly.Exports);
  checkJson(baseText: string, revisionText: string): string;
  check(baseText: string, revisionText: string): Report;
  fix(baseText: string, revisionText: string): string;
  rules(): RuleInfo[];
}

export declare function fromExports(exports: WebAssembly.Exports): BloodOAS;
export declare function fromBytes(source: ArrayBuffer | Uint8Array): Promise<BloodOAS>;

/** Node.js: load the bundled wasm module once and return the API object. */
export declare function load(): BloodOAS;
export declare function checkJson(baseText: string, revisionText: string): string;
export declare function check(baseText: string, revisionText: string): Report;
export declare function fix(baseText: string, revisionText: string): string;
export declare function rules(): RuleInfo[];

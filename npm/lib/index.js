// Node.js entry: loads dist/bloodoas.wasm synchronously from the package directory.

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { BloodOAS, version, fromBytes } from "./core.js";

export { BloodOAS, version, fromBytes };

let cached = null;

/// Instantiate the bundled wasm module once and return the API object.
export function load() {
  if (!cached) {
    const here = dirname(fileURLToPath(import.meta.url));
    const bytes = readFileSync(join(here, "..", "dist", "bloodoas.wasm"));
    const module = new WebAssembly.Module(bytes);
    const instance = new WebAssembly.Instance(module, {});
    cached = new BloodOAS(instance.exports);
  }
  return cached;
}

export function checkJson(baseText, revisionText) {
  return load().checkJson(baseText, revisionText);
}

export function check(baseText, revisionText) {
  return load().check(baseText, revisionText);
}

export function fix(baseText, revisionText) {
  return load().fix(baseText, revisionText);
}

export function rules() {
  return load().rules();
}

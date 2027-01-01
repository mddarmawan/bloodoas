// Shared WASM wrapper for Node.js and browsers.

const encoder = new TextEncoder();
const decoder = new TextDecoder();

export const version = "0.13.1";

export class BloodOAS {
  constructor(exports) {
    this.exports = exports;
    if (typeof exports.__wasm_call_ctors === "function") {
      exports.__wasm_call_ctors();
    }
  }

  _alloc(bytes) {
    const size = bytes.length || 1;
    const ptr = this.exports.blood_alloc(size, 16) >>> 0;
    if (!ptr) throw new Error("bloodoas: wasm allocation failed");
    if (bytes.length) {
      new Uint8Array(this.exports.memory.buffer, ptr, bytes.length).set(bytes);
    }
    return { ptr, size, len: bytes.length };
  }

  _free(alloc) {
    this.exports.blood_free(alloc.ptr, alloc.size);
  }

  _callWithInputs(name, inputs) {
    const allocs = inputs.map((text) => this._alloc(encoder.encode(text)));
    try {
      let capacity = 65536;
      for (let attempt = 0; attempt < 8; attempt++) {
        const out = this._alloc(new Uint8Array(capacity));
        const args = [];
        for (const a of allocs) {
          args.push(a.ptr, a.len);
        }
        args.push(out.ptr, out.size);
        const written = this.exports[name](...args);
        if (written >= 0) {
          const bytes = new Uint8Array(this.exports.memory.buffer, out.ptr, written);
          const result = decoder.decode(bytes);
          this._free(out);
          return result;
        }
        this._free(out);
        capacity = -written;
      }
      throw new Error("bloodoas: output buffer kept growing");
    } finally {
      for (const a of allocs) this._free(a);
    }
  }

  _callSimple(name) {
    let capacity = 65536;
    for (let attempt = 0; attempt < 8; attempt++) {
      const out = this._alloc(new Uint8Array(capacity));
      const written = this.exports[name](out.ptr, out.size);
      if (written >= 0) {
        const bytes = new Uint8Array(this.exports.memory.buffer, out.ptr, written);
        const result = decoder.decode(bytes);
        this._free(out);
        return result;
      }
      this._free(out);
      capacity = -written;
    }
    throw new Error("bloodoas: output buffer kept growing");
  }

  /// Report JSON string for two OpenAPI texts (same shape as `bloodoas check --json`).
  checkJson(baseText, revisionText) {
    return this._callWithInputs("bloodoas_check_json", [String(baseText), String(revisionText)]);
  }

  /// Parsed report object with `ok`, `fail_on`, `summary`, `findings` and `accepted`.
  check(baseText, revisionText) {
    return JSON.parse(this.checkJson(baseText, revisionText));
  }

  /// Backward-compatible revision YAML, or `""` when either spec cannot be parsed.
  fix(baseText, revisionText) {
    return this._callWithInputs("bloodoas_fix_yaml", [String(baseText), String(revisionText)]);
  }

  /// Rules catalogue: id, title, severity, what, why, fix and example for every rule.
  rules() {
    return JSON.parse(this._callSimple("bloodoas_rules_json"));
  }
}

export function fromExports(exports) {
  return new BloodOAS(exports);
}

/// Instantiate from raw wasm bytes or an ArrayBuffer (works in browsers and Node).
export async function fromBytes(source) {
  const bytes = source instanceof ArrayBuffer ? source : source.buffer.slice(source.byteOffset, source.byteOffset + source.byteLength);
  const { instance } = await WebAssembly.instantiate(bytes, {});
  return new BloodOAS(instance.exports);
}

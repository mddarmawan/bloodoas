// Browser entry: no Node imports. Fetch the wasm file and call load(url).

import { BloodOAS, version, fromBytes } from "./core.js";

export { BloodOAS, version, fromBytes };

/// Fetch `url` (default `./bloodoas.wasm`) and instantiate it.
export async function load(url = "./bloodoas.wasm") {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`bloodoas: failed to fetch ${url} (${response.status})`);
  if (typeof WebAssembly.instantiateStreaming === "function") {
    try {
      const { instance } = await WebAssembly.instantiateStreaming(response, {});
      return new BloodOAS(instance.exports);
    } catch {
      // Fall through to arrayBuffer instantiation when the server sends a non-wasm MIME type.
    }
  }
  const { instance } = await WebAssembly.instantiate(await response.arrayBuffer(), {});
  return new BloodOAS(instance.exports);
}

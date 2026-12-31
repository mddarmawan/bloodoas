export { BloodOAS, version, fromBytes } from "./index.js";
import type { BloodOAS } from "./index.js";

/** Fetch `url` (default `./bloodoas.wasm`) and instantiate it. */
export declare function load(url?: string): Promise<BloodOAS>;

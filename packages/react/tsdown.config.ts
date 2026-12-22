import { defineConfig } from "tsdown";

export default defineConfig({
  entry: ["src/index.ts"],
  format: ["esm", "cjs"],
  dts: true,
  clean: true,
  target: "es2019",
  platform: "neutral",
  deps: { neverBundle: ["react", "react/jsx-runtime"] },
});

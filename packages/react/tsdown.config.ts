import { defineConfig } from "tsdown";

export default defineConfig({
  entry: ["src/index.ts"],
  format: ["esm", "cjs"],
  dts: true,
  clean: true,
  target: "es2019",
  platform: "neutral",
  external: ["react", "react/jsx-runtime"],
});

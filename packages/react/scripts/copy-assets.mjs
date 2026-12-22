// Copies fonts, SVGs, CSS, metadata and the licence into the package's dist/ after tsup has run.
import { cpSync, copyFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const pkg = join(dirname(fileURLToPath(import.meta.url)), "..");
const root = join(pkg, "..", "..");
const kit = join(root, "dist");
const out = join(pkg, "dist");
mkdirSync(out, { recursive: true });
cpSync(join(kit, "fonts"), join(out, "fonts"), { recursive: true });
cpSync(join(kit, "svg"), join(out, "svg"), { recursive: true });
cpSync(join(pkg, "build-css"), out, { recursive: true });
copyFileSync(join(kit, "rrr-flag-kit.json"), join(out, "flags.json"));
copyFileSync(join(root, "LICENSE"), join(pkg, "LICENSE"));
console.log("assets copied to dist/");

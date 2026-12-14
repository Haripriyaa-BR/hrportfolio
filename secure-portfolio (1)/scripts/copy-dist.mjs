import { cpSync, rmSync, existsSync } from "node:fs";
import { resolve } from "node:path";
const root = resolve(import.meta.dirname, "..");
const from = resolve(root, "frontend", "dist");
const to = resolve(root, "dist");
if (!existsSync(from)) { console.error("frontend/dist not found"); process.exit(1); }
rmSync(to, { recursive: true, force: true });
cpSync(from, to, { recursive: true });
console.log("Copied frontend/dist -> dist");
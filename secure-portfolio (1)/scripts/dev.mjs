// Cross-platform helper for running the project WITHOUT Docker (development mode only).
//   node scripts/dev.mjs setup | backend | test
import { spawnSync, spawn } from "node:child_process";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { randomBytes } from "node:crypto";
import { join, resolve } from "node:path";

const root = resolve(import.meta.dirname, "..");
const backend = join(root, "backend");
const win = process.platform === "win32";
const venvPy = win ? join(root, ".venv", "Scripts", "python.exe") : join(root, ".venv", "bin", "python");

function run(cmd, args, opts = {}) {
  const r = spawnSync(cmd, args, { stdio: "inherit", shell: false, ...opts });
  if (r.status !== 0) {
    console.error(`\nCommand failed: ${cmd} ${args.join(" ")}`);
    process.exit(r.status ?? 1);
  }
}

function findPython() {
  for (const [cmd, args] of [["python", []], ["py", ["-3"]], ["python3", []]]) {
    const r = spawnSync(cmd, [...args, "-c", "import sys;print(sys.version_info[:2]>=(3,11))"], { encoding: "utf8" });
    if (r.status === 0 && r.stdout.trim() === "True") return [cmd, args];
  }
  console.error("Python 3.11 or newer was not found. Install it from python.org (tick 'Add python.exe to PATH').");
  process.exit(1);
}

function devEnv() {
  const secretFile = join(root, ".dev-secret");
  if (!existsSync(secretFile)) writeFileSync(secretFile, randomBytes(48).toString("hex"));
  return {
    ...process.env,
    DATABASE_URL: process.env.DATABASE_URL ?? "sqlite+pysqlite:///" + join(root, "dev.db").replaceAll("\\", "/"),
    REDIS_URL: process.env.REDIS_URL ?? "memory://",
    SECRET_KEY: readFileSync(secretFile, "utf8").trim(),
    ALLOWED_ORIGINS: "http://localhost:5173,http://127.0.0.1:5173",
    COOKIE_SECURE: "false",
    UPLOAD_DIR: join(root, "dev-uploads"),
    PYTHONDONTWRITEBYTECODE: "1",
  };
}

const task = process.argv[2];

if (task === "setup") {
  const [py, pyArgs] = findPython();
  if (!existsSync(venvPy)) run(py, [...pyArgs, "-m", "venv", join(root, ".venv")]);
  run(venvPy, ["-m", "pip", "install", "--quiet", "--upgrade", "pip"]);
  run(venvPy, ["-m", "pip", "install", "-r", join(backend, "requirements-dev.txt")]);
  run(win ? "npm.cmd" : "npm", ["--prefix", "frontend", "install"], { cwd: root, shell: win });
  console.log("\nSetup complete. Start the site with:  npm run dev");
} else if (task === "backend") {
  if (!existsSync(venvPy)) { console.error("Run `npm run setup` first."); process.exit(1); }
  const env = devEnv();
  run(venvPy, ["-m", "alembic", "upgrade", "head"], { cwd: backend, env });
  const p = spawn(venvPy, ["-m", "uvicorn", "app.main:app", "--reload", "--host", "127.0.0.1", "--port", "8000"], { cwd: backend, env, stdio: "inherit" });
  p.on("exit", (c) => process.exit(c ?? 0));
} else if (task === "test") {
  if (!existsSync(venvPy)) { console.error("Run `npm run setup` first."); process.exit(1); }
  run(venvPy, ["-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"], { cwd: backend, env: { ...process.env, PYTHONDONTWRITEBYTECODE: "1" } });
} else {
  console.error("Usage: node scripts/dev.mjs setup | backend | test");
  process.exit(1);
}

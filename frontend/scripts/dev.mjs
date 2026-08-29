import { spawn } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT = path.resolve(__dirname, "..");

const children = new Set();
let shuttingDown = false;

function start(label, scriptPath, args = []) {
  const absoluteScript = path.isAbsolute(scriptPath)
    ? scriptPath
    : path.join(ROOT, scriptPath);

  console.log(`[dev] Starting ${label}...`);

  // Use the current Node executable directly. This avoids Windows
  // npm.cmd/cmd.exe spawn issues such as `spawn EINVAL` on newer Node versions.
  const child = spawn(process.execPath, [absoluteScript, ...args], {
    cwd: ROOT,
    env: { ...process.env },
    stdio: "inherit",
    windowsHide: false,
  });

  children.add(child);

  child.on("error", (error) => {
    console.error(`[dev] ${label} failed to start:`);
    console.error(error);
    shutdown(1);
  });

  child.on("exit", (code, signal) => {
    children.delete(child);

    if (shuttingDown) return;

    if (signal) {
      console.error(`[dev] ${label} stopped by signal ${signal}.`);
      shutdown(1);
      return;
    }

    if (code !== 0) {
      console.error(`[dev] ${label} exited with code ${code}.`);
      shutdown(code ?? 1);
    }
  });

  return child;
}

function shutdown(exitCode = 0) {
  if (shuttingDown) return;
  shuttingDown = true;

  for (const child of children) {
    try {
      if (!child.killed) child.kill();
    } catch {
      // Best-effort cleanup only.
    }
  }

  setTimeout(() => process.exit(exitCode), 100);
}

console.log("Starting SMEGROW BFF + React/Vite UI...");

start("SMEGROW BFF", "server/index.js");
start("React/Vite UI", "node_modules/vite/bin/vite.js");

process.on("SIGINT", () => shutdown(0));
process.on("SIGTERM", () => shutdown(0));
process.on("uncaughtException", (error) => {
  console.error(error);
  shutdown(1);
});
process.on("unhandledRejection", (error) => {
  console.error(error);
  shutdown(1);
});

import { defineConfig } from "@playwright/test";
import { fileURLToPath } from "node:url";
const root = fileURLToPath(new URL("../", import.meta.url));
export default defineConfig({
  testDir: "./tests",
  workers: 1,
  retries: 0,
  timeout: 45000,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:8798",
    viewport: { width: 1440, height: 1050 },
    reducedMotion: "reduce",
    launchOptions: { chromiumSandbox: process.env.GITHUB_ACTIONS !== "true" },
  },
  webServer: {
    command: ".venv/bin/python scripts/demo_stack.py",
    cwd: root,
    url: "http://127.0.0.1:8798/api/health",
    reuseExistingServer: process.env.DIRECTORYGATE_REUSE === "1",
    gracefulShutdown: { signal: "SIGTERM", timeout: 20000 },
    timeout: 150000,
  },
});

import { defineConfig } from "@playwright/test";
import { tmpdir } from "node:os";
import { join } from "node:path";
const db = join(tmpdir(), "nirmaan-qa-" + process.pid + ".db").replaceAll(
  "\\",
  "/",
);
export default defineConfig({
  testDir: "./tests",
  testMatch: "**/*.spec.mjs",
  workers: 1,
  timeout: 90000,
  outputDir: join(tmpdir(), "nirmaan-browser-results"),
  use: {
    baseURL: "http://127.0.0.1:8173",
    channel: process.env.NIRMAAN_BROWSER || "chrome",
  },
  webServer: [
    {
      command:
        (process.platform === "win32"
          ? ".\\.venv\\Scripts\\python.exe"
          : ".venv/bin/python") +
        " -m uvicorn app.main:app --host 127.0.0.1 --port 8174",
      cwd: "../backend",
      url: "http://127.0.0.1:8174/health",
      env: { DATABASE_URL: "sqlite:///" + db },
      timeout: 120000,
    },
    {
      command: "npm run dev -- --host 127.0.0.1 --port 8173 --strictPort",
      url: "http://127.0.0.1:8173",
      env: { NIRMAAN_API_PROXY: "http://127.0.0.1:8174" },
    },
  ],
});

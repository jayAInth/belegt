import { defineConfig, devices } from "@playwright/test";

const port = Number(process.env.E2E_PORT ?? 4942);
const settings = {
  LLM_BASE_URL: `http://127.0.0.1:${port + 1}/v1`,
  LLM_API_KEY: "not-a-key",
  LLM_MODEL: "fake",
  LIMIT_PER_VISITOR: "3",
  LIMIT_PER_DAY: "500",
  // Counting in memory is fine for one local server. A public site must set QUOTA_TABLE instead.
  QUOTA_MEMORY_OK: "1",
  LIVE_SECRET: "test-secret-for-the-browser-tests-only",
};

/** Runs against the finished build (`npm run build` first) and a stand-in for the AI service. */
export default defineConfig({
  testDir: "tests/e2e",
  forbidOnly: Boolean(process.env.CI),
  retries: 0,
  workers: 2,
  reporter: [["list"]],
  use: { baseURL: `http://localhost:${port}`, trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "phone", use: { ...devices["Pixel 7"], viewport: { width: 360, height: 740 } } },
  ],
  webServer: [
    { command: "node tests/e2e/fake-ai.mjs", port: port + 1, env: { PORT: String(port + 1) } },
    { command: `npx next start -p ${port}`, port, env: settings },
    { command: `npx next start -p ${port + 2}`, port: port + 2, env: { ...settings, LLM_API_KEY: "" } },
  ],
});

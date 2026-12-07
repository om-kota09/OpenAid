import { defineConfig, devices } from "@playwright/test";

const apiDir = "../api";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  retries: 0,
  reporter: [["list"]],
  use: { baseURL: "http://localhost:3000", trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } } },
    { name: "mobile", use: { ...devices["Desktop Chrome"], viewport: { width: 375, height: 800 }, isMobile: false } },
  ],
  webServer: [
    {
      // Real FastAPI + PostgreSQL; the database must be migrated and seeded (see docs/OPERATIONS.md).
      command: `cd ${apiDir} && OPENAID_SEARCH_RATE_PER_MINUTE=1000 OPENAID_ASSISTANT_RATE_PER_MINUTE=1000 uvicorn openaid_api.main:app --port 8000`,
      url: "http://localhost:8000/health/ready",
      reuseExistingServer: true,
    },
    { command: "npm run start -- -p 3000", url: "http://localhost:3000/en", reuseExistingServer: true },
  ],
});

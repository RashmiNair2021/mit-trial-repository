import { defineConfig } from "@playwright/test";

// Runs against a live stack: backend on :8000 (seeded with demo data) and Vite on :5173.
// Start both first (see docs/INSTALL_WINDOWS.md), or set E2E_BASE_URL to a deployed instance.
export default defineConfig({
  testDir: "e2e",
  timeout: 60_000,
  retries: 0,
  use: {
    baseURL: process.env.E2E_BASE_URL || "http://127.0.0.1:5173",
    trace: "off",
    launchOptions: process.env.PW_CHROMIUM_PATH ? { executablePath: process.env.PW_CHROMIUM_PATH } : {},
  },
  reporter: [["list"]],
});

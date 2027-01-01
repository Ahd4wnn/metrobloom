import { defineConfig } from "@playwright/test";

// The tests bring their own MetroBloom: a fresh database, sample plants, a pretend Razorpay, and this website on port 5174.
const reuse = !!process.env.KEEP;
export default defineConfig({
  testDir: "e2e", globalSetup: process.env.NOSETUP ? undefined : "./e2e/setup.ts", fullyParallel: true, workers: 4, reporter: "line",
  use: { baseURL: "http://localhost:5174", channel: "chrome", reducedMotion: "reduce" },
  webServer: [
    { command: "uv run python tests/e2e_server.py", cwd: "../backend", url: "http://127.0.0.1:8001/healthz", reuseExistingServer: reuse, timeout: 60_000 },
    { command: "npm run dev -- --port 5174 --strictPort", url: "http://localhost:5174/policies/terms", reuseExistingServer: reuse, env: { API_URL: "http://127.0.0.1:8001", VITE_CACHE: "node_modules/.vite-e2e", SITE_ORIGIN: "http://localhost:5174" }, timeout: 60_000 },
  ],
});

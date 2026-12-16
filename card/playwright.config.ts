import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "tests",
  timeout: 5_000,
  expect: { timeout: 2_000 },
  forbidOnly: !!process.env.CI,
  projects: [
    { name: "Android", use: devices["Pixel 7"] },
    { name: "iPhone", use: devices["iPhone 15"] },
  ],
});

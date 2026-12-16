import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "tests",
  expect: { timeout: 2_000 },
  forbidOnly: !!process.env.CI,
  // Short, so that a missing element is noticed quickly. The limit for a whole test is
  // left as it is, since a browser can take long to start on GitHub.
  use: { actionTimeout: 5_000 },
  projects: [
    { name: "Android", use: devices["Pixel 7"] },
    { name: "iPhone", use: devices["iPhone 15"] },
  ],
});

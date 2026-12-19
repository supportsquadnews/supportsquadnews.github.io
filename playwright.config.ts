import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  testMatch: "**/*.spec.ts",
  workers: 2,
  use: { baseURL: "http://127.0.0.1:4176" },
  webServer: {
    command:
      "npm run preview -- --port 4176 --host 127.0.0.1 --strictPort --bypass-lock",
    url: "http://127.0.0.1:4176",
  },
});

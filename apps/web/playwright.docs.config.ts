import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// Screenshots for the documentation (not tests): pnpm --filter web docs:shots → docs/assets/screenshots/
export default defineConfig({
  ...base,
  testDir: "./docs-shots",
  retries: 0,
  reporter: "list",
  use: { ...base.use, viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 },
});

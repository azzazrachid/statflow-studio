import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// Multi-agent configuration (Stage 3, Preview) on the real engine: mode, automatic setup from this PC,
// presets, a model per agent, the estimate, and /debate following the saved mode.
const ENGINE = process.env.STATFLOW_ENGINE_URL ?? "http://127.0.0.1:8765";

test.beforeEach(async ({ page, request }) => {
  await request.put(`${ENGINE}/api/guide/settings`, {
    data: { provider: "off", ai_mode: "single", agents_preset: "balanced", agent_models: {} },
  });
  await page.addInitScript(() => {
    localStorage.setItem("statflow.wizardDone", "1");
    localStorage.setItem("statflow.firstResultShown", "1");
  });
  await page.goto("/");
  await page.getByTestId("home-template").click();
  await page.getByTestId("template-compare_groups").click();
  await expect(page.locator('[data-testid="node-ttest"] [data-testid^="badge-"]')).toHaveText(
    /Done|Up to date|Check warnings/,
    { timeout: 30_000 },
  );
});

test.afterEach(async ({ request }) => {
  await request.put(`${ENGINE}/api/guide/settings`, {
    data: { provider: "off", ai_mode: "single", agents_preset: "balanced", agent_models: {} },
  });
});

test("single mode: /debate says only the rules spoke", async ({ page }) => {
  await page.keyboard.press("Control+l");
  await page.getByTestId("guide-question").fill("/debate Does tutoring cause better final grades?");
  await page.getByTestId("guide-ask").click();
  const card = page.getByTestId("recommendation-card");
  await expect(card).toBeVisible({ timeout: 30_000 });
  await expect(card.getByTestId("debate-mode-note")).toContainText("Multi-agent mode is off");
});

test("settings: mode, auto setup, presets, a model per agent, estimate", async ({ page, request }) => {
  await page.keyboard.press("Control+l");
  await page.getByTestId("assistant-settings").click();
  const dialog = page.getByTestId("ai-settings");
  await expect(dialog).toBeVisible();

  await dialog.getByTestId("auto-run").click();
  const auto = dialog.getByTestId("auto-result");
  await expect(auto).toContainText(/GB memory/, { timeout: 30_000 });
  await expect(auto.getByTestId("auto-apply")).toBeVisible();

  await dialog.getByTestId("ai-mode-multi").click();
  await expect(dialog.getByTestId("ai-mode-multi")).toBeChecked();
  await expect(dialog.getByTestId("agents-settings")).toBeVisible();
  await dialog.getByTestId("provider-ollama").click();
  await expect(dialog.getByTestId("provider-ollama")).toBeChecked();
  await dialog.getByTestId("preset-fast").click();
  await expect(dialog.getByTestId("preset-fast")).toBeChecked();
  await expect(dialog.getByTestId("role-provider-data_analyst")).toHaveCount(0);
  await dialog.getByTestId("role-provider-critical_reviewer").selectOption("off");
  const estimate = dialog.getByTestId("agents-estimate");
  await expect(estimate).toContainText("1 model calls at most".replace("1 model", "2 model"), {
    timeout: 15_000,
  });
  const saved = await (await request.get(`${ENGINE}/api/guide/settings`)).json();
  expect(saved.ai_mode).toBe("multi");
  expect(saved.agents_preset).toBe("fast");
  expect(saved.agent_models).toEqual({ critical_reviewer: { provider: "off", model: "" } });

  const axe = await new AxeBuilder({ page }).include('[data-testid="ai-settings"]').analyze();
  expect(axe.violations.filter((v) => ["serious", "critical"].includes(v.impact ?? ""))).toEqual([]);
});

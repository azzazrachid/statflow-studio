import { resolve } from "node:path";
import { expect, test, type Page } from "@playwright/test";

const OUT = resolve(import.meta.dirname, "../../../docs/assets/screenshots");
const ENGINE = process.env.STATFLOW_ENGINE_URL ?? "http://127.0.0.1:8765";

async function sample(page: Page) {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript(() => {
    localStorage.setItem("statflow.wizardDone", "1");
    localStorage.setItem("statflow.firstResultShown", "1");
    localStorage.setItem("statflow.inspectorWide", "0");
    localStorage.setItem("statflow.dock", JSON.stringify({ open: true, tab: "assistant", height: 380 }));
  });
  await page.goto("/");
  await page.getByTestId("home-sample").click();
  await page
    .getByText("Data loaded: students.csv")
    .waitFor({ state: "detached", timeout: 10_000 })
    .catch(() => {});
  await expect(page.locator('[data-testid^="node-describe"] [data-testid^="badge-"]').first()).toBeVisible();
}

test.afterAll(async ({ request }) => {
  await request.put(`${ENGINE}/api/guide/settings`, { data: { provider: "off" } });
});

test("assistant in the dock (AI off)", async ({ page, request }) => {
  await request.put(`${ENGINE}/api/guide/settings`, { data: { provider: "off" } });
  await sample(page);
  await page.keyboard.press("Control+l");
  await page
    .getByTestId("guide-question")
    .fill("Do students who attended tutoring obtain better final grades?");
  await page.getByTestId("guide-ask").click();
  await expect(page.getByTestId("plan-card")).toBeVisible();
  await page.waitForTimeout(400);
  await page.screenshot({ path: `${OUT}/assistant-dock.png` });
});

test("model bar with a local model", async ({ page, request }) => {
  // the real local Ollama of the machine taking the screenshot; skipped when it is not running
  const tags = await request.get("http://127.0.0.1:11434/api/tags").catch(() => null);
  test.skip(!tags?.ok(), "Ollama is not running");
  const names = ((await tags!.json()) as { models: { name: string }[] }).models.map((m) => m.name);
  test.skip(!names.length, "no local model");
  await request.put(`${ENGINE}/api/guide/settings`, {
    data: { provider: "ollama", ollama_url: "http://127.0.0.1:11434", ollama_model: names[0] },
  });
  await sample(page);
  await expect(page.getByTestId("provider-status")).toHaveAttribute("data-status", /connected|slow/);
  await expect(page.getByTestId("context-window")).toBeVisible();
  await page.getByTestId("model-bar").screenshot({ path: `${OUT}/assistant-model-bar.png` });
  await page.getByTestId("guide-panel").getByLabel("AI settings").click();
  await expect(page.getByTestId("local-models")).toBeVisible();
  await expect(page.getByTestId("local-models")).not.toContainText("?");
  await page.getByTestId("ai-settings").screenshot({ path: `${OUT}/ai-settings-local.png` });
});

test("issues tab", async ({ page }) => {
  await sample(page);
  await page.locator('[data-testid^="node-read"]').first().click();
  await page.locator("body").press("Control+k");
  await page.getByTestId("command-palette").locator("input").fill("Compare two groups (t-test)");
  await page.keyboard.press("Enter");
  await page.getByTestId("dock-tab-issues").click();
  await expect(page.getByTestId("issues-list").locator('li[data-kind="validation"]')).toHaveCount(2);
  await expect(page.getByTestId("issues-list").locator("li")).toHaveCount(2);
  await page.screenshot({ path: `${OUT}/dock-issues.png` });
});

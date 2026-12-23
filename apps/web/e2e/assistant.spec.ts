import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { setLanguage, toggleTheme } from "./toolbar";

// Stage 4: the bottom dock, the assistant in AI-off mode, provider switching and the Issues/Data tabs.
const ENGINE = process.env.STATFLOW_ENGINE_URL ?? "http://127.0.0.1:8765";
const QUESTION = "Do students who attended tutoring obtain better final grades?";

test.beforeEach(async ({ page, request }) => {
  await request.put(`${ENGINE}/api/guide/settings`, { data: { provider: "off" } });
  await page.addInitScript(() => {
    localStorage.setItem("statflow.wizardDone", "1");
    localStorage.setItem("statflow.firstResultShown", "1");
  });
});

test.afterAll(async ({ request }) => {
  await request.put(`${ENGINE}/api/guide/settings`, {
    data: { provider: "off", ollama_url: "http://127.0.0.1:11434" },
  });
});

async function sample(page: Page) {
  await page.goto("/");
  await page.getByTestId("home-sample").click();
  await expect(page.locator('[data-testid^="node-describe"] [data-testid^="badge-"]').first()).toBeVisible();
}

test("AI-off assistant in the dock: Ctrl+L, a plan card, and Ctrl+J remembered", async ({ page }) => {
  await sample(page);
  await page.keyboard.press("Control+l");
  await expect(page.getByTestId("guide-question")).toBeFocused();
  await expect(page.getByTestId("assistant-mode")).toHaveAttribute("data-mode", "off");
  await expect(page.getByTestId("provider-status")).toHaveAttribute("data-status", "off");
  await page.getByTestId("guide-question").fill(QUESTION);
  await page.getByTestId("guide-ask").click();
  await expect(page.getByTestId("guide-message")).toContainText("observational");
  await expect(page.getByTestId("plan-card")).toBeVisible();
  await page.getByTestId("guide-approve").click();
  await expect(page.getByTestId("guide-message")).toContainText(/Cohen's d|d = /);

  await page.mouse.click(5, 300); // leave the text box so the shortcut is not typed
  await page.keyboard.press("Control+j");
  await expect(page.getByTestId("dock")).toHaveAttribute("data-open", "false");
  await page.reload();
  await expect(page.getByTestId("dock")).toHaveAttribute("data-open", "false");
  await page.keyboard.press("Control+j");
  await expect(page.getByTestId("dock")).toHaveAttribute("data-open", "true");
});

test("switching to an unreachable model keeps the conversation and falls back to the rules", async ({
  page,
  request,
}) => {
  await request.put(`${ENGINE}/api/guide/settings`, { data: { ollama_url: "http://127.0.0.1:9" } });
  await sample(page);
  await page.getByTestId("guide-toggle").click();
  await page.getByTestId("guide-question").fill(QUESTION);
  await page.getByTestId("guide-ask").click();
  await expect(page.getByTestId("guide-message")).toContainText("observational");

  await page.getByTestId("provider-select").selectOption("ollama");
  await expect(page.getByTestId("provider-status")).toHaveAttribute("data-status", "offline");
  await expect(page.getByTestId("assistant-mode")).toHaveAttribute("data-mode", "parser");
  await page.getByTestId("guide-question").fill("And by gender?");
  await page.getByTestId("guide-ask").click();
  await expect(page.getByTestId("assistant-error")).toHaveAttribute("data-code", "offline");
  await expect(page.getByTestId("assistant-fix")).toBeVisible();
  // both questions are still there
  await expect(page.getByText(QUESTION)).toBeVisible();
  await expect(page.getByText("And by gender?")).toBeVisible();
  // the canvas was not changed by the failed provider
  await expect(page.locator('[data-testid^="node-"][data-testid*="t_test"]')).toHaveCount(0);
});

test("Data and Issues tabs, and layout presets", async ({ page }) => {
  await sample(page);
  await page.locator('[data-testid^="node-read"]').first().click();
  await page.getByTestId("dock-tab-data").click();
  await expect(page.getByTestId("data-preview-count")).toHaveText("Preview of 100 of 300 rows");
  await page.getByTestId("dock-tab-issues").click();
  await expect(page.getByTestId("dock")).toContainText(/No problems found|Settings changed/);
  await page.getByTestId("layout-preset").selectOption("analyst");
  await expect(page.getByTestId("dock-tab-results")).toHaveAttribute("aria-selected", "true");
  await expect(page.getByTestId("dock-results")).toBeVisible();
  await page.getByTestId("dock-tab-history").click();
  await expect(page.getByTestId("history-panel")).toBeVisible();
});

for (const variant of ["light", "dark", "ar"] as const) {
  test(`dock tabs are accessible (${variant})`, async ({ page }) => {
    await sample(page);
    if (variant === "dark") await toggleTheme(page);
    if (variant === "ar") {
      await setLanguage(page, "ar");
      await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
    }
    for (const tab of ["assistant", "results", "data", "issues", "history"]) {
      await page.getByTestId(`dock-tab-${tab}`).click();
      await expect(page.getByTestId(`dock-tab-${tab}`)).toHaveAttribute("aria-selected", "true");
      await page.waitForTimeout(400);
      const result = await new AxeBuilder({ page })
        .include('[data-testid="dock"]')
        .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
        .analyze();
      const serious = result.violations
        .filter((v) => v.impact === "serious" || v.impact === "critical")
        .map((v) => `${tab}: ${v.id} — ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
      expect(serious).toEqual([]);
    }
  });
}

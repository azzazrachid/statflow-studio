import { resolve } from "node:path";
import { expect, test, type Page } from "@playwright/test";

// Screenshots for docs/how-to/multi-agent-debate.md (AI off: the rules parts of the agents speak).
const OUT = resolve(import.meta.dirname, "../../../docs/assets/screenshots");
const ENGINE = process.env.STATFLOW_ENGINE_URL ?? "http://127.0.0.1:8765";

async function open(page: Page, tab: string) {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript((t) => {
    localStorage.setItem("statflow.wizardDone", "1");
    localStorage.setItem("statflow.firstResultShown", "1");
    localStorage.setItem("statflow.inspectorWide", "0");
    localStorage.setItem("statflow.dock", JSON.stringify({ open: true, tab: t, height: 560 }));
  }, tab);
  await page.goto("/");
  await page.getByTestId("home-template").click();
  await page.getByTestId("template-compare_groups").click();
  await expect(page.locator('[data-testid="node-ttest"] [data-testid^="badge-"]')).toHaveText(
    /Done|Up to date|Check warnings/,
    { timeout: 30_000 },
  );
  await page.locator(".react-flow__pane").click({ position: { x: 20, y: 20 } });
}

test("multi-agent debate card, transcript and report", async ({ page, request }) => {
  await request.put(`${ENGINE}/api/guide/settings`, { data: { provider: "off" } });
  await open(page, "assistant");
  await page.keyboard.press("Control+l");
  await page.getByTestId("guide-question").fill("/deb");
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${OUT}/debate-command.png` });
  await page.getByTestId("guide-question").fill("/debate Does tutoring cause better final grades?");
  await page.getByTestId("guide-ask").click();
  const card = page.getByTestId("recommendation-card");
  await expect(card).toBeVisible({ timeout: 30_000 });
  await card.scrollIntoViewIfNeeded();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${OUT}/debate-card.png` });

  await card.getByTestId("debate-transcript").locator("summary").click();
  await card.getByTestId("debate-transcript").scrollIntoViewIfNeeded();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${OUT}/debate-transcript.png` });

  await page.getByRole("tab", { name: "Report" }).click();
  await expect(page.getByTestId("report-debates")).toBeVisible();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${OUT}/debate-report.png` });
});

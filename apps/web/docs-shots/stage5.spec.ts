import { resolve } from "node:path";
import { expect, test } from "@playwright/test";

const OUT = resolve(import.meta.dirname, "../../../docs/assets/screenshots");
const ENGINE = process.env.STATFLOW_ENGINE_URL ?? "http://127.0.0.1:8765";

test("typed command and diff card (AI off)", async ({ page, request }) => {
  await request.put(`${ENGINE}/api/guide/settings`, { data: { provider: "off" } });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript(() => {
    localStorage.setItem("statflow.wizardDone", "1");
    localStorage.setItem("statflow.firstResultShown", "1");
    localStorage.setItem("statflow.inspectorWide", "0");
    localStorage.setItem("statflow.dock", JSON.stringify({ open: true, tab: "assistant", height: 420 }));
  });
  await page.goto("/");
  await page.getByTestId("home-sample").click();
  await expect(page.locator('[data-testid^="node-describe"] [data-testid^="badge-"]').first()).toBeVisible();
  await page.locator('[data-testid^="node-read"]').first().click();
  await page.locator("body").press("Control+k");
  await page.getByTestId("command-palette").locator("input").fill("histogram");
  await page.keyboard.press("Enter");
  const hist = page.locator('[data-testid^="node-histogram"]').first();
  await expect(hist.locator('[data-testid^="badge-"]')).toHaveText(/Done|Up to date|Check warnings/);
  await page.locator(".react-flow__pane").click({ position: { x: 20, y: 20 } });
  await page.keyboard.press("Control+l");
  const box = page.getByTestId("guide-question");
  await box.pressSequentially("@hist");
  await expect(page.getByTestId("mention-list")).toBeVisible();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${OUT}/mention-list.png` });
  await box.press("Enter");
  await box.pressSequentially("bins 30, colour dark blue, no grid");
  await page.getByTestId("guide-ask").click();
  await expect(page.getByTestId("change-card")).toBeVisible();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${OUT}/change-card.png` });
});

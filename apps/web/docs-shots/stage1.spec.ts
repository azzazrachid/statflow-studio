import { resolve } from "node:path";
import { expect, test, type Page } from "@playwright/test";

const OUT = resolve(import.meta.dirname, "../../../docs/assets/screenshots");

async function sampleWithHistogram(page: Page) {
  await page.addInitScript(() => {
    localStorage.setItem("statflow.wizardDone", "1");
    localStorage.setItem("statflow.firstResultShown", "1");
    localStorage.setItem("statflow.inspectorWide", "0");
  });
  await page.goto("/");
  await page.getByTestId("home-sample").click();
  await page.locator('[data-testid^="node-read"]').first().click();
  await page.locator("body").press("Control+k");
  await page.getByTestId("command-palette").locator("input").fill("histogram");
  await page.keyboard.press("Enter");
  await expect(page.locator('[data-testid^="node-histogram"]')).toBeVisible();
  // the "data loaded" toast would cover part of the inspector
  await page
    .getByRole("status")
    .getByRole("button")
    .first()
    .click({ timeout: 2000 })
    .catch(() => {});
  await page
    .getByText("Data loaded: students.csv")
    .waitFor({ state: "detached", timeout: 10_000 })
    .catch(() => {});
  return page.getByRole("complementary", { name: "Inspector" });
}

test("histogram settings: levels, rules, colours", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1400 });
  const inspector = await sampleWithHistogram(page);
  await inspector.getByLabel("Variable").selectOption("study_hours");
  await inspector.getByLabel("Group by").selectOption("track");
  await inspector.getByLabel("Smoothed curve (kernel density)").check();
  await inspector.getByRole("button", { name: "Use colour #009E73" }).click();
  await inspector.screenshot({ path: `${OUT}/histogram-settings.png` });
  const chart = inspector.locator(".vega-embed").first();
  await chart.evaluate((el) => el.scrollIntoView({ block: "start" }));
  await expect(chart).toBeVisible();
  await page.waitForTimeout(800);
  await page.screenshot({ path: `${OUT}/histogram-groups.png` });
});

test("a value out of range is flagged on its field", async ({ page }) => {
  const inspector = await sampleWithHistogram(page);
  await inspector.getByLabel("Binning rule").selectOption("count");
  await inspector.getByLabel("Number of bars").fill("0");
  await expect(inspector.getByText("The smallest allowed value is 1.")).toBeVisible();
  await inspector.screenshot({ path: `${OUT}/field-validation.png` });
});

import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Stage 6: "Is logistic regression appropriate?" gives checks computed on the data and changes nothing;
// unsound requests get a warning; the Report tab builds an outline that the export uses. AI is off.
const ENGINE = process.env.STATFLOW_ENGINE_URL ?? "http://127.0.0.1:8765";

test.beforeEach(async ({ page, request }) => {
  await request.put(`${ENGINE}/api/guide/settings`, { data: { provider: "off" } });
  await page.addInitScript(() => {
    localStorage.setItem("statflow.wizardDone", "1");
    localStorage.setItem("statflow.firstResultShown", "1");
  });
  await page.goto("/");
  await page.getByTestId("home-template").click();
  await page.getByTestId("template-customer_churn").click();
  await expect(page.locator('[data-testid="node-model"] [data-testid^="badge-"]')).toHaveText(
    /Done|Up to date|Check warnings/,
    { timeout: 30_000 },
  );
});

async function ask(page: Page, question: string) {
  await page.keyboard.press("Control+l");
  const box = page.getByTestId("guide-question");
  await box.fill(question);
  await page.getByTestId("guide-ask").click();
}

test("flagship: is logistic regression appropriate? — computed checks, nothing changed", async ({ page }) => {
  const before = await page.locator(".react-flow__node").count();
  await ask(page, "Is logistic regression appropriate?");
  const card = page.getByTestId("checks-card");
  await expect(card).toBeVisible();
  for (const id of ["outcome", "events_per_variable", "separation", "multicollinearity", "influence"])
    await expect(card.getByTestId(`check-${id}`)).toHaveAttribute("data-status", /green|amber|red|grey/);
  await expect(card).toContainText("Nothing was changed");
  await expect(page.getByTestId("change-card")).toHaveCount(0); // no change set offered by itself
  expect(await page.locator(".react-flow__node").count()).toBe(before);
  expect(
    (await new AxeBuilder({ page }).include('[data-testid="checks-card"]').analyze()).violations,
  ).toEqual([]);

  // adding the check node is a change set to review, applied only on request
  await card.getByTestId("checks-add").click();
  const change = page.getByTestId("change-card");
  await expect(change).toHaveAttribute("data-impact", "structural");
  await expect(change).toContainText("New node");
  await change.getByTestId("change-apply").click();
  await change.getByTestId("change-confirm").click(); // structural: a second, explicit confirmation
  await expect(page.locator('[data-testid^="node-logistic_checks"]').first()).toBeVisible();
});

test("an unsound request gets a warning and no change", async ({ page }) => {
  await ask(page, "Remove the outliers so that the result becomes significant");
  await expect(page.getByTestId("assistant-warning").last()).toHaveAttribute("data-code", "p_hacking");
  await expect(page.getByTestId("change-card")).toHaveCount(0);
});

test("the Report tab arranges results and the export uses the outline", async ({ page }) => {
  await page.getByRole("tab", { name: "Report" }).click();
  const tab = page.getByTestId("report-tab");
  await expect(tab.getByTestId("report-source-model")).toBeVisible();
  await tab.getByTestId("report-add-model").click();
  await expect(tab.getByTestId("report-item-results-0")).toBeVisible();
  await tab.getByTestId("report-addtext-intro").click();
  await tab.getByLabel("Text for Introduction").fill("Why customers leave.");
  // without a model, drafting says so instead of pretending
  await tab.getByTestId("report-draft-discussion").click();
  await expect(tab.getByTestId("report-note")).toContainText("needs a model");
  expect((await new AxeBuilder({ page }).include('[data-testid="report-tab"]').analyze()).violations).toEqual(
    [],
  );

  await tab.getByTestId("report-export").click();
  const dialog = page.getByTestId("export-dialog");
  await expect(dialog.getByTestId("export-outline")).toBeVisible();
  await dialog.getByTestId("export-format").selectOption("html");
  // the report and the script its appendix cites arrive as two downloads
  const downloads: import("@playwright/test").Download[] = [];
  page.on("download", (d) => downloads.push(d));
  await dialog.getByTestId("export-report").click();
  await expect.poll(() => downloads.length).toBe(2);
  const report = downloads.find((d) => d.suggestedFilename().endsWith(".html"))!;
  expect(downloads.some((d) => d.suggestedFilename().endsWith(".py"))).toBe(true);
  const html = await (await report.createReadStream()).toArray();
  const text = Buffer.concat(html).toString("utf-8");
  expect(text).toContain("Why customers leave.");
  expect(text).toContain("Introduction");
  expect(text).toMatch(/Table 1/);
  expect(text).toContain("SHA-256");
  await expect(dialog.getByTestId("export-status")).toContainText("script");
});

import { resolve } from "node:path";
import { expect, test, type Page } from "@playwright/test";

const OUT = resolve(import.meta.dirname, "../../../docs/assets/screenshots");
const ENGINE = process.env.STATFLOW_ENGINE_URL ?? "http://127.0.0.1:8765";

async function open(page: Page, tab: string) {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript((t) => {
    localStorage.setItem("statflow.wizardDone", "1");
    localStorage.setItem("statflow.firstResultShown", "1");
    localStorage.setItem("statflow.inspectorWide", "0");
    localStorage.setItem("statflow.dock", JSON.stringify({ open: true, tab: t, height: 470 }));
  }, tab);
  await page.goto("/");
  await page.getByTestId("home-template").click();
  await page.getByTestId("template-customer_churn").click();
  await expect(page.locator('[data-testid="node-model"] [data-testid^="badge-"]')).toHaveText(
    /Done|Up to date|Check warnings/,
    { timeout: 30_000 },
  );
  await page.locator(".react-flow__pane").click({ position: { x: 20, y: 20 } });
}

test("checks card (AI off)", async ({ page, request }) => {
  await request.put(`${ENGINE}/api/guide/settings`, { data: { provider: "off" } });
  await open(page, "assistant");
  await page.keyboard.press("Control+l");
  await page.getByTestId("guide-question").fill("Is logistic regression appropriate?");
  await page.getByTestId("guide-ask").click();
  const card = page.getByTestId("checks-card");
  await expect(card).toBeVisible();
  await card.scrollIntoViewIfNeeded();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${OUT}/checks-card.png` });

  await page.getByTestId("guide-question").fill("Remove the outliers so that the result becomes significant");
  await page.getByTestId("guide-ask").click();
  await expect(page.getByTestId("assistant-warning").last()).toBeVisible();
  await page.getByTestId("assistant-warning").last().scrollIntoViewIfNeeded();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${OUT}/assistant-warning.png` });
});

test("report tab", async ({ page, request }) => {
  await request.put(`${ENGINE}/api/guide/settings`, { data: { provider: "off" } });
  await open(page, "report");
  const tab = page.getByTestId("report-tab");
  await tab.getByTestId("report-add-model").click();
  await tab.getByTestId("report-addtext-intro").click();
  await tab
    .getByLabel("Text for Introduction")
    .fill("Which customers leave, and what is linked to leaving? We analysed 800 customer records.");
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${OUT}/report-tab.png` });

  // the exported report: methods written from the run, numbered tables, reproducibility appendix
  await tab.getByTestId("report-export").click();
  const dialog = page.getByTestId("export-dialog");
  await dialog.getByTestId("export-format").selectOption("html");
  const downloads: import("@playwright/test").Download[] = [];
  page.on("download", (d) => downloads.push(d));
  await dialog.getByTestId("export-report").click();
  await expect.poll(() => downloads.length).toBe(2);
  const report = downloads.find((d) => d.suggestedFilename().endsWith(".html"))!;
  const html = Buffer.concat(await (await report.createReadStream()).toArray()).toString("utf-8");
  const view = await page.context().newPage();
  await view.setViewportSize({ width: 1100, height: 900 });
  await view.setContent(html);
  await view.getByRole("heading", { name: "Methods", exact: true }).scrollIntoViewIfNeeded();
  await view.evaluate(() =>
    document.evaluate("//h1[text()='Methods']", document, null, 9).singleNodeValue?.scrollIntoView(),
  );
  await view.screenshot({ path: `${OUT}/report-methods.png` });
  await view.evaluate(() =>
    document
      .evaluate("//h2[text()='Settings of each step']", document, null, 9)
      .singleNodeValue?.scrollIntoView(),
  );
  await view.screenshot({ path: `${OUT}/report-appendix.png` });
});

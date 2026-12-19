import { resolve } from "node:path";
import { expect, test, type Page } from "@playwright/test";

const OUT = resolve(import.meta.dirname, "../../../docs/assets/screenshots");

async function sample(page: Page) {
  await page.addInitScript(() => {
    localStorage.setItem("statflow.wizardDone", "1");
    localStorage.setItem("statflow.firstResultShown", "1");
    localStorage.setItem("statflow.inspectorWide", "0");
  });
  await page.goto("/");
  await page.getByTestId("home-sample").click();
  await page
    .getByText("Data loaded: students.csv")
    .waitFor({ state: "detached", timeout: 10_000 })
    .catch(() => {});
}

async function add(page: Page, query: string, prefix: string) {
  await page.locator('[data-testid^="node-read"]').first().click();
  await page.locator("body").press("Control+k");
  await page.getByTestId("command-palette").locator("input").fill(query);
  await page.keyboard.press("Enter");
  const node = page.locator(`[data-testid^="node-${prefix}"]`).first();
  await expect(node).toBeVisible();
  return node;
}

test("redesigned nodes: badge, key number, essentials on the node", async ({ page }) => {
  await sample(page);
  const hist = await add(page, "histogram", "histogram");
  await hist.click();
  await hist.locator("select").first().selectOption("study_hours");
  await expect(hist.locator('[data-testid^="badge-"]')).toHaveText(/Done|Up to date/);
  await page
    .getByRole("button", { name: "Fit View" })
    .click()
    .catch(() => {});
  await page.waitForTimeout(600);
  await page.locator(".react-flow").screenshot({ path: `${OUT}/node-redesign.png` });
});

test("logistic regression in Predict mode", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1500 });
  await sample(page);
  const node = await add(page, "logistic", "logistic");
  const inspector = page.getByRole("complementary", { name: "Inspector" });
  await inspector.getByLabel("Goal").selectOption("predict");
  await inspector.getByLabel("Outcome (two possible values)").selectOption("tutoring");
  for (const p of ["study_hours", "attendance", "math_score", "track"])
    await inspector.getByRole("button", { name: p, exact: true }).click();
  await expect(node.locator('[data-testid^="key-"]')).toHaveText(/AUC/, { timeout: 20_000 });
  await inspector.getByRole("button", { name: /Show tables and details/ }).click();
  await expect(inspector.getByText("Performance on unseen cases")).toBeVisible();
  await page.waitForTimeout(800);
  await inspector.screenshot({ path: `${OUT}/logistic-predict.png` });
});

test("manual runs: heavy nodes wait for ▶", async ({ page }) => {
  await sample(page);
  await page.getByTestId("run-policy-manual").click();
  await expect(page.getByTestId("run-policy-manual")).toHaveAttribute("aria-checked", "true");
  const run = await page.getByTestId("run").boundingBox();
  const density = await page.getByTestId("node-density").boundingBox();
  if (!run || !density) throw new Error("toolbar not found");
  const x = Math.max(0, run.x - 140);
  await page.screenshot({
    path: `${OUT}/run-policy.png`,
    clip: { x, y: run.y - 8, width: density.x + density.width + 16 - x, height: run.height + 16 },
  });
});

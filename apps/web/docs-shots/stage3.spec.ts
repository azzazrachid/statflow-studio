import { resolve } from "node:path";
import { expect, test, type Page } from "@playwright/test";

const OUT = resolve(import.meta.dirname, "../../../docs/assets/screenshots");

async function tTest(page: Page) {
  await page.setViewportSize({ width: 1600, height: 900 });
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
  await page.locator('[data-testid^="node-read"]').first().click();
  await page.locator("body").press("Control+k");
  await page.getByTestId("command-palette").locator("input").fill("Compare two groups (t-test)");
  await page.keyboard.press("Enter");
  const node = page.locator('[data-testid^="node-t_test"]').first();
  const inspector = page.getByRole("complementary", { name: "Inspector" });
  await inspector.locator('[data-param="outcome"] select').selectOption("final_grade");
  await inspector.locator('[data-param="group"] select').selectOption("tutoring");
  await expect(node.locator('[data-testid^="key-"]')).toHaveText(/^p/);
  await node.getByRole("button", { name: /^Show the code of/ }).click();
  const code = page.getByTestId("code-inspector");
  await expect(code.getByTestId("code-editor")).toBeVisible();
  await inspector
    .locator("details > summary")
    .filter({ hasText: /^Advanced/ })
    .click();
  return { code, inspector };
}

test("code inspector: executed code with a highlighted setting", async ({ page }) => {
  const { code, inspector } = await tTest(page);
  await inspector.locator('[data-param="variant"]').hover();
  await expect(code.locator(".code-hl").first()).toBeVisible();
  await page.waitForTimeout(500);
  await page.screenshot({ path: `${OUT}/code-inspector.png` });
});

test("code inspector: equivalent R code with its tested level", async ({ page }) => {
  const { code, inspector } = await tTest(page);
  await code.getByTestId("code-tab-equivalent").click();
  await code.getByTestId("code-lang-r").click();
  await inspector.locator('[data-param="confidence"]').hover();
  await expect(code.locator(".code-hl").first()).toBeVisible();
  await page.waitForTimeout(500);
  await code.screenshot({ path: `${OUT}/code-equivalent.png` });
  await code.getByTestId("code-tab-dependencies").click();
  await page.waitForTimeout(300);
  await code.screenshot({ path: `${OUT}/code-dependencies.png` });
});

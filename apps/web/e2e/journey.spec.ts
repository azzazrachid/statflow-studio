import { expect, test, type Page } from "@playwright/test";

/** Count every click the user makes (simplicity contract: ≤ 6 clicks for "Compare two groups"). */
async function countClicks(page: Page) {
  await page.addInitScript(() => {
    (window as unknown as { __clicks: number }).__clicks = 0;
    window.addEventListener("click", () => (window as unknown as { __clicks: number }).__clicks++, true);
  });
  return () => page.evaluate(() => (window as unknown as { __clicks: number }).__clicks);
}

test("compare two groups with the Flow Guide in at most 6 clicks, first value in under 90 s", async ({
  page,
}) => {
  const clicks = await countClicks(page);
  const start = Date.now();
  await page.goto("/");

  // first launch: the profile wizard counts as a click
  await page.getByTestId("wizard-skip").click();
  await page.getByTestId("home-sample").click();
  // time to first value: the sample data's description is on screen
  await expect(page.locator('[data-testid^="node-describe"]')).toContainText(/\d/);
  const ttfv = (Date.now() - start) / 1000;
  expect(ttfv).toBeLessThan(90);

  await page.getByTestId("guide-toggle").click();
  await page
    .getByTestId("guide-question")
    .fill("Do students who attended tutoring obtain better final grades?");
  await page.getByTestId("guide-ask").click();
  await expect(page.getByTestId("plan-card")).toBeVisible();
  await expect(page.getByTestId("observational-note")).toBeVisible();
  await page.getByTestId("guide-approve").click();

  // the answer, from the executed t-test, with its effect size
  await expect(page.getByTestId("guide-message")).toContainText("final_grade");
  await expect(page.getByTestId("guide-message")).toContainText(/Cohen's d|d = /);
  await expect(
    page.locator('[data-testid^="node-g_t_test_independent"], [data-testid^="node-g_mann_whitney"]'),
  ).toBeVisible();

  const n = await clicks();
  console.log(`clicks=${n} ttfv=${ttfv.toFixed(1)}s`);
  expect(n).toBeLessThanOrEqual(6);
});

test("command palette adds a node with the keyboard", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("statflow.wizardDone", "1"));
  await page.goto("/");
  await page.getByTestId("home-sample").click();
  await expect(page.locator('[data-testid^="node-describe"]')).toContainText(/\d/);
  await page.locator("body").press("Control+k");
  await page.getByTestId("command-palette").locator("input").fill("histogram");
  await page.keyboard.press("Enter");
  await expect(page.locator('[data-testid^="node-histogram"]')).toBeVisible();
  await expect(page.getByTestId("journey-explore")).toHaveText(/./);
});

test("questionnaire template runs and the report dialog creates a Word file", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("statflow.wizardDone", "1"));
  await page.goto("/");
  await page.getByTestId("home-template").click();
  await page.getByTestId("template-questionnaire").click();
  await expect(page.locator('[data-testid="node-rel_sat"]')).toContainText(/α|alpha|\d/);
  await page.getByTestId("share").click();
  const download = page.waitForEvent("download");
  await page.getByTestId("export-report").click();
  const file = await download;
  expect(file.suggestedFilename()).toMatch(/\.docx$/);
  await expect(page.getByTestId("journey-share")).toBeVisible();
});

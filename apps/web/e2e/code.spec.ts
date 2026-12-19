import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("statflow.wizardDone", "1");
    localStorage.setItem("statflow.firstResultShown", "1");
  });
  await page.goto("/");
  await page.getByTestId("home-sample").click();
});

test("code inspector: executed and equivalent code follow the settings; lines light up", async ({ page }) => {
  const read = page.locator('[data-testid^="node-read"]').first();
  await expect(read.locator('[data-testid^="badge-"]')).toHaveText(/Done|Up to date/);
  await read.click();
  await page.locator("body").press("Control+k");
  await page.getByTestId("command-palette").locator("input").fill("logistic");
  await page.keyboard.press("Enter");
  const node = page.locator('[data-testid^="node-logistic"]').first();
  const inline = node.locator('[data-testid^="inline-"]');
  await inline.locator("select").nth(0).selectOption("predict");
  await inline.locator("select").nth(1).selectOption("tutoring");
  await inline.getByRole("button", { name: "math_score", exact: true }).click();

  await node.getByRole("button", { name: /^Show the code of/ }).click();
  const code = page.getByTestId("code-inspector");
  await expect(code).toBeVisible();
  // executed code: the node's own file, and the settings it is called with
  await expect(code.getByTestId("code-text-executed")).toContainText("def run(");
  await expect(code.getByTestId("code-call")).toContainText('"test_size": 0.2');
  await expect(code.getByTestId("equivalence-python")).toHaveAttribute("data-level", "exact");
  await expect(code.getByTestId("equivalence-r")).toHaveAttribute("data-level", "approximate");

  // change the test share in the inspector: both views update
  const inspector = page.getByRole("complementary", { name: "Inspector" });
  await inspector.locator('[data-param="test_size"] input').fill("0.3");
  await inspector.locator('[data-param="test_size"] input').blur();
  await expect(code.getByTestId("code-call")).toContainText('"test_size": 0.3');
  await code.getByTestId("code-tab-equivalent").click();
  await code.getByTestId("code-lang-python").click();
  await expect(code.getByTestId("code-text-equivalent")).toContainText("test_size=0.3");

  // pointing at the setting highlights the lines it controls
  await inspector.locator('[data-param="test_size"]').hover();
  await expect(code.locator(".code-hl").first()).toBeVisible();

  await code.getByTestId("code-tab-standalone").click();
  await code.getByTestId("code-lang-r").click();
  await expect(code.getByTestId("code-text-standalone")).toContainText("sessionInfo()");
  await expect(code.getByTestId("code-text-standalone")).toContainText('read.csv("students.csv"');
  await code.getByTestId("code-tab-dependencies").click();
  await expect(code.getByTestId("code-dependencies")).toContainText("scikit-learn");
  await code.getByTestId("code-tab-explanation").click();
  await expect(code.getByTestId("code-explanation")).toContainText("Test share: 0.3");
});

test("double-clicking a node opens its code; renaming still works on the name", async ({ page }) => {
  const describe = page.locator('[data-testid^="node-describe"]').first();
  await expect(describe.locator('[data-testid^="badge-"]')).toHaveText(/Done|Up to date/);
  await describe.locator('[data-testid^="settings-"], [data-testid^="inline-"]').first().dblclick();
  await expect(page.getByTestId("code-inspector")).toBeVisible();
  await expect(page.getByTestId("code-text-executed")).toContainText("def run(");
  await page.getByRole("button", { name: "Close the code" }).click();
  await expect(page.getByTestId("code-inspector")).toHaveCount(0);
});

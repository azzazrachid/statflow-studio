import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("statflow.wizardDone", "1");
    localStorage.setItem("statflow.firstResultShown", "1");
  });
  await page.goto("/");
  await page.getByTestId("home-sample").click();
});

test("a node shows its state, its essentials and a key number; settings can change on the node", async ({
  page,
}) => {
  const read = page.locator('[data-testid^="node-read"]').first();
  await expect(read.locator('[data-testid^="badge-"]')).toHaveText(/Done|Up to date/);
  const describe = page.locator('[data-testid^="node-describe"]').first();
  await page.locator(".react-flow__pane").click({ position: { x: 20, y: 20 } }); // nothing selected
  await expect(describe.locator('[data-testid^="settings-"]')).toContainText("Variables");

  // add a logistic regression and set it up from the node itself
  await read.click();
  await page.locator("body").press("Control+k");
  await page.getByTestId("command-palette").locator("input").fill("logistic");
  await page.keyboard.press("Enter");
  const node = page.locator('[data-testid^="node-logistic"]').first();
  await expect(node.locator('[data-testid^="badge-"]')).toHaveText("To set up");
  await expect(node.getByTestId(/^setup-/)).toContainText("Choose:");
  const inline = node.locator('[data-testid^="inline-"]');
  await inline.locator("select").nth(1).selectOption("tutoring"); // Goal, then Outcome
  await inline.getByRole("button", { name: "math_score", exact: true }).click();
  await expect(node.locator('[data-testid^="key-"]')).toHaveText(/^p/);
  // the inspector marks the settings the user chose
  const inspector = page.getByRole("complementary", { name: "Inspector" });
  await expect(inspector.getByTestId("provenance-outcome")).toHaveText(/you/);
  await expect(inspector.getByTestId("provenance-threshold")).toHaveCount(0);
});

test("manual run policy: ▶ runs one node; the choice is kept", async ({ page }) => {
  await page.getByTestId("more-menu").click();
  await page.getByTestId("run-policy-manual").click();
  await page.keyboard.press("Escape");
  const describe = page.locator('[data-testid^="node-describe"]').first();
  await describe.getByRole("button", { name: /^Run / }).click();
  await expect(describe.locator('[data-testid^="badge-"]')).toHaveText(/Done|Up to date/);
  await page.getByTestId("more-menu").click();
  await expect(page.getByTestId("run-policy-manual")).toHaveAttribute("aria-checked", "true");
});

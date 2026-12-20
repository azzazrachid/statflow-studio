import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// Code workspace (ADR 0029, Preview) on the real engine: run Python, see variables, load a node's table,
// save the script as a node with a parameter and add it to the canvas. The agent panel shows either the
// install message, the update message or the Start button, depending on the OpenCode found (never a mock).
test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("statflow.wizardDone", "1");
    localStorage.setItem("statflow.firstResultShown", "1");
  });
  await page.goto("/");
  await page.getByTestId("home-template").click();
  await page.getByTestId("template-compare_groups").click();
  await expect(page.locator('[data-testid="node-ttest"] [data-testid^="badge-"]')).toHaveText(
    /Done|Up to date|Check warnings/,
    { timeout: 30_000 },
  );
});

async function typeCode(page: import("@playwright/test").Page, code: string) {
  const editor = page.getByTestId("code-tab").getByTestId("code-editor");
  await editor.click();
  await page.keyboard.press("Control+a");
  await page.keyboard.press("Delete");
  await page.keyboard.insertText(code);
}

test("code tab: run Python, variables, load a node's table, save as node", async ({ page }) => {
  await page.getByTestId("dock-tab-code").click();
  await expect(page.getByTestId("code-tab")).toBeVisible();

  await typeCode(page, "x = [3, 4, 5]\nprint('mean', sum(x) / len(x))\n");
  await page.getByTestId("ws-run").click();
  await expect(page.getByTestId("ws-console")).toContainText("mean 4.0", { timeout: 30_000 });
  await page.getByTestId("ws-side-variables").click();
  await expect(page.getByTestId("ws-vars")).toContainText("list");

  const load = page.getByTestId("ws-load");
  const option = load.locator("option").nth(1);
  await load.selectOption(await option.getAttribute("value"));
  await expect(page.getByTestId("ws-note")).toContainText("300 rows", { timeout: 30_000 });
  await expect(page.getByTestId("ws-vars")).toContainText("DataFrame");

  await typeCode(page, "minimum = 10\nresult = df[df['final_grade'] >= minimum]\nprint(len(result))\n");
  await page.getByTestId("ws-run").click();
  await expect(page.getByTestId("ws-console")).toContainText(/print\(len\(result\)\)\s*[1-9]\d*/, {
    timeout: 30_000,
  });

  const before = await page.locator(".react-flow__node").count();
  await page.getByTestId("ws-save-node").click();
  await page.getByTestId("ws-node-name").fill("Passed students");
  await page.getByTestId("ws-param-minimum").check();
  await page.getByTestId("ws-node-submit").click();
  await expect(page.getByTestId("ws-node-saved")).toContainText("Passed students");
  await page.getByTestId("ws-node-add").click();
  await expect(page.locator(".react-flow__node")).toHaveCount(before + 1);

  await page.getByTestId("ws-side-agent").click();
  await expect(
    page
      .getByTestId("agent-missing")
      .or(page.getByTestId("agent-start"))
      .or(page.getByTestId("agent-unsupported")),
  ).toBeVisible({
    timeout: 30_000,
  });

  const axe = await new AxeBuilder({ page }).include('[data-testid="code-tab"]').analyze();
  expect(axe.violations.filter((v) => ["serious", "critical"].includes(v.impact ?? ""))).toEqual([]);
});

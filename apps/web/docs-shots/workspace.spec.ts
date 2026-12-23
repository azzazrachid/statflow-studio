import { resolve } from "node:path";
import { expect, test, type Page } from "@playwright/test";

// Screenshots for docs/how-to/code-workspace.md. The agent shot needs OpenCode 2.6+: set OPENCODE_EXE to
// its path (the engine runs with its own data folder, so the user's OpenCode setup is not touched). It uses
// a free hosted model with no retention per its official terms, and a request with no data in it.
const OUT = resolve(import.meta.dirname, "../../../docs/assets/screenshots");
const ENGINE = process.env.STATFLOW_ENGINE_URL ?? "http://127.0.0.1:8765";

async function open(page: Page) {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript(() => {
    localStorage.setItem("statflow.wizardDone", "1");
    localStorage.setItem("statflow.firstResultShown", "1");
    localStorage.setItem("statflow.inspectorWide", "0");
    localStorage.setItem("statflow.dock", JSON.stringify({ open: true, tab: "code", height: 600 }));
  });
  await page.goto("/");
  await page.getByTestId("home-template").click();
  await page.getByTestId("template-compare_groups").click();
  await expect(page.locator('[data-testid="node-ttest"] [data-testid^="badge-"]')).toHaveText(
    /Done|Up to date|Check warnings/,
    { timeout: 30_000 },
  );
  await page.locator(".react-flow__pane").click({ position: { x: 20, y: 20 } });
}

async function typeCode(page: Page, code: string) {
  await page.getByTestId("code-tab").getByTestId("code-editor").click();
  await page.keyboard.press("Control+a");
  await page.keyboard.press("Delete");
  await page.keyboard.insertText(code);
}

test("code workspace: console, variables, plot, save as node", async ({ page }) => {
  await open(page);
  const load = page.getByTestId("ws-load");
  await load.selectOption(await load.locator("option").nth(1).getAttribute("value"));
  await expect(page.getByTestId("ws-note")).toContainText("rows", { timeout: 30_000 });
  await typeCode(
    page,
    [
      "import matplotlib.pyplot as plt",
      "",
      "minimum = 10",
      "result = df[df['final_grade'] >= minimum]",
      "print(result.groupby('tutoring')['final_grade'].agg(['count', 'mean']).round(2))",
      "",
      "df.boxplot(column='final_grade', by='tutoring')",
      "plt.suptitle('')",
      "",
    ].join("\n"),
  );
  await page.getByTestId("ws-run").click();
  await expect(page.getByTestId("ws-plot")).toBeVisible({ timeout: 60_000 });
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${OUT}/workspace-plot.png` });
  await page.getByTestId("ws-side-console").click();
  await page.waitForTimeout(200);
  await page.screenshot({ path: `${OUT}/workspace-console.png` });
  await page.getByTestId("ws-side-variables").click();
  await page.getByTestId("ws-save-node").click();
  await page.getByTestId("ws-node-name").fill("Passed students");
  await page.getByTestId("ws-param-minimum").check();
  await page.waitForTimeout(200);
  await page.screenshot({ path: `${OUT}/workspace-save-node.png` });
});

test("code workspace: OpenCode agent asks before changing a file", async ({ page, request }) => {
  const exe = process.env.OPENCODE_EXE;
  test.skip(!exe, "set OPENCODE_EXE to an OpenCode 2.6+ executable");
  await request.put(`${ENGINE}/api/guide/settings`, {
    data: { opencode_path: exe, opencode_model: "", opencode_hosted_consent: false },
  });
  await open(page);
  await page.getByTestId("ws-side-agent").click();
  await page.getByTestId("agent-start").click();
  const model = page.getByTestId("agent-model");
  await expect(model).toBeVisible({ timeout: 60_000 });
  await model.selectOption("opencode/deepseek-v4.1-flash-free");
  await expect(page.getByTestId("agent-consent")).toBeVisible();
  await page.screenshot({ path: `${OUT}/workspace-agent-consent.png` });
  await page.getByTestId("agent-agree").click();
  await page
    .getByTestId("agent-prompt")
    .fill(
      "Create outliers.py with a function iqr_outliers(values) returning the values outside 1.5 IQR. Do not run it.",
    );
  await page.getByTestId("agent-send").click();
  const card = page.getByTestId("agent-permission").first();
  await expect(card).toBeVisible({ timeout: 120_000 });
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${OUT}/workspace-agent-permission.png` });
  // the model may ask for more than one change: answer each card as it comes, until the run finishes
  const transcript = page.getByTestId("agent-transcript");
  const deadline = Date.now() + 180_000;
  while (!(await transcript.textContent())?.includes("Finished")) {
    expect(Date.now()).toBeLessThan(deadline);
    const allow = page.getByTestId("agent-allow").first();
    if (await allow.isVisible()) await allow.click();
    else await page.waitForTimeout(500);
  }
  await expect(page.getByTestId("ws-file").locator("option", { hasText: "outliers.py" })).toHaveCount(1);
  await request.post(`${ENGINE}/api/workspace/stop`, { data: { ws: "default" } });
});

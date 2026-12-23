import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// Multi-agent Stage 2 (Preview): "/debate <question>" runs the agents on the real engine (AI off: the
// rules parts speak), shows the Advisor-gated card, keeps the debate collapsed, offers Apply as a change
// set, and reproduces the debate in the report appendix.
const ENGINE = process.env.STATFLOW_ENGINE_URL ?? "http://127.0.0.1:8765";

test.beforeEach(async ({ page, request }) => {
  await request.put(`${ENGINE}/api/guide/settings`, { data: { provider: "off" } });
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

test("/debate: Advisor-gated card, collapsed debate, Apply as a change set, report appendix", async ({
  page,
}) => {
  const before = await page.locator(".react-flow__node").count();
  await page.keyboard.press("Control+l");
  await page.getByTestId("guide-question").fill("/debate Does tutoring cause better final grades?");
  await page.getByTestId("guide-ask").click();

  const card = page.getByTestId("recommendation-card");
  await expect(card).toBeVisible({ timeout: 30_000 });
  await expect(card).toHaveAttribute("data-method", "welch_t");
  await expect(card).toHaveAttribute("data-agreement", "consensus");
  await expect(card.getByTestId("recommendation-warnings").locator("[data-code]")).toHaveCount(2);
  await expect(card.getByTestId("debate-stop")).toHaveAttribute("data-reason", "consensus");
  const transcript = card.getByTestId("debate-transcript");
  await expect(transcript).not.toHaveAttribute("open", "");
  await transcript.locator("summary").click();
  await expect(transcript.getByTestId("debate-message").first()).toBeVisible();
  await expect(transcript.getByText("Econometrician").first()).toBeVisible();
  expect(
    (await new AxeBuilder({ page }).include('[data-testid="recommendation-card"]').analyze()).violations,
  ).toEqual([]);
  expect(await page.locator(".react-flow__node").count()).toBe(before); // nothing changed by itself

  const change = page.getByTestId("change-card");
  await expect(change).toHaveAttribute("data-impact", "structural");
  await change.getByTestId("change-apply").click();
  await change.getByTestId("change-confirm").click();
  await expect.poll(() => page.locator(".react-flow__node").count()).toBe(before + 1);

  await page.getByRole("tab", { name: "Report" }).click();
  const tab = page.getByTestId("report-tab");
  await expect(tab.getByTestId("report-debates")).toContainText("Does tutoring cause better final grades?");
  await tab.getByTestId("report-export").click();
  const dialog = page.getByTestId("export-dialog");
  await dialog.getByTestId("export-format").selectOption("html");
  const downloads: import("@playwright/test").Download[] = [];
  page.on("download", (d) => downloads.push(d));
  await dialog.getByTestId("export-report").click();
  await expect.poll(() => downloads.length).toBe(2);
  const report = downloads.find((d) => d.suggestedFilename().endsWith(".html"))!;
  const text = Buffer.concat(await (await report.createReadStream()).toArray()).toString("utf-8");
  expect(text).toContain("Method decisions (multi-agent debate)");
  expect(text).toContain("Question: Does tutoring cause better final grades?");
  expect(text).toMatch(/Round 1 · Econometrician \(rules, inform\)/);
});

test("/debate without a question explains how to ask", async ({ page }) => {
  await page.keyboard.press("Control+l");
  await page.getByTestId("guide-question").fill("/debate");
  await page.getByTestId("guide-ask").click();
  await expect(page.getByTestId("guide-message").last()).toContainText("Type a question after /debate");
});

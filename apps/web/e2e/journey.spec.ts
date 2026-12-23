import { copyFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { setLanguage } from "./toolbar";

/** Count every click the user makes (simplicity contract: ≤ 6 clicks for "Compare two groups"). */
async function countClicks(page: Page) {
  await page.addInitScript(() => {
    localStorage.setItem("statflow.firstResultShown", "1");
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
  const download = page.waitForEvent("download", {
    predicate: (d) => d.suggestedFilename().endsWith(".docx"),
  });
  await page.getByTestId("export-report").click();
  const file = await download;
  expect(file.suggestedFilename()).toMatch(/\.docx$/);
  await expect(page.getByTestId("journey-share")).toBeVisible();
});

test("usability gate path: raw questionnaire file → Flow Guide → Word report", async ({ page }, info) => {
  const clicks = await countClicks(page);
  // a raw export with spaces and accents in its name
  const raw = info.outputPath("enquête étudiants 2026.csv");
  copyFileSync(resolve(process.cwd(), "../../sample_data/survey.csv"), raw);
  const start = Date.now();
  await page.addInitScript(() => localStorage.setItem("statflow.wizardDone", "1"));
  await page.goto("/");

  const chooser = page.waitForEvent("filechooser");
  await page.getByTestId("home-open").click();
  await (await chooser).setFiles(raw);
  await page.getByTestId("guide-toggle").click();
  await page.getByTestId("guide-question").fill("Analyse my questionnaire");
  await page.getByTestId("guide-ask").click();
  await expect(page.getByTestId("plan-card")).toBeVisible();
  await expect(page.getByTestId("guide-message")).toContainText("sat3");
  await page.getByTestId("guide-approve").click();
  await expect(page.getByTestId("guide-message")).toContainText("α");

  await page.getByTestId("share").click();
  const download = page.waitForEvent("download", {
    predicate: (d) => d.suggestedFilename().endsWith(".docx"),
  });
  await page.getByTestId("export-report").click();
  expect((await download).suggestedFilename()).toMatch(/\.docx$/);
  const seconds = (Date.now() - start) / 1000;
  console.log(`questionnaire gate path: clicks=${await clicks()} automated time=${seconds.toFixed(1)}s`);
});

test("discoveries are exploratory and can be analysed properly", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("statflow.wizardDone", "1"));
  await page.goto("/");
  await page.getByTestId("home-sample").click();
  await expect(page.locator('[data-testid^="node-describe"]')).toContainText(/\d/);
  await page.getByTestId("more-menu").click();
  await page.getByTestId("discoveries-toggle").click();
  await page.getByTestId("discoveries-find").click();
  const list = page.getByTestId("discoveries-list");
  await expect(list.locator("li")).toHaveCount(3);
  await expect(list).toContainText("Exploratory");
  await list.getByTestId("discovery-analyse").first().click();
  await expect(
    page.locator('[data-testid^="node-anova_oneway"], [data-testid^="node-correlation"]'),
  ).toBeVisible();
});

test("first result is celebrated once, and the session summary lists findings", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("statflow.wizardDone", "1"));
  await page.goto("/");
  await page.getByTestId("home-sample").click();
  await page.getByTestId("guide-toggle").click();
  await page
    .getByTestId("guide-question")
    .fill("Do students who attended tutoring obtain better final grades?");
  await page.getByTestId("guide-ask").click();
  await page.getByTestId("guide-approve").click();
  await expect(page.getByTestId("celebration")).toContainText("final_grade");
  await page.getByTestId("summary-open").click();
  await expect(page.getByTestId("summary-findings")).toContainText("final_grade");
  await page.reload();
  await page.getByTestId("home-sample").click();
  await expect(page.locator('[data-testid^="node-describe"]')).toContainText(/\d/);
  await expect(page.getByTestId("celebration")).toHaveCount(0);
});

test("save a workflow as a personal template and start from it", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("statflow.wizardDone", "1");
    localStorage.setItem("statflow.firstResultShown", "1");
  });
  await page.goto("/");
  await page.getByTestId("home-sample").click();
  await expect(page.locator('[data-testid^="node-describe"]')).toContainText(/\d/);
  await page.locator("body").press("Control+k");
  await page.getByTestId("command-palette").locator("input").fill("Save as template");
  await page.keyboard.press("Enter");
  const dialog = page.getByTestId("save-template");
  await dialog.locator("input").fill("Étude pilote — été");
  await page.getByTestId("save-template-ok").click();
  await page.getByRole("button", { name: "New", exact: true }).click();
  await page.getByTestId("home-template").click();
  await expect(page.getByTestId("template-list")).toContainText("Étude pilote — été");
  await expect(page.getByTestId("template-sales_forecast")).toBeDisabled();
  // earlier runs leave templates with the same title in the user data folder: open one of them
  await page.getByTestId("template-list").getByText("Étude pilote — été").first().click();
  await expect(page.locator('[data-testid^="node-describe"]')).toContainText(/\d/);
});

test("an Academy mission ticks its steps from the real workflow and earns mastery", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("statflow.wizardDone", "1");
    localStorage.setItem("statflow.firstResultShown", "1");
  });
  await page.goto("/");
  await page.getByTestId("home-academy").click();
  await page.getByTestId("mission-first_ttest").click();
  await expect(page.getByTestId("mastery-comparison")).toHaveText("0/4");
  await page.getByTestId("mission-start").click();
  const bar = page.getByTestId("mission-bar");
  await expect(bar).toContainText("Compare final_grade");
  await expect(page.getByTestId("mission-done")).toHaveCount(0);
  await page.getByTestId("guide-toggle").click();
  await page
    .getByTestId("guide-question")
    .fill("Do students who attended tutoring obtain better final grades?");
  await page.getByTestId("guide-ask").click();
  await page.getByTestId("guide-approve").click();
  await expect(page.getByTestId("mission-done")).toContainText("effect size");
  await page.getByTestId("more-menu").click();
  await page.getByTestId("academy-open").click();
  await expect(page.getByTestId("mastery-comparison")).toHaveText("1/4");
});

test("Story Mode follows the audience and the dashboard flags a zoomed bar axis", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("statflow.wizardDone", "1");
    localStorage.setItem("statflow.firstResultShown", "1");
  });
  await page.goto("/");
  await page.getByTestId("home-template").click();
  await page.getByTestId("template-ab_test").click();
  await page.getByTestId("more-menu").click();
  await page.getByTestId("story-open").click();
  const preview = page.getByTestId("story-preview");
  await expect(page.getByTestId("story-section-finding")).toBeVisible();
  await page.getByTestId("story-context").fill("We tested a new landing page.");
  await expect(page.getByTestId("story-section-context")).toContainText("We tested a new landing page.");
  await page.getByTestId("audience-teacher").click();
  await expect(page.getByTestId("story-section-evidence")).toContainText("Assumption checks");
  await page.getByTestId("audience-public").click();
  await expect(page.getByTestId("story-section-evidence")).not.toContainText("Assumption checks");
  await expect(preview).toContainText("cases");
  const download = page.waitForEvent("download", {
    predicate: (d) => d.suggestedFilename().endsWith(".html"),
  });
  await page.getByTestId("story-export").click();
  expect((await download).suggestedFilename()).toMatch(/\.html$/);

  await page.getByTestId("tab-dashboard").click();
  await expect(page.getByTestId("kpi-read:rows")).toBeVisible();
  await expect(page.getByTestId("dash-chart-bar")).toBeVisible();
  await expect(page.getByTestId("warn-truncated_axis")).toHaveCount(0);
  await page.getByTestId("zoom-bar").click();
  await expect(page.getByTestId("warn-truncated_axis")).toBeVisible();
});

test("switching language translates node names and result sentences", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("statflow.wizardDone", "1"));
  await page.goto("/");
  await page.getByTestId("home-sample").click();
  const describe = page.locator('[data-testid^="node-describe"]');
  await expect(describe).toContainText(/\d/);
  await describe.click();
  const answer = page.getByTestId("interpretation");
  await expect(answer).toContainText("mean");
  await setLanguage(page, "fr");
  // manifests are fetched again in French and the workflow re-runs (cached, sentences re-rendered)
  await expect(describe).toContainText("Décrire");
  await expect(answer).toContainText("moyenne");
  await setLanguage(page, "ar");
  await expect(describe).toContainText("وصف");
  await expect(answer).toContainText("المتوسط");
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
});

test("charts and tables copy to the clipboard for Word and PowerPoint", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.addInitScript(() => localStorage.setItem("statflow.wizardDone", "1"));
  await page.goto("/");
  await page.getByTestId("home-sample").click();
  await page.locator('[data-testid^="node-read"]').first().click();
  await page.getByTestId("copy-table").click();
  const text = await page.evaluate(() => navigator.clipboard.readText());
  expect(text.split("\n")[0]).toContain("student_id\tgender");
  // a chart: add a histogram with the palette, then copy it as an image
  await page.locator("body").press("Control+k");
  await page.getByTestId("command-palette").locator("input").fill("histogram");
  await page.keyboard.press("Enter");
  // the new node is selected, so the Inspector shows its chart
  await expect(page.locator('[data-testid^="node-histogram"]')).toBeVisible();
  await page.getByTestId("copy-chart").click();
  await expect(page.getByTestId("copy-chart")).toContainText("Copied");
  const types = await page.evaluate(async () => (await navigator.clipboard.read()).flatMap((i) => i.types));
  expect(types).toContain("image/png");
});

test("the report keeps its content in every look; the chosen look is remembered", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("statflow.wizardDone", "1"));
  await page.goto("/");
  await page.getByTestId("home-template").click();
  await page.getByTestId("template-questionnaire").click();
  await expect(page.locator('[data-testid="node-rel_sat"]')).toBeVisible();
  await page.getByTestId("share").click();
  await page.getByTestId("export-format").selectOption("html");
  await page.getByTestId("export-theme").getByText("Corporate").click();
  const download = page.waitForEvent("download", {
    predicate: (d) => d.suggestedFilename().endsWith(".html"),
  });
  await page.getByTestId("export-report").click();
  const file = await (await download).path();
  const { readFileSync } = await import("node:fs");
  const html = readFileSync(file, "utf-8");
  expect(html).toContain("thead th{background:#1f6fb2");
  expect(html).toContain("Key findings");
  expect(html).toContain("Cronbach");
  await page.keyboard.press("Escape");
  await page.mouse.click(5, 300);
  await page.getByTestId("share").click();
  await expect(page.getByTestId("export-theme").getByRole("radio", { name: /Corporate/ })).toBeChecked();
});

test("classic menus add nodes (mouse and keyboard)", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("statflow.wizardDone", "1"));
  await page.goto("/");
  await page.getByTestId("home-sample").click();
  await page.locator('[data-testid^="node-read"]').first().click();
  await page.getByTestId("more-menu").click();
  await page.getByTestId("classic-toggle").click();
  await page.getByTestId("classic-analyse").click();
  await expect(page.getByRole("menu", { name: "Analyse" })).toBeVisible();
  await page.getByTestId("classic-item-stats.t_test_independent").click();
  await expect(page.locator('[data-testid^="node-t_test_independent"]')).toBeVisible();
  await expect(page.getByRole("menu")).toHaveCount(0);
  // keyboard: Graphs menu, first item is the histogram
  await page.getByTestId("classic-graphs").focus();
  await page.keyboard.press("ArrowDown");
  await expect(page.getByTestId("classic-item-viz.histogram")).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator('[data-testid^="node-histogram"]')).toBeVisible();
  // the setting is remembered
  await page.reload();
  await expect(page.getByTestId("classic-menu")).toBeVisible();
});

test("settings are checked on the exact field; histogram rules, groups and colours", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("statflow.wizardDone", "1"));
  await page.goto("/");
  await page.getByTestId("home-sample").click();
  await page.locator('[data-testid^="node-read"]').first().click();
  await page.locator("body").press("Control+k");
  await page.getByTestId("command-palette").locator("input").fill("histogram");
  await page.keyboard.press("Enter");
  await expect(page.locator('[data-testid^="node-histogram"]')).toBeVisible();
  const inspector = page.getByRole("complementary", { name: "Inspector" });
  // column lists come from the data reaching the node; the group list offers categories only
  await expect(inspector.getByLabel("Group by").locator("option", { hasText: "track" })).toHaveCount(1);
  await expect(inspector.getByLabel("Group by").locator("option", { hasText: "study_hours" })).toHaveCount(0);
  // a fixed number of bars appears only for that rule, and an impossible value is flagged on the field
  await expect(inspector.getByLabel("Number of bars")).toHaveCount(0);
  await inspector.getByLabel("Binning rule").selectOption("count");
  const bars = inspector.getByLabel("Number of bars");
  await bars.fill("0");
  await expect(inspector.getByText("The smallest allowed value is 1.")).toBeVisible();
  await expect(bars).toHaveAttribute("aria-invalid", "true");
  await bars.fill("12");
  await expect(inspector.getByText("The smallest allowed value is 1.")).toHaveCount(0);
  // colours: a palette swatch sets the bar colour
  const orange = inspector.getByRole("button", { name: "Use colour #E69F00" });
  await orange.click();
  await expect(orange).toHaveAttribute("aria-pressed", "true");
  await expect(inspector.getByLabel("Bar colour")).toHaveValue("#e69f00");
});

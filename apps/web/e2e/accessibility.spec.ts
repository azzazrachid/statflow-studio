import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { setLanguage, toggleTheme } from "./toolbar";

/** WCAG 2.1 A/AA rules from axe-core; serious and critical violations fail the test. */
async function expectAccessible(page: Page, screen: string) {
  await page.waitForTimeout(500); // let transitions settle so colours are final
  const result = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  const serious = result.violations
    .filter((v) => v.impact === "serious" || v.impact === "critical")
    .map((v) => `${screen}: ${v.id} — ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
  expect(serious).toEqual([]);
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("statflow.firstResultShown", "1");
  });
});

test("first-launch wizard and home screen", async ({ page }) => {
  await page.goto("/");
  await expectAccessible(page, "wizard");
  await page.getByTestId("wizard-skip").click();
  await expectAccessible(page, "home");
});

for (const theme of ["light", "dark"] as const) {
  test(`workspace, report, Flow Guide, Academy and Story (${theme})`, async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("statflow.wizardDone", "1"));
    await page.goto("/");
    if (theme === "dark") await toggleTheme(page);
    await page.getByTestId("home-template").click();
    await page.getByTestId("template-questionnaire").click();
    await page.locator('[data-testid="node-rel_sat"]').click();
    await expectAccessible(page, "report");
    await page.getByTestId("guide-toggle").click();
    await expectAccessible(page, "guide");
    await page.getByTestId("guide-toggle").click();
    await page.getByTestId("more-menu").click();
    await page.getByTestId("academy-open").click();
    await expectAccessible(page, "academy");
    await page.keyboard.press("Escape");
    await page.mouse.click(5, 300);
    await page.getByTestId("more-menu").click();
    await page.getByTestId("story-open").click();
    await expectAccessible(page, "story");
    await page.keyboard.press("Escape");
    await page.mouse.click(5, 300);
    await page.getByTestId("share").click();
    await expectAccessible(page, "export");
  });
}

test("workspace in Arabic (right-to-left)", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("statflow.wizardDone", "1"));
  await page.goto("/");
  await page.getByTestId("home-sample").click();
  await page.locator('[data-testid^="node-describe"]').click();
  await setLanguage(page, "ar");
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expectAccessible(page, "workspace-ar");
  await page.getByTestId("more-menu").click();
  await page.getByTestId("classic-toggle").click();
  await page.getByTestId("classic-analyse").click();
  await expectAccessible(page, "classic-menu-ar");
});

for (const variant of ["light", "dark", "ar"] as const) {
  test(`code inspector (${variant})`, async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("statflow.wizardDone", "1"));
    await page.goto("/");
    if (variant === "dark") await toggleTheme(page);
    await page.getByTestId("home-sample").click();
    const describe = page.locator('[data-testid^="node-describe"]').first();
    await expect(describe.locator('[data-testid^="badge-"]')).toBeVisible();
    await describe.locator('[data-testid^="code-"]').click();
    await expect(page.getByTestId("code-editor")).toBeVisible();
    if (variant === "ar") {
      await setLanguage(page, "ar");
      await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
    }
    await expectAccessible(page, `code-${variant}`);
    await page.getByTestId("code-tab-dependencies").click();
    await expectAccessible(page, `code-dependencies-${variant}`);
  });
}

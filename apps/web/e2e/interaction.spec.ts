import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Stage 5: @ mentions, the deterministic command parser, diff cards, undo and clarifying questions —
// with AI off, so these run on any computer.
const ENGINE = process.env.STATFLOW_ENGINE_URL ?? "http://127.0.0.1:8765";

test.beforeEach(async ({ page, request }) => {
  await request.put(`${ENGINE}/api/guide/settings`, { data: { provider: "off" } });
  await page.addInitScript(() => {
    localStorage.setItem("statflow.wizardDone", "1");
    localStorage.setItem("statflow.firstResultShown", "1");
  });
  await page.goto("/");
  await page.getByTestId("home-sample").click();
  await expect(page.locator('[data-testid^="node-describe"] [data-testid^="badge-"]').first()).toBeVisible();
});

async function addHistogram(page: Page) {
  await page.locator('[data-testid^="node-read"]').first().click();
  await page.locator("body").press("Control+k");
  await page.getByTestId("command-palette").locator("input").fill("histogram");
  await page.keyboard.press("Enter");
}

test("flagship: @mention, a typed command, a diff card, Apply and Undo", async ({ page }) => {
  await addHistogram(page);
  const hist = page.locator('[data-testid^="node-histogram"]').first();
  await expect(hist.locator('[data-testid^="badge-"]')).toHaveText(/Done|Up to date|Check warnings/);
  const id = ((await hist.getAttribute("data-testid")) ?? "").replace(/^node-/, "");

  await page.keyboard.press("Control+l");
  const box = page.getByTestId("guide-question");
  await box.pressSequentially("@hist");
  await expect(page.getByTestId("mention-list")).toContainText("Histogram");
  await box.press("Enter");
  await expect(box).toHaveValue(`@${id} `);
  await box.pressSequentially("bins 30, colour dark blue, no grid");
  await page.getByTestId("guide-ask").click();

  const card = page.getByTestId("change-card");
  await expect(card).toHaveAttribute("data-impact", "cosmetic");
  await expect(card.getByTestId(`change-row-${id}-bins`)).toContainText("30");
  await expect(card.getByTestId(`change-row-${id}-fill_color`)).toContainText("#1f3a93");
  await expect(card.getByTestId(`change-row-${id}-show_grid`)).toContainText("off");
  expect(
    (await new AxeBuilder({ page }).include('[data-testid="change-card"]').analyze()).violations,
  ).toEqual([]);

  await card.getByTestId("change-apply").click();
  await expect(card.getByTestId("change-applied")).toBeVisible();
  await expect(page.getByTestId("guide-message")).toContainText("Changed:");
  await hist.click();
  const inspector = page.getByRole("complementary", { name: "Inspector" });
  await expect(inspector.getByTestId("provenance-bins")).toHaveText(/cmd/);

  await card.getByTestId("change-undo").click();
  await expect(card).toHaveAttribute("data-status", "pending");
  await expect(inspector.getByTestId("provenance-bins")).toHaveCount(0);
});

test("an ambiguous reference is asked about, never guessed", async ({ page }) => {
  await addHistogram(page);
  await addHistogram(page);
  await expect(page.locator('[data-testid^="node-histogram"]')).toHaveCount(2);
  await page.keyboard.press("Control+l");
  await page.getByTestId("guide-question").fill("make the histogram red");
  await page.getByTestId("guide-ask").click();
  await expect(page.getByTestId("guide-message")).toContainText("Which one");
  const choice = page.locator('[data-testid^="clarify-"]').first();
  await choice.hover();
  await expect(page.locator("[data-highlight]")).toHaveCount(1); // the canvas shows which node it is
  await choice.click();
  await expect(page.getByTestId("change-card")).toHaveAttribute("data-impact", "cosmetic");
  await expect(page.getByTestId("change-card").locator('[data-testid$="-fill_color"]')).toHaveCount(1);
});

test("/describe-data and remove @node with a structural confirmation", async ({ page }) => {
  await addHistogram(page);
  await page.keyboard.press("Control+l");
  const box = page.getByTestId("guide-question");
  await box.fill("/describe-data");
  await page.getByTestId("guide-ask").click();
  await expect(page.getByTestId("guide-message")).toContainText("300 rows");

  const hist = page.locator('[data-testid^="node-histogram"]').first();
  const id = ((await hist.getAttribute("data-testid")) ?? "").replace(/^node-/, "");
  await box.fill(`remove @${id}`);
  await page.getByTestId("guide-ask").click();
  const card = page.getByTestId("change-card");
  await expect(card).toHaveAttribute("data-impact", "structural");
  await card.getByTestId("change-apply").click();
  await expect(card.getByTestId("change-confirm-text")).toBeVisible();
  await expect(page.locator('[data-testid^="node-histogram"]')).toHaveCount(1); // not yet
  await card.getByTestId("change-confirm").click();
  await expect(page.locator('[data-testid^="node-histogram"]')).toHaveCount(0);
  await page.locator("body").press("Control+z");
  await expect(page.locator('[data-testid^="node-histogram"]')).toHaveCount(1);
});

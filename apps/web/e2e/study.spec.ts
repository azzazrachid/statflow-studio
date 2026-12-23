import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// Study Mode (Phase 4) on the real engine: consent, a timed task that is recorded, the questionnaires
// and the anonymised CSV export. The engine runs with a temporary user data directory (playwright.config).
const ENGINE = process.env.STATFLOW_ENGINE_URL ?? "http://127.0.0.1:8765";

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("statflow.wizardDone", "1");
    localStorage.setItem("statflow.firstResultShown", "1");
    localStorage.setItem("statflow.studyMode", "1");
  });
  await page.goto("/");
});

async function openStudy(page: import("@playwright/test").Page) {
  await page.locator("body").press("Control+k");
  await page.getByTestId("command-palette").locator("input").fill("Study Mode");
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("study-start")).toBeVisible();
}

test("consent, a timed task and its record", async ({ page, request }) => {
  await openStudy(page);
  await page.getByTestId("study-consent").check();
  await page.getByTestId("study-begin").click();
  const panel = page.getByTestId("study-panel");
  await expect(panel).toBeVisible();
  await expect(panel).toContainText("Task 1 of 5");

  await panel.getByRole("button", { name: "Open the task" }).click();
  await expect(page.locator('[data-testid^="node-"]').first()).toBeVisible();
  await panel.getByRole("button", { name: "Start the timer" }).click();
  await expect(page.getByTestId("study-timer")).not.toHaveText("00:00");
  await panel.getByRole("button", { name: "I finished this task" }).click();
  await expect(page.getByTestId("study-check")).toBeVisible();

  const sessions = await (await request.get(`${ENGINE}/api/study/sessions`)).json();
  expect(sessions[0].tasks_done).toBe(1);
});

test("questionnaires and CSV export from a resumed session", async ({ page, request }) => {
  const created = await request.post(`${ENGINE}/api/study/sessions`, {
    data: { condition: "statflow", set: "A", profile: { consent: true } },
  });
  const session = await created.json();
  const tasks = ["T1", "T2", "T3", "T4", "T5"].map((t) => ({ task_id: t, seconds: 30, success: true }));
  await request.patch(`${ENGINE}/api/study/sessions/${session.participant}?condition=statflow`, {
    data: { tasks },
  });

  await openStudy(page);
  await page.getByLabel("Participant code").fill(session.participant);
  await page.getByRole("button", { name: "Resume" }).click();
  await expect(page.getByTestId("study-panel")).toContainText("Questionnaires");

  for (let i = 1; i <= 10; i++) {
    await page
      .getByRole("group", { name: `SUS ${i}`, exact: true })
      .getByRole("button", { name: "3" })
      .click();
  }
  for (let i = 1; i <= 8; i++) {
    await page
      .getByRole("group", { name: `Transparency ${i}`, exact: true })
      .getByRole("button", { name: "4" })
      .click();
  }
  for (const slider of await page.getByTestId("study-panel").getByRole("slider").all()) {
    await slider.fill("40");
  }
  const axe = await new AxeBuilder({ page }).include('[data-testid="study-panel"]').analyze();
  expect(axe.violations.filter((v) => ["serious", "critical"].includes(v.impact ?? ""))).toEqual([]);

  await page.getByTestId("study-submit").click();
  await expect(page.getByTestId("study-panel")).toContainText("Thank you!");
  const download = page.waitForEvent("download");
  await page.getByTestId("study-export").click();
  expect((await download).suggestedFilename()).toBe("study_merged.csv");
});

import { resolve } from "node:path";
import { expect, test, type Page } from "@playwright/test";

// Screenshots for docs/how-to/study-mode.md: consent, a task with its timer, the questionnaires.
const OUT = resolve(import.meta.dirname, "../../../docs/assets/screenshots");
const ENGINE = process.env.STATFLOW_ENGINE_URL ?? "http://127.0.0.1:8765";

async function openStudy(page: Page) {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript(() => {
    localStorage.setItem("statflow.wizardDone", "1");
    localStorage.setItem("statflow.firstResultShown", "1");
    localStorage.setItem("statflow.studyMode", "1");
  });
  await page.goto("/");
  await page.locator("body").press("Control+k");
  await page.getByTestId("command-palette").locator("input").fill("Study Mode");
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("study-start")).toBeVisible();
}

test("consent and a task", async ({ page }) => {
  await openStudy(page);
  await page.screenshot({ path: `${OUT}/study-consent.png` });
  await page.getByTestId("study-consent").check();
  await page.getByTestId("study-begin").click();
  await expect(page.getByTestId("study-panel")).toBeVisible();
  await page.getByTestId("study-panel").getByRole("button", { name: "Start the timer" }).click();
  await page.waitForTimeout(1200);
  await page.getByTestId("study-panel").screenshot({ path: `${OUT}/study-task.png` });
});

test("questionnaires and the export screen", async ({ page, request }) => {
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
  const panel = page.getByTestId("study-panel");
  await expect(panel).toContainText("Questionnaires");
  for (let i = 1; i <= 10; i++) {
    await page
      .getByRole("group", { name: `SUS ${i}`, exact: true })
      .getByRole("button", { name: "4" })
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
  await panel.getByText("SUS", { exact: true }).scrollIntoViewIfNeeded();
  await panel.screenshot({ path: `${OUT}/study-questions.png` });
  await page.getByTestId("study-submit").click();
  await expect(panel).toContainText("Thank you!");
  await panel.screenshot({ path: `${OUT}/study-done.png` });
});

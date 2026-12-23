import type { Page } from "@playwright/test";

/** Language, theme and the other secondary settings live in the toolbar's "More" menu. */
export async function setLanguage(page: Page, code: string) {
  await page.getByTestId("more-menu").click();
  await page.getByTestId("language").selectOption(code);
  await page.keyboard.press("Escape");
}

export async function toggleTheme(page: Page) {
  await page.getByTestId("more-menu").click();
  await page
    .getByTestId("more-panel")
    .getByRole("button", { name: /theme|thème|الوضع/i })
    .click();
}

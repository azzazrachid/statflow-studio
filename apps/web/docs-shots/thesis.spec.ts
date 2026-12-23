import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test, type Page } from "@playwright/test";

// Thesis figures (§14.3), 1920×1080. By default the English / light set is captured under the given
// names; set THESIS_LANGS and THESIS_THEMES to regenerate every language and theme (the files then carry
// a _<lang>_<theme> suffix so the numbered set stays intact):
//   pnpm --filter web docs:shots -- thesis
//   $env:THESIS_LANGS="en,fr,ar"; $env:THESIS_THEMES="light,dark"; pnpm --filter web docs:shots -- thesis
const OUT = resolve(import.meta.dirname, "../../../docs/assets/screenshots");
const LOCALES = resolve(import.meta.dirname, "../src/i18n/locales");
const ENGINE = process.env.STATFLOW_ENGINE_URL ?? "http://127.0.0.1:8765";
const LANGS = (process.env.THESIS_LANGS ?? "en").split(",");
const THEMES = (process.env.THESIS_THEMES ?? "light").split(",");
test.setTimeout(600_000); // thirteen figures per language and theme

/** A translated interface label, read from the same JSON files the app uses. */
function label(lang: string, key: string): string {
  const data = JSON.parse(readFileSync(resolve(LOCALES, `${lang}.json`), "utf8")) as Record<string, unknown>;
  return key
    .split(".")
    .reduce<unknown>((o, k) => (o as Record<string, unknown> | undefined)?.[k], data) as string;
}

async function open(
  page: Page,
  lang: string,
  theme: string,
  opts: { wizard?: boolean; dock?: string } = {},
): Promise<void> {
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.addInitScript(
    ({ lang, theme, wizard, dock }) => {
      localStorage.setItem("statflow.lang", lang);
      localStorage.setItem("statflow.theme", theme);
      localStorage.setItem("statflow.firstResultShown", "1");
      localStorage.setItem("statflow.inspectorWide", "0");
      localStorage.removeItem("statflow.session");
      if (wizard) localStorage.removeItem("statflow.wizardDone");
      else localStorage.setItem("statflow.wizardDone", "1");
      if (dock) localStorage.setItem("statflow.dock", JSON.stringify({ open: true, tab: dock, height: 430 }));
      else localStorage.removeItem("statflow.dock");
    },
    { lang, theme, wizard: opts.wizard ?? false, dock: opts.dock ?? "" },
  );
  await page.goto("/");
}

async function shot(page: Page, name: string, lang: string, theme: string): Promise<void> {
  const suffix = lang === "en" && theme === "light" ? "" : `_${lang}_${theme}`;
  await page.waitForTimeout(400);
  await page.screenshot({ path: `${OUT}/${name}${suffix}.png` });
}

async function sample(page: Page): Promise<void> {
  await page.getByTestId("home-sample").click();
  await expect(page.locator('[data-testid^="node-describe"] [data-testid^="badge-"]').first()).toBeVisible({
    timeout: 30_000,
  });
}

async function addNode(page: Page, nodeType: string, prefix: string) {
  await page.locator('[data-testid^="node-read"]').first().click();
  await page.locator("body").press("Control+k");
  await page.getByTestId("command-palette").locator("input").fill(nodeType);
  await page.keyboard.press("Enter");
  const node = page.locator(`[data-testid^="node-${prefix}"]`).first();
  await expect(node).toBeVisible();
  return node;
}

async function ask(page: Page, question: string): Promise<void> {
  await page.keyboard.press("Control+l");
  await page.getByTestId("guide-question").fill(question);
  await page.getByTestId("guide-ask").click();
  await expect(page.getByTestId("plan-card")).toBeVisible({ timeout: 30_000 });
}

for (const lang of LANGS) {
  for (const theme of THEMES) {
    test(`thesis figures (${lang}, ${theme})`, async ({ page, request }) => {
      await request.put(`${ENGINE}/api/guide/settings`, { data: { provider: "off" } });

      // Fig. 17 - first launch: profile, language and AI provider
      await open(page, lang, theme, { wizard: true });
      await expect(page.getByTestId("wizard")).toBeVisible();
      await shot(page, "fig17_first_launch_wizard", lang, theme);

      // Fig. 18 - main interface: journey bar, canvas, inspector, bottom panel
      await open(page, lang, theme, { dock: "assistant" });
      await sample(page);
      await shot(page, "fig18_main_interface", lang, theme);

      // Fig. 19 and 22 - the question, the editable plan card, the method options
      await ask(page, "Do students who attended tutoring obtain better final grades?");
      await page.getByTestId("plan-card").screenshot({
        path: `${OUT}/fig19_ask_plan_card${lang === "en" && theme === "light" ? "" : `_${lang}_${theme}`}.png`,
      });
      await shot(page, "fig22_method_advisor", lang, theme);

      // Fig. 23 - three-layer results of the descriptive node
      await page.locator('[data-testid^="node-describe"]').first().click();
      await expect(page.getByTestId("interpretation")).toBeVisible();
      await shot(page, "fig23_three_layer_results", lang, theme);

      // Fig. 20 - data quality
      await open(page, lang, theme);
      await sample(page);
      await addNode(page, "explore.data_quality", "data_quality");
      await page.waitForTimeout(4000); // the node runs on the sample data
      await shot(page, "fig20_data_quality", lang, theme);

      // Fig. 21 - explore previews (describe + histogram with its preview)
      const hist = await addNode(page, "viz.histogram", "histogram");
      await hist.click();
      await hist.locator("select").first().selectOption("study_hours");
      await page.waitForTimeout(4000); // the histogram runs on the sample data
      await shot(page, "fig21_explore_previews", lang, theme);

      // Fig. 25 - code behind a step (Monaco inspector)
      await page.locator('[data-testid^="node-describe"]').first().click();
      await page.locator('[data-testid^="node-describe"] [data-testid^="code-"]').first().click();
      await expect(page.getByTestId("code-inspector")).toBeVisible({ timeout: 30_000 });
      await shot(page, "fig25_code_export", lang, theme);

      // Fig. 26 - history with user and AI actions
      await page.getByTestId("dock-tab-history").click();
      await shot(page, "fig26_history", lang, theme);

      // Fig. 27 - the pitfall guardian on a causal claim (the observational note)
      await ask(page, "Does tutoring improve final grades?");
      await expect(page.getByTestId("observational-note")).toBeVisible({ timeout: 30_000 });
      await shot(page, "fig27_pitfall_guardian", lang, theme);

      // Fig. 24 - report builder
      await open(page, lang, theme, { dock: "report" });
      await sample(page);
      await expect(page.getByTestId("report-tab")).toBeVisible();
      await shot(page, "fig24_word_report", lang, theme);

      // Fig. 28 - AI settings
      await page.keyboard.press("Control+l");
      await page.getByTestId("assistant-settings").click();
      await expect(page.getByTestId("ai-settings")).toBeVisible();
      await shot(page, "fig28_ai_settings", lang, theme);
      await page.getByTestId("ai-settings").locator("button").first().click();

      // Fig. 29 - dashboard and story mode
      await page.locator("body").press("Control+k");
      await page.getByTestId("command-palette").locator("input").fill(label(lang, "story.tab"));
      await page.keyboard.press("Enter");
      await shot(page, "fig29_dashboard_story", lang, theme);
    });
  }
}

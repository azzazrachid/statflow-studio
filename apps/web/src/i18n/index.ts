import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import en from "./locales/en.json";
import fr from "./locales/fr.json";
import ar from "./locales/ar.json";

export const LANGUAGES = [
  { code: "en", label: "English", dir: "ltr" },
  { code: "fr", label: "Français", dir: "ltr" },
  { code: "ar", label: "العربية", dir: "rtl" },
] as const;

export type LanguageCode = (typeof LANGUAGES)[number]["code"];

const stored = typeof localStorage !== "undefined" ? localStorage.getItem("statflow.lang") : null;
const browser = typeof navigator !== "undefined" ? navigator.language.slice(0, 2) : "en";
const initial = (stored ?? (["en", "fr", "ar"].includes(browser) ? browser : "en")) as LanguageCode;

export function applyDirection(lang: string): void {
  const dir = LANGUAGES.find((l) => l.code === lang)?.dir ?? "ltr";
  document.documentElement.lang = lang;
  document.documentElement.dir = dir;
}

void i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, fr: { translation: fr }, ar: { translation: ar } },
  lng: initial,
  fallbackLng: "en",
  interpolation: { escapeValue: false },
});

i18n.on("languageChanged", (lng) => {
  localStorage.setItem("statflow.lang", lng);
  applyDirection(lng);
});
if (typeof document !== "undefined") applyDirection(initial);

export default i18n;

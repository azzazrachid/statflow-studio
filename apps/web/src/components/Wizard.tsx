import { useState } from "react";
import { useTranslation } from "react-i18next";
import { LANGUAGES } from "../i18n";
import { PROFILES, setProfile, type Profile } from "../lib/session";

/** First launch (§7.16): language and profile. The profile only sets defaults (explanation level). */
export function Wizard({ onDone }: { onDone: (p: Profile) => void }) {
  const { t, i18n } = useTranslation();
  const [choice, setChoice] = useState<Profile>("student");
  const finish = (p: Profile | null) => {
    if (p) setProfile(p);
    localStorage.setItem("statflow.wizardDone", "1");
    onDone(p ?? "student");
  };
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black/40">
      <div
        role="dialog"
        aria-modal="true"
        aria-label={t("wizard.title")}
        className="surface w-[34rem] rounded-2xl p-6 shadow-2xl"
        data-testid="wizard"
      >
        <h2 className="text-xl font-semibold">{t("wizard.title")}</h2>
        <p className="mt-1 text-sm text-muted">{t("wizard.intro")}</p>
        <label className="mt-4 block text-sm">
          <span className="font-medium">{t("wizard.language")}</span>
          <select
            className="input mt-1"
            value={i18n.language}
            onChange={(e) => void i18n.changeLanguage(e.target.value)}
          >
            {LANGUAGES.map((l) => (
              <option key={l.code} value={l.code}>
                {l.label}
              </option>
            ))}
          </select>
        </label>
        <fieldset className="mt-4">
          <legend className="text-sm font-medium">{t("wizard.profile")}</legend>
          <div className="mt-2 grid grid-cols-2 gap-2">
            {PROFILES.map((p) => (
              <label
                key={p}
                className={`flex cursor-pointer flex-col rounded-xl border-2 p-3 text-sm ${choice === p ? "border-[var(--color-accent)] bg-[var(--color-accent-soft)]" : "border-base"}`}
              >
                <input
                  type="radio"
                  name="profile"
                  className="sr-only"
                  checked={choice === p}
                  onChange={() => setChoice(p)}
                />
                <span className="font-semibold">{t(`wizard.profiles.${p}`)}</span>
                <span className="text-xs text-muted">{t(`wizard.profileHints.${p}`)}</span>
              </label>
            ))}
          </div>
        </fieldset>
        <div className="mt-5 flex justify-end gap-2">
          <button type="button" className="btn" onClick={() => finish(null)} data-testid="wizard-skip">
            {t("wizard.skip")}
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => finish(choice)}
            data-testid="wizard-done"
          >
            {t("wizard.start")}
          </button>
        </div>
      </div>
    </div>
  );
}

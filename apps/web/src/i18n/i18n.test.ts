import { describe, expect, it } from "vitest";
import en from "./locales/en.json";
import fr from "./locales/fr.json";
import ar from "./locales/ar.json";

function keys(obj: object, prefix = ""): string[] {
  return Object.entries(obj).flatMap(([k, v]) =>
    v && typeof v === "object" ? keys(v, `${prefix}${k}.`) : [`${prefix}${k}`],
  );
}

describe("translations", () => {
  const base = keys(en).sort();
  it.each([
    ["fr", fr],
    ["ar", ar],
  ])("%s has exactly the same keys as en", (_, locale) => {
    expect(keys(locale).sort()).toEqual(base);
  });
  it.each([
    ["fr", fr],
    ["ar", ar],
  ])("%s keeps every {{placeholder}}", (_, locale) => {
    const flat = (o: object) =>
      Object.fromEntries(
        keys(o).map((k) => [k, k.split(".").reduce<unknown>((a, p) => (a as Record<string, unknown>)[p], o)]),
      );
    const e = flat(en);
    const l = flat(locale);
    for (const k of base) {
      const ph = (s: unknown) => (String(s).match(/{{\w+}}/g) ?? []).sort();
      expect(ph(l[k]), k).toEqual(ph(e[k]));
    }
  });
});

import { describe, expect, it } from "vitest";
import { formulaRuns } from "./bidi";

const ltr = (text: string) =>
  formulaRuns(text)
    .filter((r) => r.ltr)
    .map((r) => r.text);

describe("formulaRuns", () => {
  it("marks statistics and intervals inside Arabic sentences", () => {
    const text = "المتوسط 12.20 (95% فترة الثقة [11.93, 12.47])، (p = .139)، d لكوهين = 0.09، n = 300.";
    expect(ltr(text)).toEqual(["[11.93, 12.47]", "p = .139", "n = 300"]);
  });

  it("keeps argument lists and Greek symbols with their value", () => {
    expect(ltr("F(2, 297) = 3.10، p < .001، χ²(28, N = 300) = 458.66، η² = .06")).toEqual([
      "F(2, 297) = 3.10",
      "p < .001",
      "χ²(28, N = 300) = 458.66",
      "η² = .06",
    ]);
  });

  it("returns the text unchanged when there is no formula", () => {
    expect(formulaRuns("لا يوجد فرق واضح")).toEqual([{ text: "لا يوجد فرق واضح", ltr: false }]);
    expect(
      formulaRuns("a = 1 b")
        .map((r) => r.text)
        .join(""),
    ).toBe("a = 1 b");
  });
});

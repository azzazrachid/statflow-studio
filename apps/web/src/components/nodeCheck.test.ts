import { describe, expect, it } from "vitest";
import i18n from "../i18n";
import { checkedColumns, issueText, uiLevel } from "./nodeCheck";

describe("parameter levels and validation messages", () => {
  it("maps v1 levels to the four v2 levels", () => {
    expect(uiLevel("beginner")).toBe("essential");
    expect(uiLevel(undefined)).toBe("standard");
    expect(uiLevel("advanced")).toBe("advanced");
    expect(uiLevel("expert")).toBe("expert");
  });

  it("translates issues with their values and falls back to the engine's English", async () => {
    const t = i18n.getFixedT("fr");
    const issue = {
      param: "outcome",
      code: "column_kind" as const,
      message: "'Outcome': 'gender' is categorical, but numeric is needed.",
      severity: "error" as const,
      values: { column: "gender", kind: "categorical", expected: "numeric" },
    };
    expect(issueText(t, issue)).toBe(
      "« gender » est de type catégoriel ; ce réglage demande des données de type numérique.",
    );
    const min = { ...issue, code: "minimum" as const, values: { minimum: 1 } };
    expect(issueText(i18n.getFixedT("en"), min)).toBe("The smallest allowed value is 1.");
    const rule = { ...issue, code: "constraint" as const, message: "L1 needs the saga solver." };
    expect(issueText(t, rule)).toBe("L1 needs the saga solver.");
  });

  it("reads propagated columns per port", () => {
    const cols = [{ name: "age", kind: "numeric" as const, dtype: "int64", missing: 0 }];
    expect(checkedColumns({ issues: [], ports: { table: cols } }, "table")).toBe(cols);
    expect(checkedColumns({ issues: [], ports: { table: null } }, "table")).toBeNull();
    expect(checkedColumns({ issues: [], ports: {} }, undefined)).toBeNull();
  });
});

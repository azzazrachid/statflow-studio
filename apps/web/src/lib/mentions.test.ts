import { describe, expect, it } from "vitest";
import { activeTrigger, fuzzy, mentionedIds, mentionNodes, suggestions } from "./mentions";

const nodes = [
  { id: "read", data: { type: "io.read_csv", params: {} } },
  { id: "hist_1", data: { type: "viz.histogram", params: { column: "final_grade" } } },
  { id: "hist_2", data: { type: "viz.histogram", params: { column: "age" } } },
  { id: "t1", data: { type: "stats.t_test_independent", params: {}, label: "Tutoring effect" } },
];
const names: Record<string, string> = {
  "io.read_csv": "Read CSV",
  "viz.histogram": "Histogram",
  "stats.t_test_independent": "Compare two groups",
};
const entries = mentionNodes(
  nodes,
  (n) => names[n.data.type],
  (type) => type.split(".")[0],
  (type) => (type === "viz.histogram" ? ["column"] : []),
  (id) => (id === "t1" ? "done" : undefined),
);

describe("mentions", () => {
  it("tells duplicate labels apart by their variable and keeps own labels", () => {
    expect(entries.map((e) => e.display)).toEqual([
      "Read CSV",
      "Histogram (final_grade)",
      "Histogram (age)",
      "Tutoring effect",
    ]);
  });

  it("finds the reference being typed before the caret", () => {
    expect(activeTrigger("make @his", 9)).toEqual({ trigger: "@", query: "his", start: 5 });
    expect(activeTrigger("/exp", 4)).toEqual({ trigger: "/", query: "exp", start: 0 });
    expect(activeTrigger("a / b", 3)).toBeNull(); // commands only at the start
    expect(activeTrigger("email@x", 7)).toBeNull();
  });

  it("suggests nodes by fuzzy label, results only for nodes that ran, and commands", () => {
    const s = suggestions(
      "@",
      "hist",
      entries,
      [],
      (c) => c,
      (t) => t,
    );
    expect(s.slice(0, 2).map((x) => x.insert)).toEqual(["@hist_1 ", "@hist_2 "]);
    expect(
      suggestions(
        "#",
        "",
        entries,
        [],
        (c) => c,
        (t) => t,
      ).map((x) => x.id),
    ).toEqual(["t1"]);
    expect(
      suggestions(
        "/",
        "fix",
        entries,
        [],
        (c) => c,
        (t) => t,
      )[0].insert,
    ).toBe("/fix-issues ");
    const cols = suggestions(
      "@",
      "read.fin",
      entries,
      [{ node: "read", name: "final_grade", kind: "numeric" }],
      (c) => c,
      (t) => t,
    );
    expect(cols[0].insert).toBe("@read.final_grade ");
  });

  it("scores substrings before scattered letters and rejects non-matches", () => {
    expect(fuzzy("gram", "Histogram")).toBeLessThan(fuzzy("hsgm", "Histogram"));
    expect(fuzzy("xyz", "Histogram")).toBe(-1);
  });

  it("lists mentioned node ids for pulsing", () => {
    expect(mentionedIds("@hist_1 and #t1.result, not mail@hist_2", ["hist_1", "hist_2", "t1"])).toEqual([
      "hist_1",
      "t1",
    ]);
  });
});

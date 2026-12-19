import { beforeEach, describe, expect, it } from "vitest";
import type { Mission } from "../api/types";
import { learningDays, mastery, useAcademy } from "./academy";

const mission = (id: string, concept: Mission["concept"], kinds: string[]): Mission => ({
  id,
  concept,
  minutes: 5,
  dataset: "sample://students.csv",
  illustration: concept,
  title: id,
  story: "",
  takeaway: "",
  steps: kinds.map((k) => ({ text: k, kind: k, event: k === "event" ? "export_code" : null })),
});

describe("academy", () => {
  beforeEach(() => {
    localStorage.clear();
    useAcademy.setState({ completed: {}, active: null, status: [], events: [], streaks: false });
  });

  it("completes a mission only when every workflow check passes", () => {
    const m = mission("a", "comparison", ["node", "after"]);
    useAcademy.getState().start(m);
    useAcademy.getState().setStatus([true, false]);
    expect(useAcademy.getState().completed).toEqual({});
    useAcademy.getState().setStatus([true, true]);
    expect(Object.keys(useAcademy.getState().completed)).toEqual(["a"]);
    expect(JSON.parse(localStorage.getItem("statflow.academy")!).completed.a).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });

  it("event steps tick only when the app records the event", () => {
    const m = mission("b", "reproducibility", ["node", "event"]);
    useAcademy.getState().start(m);
    useAcademy.getState().setStatus([true, null]);
    expect(useAcademy.getState().status).toEqual([true, false]);
    useAcademy.getState().record("export_code");
    expect(useAcademy.getState().status).toEqual([true, true]);
    expect(useAcademy.getState().completed.b).toBeDefined();
  });

  it("computes mastery per concept and distinct learning days", () => {
    const ms = [
      mission("a", "comparison", []),
      mission("b", "comparison", []),
      mission("c", "regression", []),
    ];
    expect(mastery(ms, { a: "2026-12-19" })).toEqual({ comparison: [1, 2], regression: [0, 1] });
    expect(learningDays({ a: "2026-12-19", b: "2026-12-19", c: "2026-12-20" })).toBe(2);
  });
});

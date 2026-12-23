import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import "../i18n";

const api = vi.hoisted(() => ({
  studyConfig: vi.fn(),
  studyTexts: vi.fn(),
  studyStart: vi.fn(),
  studyUpdate: vi.fn(),
  studyCheck: vi.fn(),
  studyExport: vi.fn(),
  template: vi.fn(),
}));
vi.mock("../api/client", () => ({ api, ApiError: class extends Error {} }));
vi.mock("../lib/platform", () => ({ downloadText: vi.fn() }));

import { StudyMode } from "./StudyMode";

const TASKS = ["T1", "T2", "T3", "T4", "T5"];
const CONFIG = {
  conditions: ["statflow", "external"],
  sets: ["A", "B"],
  tasks: TASKS,
  languages: ["en", "fr", "ar"],
  task_meta: TASKS.map((t) => ({
    task_id: t,
    set: "A",
    dataset: t === "T1" ? "sample://students.csv" : "",
    template: t === "T4" ? "compare_groups" : "",
    reproduce: t === "T5",
  })),
};
const TEXTS = {
  language: "en",
  consent: { title: "Informed consent", text: "You take part in a study.", accept: "I agree." },
  profile: {
    age_band: "Age",
    gender: "Gender",
    field: "Field",
    stats_experience: "Experience",
    languages: "Languages",
  },
  tasks: Object.fromEntries(TASKS.map((t) => [t, { title: `Title ${t}` }])),
  briefs: Object.fromEntries(TASKS.map((t) => [`${t}_A`, `Brief ${t}`])),
  sus: { instruction: "Rate", items: Array.from({ length: 10 }, (_, i) => `SUS item ${i + 1}`) },
  tlx: {
    instruction: "Rate",
    scales: {
      mental: "Mental",
      physical: "Physical",
      temporal: "Temporal",
      performance: "Performance",
      effort: "Effort",
      frustration: "Frustration",
    },
  },
  transparency: {
    instruction: "Rate",
    items: Array.from({ length: 8 }, (_, i) => `Transparency item ${i + 1}`),
  },
  quiz: { instruction: "Answer", items: Array.from({ length: 5 }, (_, i) => `Quiz item ${i + 1}`) },
};
const SESSION = {
  participant: "P-ABC123",
  condition: "statflow",
  set: "A",
  started_at: "2026-12-22T10:00:00+00:00",
  finished_at: "",
  profile: {
    age_band: "18–24",
    gender: "Female",
    field_of_study: "ESGEN",
    stats_experience: "some",
    languages: ["en"],
    consent: true,
  },
  tasks: [],
  questionnaire: { sus: [], tlx: {}, transparency: [], quiz: [], quiz_answers: [] },
};

beforeEach(() => {
  api.studyConfig.mockReset().mockResolvedValue(CONFIG);
  api.studyTexts.mockReset().mockResolvedValue(TEXTS);
  api.studyStart.mockReset().mockResolvedValue(SESSION);
  api.studyUpdate
    .mockReset()
    .mockImplementation(async (_p: string, body: Record<string, unknown>) => ({ ...SESSION, ...body }));
  api.studyCheck.mockReset().mockResolvedValue({
    task_id: "T1",
    set: "A",
    success: true,
    identical_rerun: null,
    methods: ["stats.t_test_independent"],
    reference_node: "stats.t_test_independent",
    expected: {},
  });
});

describe("Study Mode", () => {
  it("asks for consent before starting", async () => {
    render(<StudyMode onClose={() => {}} />);
    const begin = (await screen.findByTestId("study-begin")) as HTMLButtonElement;
    expect(begin.disabled).toBe(true);
    fireEvent.click(screen.getByTestId("study-consent"));
    expect(begin.disabled).toBe(false);
    expect(screen.getByText("You take part in a study.")).toBeTruthy();
  });

  it("times a task, judges it and records it", async () => {
    render(<StudyMode onClose={() => {}} />);
    fireEvent.click(await screen.findByTestId("study-consent"));
    fireEvent.click(screen.getByTestId("study-begin"));
    expect(await screen.findByTestId("study-panel")).toBeTruthy();
    expect(screen.getByText("Brief T1")).toBeTruthy();
    expect(screen.getByText(/Task 1 of 5/)).toBeTruthy();
    fireEvent.click(screen.getByText("Start the timer"));
    fireEvent.click(screen.getByText("I finished this task"));
    await waitFor(() => expect(api.studyCheck).toHaveBeenCalled());
    const [participant, body] = api.studyUpdate.mock.calls[0] as [string, { tasks: { task_id: string }[] }];
    expect(participant).toBe("P-ABC123");
    expect(body.tasks[0].task_id).toBe("T1");
    expect(await screen.findByTestId("study-check")).toBeTruthy();
  });

  it("collects the questionnaires and finishes the session", async () => {
    api.studyStart.mockResolvedValue({ ...SESSION, tasks: TASKS.map((t) => ({ task_id: t })) });
    render(<StudyMode onClose={() => {}} />);
    fireEvent.click(await screen.findByTestId("study-consent"));
    fireEvent.click(screen.getByTestId("study-begin"));
    expect(await screen.findByTestId("study-submit")).toBeTruthy();
    for (let i = 1; i <= 10; i++) {
      fireEvent.click(within(screen.getByRole("group", { name: `SUS ${i}` })).getByText("3"));
    }
    for (let i = 1; i <= 8; i++) {
      fireEvent.click(within(screen.getByRole("group", { name: `Transparency ${i}` })).getByText("4"));
    }
    // NASA-TLX scales left untouched are missing answers, never a silent 50.
    fireEvent.click(screen.getByTestId("study-submit"));
    expect(api.studyUpdate).not.toHaveBeenCalled();
    for (const slider of screen.getAllByRole("slider")) fireEvent.change(slider, { target: { value: "40" } });
    fireEvent.click(screen.getByTestId("study-submit"));
    await waitFor(() => expect(api.studyUpdate).toHaveBeenCalled());
    const body = api.studyUpdate.mock.calls[0][1] as {
      finished: boolean;
      questionnaire: { sus: number[]; transparency: number[]; tlx: Record<string, number> };
    };
    expect(body.finished).toBe(true);
    expect(body.questionnaire.sus).toEqual(Array(10).fill(3));
    expect(body.questionnaire.transparency).toEqual(Array(8).fill(4));
    expect(body.questionnaire.tlx.mental).toBe(40);
    expect(Object.keys(body.questionnaire.tlx)).toHaveLength(6);
  });
});

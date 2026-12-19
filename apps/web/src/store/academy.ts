import { create } from "zustand";
import type { Concept, Mission } from "../api/types";

const KEY = "statflow.academy";

interface Saved {
  completed: Record<string, string>; // mission id -> ISO date (local)
  streaks: boolean; // optional learning-days counter, off by default
}

function load(): Saved {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null") as Saved | null;
    if (s && typeof s.completed === "object") return { completed: s.completed, streaks: !!s.streaks };
  } catch {
    /* ignore */
  }
  return { completed: {}, streaks: false };
}

const today = () => new Date().toLocaleDateString("sv"); // YYYY-MM-DD in local time

interface AcademyState extends Saved {
  active: Mission | null;
  status: (boolean | null)[];
  events: string[];
  start: (m: Mission) => void;
  stop: () => void;
  setStatus: (s: (boolean | null)[]) => void;
  record: (event: string) => void;
  setStreaks: (on: boolean) => void;
}

export const useAcademy = create<AcademyState>()((set, get) => ({
  ...load(),
  active: null,
  status: [],
  events: [],
  start: (m) => set({ active: m, status: m.steps.map(() => false), events: [] }),
  stop: () => set({ active: null, status: [] }),
  setStatus: (server) => {
    const { active, events, completed, streaks } = get();
    if (!active) return;
    // event steps are recorded by the app (e.g. exporting code), never by a "done" button
    const status = active.steps.map((st, i) =>
      st.kind === "event" ? events.includes(st.event ?? "") : server[i],
    );
    const done = status.every((x) => x === true);
    const next = done && !completed[active.id] ? { ...completed, [active.id]: today() } : completed;
    set({ status, completed: next });
    if (next !== completed) localStorage.setItem(KEY, JSON.stringify({ completed: next, streaks }));
  },
  record: (event) => {
    const { events, active, status } = get();
    if (events.includes(event)) return;
    set({ events: [...events, event] });
    if (active) get().setStatus(status);
  },
  setStreaks: (on) => {
    set({ streaks: on });
    localStorage.setItem(KEY, JSON.stringify({ completed: get().completed, streaks: on }));
  },
}));

/** Mastery: share of a concept's missions completed — earned only by finishing missions. */
export function mastery(
  missions: Mission[],
  completed: Record<string, string>,
): Record<Concept, [number, number]> {
  const out = {} as Record<Concept, [number, number]>;
  for (const m of missions) {
    const [d, n] = out[m.concept] ?? [0, 0];
    out[m.concept] = [d + (completed[m.id] ? 1 : 0), n + 1];
  }
  return out;
}

/** Distinct days with a completed mission (the optional, penalty-free learning-days counter). */
export const learningDays = (completed: Record<string, string>): number =>
  new Set(Object.values(completed)).size;

/** Other components announce actions the Academy can check (e.g. "export_code"). */
export const academyEvent = (name: string): void => useAcademy.getState().record(name);

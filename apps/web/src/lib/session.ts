import type { ProjectFile, Workflow } from "../api/types";

const SESSION = "statflow.session";
const RECENTS = "statflow.recents";
const PROFILE = "statflow.profile";

export interface SavedSession {
  title: string;
  workflow: Workflow;
  at: number;
}
export interface RecentProject {
  title: string;
  path: string;
  at: number;
}

export function saveSession(title: string, workflow: Workflow): void {
  try {
    if (workflow.nodes.length === 0) return;
    localStorage.setItem(SESSION, JSON.stringify({ title, workflow, at: Date.now() } satisfies SavedSession));
  } catch {
    /* storage full or disabled */
  }
}

export function lastSession(): SavedSession | null {
  try {
    const s = JSON.parse(localStorage.getItem(SESSION) ?? "null") as SavedSession | null;
    return s && Array.isArray(s.workflow?.nodes) && s.workflow.nodes.length ? s : null;
  } catch {
    return null;
  }
}

export function sessionAsProject(s: SavedSession): ProjectFile {
  return {
    format: "statflow-project",
    format_version: 1,
    title: s.title,
    workflow: s.workflow,
    result_hashes: {},
    ui: {},
  };
}

export function recents(): RecentProject[] {
  try {
    return (JSON.parse(localStorage.getItem(RECENTS) ?? "[]") as RecentProject[]).slice(0, 5);
  } catch {
    return [];
  }
}

export function addRecent(title: string, path: string): void {
  const list = [{ title, path, at: Date.now() }, ...recents().filter((r) => r.path !== path)].slice(0, 5);
  localStorage.setItem(RECENTS, JSON.stringify(list));
}

export type Profile = "student" | "researcher" | "business" | "data_scientist" | "survey" | "admin";
export const PROFILES: Profile[] = ["student", "researcher", "business", "data_scientist", "survey", "admin"];
/** Explanation level per profile (1 beginner · 2 standard · 3 expert); everyone can change it later. */
export const PROFILE_LEVEL: Record<Profile, number> = {
  student: 1,
  researcher: 2,
  business: 1,
  data_scientist: 3,
  survey: 2,
  admin: 2,
};

export function profile(): Profile | null {
  const p = localStorage.getItem(PROFILE) as Profile | null;
  return p && PROFILES.includes(p) ? p : null;
}

export function setProfile(p: Profile): void {
  localStorage.setItem(PROFILE, p);
  localStorage.setItem("statflow.explanationLevel", String(PROFILE_LEVEL[p]));
}

/** When this app session started (for the session summary; never sent anywhere). */
export const SESSION_START = Date.now();

const CELEBRATE = "statflow.celebrate";
const FIRST_RESULT = "statflow.firstResultShown";
export const celebrationsOn = (): boolean => localStorage.getItem(CELEBRATE) !== "0";
export const setCelebrations = (on: boolean): void => localStorage.setItem(CELEBRATE, on ? "1" : "0");
export const firstResultShown = (): boolean => localStorage.getItem(FIRST_RESULT) === "1";
export const markFirstResultShown = (): void => localStorage.setItem(FIRST_RESULT, "1");

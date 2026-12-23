/** Research / Study Mode is hidden for normal users: enable it once with ?study=1 or the Research link. */

const KEY = "statflow.studyMode";

export function studyModeEnabled(): boolean {
  try {
    if (new URLSearchParams(window.location.search).get("study") === "1") {
      localStorage.setItem(KEY, "1");
      return true;
    }
    return localStorage.getItem(KEY) === "1";
  } catch {
    return false;
  }
}

export function setStudyMode(on: boolean): void {
  try {
    localStorage.setItem(KEY, on ? "1" : "0");
  } catch {
    /* storage disabled */
  }
}

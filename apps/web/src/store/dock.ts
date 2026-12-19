/**
 * Bottom dock (brief §2): Assistant, Results, Data, Issues and History tabs under the canvas. Its size,
 * open state, tab and layout preset are remembered on this computer (never in the project file).
 */
import { create } from "zustand";

export type DockTab = "assistant" | "results" | "data" | "issues" | "history";
export const DOCK_TABS: DockTab[] = ["assistant", "results", "data", "issues", "history"];
export type LayoutPreset = "beginner" | "analyst" | "expert";

export const MIN_HEIGHT = 160;
export const DEFAULT_HEIGHT = 300;
const KEY = "statflow.dock";

/** What each layout preset does: which tab is in front and how much room the dock takes. */
export const PRESETS: Record<LayoutPreset, { tab: DockTab; share: number; open: boolean }> = {
  beginner: { tab: "assistant", share: 0.42, open: true },
  analyst: { tab: "results", share: 0.34, open: true },
  expert: { tab: "issues", share: 0.26, open: true },
};

interface Saved {
  open: boolean;
  tab: DockTab;
  height: number;
  preset: LayoutPreset | null;
}

function load(): Saved {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null") as Partial<Saved> | null;
    return {
      open: s?.open ?? false,
      tab: s?.tab && DOCK_TABS.includes(s.tab) ? s.tab : "assistant",
      height: Math.max(MIN_HEIGHT, Number(s?.height) || DEFAULT_HEIGHT),
      preset: s?.preset ?? null,
    };
  } catch {
    return { open: false, tab: "assistant", height: DEFAULT_HEIGHT, preset: null };
  }
}

interface DockState extends Saved {
  /** Incremented to ask the assistant to focus its question box (Ctrl+L). */
  focusTick: number;
  /** A node the canvas should select and centre (clickable references, Issues "Go to node"). */
  centre: { id: string; tick: number } | null;
  setOpen: (open: boolean) => void;
  toggle: () => void;
  show: (tab: DockTab) => void;
  /** Ctrl+L: open the assistant and put the cursor in the question box. */
  focusAssistant: () => void;
  setHeight: (height: number) => void;
  applyPreset: (preset: LayoutPreset, viewport?: number) => void;
  centreOn: (id: string) => void;
}

export const maxHeight = (viewport = window.innerHeight) => Math.max(MIN_HEIGHT, Math.round(viewport * 0.7));
const clamp = (h: number) => Math.min(maxHeight(), Math.max(MIN_HEIGHT, Math.round(h)));

export const useDock = create<DockState>((set, get) => {
  const save = () => {
    const { open, tab, height, preset } = get();
    localStorage.setItem(KEY, JSON.stringify({ open, tab, height, preset }));
  };
  const update = (patch: Partial<DockState>) => {
    set(patch);
    save();
  };
  return {
    ...load(),
    focusTick: 0,
    centre: null,
    setOpen: (open) => update({ open }),
    toggle: () => update({ open: !get().open }),
    show: (tab) => update({ tab, open: true }),
    focusAssistant: () => {
      update({ tab: "assistant", open: true });
      set({ focusTick: get().focusTick + 1 });
    },
    setHeight: (height) => update({ height: clamp(height) }),
    applyPreset: (preset, viewport = window.innerHeight) => {
      const p = PRESETS[preset];
      update({ preset, tab: p.tab, open: p.open, height: clamp(viewport * p.share) });
    },
    centreOn: (id) => set({ centre: { id, tick: (get().centre?.tick ?? 0) + 1 } }),
  };
});

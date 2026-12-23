import {
  ArrowLeftRight,
  ArrowUpDown,
  BookOpen,
  Box,
  Calculator,
  Calendar,
  ChartColumn,
  ChartScatter,
  CircleDashed,
  Columns2,
  Columns3,
  CopyMinus,
  Database,
  FileText,
  Funnel,
  Gauge,
  GitBranch,
  Grid3x3,
  ListOrdered,
  Merge,
  Repeat,
  Replace,
  ShieldCheck,
  Sheet,
  Sigma,
  SpellCheck,
  SquareDashed,
  Table2,
  Target,
  TrendingUp,
  type LucideIcon,
} from "lucide-react";
import type { TFunction } from "i18next";
import type { NodeManifest, NodeStatus } from "../api/types";

const ICONS: Record<string, LucideIcon> = {
  "file-text": FileText,
  sigma: Sigma,
  "bar-chart": ChartColumn,
  "bar-chart-3": ChartColumn,
  "columns-2": Columns2,
  "columns-3": Columns3,
  repeat: Repeat,
  target: Target,
  "grid-3x3": Grid3x3,
  "trending-up": TrendingUp,
  "git-branch": GitBranch,
  gauge: Gauge,
  "list-ordered": ListOrdered,
  "book-open": BookOpen,
  "shield-check": ShieldCheck,
  sheet: Sheet,
  database: Database,
  filter: Funnel,
  replace: Replace,
  calculator: Calculator,
  merge: Merge,
  "table-2": Table2,
  "circle-dashed": CircleDashed,
  "scatter-chart": ChartScatter,
  calendar: Calendar,
  "copy-minus": CopyMinus,
  "arrow-left-right": ArrowLeftRight,
  "spell-check": SpellCheck,
  "arrow-up-down": ArrowUpDown,
  "square-dashed": SquareDashed,
};

export function nodeIcon(m?: NodeManifest): LucideIcon {
  return (m?.icon && ICONS[m.icon]) || Box;
}

/** Translated node name, falling back to the manifest (plugins may not ship translations). */
export function nodeName(t: TFunction, m?: NodeManifest, fallback = "?"): string {
  if (!m) return fallback;
  const key = `${m.i18n ?? `nodes.${m.id}`}.name`;
  return t(key, { defaultValue: m.name });
}

export function nodeSummary(t: TFunction, m?: NodeManifest): string {
  if (!m) return "";
  return t(`${m.i18n ?? `nodes.${m.id}`}.summary`, { defaultValue: m.help.summary });
}

/** Nodes whose table output is the data itself (readers and preparation steps), not a summary of it. */
export function producesData(m?: NodeManifest): boolean {
  return !!m && (m.category === "io" || m.category === "prep");
}

export const STATUS_STYLE: Record<NodeStatus, { dot: string; ring: string }> = {
  idle: { dot: "bg-gray-400", ring: "border-[var(--border)]" },
  running: { dot: "bg-[var(--color-accent)] animate-pulse", ring: "border-[var(--color-accent)]" },
  done: { dot: "bg-[var(--color-ok)]", ring: "border-[var(--color-ok)]" },
  cached: { dot: "bg-[var(--color-ok)]", ring: "border-[var(--color-ok)]" },
  error: { dot: "bg-[var(--color-err)]", ring: "border-[var(--color-err)]" },
  skipped: { dot: "bg-gray-400", ring: "border-dashed border-[var(--border)]" },
  pending: { dot: "bg-[var(--color-accent)]", ring: "border-dashed border-[var(--color-accent)]" },
};

/** File extension → reader node (Open data, drag and drop). */
export const READERS: Record<string, string> = {
  csv: "io.read_csv",
  txt: "io.read_csv",
  tsv: "io.read_csv",
  xlsx: "io.read_excel",
  xlsm: "io.read_excel",
  sav: "io.read_spss",
  zsav: "io.read_spss",
  por: "io.read_spss",
  dta: "io.read_stata",
  parquet: "io.read_parquet",
  pq: "io.read_parquet",
  sqlite: "io.read_sqlite",
  sqlite3: "io.read_sqlite",
  db: "io.read_sqlite",
};

export function readerFor(path: string): string | null {
  const ext = path.split(".").pop()?.toLowerCase() ?? "";
  return READERS[ext] ?? null;
}

/** What usually comes after ``manifest``: the curated next steps first, then nodes that accept its output. */
export function suggestedNext(
  manifest: NodeManifest,
  manifests: Record<string, NodeManifest>,
  rules: Record<string, string[]>,
  limit = 3,
): string[] {
  const outTypes = new Set(manifest.outputs.map((o) => o.type));
  const ruled = (rules[manifest.id] ?? []).filter((id) => manifests[id]);
  const compatible = Object.values(manifests)
    .filter((m) => m.inputs[0] && outTypes.has(m.inputs[0].type) && !ruled.includes(m.id))
    .map((m) => m.id);
  return [...ruled, ...compatible].slice(0, limit);
}

/** "Outcome (what you measured)" → "Outcome": the short name of a setting, for one-line hints. */
export function shortLabel(label: string): string {
  return label.replace(/\s*\([^)]*\)\s*$/, "").trim() || label;
}

export const CONFIG_CODES = new Set([
  "missing_parameter",
  "invalid_parameter",
  "unknown_column",
  "unknown_parameter",
]);

import { BarChart3, Box, FileText, Sigma, type LucideIcon } from "lucide-react";
import type { TFunction } from "i18next";
import type { NodeManifest, NodeStatus } from "../api/types";

const ICONS: Record<string, LucideIcon> = {
  "file-text": FileText,
  sigma: Sigma,
  "bar-chart": BarChart3,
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

export const STATUS_STYLE: Record<NodeStatus, { dot: string; ring: string }> = {
  idle: { dot: "bg-gray-400", ring: "border-[var(--border)]" },
  running: { dot: "bg-[var(--color-accent)] animate-pulse", ring: "border-[var(--color-accent)]" },
  done: { dot: "bg-[var(--color-ok)]", ring: "border-[var(--color-ok)]" },
  cached: { dot: "bg-[var(--color-ok)]", ring: "border-[var(--color-ok)]" },
  error: { dot: "bg-[var(--color-err)]", ring: "border-[var(--color-err)]" },
  skipped: { dot: "bg-gray-400", ring: "border-dashed border-[var(--border)]" },
};

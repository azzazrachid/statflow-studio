/** References typed in the assistant (brief §4.1): `@node`, `@node.column`, `#node.result`, `/command`.
 *
 * Mentions are inserted as stable node ids, so they survive renaming; the list shows labels, with the
 * analysed variable added when two nodes share a label ("Histogram (final_grade)"). */
import type { SlashCommand } from "../api/types";

export interface MentionNode {
  id: string;
  label: string;
  /** label + variable when two nodes have the same label */
  display: string;
  type: string;
  category: string;
  status?: string;
  hasResult: boolean;
}

export interface Suggestion {
  kind: "node" | "column" | "result" | "command";
  /** text that replaces the trigger and query, e.g. "@hist_1 " */
  insert: string;
  label: string;
  detail: string;
  id?: string;
}

export const COMMANDS: SlashCommand[] = [
  "explain",
  "check-assumptions",
  "suggest-next",
  "fix-issues",
  "describe-data",
  "report",
  "undo",
  "debate",
  "build",
];

interface NodeLike {
  id: string;
  data: { type: string; label?: unknown; params: Record<string, unknown> };
}

/** The variable a node is about: its first column-type parameter. */
function variableOf(n: NodeLike, columnParams: string[]): string {
  for (const p of columnParams) {
    const v = n.data.params[p];
    if (typeof v === "string" && v) return v;
    if (Array.isArray(v) && v.length) return String(v[0]);
  }
  return "";
}

export function mentionNodes(
  nodes: NodeLike[],
  name: (n: NodeLike) => string,
  category: (type: string) => string,
  columnParams: (type: string) => string[],
  status: (id: string) => string | undefined,
): MentionNode[] {
  const base = nodes.map((n) => ({
    id: n.id,
    label: (typeof n.data.label === "string" && n.data.label) || name(n),
    type: n.data.type,
    category: category(n.data.type),
    status: status(n.id),
    variable: variableOf(n, columnParams(n.data.type)),
  }));
  const count = new Map<string, number>();
  for (const b of base) count.set(b.label, (count.get(b.label) ?? 0) + 1);
  return base.map((b) => ({
    id: b.id,
    label: b.label,
    display: (count.get(b.label) ?? 0) > 1 ? `${b.label} (${b.variable || b.id})` : b.label,
    type: b.type,
    category: b.category,
    status: b.status,
    hasResult: b.status === "done" || b.status === "cached",
  }));
}

const fold = (s: string) =>
  s
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();

/** Fuzzy score: every query character in order (lower is better), -1 when it does not match. */
export function fuzzy(query: string, text: string): number {
  const q = fold(query);
  const t = fold(text);
  if (!q) return 0;
  const at = t.indexOf(q);
  if (at >= 0) return at;
  let pos = 0;
  let gaps = 0;
  for (const ch of q) {
    const next = t.indexOf(ch, pos);
    if (next < 0) return -1;
    gaps += next - pos;
    pos = next + 1;
  }
  return 100 + gaps;
}

/** The reference being typed just before the caret: trigger character and query. */
export function activeTrigger(
  text: string,
  caret: number,
): { trigger: "@" | "#" | "/"; query: string; start: number } | null {
  const before = text.slice(0, caret);
  const m = /(^|\s)([@#/])([\w.\-\u0600-\u06ff]*)$/u.exec(before);
  if (!m) return null;
  const trigger = m[2] as "@" | "#" | "/";
  if (trigger === "/" && before.slice(0, before.length - m[3].length - 1).trim() !== "") return null;
  return { trigger, query: m[3], start: before.length - m[3].length - 1 };
}

export function suggestions(
  trigger: "@" | "#" | "/",
  query: string,
  nodes: MentionNode[],
  columns: { node: string; name: string; kind: string }[],
  commandLabel: (c: SlashCommand) => string,
  typeName: (type: string) => string,
): Suggestion[] {
  const rank = <T>(items: T[], key: (x: T) => string, q = query) =>
    items
      .map((x) => ({ x, score: fuzzy(q, key(x)) }))
      .filter((r) => r.score >= 0)
      .sort((a, b) => a.score - b.score)
      .map((r) => r.x);
  if (trigger === "/")
    return rank(COMMANDS, (c) => c).map((c) => ({
      kind: "command",
      insert: `/${c} `,
      label: `/${c}`,
      detail: commandLabel(c),
    }));
  if (trigger === "#")
    return rank(
      nodes.filter((n) => n.hasResult),
      (n) => `${n.display} ${n.id}`,
    ).map((n) => ({
      kind: "result",
      insert: `#${n.id}.result `,
      label: n.display,
      detail: typeName(n.type),
      id: n.id,
    }));
  const [head, col] = query.includes(".") ? query.split(".", 2) : [query, null];
  if (col !== null) {
    const node = nodes.find((n) => n.id === head);
    if (node)
      return rank(
        columns.filter((c) => c.node === node.id),
        (c) => c.name,
        col,
      ).map((c) => ({
        kind: "column",
        insert: `@${node.id}.${c.name} `,
        label: c.name,
        detail: `${c.kind} · ${node.display}`,
      }));
  }
  const byNode: Suggestion[] = rank(nodes, (n) => `${n.display} ${n.id}`).map((n) => ({
    kind: "node",
    insert: `@${n.id} `,
    label: n.display,
    detail: typeName(n.type),
    id: n.id,
  }));
  const byColumn: Suggestion[] = query
    ? rank(columns, (c) => c.name).map((c) => ({
        kind: "column",
        insert: `@${c.node}.${c.name} `,
        label: c.name,
        detail: c.kind,
      }))
    : [];
  return [...byNode, ...byColumn].slice(0, 12);
}

/** Node ids mentioned in a message (for pulsing them while the assistant works). */
export function mentionedIds(text: string, ids: string[]): string[] {
  const out: string[] = [];
  for (const m of text.matchAll(/(?:^|[^\w@#])[@#]([\w][\w.-]*)/gu)) {
    const token = m[1];
    const id = ids.includes(token) ? token : ids.find((i) => token.startsWith(`${i}.`));
    if (id && !out.includes(id)) out.push(id);
  }
  return out;
}

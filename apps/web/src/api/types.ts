// Types mirroring core/statflow_core (node contract, workflow, results).

export type PortType = "table" | "model" | "chart" | "report_block" | "scalar" | "text";

export interface Port {
  id: string;
  type: PortType;
  label?: string;
  optional?: boolean;
}

export interface ParameterSpec {
  id: string;
  type: "string" | "integer" | "number" | "boolean" | "enum" | "file" | "column" | "columns" | "level";
  label: string;
  description?: string;
  default?: unknown;
  required?: boolean;
  level?: "beginner" | "expert";
  options?: (string | number)[];
  minimum?: number;
  maximum?: number;
  column_kind?: "any" | "numeric" | "categorical";
  from_input?: string;
  file_types?: string[];
  multiline?: boolean;
  placeholder?: string;
  option_labels?: Record<string, string>;
  /** Show only when other parameters have these values (a list means "any of"). */
  visible_if?: Record<string, unknown>;
  /** For a "level" parameter: the column parameter whose values are offered. */
  levels_from?: string;
}

export interface NodeManifest {
  id: string;
  name: string;
  category: string;
  version: string;
  engine: string;
  icon?: string;
  inputs: Port[];
  outputs: Port[];
  parameters: ParameterSpec[];
  help: {
    summary: string;
    plain?: string;
    when_to_use?: string;
    when_not_to_use?: string;
    example?: string;
    glossary?: string[];
  };
  citations?: string[];
  i18n?: string;
  keywords?: string[];
  menu?: string;
}

export interface WorkflowNode {
  id: string;
  type: string;
  params: Record<string, unknown>;
  position: { x: number; y: number };
  label?: string | null;
}

export interface WorkflowEdge {
  id?: string;
  source: string;
  source_port: string;
  target: string;
  target_port: string;
}

export interface Workflow {
  nodes: WorkflowNode[];
  edges: WorkflowEdge[];
}

export interface ColumnInfo {
  name: string;
  dtype: string;
  kind: "numeric" | "categorical" | "datetime";
  missing: number;
  measure?: "nominal" | "ordinal" | "scale";
  label?: string;
  /** Distinct values, when there are few (categories, or numeric codes such as 0/1). */
  levels?: string[];
}

export type CellFormat = "text" | "int" | "num2" | "num3" | "num4" | "p" | "bounded" | "pct" | "df";

export interface ReportTable {
  title: string;
  columns: { key: string; label: string; format: CellFormat }[];
  rows: Record<string, unknown>[];
  note: string;
}

export interface AssumptionCheck {
  id: string;
  label: string;
  status: "green" | "amber" | "red" | "grey";
  detail: string;
  fix: string;
}

export interface Alternative {
  node: string;
  label: string;
  params: Record<string, unknown>;
  reason?: string;
}

export interface Report {
  kind: "report";
  title: string;
  method: string;
  answer: string;
  explanation: string;
  technical: string;
  values: Record<string, number | string | null>;
  tables: ReportTable[];
  assumptions: AssumptionCheck[];
  alternatives: Alternative[];
  warnings: string[];
  citations: string[];
  charts: Record<string, unknown>[];
}

export type Preview =
  | {
      kind: "table";
      n_rows: number;
      n_cols: number;
      columns: ColumnInfo[];
      rows: unknown[][];
      truncated: boolean;
    }
  | { kind: "chart"; format: "vega-lite"; spec: Record<string, unknown> }
  | { kind: "text"; text: string }
  | { kind: "scalar"; value: number | string | boolean | null }
  | Report
  | { kind: "unknown"; repr: string };

export interface NodeErrorInfo {
  message: string;
  why: string;
  fix: string;
  code: string;
}

export type NodeStatus = "idle" | "running" | "done" | "cached" | "error" | "skipped";

export interface NodeResult {
  node_id: string;
  status: Exclude<NodeStatus, "idle" | "running">;
  hash: string | null;
  duration_ms: number;
  warnings: string[];
  error: NodeErrorInfo | null;
  info: { interpretation?: string; [k: string]: unknown };
  outputs?: Record<string, Preview>;
}

export interface RunResponse {
  results: Record<string, NodeResult>;
  cache: { hits: number; misses: number; entries: number };
}

export interface ProjectFile {
  format: "statflow-project";
  format_version: number;
  title: string;
  app_version?: string;
  created?: string;
  modified?: string;
  environment?: Record<string, string>;
  workflow: Workflow;
  result_hashes: Record<string, string>;
  ui?: Record<string, unknown>;
}

export interface SampleFile {
  name: string;
  uri: string;
  size: number;
}

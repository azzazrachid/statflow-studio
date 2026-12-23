// Types mirroring core/statflow_core (node contract, workflow, results).

export type PortType = "table" | "model" | "chart" | "report_block" | "scalar" | "text";

export interface Port {
  id: string;
  type: PortType;
  label?: string;
  optional?: boolean;
}

export type ParamLevel = "essential" | "standard" | "advanced" | "expert" | "beginner";

export interface ParameterSpec {
  id: string;
  type:
    "string" | "integer" | "number" | "boolean" | "enum" | "file" | "column" | "columns" | "level" | "color";
  label: string;
  description?: string;
  default?: unknown;
  required?: boolean;
  /** The engine maps v1 values (beginner → essential, none → standard), ADR 0023. */
  level?: ParamLevel;
  /** What a change does: cosmetic (looks), analytical (method), data (rows/values), structural. */
  impact?: "cosmetic" | "analytical" | "data" | "structural";
  aliases?: string[];
  unit?: "percent" | "fraction" | "count" | "px" | "seconds";
  step?: number;
  /** false: changing it only changes the look (no recomputation needed). */
  affects_cache?: boolean;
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
  /** Node version the parameters were written for (ADR 0023). */
  version?: string | null;
  /** Who set each parameter (not part of the cache key). */
  provenance?: Provenance | null;
}

/** A parameter set by the user or by the Flow Guide; parameters without an entry keep their default. */
export type Provenance = Record<string, { by: "user" | "ai" | "parser"; at: number }>;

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

/** pending: waits for ▶ under the manual run policy (heavy node or data). */
export type NodeStatus = "idle" | "running" | "done" | "cached" | "error" | "skipped" | "pending";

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
  /** Nodes whose saved parameters were brought up to their current version. */
  migrated?: Record<string, { version: string; params: Record<string, unknown> }>;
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

// ---- Phase 2: guidance, Flow Guide, export ------------------------------------------------------
export type Goal =
  | "describe"
  | "compare_groups"
  | "compare_paired"
  | "compare_to_value"
  | "association"
  | "correlation"
  | "prediction"
  | "reliability"
  | "structure"
  | "planning"
  | "dimension_reduction"
  | "clustering"
  | "survival"
  | "questionnaire";

export interface Plan {
  question?: string;
  goal: Goal | "";
  outcome: string;
  group: string;
  predictors: string[];
  variables: string[];
  items: string[];
  scales?: Record<string, string[]>;
  first: string;
  second: string;
  time: string;
  event: string;
  mu: number | null;
  design: string;
  observational: boolean;
  confidence?: string;
  notes?: string[];
}

export interface MethodOptionView {
  node: string;
  name: string;
  params: Record<string, unknown>;
  status: "green" | "amber" | "red";
  recommended: boolean;
  reason: string;
  checks: { label: string; status: "green" | "amber" | "red"; detail: string }[];
  chart?: { node: string; params: Record<string, unknown> } | null;
}

export interface GuideAction {
  op: "add_node" | "connect" | "set_parameters" | "run";
  node?: WorkflowNode & { unverified?: boolean };
  edge?: WorkflowEdge;
  node_id?: string;
  params?: Record<string, unknown>;
}

export interface Pitfall {
  id: string;
  label: string;
  severity: "amber" | "red";
  explain: string;
  nodes: string[];
  fix?: Record<string, unknown>;
}

export interface GuideResponse {
  provider: string;
  model: string;
  message: string;
  note: string;
  plan: Plan | null;
  recommendation: { goal: string; options: MethodOptionView[]; problems: string[] } | null;
  actions: GuideAction[];
  workflow: Workflow;
  needs_approval: boolean;
  ran: boolean;
  grounding: {
    checked: number;
    ungrounded_before: string[];
    ungrounded_after: string[];
    regenerated: boolean;
    fallback: boolean;
  };
  pitfalls: Pitfall[];
  latency_ms: number;
  /** How the model was driven: tools, json (structured output), parser (rules) or off. */
  mode?: AssistantMode;
  error?: ProviderErrorInfo | null;
  privacy?: PrivacyReport | Record<string, never>;
  budget?: Record<string, unknown>;
  /** Node interaction (Stage 5): a validated change set to review, a question back, a slash command. */
  change_set?: ChangeSet | null;
  clarify?: Clarify | null;
  /** Statistical assistance (Stage 6): appropriateness checks, and a warning instead of an action. */
  checks?: ChecksCardData | null;
  warning?: "p_hacking" | "multiple_tests" | "causal" | null;
  command?: SlashCommand | null;
  references?: References;
  unparsed?: string[];
}

export type Impact = "cosmetic" | "analytical" | "data" | "structural";
export type ChangeActor = "user" | "ai" | "parser";
export type SlashCommand =
  | "explain"
  | "check-assumptions"
  | "suggest-next"
  | "fix-issues"
  | "describe-data"
  | "report"
  | "undo"
  | "debate"
  | "build";
/** A node added by a change set (``add_node``), with the connections that feed it. */
export interface NewNodeSpec {
  id?: string;
  type: string;
  params?: Record<string, unknown>;
  position?: { x: number; y: number };
  label?: string;
  inputs?: { source: string; source_port?: string; target_port?: string }[];
}
export interface ChangeEntry {
  op: "set" | "add_node" | "remove_node" | "connect" | "disconnect";
  node?: NewNodeSpec;
  node_id?: string;
  param?: string;
  label?: string;
  from?: unknown;
  to?: unknown;
  current?: unknown;
  impact?: Impact;
  implied?: boolean;
  ok?: boolean;
  source?: string;
  source_port?: string;
  target?: string;
  target_port?: string;
}
export interface ChangeIssue {
  index: number | null;
  code: string;
  message: string;
  severity: string;
}
/** A change set validated by the engine (ADR 0025): applied as one undoable step, never silently. */
export interface ChangeSet {
  valid: boolean;
  intent: string;
  explanation: string;
  impact: Impact;
  changes: ChangeEntry[];
  issues: ChangeIssue[];
  downstream: string[];
  summary: Record<
    string,
    { rows_before: number; rows_after: number; cols_before: number; cols_after: number }
  >;
  actor?: ChangeActor;
  extend?: { nodes: string[]; changes: { node_id: string; param: string; to: unknown }[] } | null;
}
/** A workflow designed from a research goal (`POST /api/guide/build`): shown as one change set. */
export interface BuildResult {
  plan: Plan;
  method: string;
  nodes: string[];
  summary: string;
  change_set: ChangeSet;
}
export interface Clarify {
  phrase: string;
  choices: { id: string; type: string; label: string }[];
}
export interface References {
  nodes: string[];
  columns: { node_id: string; column: string }[];
  results: string[];
  command: SlashCommand | null;
  ambiguous: Clarify[];
  unknown: string[];
}

export type ProviderKind = "off" | "ollama" | "opencode" | "openai" | "anthropic";
export type AssistantMode = "tools" | "json" | "parser" | "off";
export type ProviderFix = "open_settings" | "pull_model" | "switch_local" | "retry" | "";
export interface ProviderErrorInfo {
  message: string;
  code: string;
  fix: ProviderFix;
}
export interface PrivacyReport {
  masked: Record<string, number>;
  hidden_columns: string[];
  instruction_like: string[];
}
export interface ProviderStatus {
  provider: ProviderKind;
  model: string | null;
  leaves_machine: boolean;
  status: "off" | "connected" | "slow" | "offline";
  latency_ms?: number | null;
  detail?: string | null;
  code?: string | null;
  capabilities: { context_window?: number | null; tools?: boolean | null; structured?: boolean | null };
  mode: AssistantMode;
  error?: ProviderErrorInfo;
}
export type SharingLevel = "metadata" | "sample" | "full";
export interface ChatTurn {
  role: "user" | "assistant";
  content: string;
  at: number;
  provider?: string;
  model?: string;
  /** A proposed change set and what the user did with it. */
  changeSet?: ChangeSet;
  status?: "pending" | "applied" | "rejected";
  clarify?: Clarify;
  checks?: ChecksCardData;
  warning?: string;
  /** A multi-agent debate (Preview, ADR 0028): the recommendation card and the full transcript. */
  debate?: SavedDebate;
}

// ----------------------------------------------------------------------------- multi-agent (ADR 0028)
export type AgentStance = "propose" | "support" | "oppose" | "inform";
export interface AgentObjection {
  text: string;
  severity: "note" | "warning" | "blocker";
  code?: string | null;
  target?: string | null;
}
export interface AgentMessage {
  role: string;
  name: string;
  round: number;
  source: "rules" | "model";
  stance: AgentStance;
  claim: string;
  method?: string | null;
  plan_changes: { field: string; value: unknown }[];
  evidence: string[];
  confidence: number;
  objections: AgentObjection[];
  adjusted: string[];
}
export interface DebateFact {
  ref: string;
  label: string;
  value: unknown;
  source: string;
}
export type Light = "green" | "amber" | "red" | "grey";
export interface RecommendationData {
  summary: string;
  method: {
    id: string;
    node: string;
    name: string;
    params: Record<string, unknown>;
    status: Light;
    reason: string;
    plan: string;
    plan_changes: { field: string; value: unknown }[];
    supporters: string[];
    opposers: string[];
  } | null;
  checks: { id: string; label: string; status: Light; detail: string }[];
  alternatives: {
    id: string | null;
    name: string;
    node: string | null;
    status: Light;
    verified: boolean;
    plan: string;
    supporters: string[];
  }[];
  arguments_for: { role: string; text: string; evidence?: string[] }[];
  arguments_against: { role: string; text: string }[];
  unresolved: { role: string; text: string; code?: string | null }[];
  warnings: { code: string; text: string; role: string }[];
  agreement: "consensus" | "disputed" | "none";
  change_set: ChangeSet | null;
}
export type DebateStop = "consensus" | "no_change" | "max_rounds" | "rules_only" | "no_method" | "cancelled";
export interface Debate {
  question: string;
  plan: Record<string, unknown>;
  mode: "rules" | "model";
  roles: { id: string; name: string }[];
  messages: AgentMessage[];
  dropped: { role: string; round: number; errors: string[]; reply: string }[];
  card: RecommendationData;
  evidence: DebateFact[];
  rounds: number;
  max_rounds: number;
  stop_reason: DebateStop;
  rounds_log: {
    round: number;
    method: string | null;
    agreement: string;
    unresolved: number;
    messages: number;
  }[];
  seconds: number;
  model_calls: number;
  provider?: string | null;
  model?: string | null;
  /** Why only StatFlow's rules spoke: multi-agent mode off, or AI off (Stage 3). */
  mode_note?: "multi_off" | "ai_off" | null;
  agents?: Record<string, { calls: number; seconds: number; model: string }>;
}
/** A debate kept with the project (`ui.debates`): reproduced in the report appendix. */
export interface SavedDebate extends Debate {
  id: string;
  at: number;
}
export type DebateEvent =
  | { type: "start"; turn_id: string }
  | { type: "message"; message: AgentMessage }
  | { type: "thinking"; role: string; name: string; round: number }
  | {
      type: "round";
      round: number;
      method: string | null;
      agreement: string;
      unresolved: number;
      messages: number;
    }
  | { type: "done"; result: Debate }
  | { type: "error"; message: string };
export interface ChecksCardData {
  node_id: string;
  method: string;
  title: string;
  answer: string;
  items: {
    id: string;
    label: string;
    status: "green" | "amber" | "red" | "grey";
    detail: string;
    fix?: string;
  }[];
  counts: Record<"green" | "amber" | "red" | "grey", number>;
  advisor: string;
  alternatives: { name: string; verified: boolean; available: boolean; because: string }[];
  /** A validated change set that adds the check node to the canvas (offered, never applied by itself). */
  add: ChangeSet | null;
}
export type GuideStreamEvent =
  | { type: "start"; turn_id: string }
  | { type: "step"; tool: string }
  | { type: "delta"; text: string }
  | { type: "reset" }
  | { type: "mode"; mode: AssistantMode }
  | { type: "done"; result: GuideResponse }
  | { type: "error"; message: string };
export interface HardwareModel {
  name: string;
  installed: boolean;
  size: number | null;
  fits: "gpu" | "cpu" | "no" | "unknown";
}
export interface HardwareInfo {
  hardware: {
    ram: number | null;
    vram: number | null;
    gpus: { name: string; vram: number }[];
    cores: number | null;
    apple_silicon: boolean;
  };
  models: HardwareModel[];
  recommended: string | null;
  ollama_running: boolean;
  rule: { factor: number; working_gb: number; ram_share: number };
}
export interface PullEvent {
  status: string;
  completed?: number | null;
  total?: number | null;
  error?: string;
  turn_id?: string;
}

export interface StoryPart {
  part: "context" | "question" | "key_finding" | "evidence" | "implication" | "action";
  text: string;
  node: string | null;
}

export interface GuideSettings {
  provider: ProviderKind;
  ollama_url: string;
  ollama_model: string;
  openai_url: string;
  openai_model: string;
  anthropic_model: string;
  temperature_actions: number;
  temperature_explain: number;
  max_tokens: number;
  timeout_s: number;
  tool_mode: "auto" | "tools" | "json" | "parser";
  auto_approve: boolean;
  allow_rows: boolean;
  opencode_path: string;
  opencode_model: string;
  opencode_hosted_consent: boolean;
  ai_mode: AiMode;
  agents_preset: AgentPreset;
  agent_models: Partial<Record<AgentRole, { provider: ProviderKind; model: string }>>;
  has_key: boolean;
  has_keys: { anthropic: boolean; openai: boolean };
}

export interface TemplateInfo {
  id: string;
  title: string;
  description: string;
  nodes: number;
  personal: boolean;
  category: string;
  available: boolean;
}

export interface GlossaryTerm {
  term: string;
  definition: string;
}

export type ReportFormat = "html" | "docx" | "pdf";
export type CodeLanguage = "python" | "r" | "quarto";
export interface ExportResult {
  filename: string;
  path?: string;
  bytes?: number;
  mime?: string;
  content_base64?: string;
  script_path?: string;
  script?: { filename: string; content: string };
}

// ---- Stage 6: report builder ---------------------------------------------------------------------
export type ReportSectionKind =
  "summary" | "intro" | "data" | "methods" | "results" | "discussion" | "references" | "appendix";
export type ReportPart = "answer" | "explanation" | "technical" | "tables" | "charts" | "checks" | "warnings";
export type ReportItem =
  | { type: "auto" }
  | { type: "node"; node_id: string; parts?: ReportPart[] }
  | { type: "text"; text: string; ai?: boolean; reviewed?: boolean };
export interface ReportSection {
  kind: ReportSectionKind;
  title?: string;
  items: ReportItem[];
}
export interface ReportOutline {
  sections: ReportSection[];
}
export interface DraftResult {
  section: string;
  text: string;
  draft: boolean;
  removed: number;
  retried: boolean;
  provider: string;
  model: string;
}

// ---- Phase 3: discoveries ------------------------------------------------------------------------
export interface Discovery {
  key: string;
  kind: "correlation" | "difference" | "association";
  test: string;
  variables: string[];
  p: number;
  p_adjusted: number;
  effect: { name: string; value: number };
  n: number;
  exploratory: true;
  sentence: string;
  node: { type: string; params: Record<string, unknown> };
  chart: { type: string; params: Record<string, unknown> };
}

export interface DiscoveryResult {
  node_id: string;
  tested: number;
  significant: number;
  discoveries: Discovery[];
  note: string;
}

// ---- Phase 3: academy ----------------------------------------------------------------------------
export type Concept =
  | "descriptives"
  | "visualization"
  | "comparison"
  | "association"
  | "regression"
  | "reliability"
  | "reproducibility";

export interface Mission {
  id: string;
  concept: Concept;
  minutes: number;
  dataset: string;
  illustration: string;
  title: string;
  story: string;
  takeaway: string;
  steps: { text: string; kind: string; event: string | null }[];
}

// ---- Phase 3: story mode and dashboard -----------------------------------------------------------
export type Audience = "teacher" | "manager" | "executive" | "public";

export interface StorySentence {
  text: string;
  node: string | null;
  keys: string[];
  suggested: boolean;
}

export interface Story {
  title: string;
  audience: Audience;
  language: string;
  main: string | null;
  sections: { id: string; title: string; sentences: StorySentence[] }[];
  charts: string[];
  candidates: { id: string; title: string }[];
}

export interface StoryInput {
  audience: Audience;
  title: string;
  context: string;
  question: string;
  action: string;
  main: string | null;
  footer: boolean;
}

export interface ChartWarning {
  id: string;
  message: string;
}

export interface DashboardData {
  kpis: { id: string; node: string; key: string; label: string; value: string; note: string }[];
  charts: {
    id: string;
    node: string;
    index: number | null;
    title: string;
    n: number | null;
    spec: Record<string, unknown>;
    warnings: ChartWarning[];
  }[];
}

/** One problem with a parameter value, from the shared validation engine (ADR 0025). */
export interface ValidationIssue {
  param: string;
  code:
    | "unknown"
    | "type"
    | "option"
    | "minimum"
    | "maximum"
    | "required"
    | "column_missing"
    | "column_kind"
    | "constraint";
  message: string;
  severity: "error" | "warning";
  values: Record<string, unknown>;
}

export interface NodeCheck {
  issues: ValidationIssue[];
  /** Columns reaching each input port (null: unknown until the upstream node works). */
  ports: Record<string, ColumnInfo[] | null>;
}

/** Code inspector (brief §6, ADR 0024). */
export type EquivalenceLevel = "exact" | "tolerance" | "approximate" | "unverified" | "not_available";
export interface EquivalenceClaim {
  level: EquivalenceLevel;
  tolerance?: number;
  note?: string;
}
export type ParamLines = Record<string, number[]>;
export interface CodeFile {
  path: string;
  role: "node" | "helper";
  module?: string;
  code: string;
  sha256: string;
}
export interface Dependency {
  language: "python" | "r";
  package: string;
  import?: string;
  version: string;
  licence: string;
  citation: string;
}
export interface CodeView {
  node_id: string;
  type: string;
  version: string;
  executed: { language: "python"; call: string; files: CodeFile[]; param_lines: ParamLines };
  equivalent: { language: "python" | "r"; code: string; claim: EquivalenceClaim; param_lines: ParamLines }[];
  standalone: Record<"python" | "r", { code: string; param_lines: ParamLines }>;
  dependencies: Record<"python" | "r", Dependency[]>;
  explanation: {
    summary: string;
    plain: string;
    settings: { id: string; label: string; value: string; default: boolean; description: string }[];
    equivalence: Record<"python" | "r", EquivalenceClaim>;
    citations: string[];
  };
}

// ----------------------------------------------------------------------------- code workspace (ADR 0029)
export type WsLanguage = "python" | "r";
export interface WsVariable {
  name: string;
  type: string;
  shape: string;
  preview: string;
}
export interface WsRunResult {
  ok: boolean;
  stdout: string;
  stderr: string;
  error: string | null;
  plots: string[];
  vars: WsVariable[];
  restarted?: boolean;
  code?: string;
}
export interface WsStatus {
  folder: string;
  python_running: boolean;
  rscript: string | null;
  opencode: { found: boolean; path?: string; version?: string; tested?: boolean; supported?: boolean };
  opencode_model: string;
  hosted_consent: boolean;
  agent_running: boolean;
  terms_checked: string;
}
export interface WsFile {
  path: string;
  size: number;
  text: boolean;
}
export interface WsConstant {
  name: string;
  value: string | number | boolean;
  type: "string" | "integer" | "number" | "boolean";
  line: number;
}
export type ModelTerms = "local" | "zero_retention" | "check_terms";
export interface AgentModel {
  id: string;
  name: string;
  terms: ModelTerms;
}
export type AgentEvent =
  | { type: "text"; text: string }
  | { type: "tool"; id: string; title: string; kind: string; status: string }
  | { type: "tool_update"; id: string; status: string }
  | { type: "permission"; id: string; kind: string; title: string; detail: unknown }
  | { type: "permission_done"; id: string; allowed: boolean }
  | { type: "usage"; usage: Record<string, unknown> }
  | { type: "done"; stop_reason: string; usage?: Record<string, number> }
  | { type: "error"; message: string };

// ----------------------------------------------------------------------------- multi-agent configuration
export type AiMode = "off" | "single" | "multi";
export type AgentPreset = "fast" | "balanced" | "rigorous";
export type AgentRole = "data_analyst" | "methodologist" | "econometrician" | "critical_reviewer";
export interface AgentEstimate {
  mode: AiMode;
  preset: AgentPreset;
  rounds: number;
  roles: {
    role: AgentRole;
    model: string;
    local: boolean;
    seconds: number;
    source: "measured" | "default";
    runs?: number;
  }[];
  seconds_min: number;
  seconds_max: number;
  model_calls_max: number;
  tokens_in: number;
  tokens_out: number;
  cost_usd: number | null;
  prices_checked: string;
  leaves_machine: boolean;
  prompt_tokens: number;
  measured_prompt: boolean;
}
export interface AutoSetup {
  ai_mode: AiMode;
  agents_preset: AgentPreset;
  provider: ProviderKind | "";
  ollama_model?: string;
  reasons: string[];
  suggest_cloud?: boolean;
  hardware: { ram: number | null; vram: number | null; cores?: number | null };
  ollama_running: boolean;
  coding_agent: string;
}

// ---- Phase 4: Study Mode -------------------------------------------------------------------------
export interface StudyTaskMeta {
  task_id: string;
  set: string;
  dataset: string;
  template: string;
  reproduce: boolean;
}
export interface StudyConfig {
  conditions: string[];
  sets: string[];
  tasks: string[];
  languages: string[];
  task_meta: StudyTaskMeta[];
}
export interface StudyTexts {
  language: string;
  consent: { title: string; text: string; accept: string };
  profile: Record<string, string>;
  tasks: Record<string, { title: string }>;
  briefs: Record<string, string>;
  sus: { instruction: string; items: string[] };
  tlx: { instruction: string; scales: Record<string, string> };
  transparency: { instruction: string; items: string[] };
  quiz: { instruction: string; items: string[] };
}
export interface StudyProfile {
  age_band: string;
  gender: string;
  field_of_study: string;
  stats_experience: string;
  languages: string[];
  consent: boolean;
}
export interface StudyTaskRecord {
  task_id: string;
  set: string;
  started_at: string;
  finished_at: string;
  seconds: number;
  interactions: number;
  methods: string[];
  result_hash: string;
  success: boolean;
  identical_rerun: boolean | null;
}
export interface StudyQuestionnaire {
  sus: number[];
  tlx: Record<string, number>;
  transparency: number[];
  quiz: number[];
}
export interface StudySession {
  participant: string;
  condition: string;
  set: string;
  started_at: string;
  finished_at: string;
  profile: StudyProfile;
  tasks: StudyTaskRecord[];
  questionnaire: StudyQuestionnaire;
}
export interface StudySessionSummary {
  participant: string;
  condition: string;
  set: string;
  started_at: string;
  finished_at: string;
  tasks_done: number;
}
export interface StudyCheck {
  task_id: string;
  set: string;
  success: boolean;
  identical_rerun: boolean | null;
  methods: string[];
  reference_node: string;
  expected: Record<string, unknown>;
}
export interface StudyExport {
  directory: string;
  files: Record<string, string>;
  columns: string[];
  rows: Record<string, unknown>[];
  merged_csv: string;
}
export interface StudyAnalysis {
  directory: string;
  project_path: string;
  r_path: string;
  project: ProjectFile;
  r_script: string;
  merged_csv: string;
}
export interface TelemetrySettingsInfo {
  enabled: boolean;
  events: number;
  path: string;
}
export interface TelemetrySummary {
  events: number;
  days: number;
  by_event: Record<string, number>;
  features: string[];
  runs: number;
  runs_with_errors: number;
  node_errors: number;
  median_time_to_first_value_ms: number | null;
}
export interface CertificateVerification {
  nodes: { node: string; type: string; saved: string; current: string; status: string }[];
  identical: boolean;
  checked: number;
  changed: number;
}
export interface CertificateResult {
  filename: string;
  mime?: string;
  content_base64?: string;
  path?: string;
  bytes?: number;
  verification: CertificateVerification | null;
}
export interface HubWorkflow {
  id: string;
  title: string;
  description: string;
  category: string;
  methods: string[];
  keywords: string[];
  author: string;
  version: string;
  min_app_version: string;
  example_data: string;
  expected_outputs: string[];
  badges: string[];
  installed: boolean;
  installed_at: string;
}
export interface HubIndex {
  workflows: HubWorkflow[];
  categories: string[];
  methods: string[];
}
export interface HubDetail {
  workflow: HubWorkflow;
  project: ProjectFile;
  missing_nodes: string[];
}
export interface ResearchVariable {
  name: string;
  role: string;
  measure: string;
  definition: string;
}
export interface ResearchReference {
  authors: string;
  year: string;
  title: string;
  source: string;
  doi: string;
  verified: boolean;
}
export interface ResearchQuestionnaireItem {
  id: string;
  text: string;
  kind: string;
  options: string[];
  required: boolean;
  condition: string;
}
export interface ResearchProject {
  id: string;
  title: string;
  kind: string;
  language: string;
  problematique: string;
  questions: string[];
  objectives: string[];
  hypotheses: string[];
  variables: ResearchVariable[];
  references: ResearchReference[];
  questionnaire: ResearchQuestionnaireItem[];
  datasets: Record<string, unknown>[];
  analyses: Record<string, unknown>[];
  documents: Record<string, unknown>[];
  notes: string;
  created_at: string;
  updated_at: string;
}
export interface ResearchSummary {
  id: string;
  title: string;
  kind: string;
  updated_at: string;
  done: number;
  total: number;
  next_stage: string | null;
}
export interface ResearchIndex {
  projects: ResearchSummary[];
  kinds: string[];
  stages: string[];
}
export interface ResearchDetail {
  project: ResearchProject;
  stages: Record<string, boolean>;
  next_stage: string | null;
}
export interface DataEditResult {
  path: string;
  changed: number;
  node: { type: string; params: Record<string, unknown> };
  preview: Preview;
}

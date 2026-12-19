import { Handle, Position, type NodeProps } from "@xyflow/react";
import { AlertTriangle } from "lucide-react";
import type { TFunction } from "i18next";
import { memo } from "react";
import { useTranslation } from "react-i18next";
import type { NodeStatus, Preview } from "../api/types";
import { useWorkflow, type FlowNode as FlowNodeT } from "../store/workflow";
import { nodeIcon, nodeName, STATUS_STYLE } from "./nodeMeta";

function miniPreview(p: Preview | undefined, t: TFunction): string | null {
  if (!p) return null;
  if (p.kind === "table") return t("inspector.rows", { rows: p.n_rows, cols: p.n_cols });
  if (p.kind === "chart") return String((p.spec.description as string) ?? "");
  if (p.kind === "text") return p.text.split("\n")[0] ?? null;
  if (p.kind === "report") return p.answer;
  return null;
}

function FlowNodeImpl({ id, data, selected }: NodeProps<FlowNodeT>) {
  const { t } = useTranslation();
  const manifest = useWorkflow((s) => s.manifests[data.type]);
  const result = useWorkflow((s) => s.results[id]);
  const running = useWorkflow((s) => s.running);
  const status: NodeStatus = result ? result.status : running ? "running" : "idle";
  const style = STATUS_STYLE[status];
  const Icon = nodeIcon(manifest);
  const firstOutput = manifest?.outputs[0]?.id;
  const preview = miniPreview(firstOutput ? result?.outputs?.[firstOutput] : undefined, t);
  const light = result?.info?.status as "green" | "amber" | "red" | undefined;
  const inputs = manifest?.inputs ?? [];
  const outputs = manifest?.outputs ?? [];

  return (
    <div
      dir="auto"
      className={`surface w-56 rounded-xl border-2 shadow-sm ${style.ring} ${
        selected ? "ring-2 ring-[var(--color-accent)] ring-offset-2 ring-offset-[var(--surface-2)]" : ""
      }`}
      data-testid={`node-${id}`}
    >
      {inputs.map((p, i) => (
        <Handle
          key={p.id}
          type="target"
          id={p.id}
          position={Position.Left}
          style={{ top: 28 + i * 22 }}
          title={`${p.label ?? p.id} (${p.type})`}
          aria-label={`${p.label ?? p.id} input`}
        />
      ))}
      <div className="flex items-center gap-2 px-3 pt-2.5">
        <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-[var(--color-accent-soft)] text-[var(--color-accent)]">
          <Icon size={16} aria-hidden />
        </span>
        <div className="min-w-0 flex-1">
          <div className="truncate font-semibold">{nodeName(t, manifest, data.type)}</div>
        </div>
        {light && light !== "green" && (
          <span
            className={`rounded px-1 text-[10px] font-semibold uppercase ${
              light === "red" ? "bg-[var(--color-err)] text-white" : "bg-[var(--color-warn)] text-black"
            }`}
            title={t(`report.status.${light}`)}
          >
            {t(`report.statusShort.${light}`)}
          </span>
        )}
        {data.unverified && (
          <span
            className="rounded border border-[var(--color-warn)] px-1 text-[10px] font-semibold text-[var(--color-warn)]"
            title={t("guide.unverifiedNode")}
            data-testid="unverified"
          >
            {t("guide.unverifiedShort")}
          </span>
        )}
        <span className="flex items-center gap-1 text-[11px] text-muted" title={t(`status.${status}`)}>
          <span className={`inline-block h-2.5 w-2.5 rounded-full ${style.dot}`} aria-hidden />
          <span className="sr-only">{t(`status.${status}`)}</span>
        </span>
      </div>
      <div className="min-h-[1.75rem] px-3 pb-2.5 pt-1 text-xs text-muted">
        {result?.status === "error" ? (
          <span className="flex items-start gap-1 text-[var(--color-err)]">
            <AlertTriangle size={13} className="mt-px shrink-0" aria-hidden />
            <span className="line-clamp-2">{result.error?.message}</span>
          </span>
        ) : (
          <span className="line-clamp-2">{preview ?? t(`status.${status}`)}</span>
        )}
      </div>
      {outputs.map((p, i) => (
        <Handle
          key={p.id}
          type="source"
          id={p.id}
          position={Position.Right}
          style={{ top: 28 + i * 22 }}
          title={`${p.label ?? p.id} (${p.type})`}
          aria-label={`${p.label ?? p.id} output`}
        />
      ))}
    </div>
  );
}

export const FlowNode = memo(FlowNodeImpl);

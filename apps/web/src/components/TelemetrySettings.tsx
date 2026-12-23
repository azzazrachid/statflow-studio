import { Download, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import type { TelemetrySummary } from "../api/types";
import { downloadText } from "../lib/platform";

/** Local usage log (Phase 4, §14.2): off by default, readable, exportable and clearable by the user. */
export function TelemetrySettings() {
  const { t } = useTranslation();
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [events, setEvents] = useState(0);
  const [sum, setSum] = useState<TelemetrySummary | null>(null);

  const refresh = async () => {
    const s = await api.telemetrySettings();
    setEnabled(s.enabled);
    setEvents(s.events);
    setSum(await api.telemetrySummary());
  };
  useEffect(() => {
    void refresh();
  }, []);

  const toggle = async (on: boolean) => {
    await api.setTelemetry(on);
    await refresh();
  };
  const exportLog = async () => {
    const out = await api.telemetryExport();
    downloadText("statflow_usage_log.jsonl", out.text, "application/x-ndjson");
  };
  const clear = async () => {
    await api.telemetryClear();
    await refresh();
  };

  if (enabled === null) return null;
  const first = sum?.median_time_to_first_value_ms;
  return (
    <section className="rounded-lg border border-base p-2 text-xs" data-testid="telemetry">
      <label className="flex items-center gap-2">
        <input
          type="checkbox"
          checked={enabled}
          onChange={(e) => void toggle(e.target.checked)}
          data-testid="telemetry-toggle"
        />
        <span className="font-medium">{t("telemetry.title")}</span>
      </label>
      <p className="mt-1 text-muted">{t("telemetry.hint")}</p>
      {events === 0 ? (
        <p className="mt-1 text-muted">{t("telemetry.nothing")}</p>
      ) : (
        <p className="mt-1 text-muted">
          {t("telemetry.counts", {
            events,
            runs: sum?.runs ?? 0,
            errors: sum?.node_errors ?? 0,
          })}
          {first != null && ` · ${t("telemetry.firstValue", { s: Math.round(first / 100) / 10 })}`}
        </p>
      )}
      <div className="mt-1 flex gap-2">
        <button type="button" className="btn !px-2" onClick={() => void exportLog()} disabled={events === 0}>
          <Download size={12} aria-hidden /> {t("telemetry.export")}
        </button>
        <button type="button" className="btn !px-2" onClick={() => void clear()} disabled={events === 0}>
          <Trash2 size={12} aria-hidden /> {t("telemetry.clear")}
        </button>
      </div>
    </section>
  );
}

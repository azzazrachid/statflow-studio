import { Plus, RotateCcw, Save, Trash2 } from "lucide-react";
import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import type { Preview } from "../api/types";
import { useWorkflow } from "../store/workflow";

type TablePreview = Extract<Preview, { kind: "table" }>;

interface Structure {
  deletedRows: number[];
  addedRows: number; // how many empty rows were appended
  newColumns: { name: string; formula: string }[];
  deletedColumns: string[];
}

const EMPTY: Structure = { deletedRows: [], addedRows: 0, newColumns: [], deletedColumns: [] };

/**
 * The Data tab as a small spreadsheet: edit cells, add or delete rows and columns (a cell starting with
 * "=" is a formula on its row), then save. The engine applies the edits to the whole table and the result
 * becomes a new data node, so nothing is lost and the change stays visible.
 */
export function EditableTable({ preview, nodeId }: { preview: TablePreview; nodeId: string }) {
  const { t } = useTranslation();
  // cell values live in a ref: a hundred rows of inputs must not re-render on each keystroke
  const pending = useRef<Record<string, string>>({});
  const [structure, setStructure] = useState<Structure>(EMPTY);
  const [generation, setGeneration] = useState(0);
  const [dirty, setDirty] = useState(false);
  const [columnName, setColumnName] = useState("");
  const [columnFormula, setColumnFormula] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  const columns = preview.columns.map((c) => c.name).filter((c) => !structure.deletedColumns.includes(c));
  const keptRows = preview.rows
    .map((values, index) => ({ values, index }))
    .filter(({ index }) => !structure.deletedRows.includes(index));
  const added = Array.from({ length: structure.addedRows }, (_, i) => i);

  const touch = () => setDirty(true);
  const edit = (key: string, value: string) => {
    pending.current[key] = value;
    touch();
  };
  const reset = () => {
    pending.current = {};
    setStructure(EMPTY);
    setGeneration((g) => g + 1);
    setDirty(false);
    setMessage("");
  };

  const save = async () => {
    const st = useWorkflow.getState();
    const edits: Record<string, unknown>[] = [];
    for (const [key, value] of Object.entries(pending.current)) {
      const [row, column] = key.split(":");
      if (row.startsWith("add")) {
        const i = Number(row[3]);
        edits.push({ op: "add_row", values: { [column]: value }, _index: i });
      } else {
        edits.push({ op: "set", row: Number(row), column, value });
      }
    }
    // one add_row per added row, with all its typed cells
    const addedValues: Record<string, Record<string, string>> = {};
    for (const e of edits.filter((e) => e.op === "add_row")) {
      addedValues[String(e._index)] = {
        ...(addedValues[String(e._index)] ?? {}),
        ...(e.values as Record<string, string>),
      };
    }
    const ops = [
      ...edits.filter((e) => e.op === "set"),
      ...structure.deletedRows.map((row) => ({ op: "delete_row", row })),
      ...Object.values(addedValues).map((values) => ({ op: "add_row", values })),
      ...structure.newColumns.map((c) => ({ op: "add_column", name: c.name, formula: c.formula })),
      ...structure.deletedColumns.map((column) => ({ op: "delete_column", column })),
    ];
    setBusy(true);
    setMessage("");
    try {
      const out = await api.dataEdit({
        workflow: st.toWorkflow(),
        node_id: nodeId,
        edits: ops,
        title: t("dataEdit.title"),
        expected_hash: st.results[nodeId]?.hash ?? null,
      });
      st.addNode(out.node.type, { params: out.node.params });
      reset();
      setMessage(t("dataEdit.saved", { n: out.changed }));
      st.toast({ kind: "success", message: t("dataEdit.saved", { n: out.changed }) });
    } catch (e) {
      setMessage(String((e as Error).message ?? e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-1" data-testid="editable-data">
      <div className="flex flex-wrap items-center gap-1 text-xs">
        <button
          type="button"
          className="btn !px-2 !py-0.5"
          onClick={() => {
            setStructure((s) => ({ ...s, addedRows: s.addedRows + 1 }));
            touch();
          }}
        >
          <Plus size={11} aria-hidden /> {t("dataEdit.addRow")}
        </button>
        <button type="button" className="btn !px-2 !py-0.5" disabled={!dirty || busy} onClick={reset}>
          <RotateCcw size={11} aria-hidden /> {t("dataEdit.reset")}
        </button>
        <button
          type="button"
          className="btn btn-primary !px-2 !py-0.5"
          disabled={!dirty || busy}
          onClick={() => void save()}
          data-testid="data-edit-save"
        >
          <Save size={11} aria-hidden /> {t("dataEdit.save")}
        </button>
        {message && <span className="text-muted">{message}</span>}
      </div>
      <p className="text-[11px] text-muted">{t("dataEdit.formulaHint")}</p>
      <div
        className="max-h-72 overflow-auto rounded-lg border border-base"
        dir="ltr"
        tabIndex={0}
        role="region"
        aria-label={t("inspector.tableRegion")}
      >
        <table className="w-full border-collapse text-xs tabular-nums">
          <thead className="surface-3 sticky top-0">
            <tr>
              <th className="w-8 border border-base px-1 text-muted">#</th>
              {columns.map((c) => (
                <th key={c} className="border border-base px-1 text-start font-medium">
                  <span className="flex items-center gap-1">
                    <span className="truncate">{c}</span>
                    <button
                      type="button"
                      aria-label={`${t("dataEdit.deleteColumn")}: ${c}`}
                      className="ms-auto text-muted hover:text-[var(--color-err-text)]"
                      onClick={() => {
                        setStructure((s) => ({ ...s, deletedColumns: [...s.deletedColumns, c] }));
                        touch();
                      }}
                    >
                      <Trash2 size={10} aria-hidden />
                    </button>
                  </span>
                </th>
              ))}
              {structure.newColumns.map((c) => (
                <th
                  key={c.name}
                  className="border border-base bg-[var(--color-accent-soft)] px-1 text-start font-medium"
                >
                  {c.name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {keptRows.map(({ values, index }) => (
              <tr key={`${generation}-${index}`}>
                <td className="border border-base text-center text-muted">
                  <button
                    type="button"
                    aria-label={`${t("dataEdit.deleteRow")} ${index + 1}`}
                    className="hover:text-[var(--color-err-text)]"
                    onClick={() => {
                      setStructure((s) => ({ ...s, deletedRows: [...s.deletedRows, index] }));
                      touch();
                    }}
                  >
                    <Trash2 size={10} aria-hidden />
                  </button>
                </td>
                {preview.columns.map((c, j) =>
                  columns.includes(c.name) ? (
                    <td key={c.name} className="border border-base p-0">
                      <input
                        className="w-full min-w-16 bg-transparent px-1 py-0.5"
                        defaultValue={values[j] == null ? "" : String(values[j])}
                        onChange={(e) => edit(`${index}:${c.name}`, e.target.value)}
                        onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()}
                        aria-label={`${c.name} ${index + 1}`}
                      />
                    </td>
                  ) : null,
                )}
              </tr>
            ))}
            {added.map((i) => (
              <tr key={`added-${generation}-${i}`} className="bg-[var(--surface-2)]">
                <td className="border border-base text-center text-muted">+</td>
                {columns.map((c) => (
                  <td key={c} className="border border-base p-0">
                    <input
                      className="w-full min-w-16 bg-transparent px-1 py-0.5"
                      placeholder="..."
                      onChange={(e) => edit(`add${i}:${c}`, e.target.value)}
                      aria-label={`${c} new ${i + 1}`}
                    />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex flex-wrap items-center gap-1 text-xs">
        <input
          className="input !w-40"
          placeholder={t("dataEdit.columnName")}
          value={columnName}
          onChange={(e) => setColumnName(e.target.value)}
          aria-label={t("dataEdit.columnName")}
        />
        <input
          className="input !w-52"
          placeholder={t("dataEdit.formula")}
          value={columnFormula}
          onChange={(e) => setColumnFormula(e.target.value)}
          aria-label={t("dataEdit.formula")}
        />
        <button
          type="button"
          className="btn !px-2 !py-0.5"
          disabled={!columnName.trim()}
          onClick={() => {
            setStructure((s) => ({
              ...s,
              newColumns: [...s.newColumns, { name: columnName.trim(), formula: columnFormula.trim() }],
            }));
            setColumnName("");
            setColumnFormula("");
            touch();
          }}
        >
          <Plus size={11} aria-hidden /> {t("dataEdit.addColumn")}
        </button>
      </div>
    </div>
  );
}

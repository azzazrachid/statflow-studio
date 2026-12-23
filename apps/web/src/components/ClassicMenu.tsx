import { ChevronDown } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useWorkflow } from "../store/workflow";
import { nodeName } from "./nodeMeta";

/** Menus familiar to SPSS/jamovi users. Each item adds a node; groups become headings inside a menu. */
export const CLASSIC_MENUS: { id: string; groups: { id: string; nodes: string[] }[] }[] = [
  {
    id: "data",
    groups: [
      {
        id: "open",
        nodes: [
          "io.read_csv",
          "io.read_excel",
          "io.read_spss",
          "io.read_stata",
          "io.read_parquet",
          "io.read_sqlite",
          "survey.read_survey",
        ],
      },
      {
        id: "cases",
        nodes: ["prep.filter", "prep.sort", "prep.remove_duplicates", "prep.select_columns"],
      },
      { id: "restructure", nodes: ["prep.join", "prep.pivot_longer", "prep.pivot_wider"] },
      { id: "check", nodes: ["explore.data_quality", "explore.data_dictionary"] },
    ],
  },
  {
    id: "transform",
    groups: [
      {
        id: "variables",
        nodes: ["prep.compute", "prep.recode", "prep.convert_types", "prep.clean_text", "prep.dates"],
      },
      { id: "missing", nodes: ["prep.missing_values", "prep.outliers"] },
      { id: "scales", nodes: ["survey.reverse_items", "survey.scale_score"] },
    ],
  },
  {
    id: "analyse",
    groups: [
      { id: "descriptives", nodes: ["explore.describe", "explore.frequencies", "explore.crosstab"] },
      {
        id: "means",
        nodes: [
          "stats.t_test_one_sample",
          "stats.t_test_independent",
          "stats.t_test_paired",
          "stats.anova_oneway",
          "stats.equivalence",
        ],
      },
      {
        id: "nonparametric",
        nodes: ["stats.mann_whitney", "stats.wilcoxon", "stats.kruskal_wallis", "stats.chi_square"],
      },
      { id: "correlate", nodes: ["stats.correlation"] },
      {
        id: "regression",
        nodes: ["stats.linear_regression", "stats.logistic_regression", "stats.logistic_checks"],
      },
      { id: "scale", nodes: ["survey.reliability", "survey.efa"] },
      {
        id: "multivariate",
        nodes: ["stats.pca", "stats.kmeans", "stats.decision_tree", "stats.survival"],
      },
      { id: "other", nodes: ["stats.power", "stats.adjust_p", "stats.multiverse"] },
    ],
  },
  {
    id: "graphs",
    groups: [{ id: "charts", nodes: ["viz.histogram", "viz.box_plot", "viz.bar_chart", "viz.scatter_plot"] }],
  },
];

function addFromMenu(type: string) {
  const st = useWorkflow.getState();
  st.addNode(type, {
    connectFrom: st.selectedId ?? st.nodes.find((n) => st.manifests[n.data.type]?.category === "io")?.id,
  });
}

export function ClassicMenu() {
  const { t } = useTranslation();
  const manifests = useWorkflow((s) => s.manifests);
  const [open, setOpen] = useState<number | null>(null);
  const bar = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (open === null) return;
    const away = (e: MouseEvent) => {
      if (!bar.current?.contains(e.target as Node)) setOpen(null);
    };
    document.addEventListener("mousedown", away);
    return () => document.removeEventListener("mousedown", away);
  }, [open]);

  // focus the first item when a menu opens
  useEffect(() => {
    if (open === null) return;
    bar.current?.querySelector<HTMLElement>(`[data-menu="${open}"] [role="menuitem"]`)?.focus();
  }, [open]);

  const topButtons = () => [
    ...(bar.current?.querySelectorAll<HTMLElement>('[role="menubar"] > div > button') ?? []),
  ];
  const moveTop = (i: number, delta: number, keepOpen: boolean) => {
    const n = CLASSIC_MENUS.length;
    const next = (i + delta + n) % n;
    if (keepOpen) setOpen(next);
    else topButtons()[next]?.focus();
  };

  const onItemKey = (e: React.KeyboardEvent, menu: number) => {
    const items = [
      ...(bar.current?.querySelectorAll<HTMLElement>(`[data-menu="${menu}"] [role="menuitem"]`) ?? []),
    ];
    const at = items.indexOf(e.currentTarget as HTMLElement);
    const go = (i: number) => items[(i + items.length) % items.length]?.focus();
    if (e.key === "ArrowDown") go(at + 1);
    else if (e.key === "ArrowUp") go(at - 1);
    else if (e.key === "Home") go(0);
    else if (e.key === "End") go(items.length - 1);
    else if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
      const rtl = document.documentElement.dir === "rtl";
      moveTop(menu, (e.key === "ArrowRight") !== rtl ? 1 : -1, true);
    } else if (e.key === "Escape") {
      setOpen(null);
      topButtons()[menu]?.focus();
    } else return;
    e.preventDefault();
  };

  return (
    <div ref={bar} className="surface relative z-30 border-b border-base px-2" data-testid="classic-menu">
      <div role="menubar" aria-label={t("classic.title")} className="flex gap-0.5">
        {CLASSIC_MENUS.map((menu, i) => (
          <div key={menu.id} className="relative" role="none">
            <button
              type="button"
              className={`flex items-center gap-1 rounded px-2.5 py-1 text-sm hover:bg-[var(--surface-2)] ${
                open === i ? "bg-[var(--surface-2)]" : ""
              }`}
              role="menuitem"
              aria-haspopup="menu"
              aria-expanded={open === i}
              data-testid={`classic-${menu.id}`}
              onClick={() => setOpen(open === i ? null : i)}
              onMouseEnter={() => open !== null && setOpen(i)}
              onKeyDown={(e) => {
                const rtl = document.documentElement.dir === "rtl";
                if (e.key === "ArrowDown" || e.key === "Enter" || e.key === " ") setOpen(i);
                else if (e.key === "ArrowRight") moveTop(i, rtl ? -1 : 1, false);
                else if (e.key === "ArrowLeft") moveTop(i, rtl ? 1 : -1, false);
                else return;
                e.preventDefault();
              }}
            >
              {t(`classic.menus.${menu.id}`)}
              <ChevronDown size={12} aria-hidden />
            </button>
            {open === i && (
              <div
                role="menu"
                aria-label={t(`classic.menus.${menu.id}`)}
                data-menu={i}
                className="surface absolute start-0 top-full mt-0.5 max-h-[70vh] w-64 overflow-y-auto rounded-lg border border-base py-1 text-sm shadow-lg"
              >
                {menu.groups.map((g, gi) => {
                  const nodes = g.nodes.filter((id) => manifests[id]);
                  if (!nodes.length) return null;
                  return (
                    <div key={g.id} role="group" aria-label={t(`classic.groups.${g.id}`)}>
                      {gi > 0 && <div role="separator" className="my-1 border-t border-base" />}
                      <div className="px-3 pb-0.5 pt-1 text-xs font-semibold text-muted" aria-hidden>
                        {t(`classic.groups.${g.id}`)}
                      </div>
                      {nodes.map((id) => (
                        <button
                          key={id}
                          type="button"
                          role="menuitem"
                          tabIndex={-1}
                          data-testid={`classic-item-${id}`}
                          className="block w-full px-4 py-1 text-start hover:bg-[var(--surface-2)] focus:bg-[var(--surface-2)] focus:outline-none"
                          onClick={() => {
                            addFromMenu(id);
                            setOpen(null);
                          }}
                          onKeyDown={(e) => onItemKey(e, i)}
                        >
                          {nodeName(t, manifests[id])}
                        </button>
                      ))}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

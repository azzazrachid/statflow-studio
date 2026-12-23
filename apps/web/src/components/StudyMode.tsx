import { ClipboardList, Play, Square, X } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import type {
  StudyCheck,
  StudyConfig,
  StudySession,
  StudyTaskMeta,
  StudyTaskRecord,
  StudyTexts,
} from "../api/types";
import { downloadText } from "../lib/platform";
import { useWorkflow } from "../store/workflow";

const AGE_BANDS = ["<18", "18–24", "25–34", "35–44", "45–54", "55+"];
const GENDERS = ["Female", "Male", "Other", "Prefer not to say"];
const EXPERIENCE = ["none", "some", "good"];

function iso(ms: number | null): string {
  return ms === null ? "" : new Date(ms).toISOString();
}

function mmss(seconds: number): string {
  const s = Math.max(0, Math.round(seconds));
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}

/** A 1–5 answer row (SUS, transparency). */
function Scale5(props: { value: number; label: string; onChange: (v: number) => void }) {
  return (
    <div className="flex shrink-0 items-center gap-1" role="group" aria-label={props.label}>
      {[1, 2, 3, 4, 5].map((v) => (
        <button
          key={v}
          type="button"
          aria-pressed={props.value === v}
          className={`h-6 w-6 rounded-full border text-xs ${
            props.value === v ? "border-[var(--color-accent)] bg-[var(--color-accent-soft)]" : "border-base"
          }`}
          onClick={() => props.onChange(v)}
        >
          {v}
        </button>
      ))}
    </div>
  );
}

function Field(props: { label: string; children: React.ReactNode }) {
  return (
    <label className="block text-xs">
      <span className="text-muted">{props.label}</span>
      <div className="mt-0.5">{props.children}</div>
    </label>
  );
}

/** Study Mode (Phase 4, §14.1): consent, the five tasks with a timer, questionnaires and export. */
export function StudyMode({ onClose }: { onClose: () => void }) {
  const { t, i18n } = useTranslation();
  const [cfg, setCfg] = useState<StudyConfig | null>(null);
  const [texts, setTexts] = useState<StudyTexts | null>(null);
  const [session, setSession] = useState<StudySession | null>(null);
  const [phase, setPhase] = useState<"start" | "tasks" | "questions" | "done">("start");
  const [index, setIndex] = useState(0);
  const [error, setError] = useState("");
  // start form
  const [consent, setConsent] = useState(false);
  const [condition, setCondition] = useState("statflow");
  const [taskSet, setTaskSet] = useState("A");
  const [ageBand, setAgeBand] = useState("");
  const [gender, setGender] = useState("");
  const [field, setField] = useState("");
  const [experience, setExperience] = useState("");
  const [languages, setLanguages] = useState<string[]>([i18n.language.slice(0, 2)]);
  const [resumeCode, setResumeCode] = useState("");
  // timer (timestamp based, so it stays exact when the tab is busy)
  const [runningSince, setRunningSince] = useState<number | null>(null);
  const [accumulated, setAccumulated] = useState(0);
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const [pastAtStart, setPastAtStart] = useState(0);
  const [, setTick] = useState(0);
  const [check, setCheck] = useState<StudyCheck | null>(null);
  const [finishedTask, setFinishedTask] = useState(false);
  // questionnaires
  const [sus, setSus] = useState<number[]>(Array(10).fill(0));
  const [tlx, setTlx] = useState<Record<string, number>>({});
  const [transparency, setTransparency] = useState<number[]>(Array(8).fill(0));
  const [quiz, setQuiz] = useState<number[]>(Array(5).fill(0));
  const [quizAnswers, setQuizAnswers] = useState<string[]>(Array(5).fill(""));
  const [exported, setExported] = useState(false);
  const [analysisBuilt, setAnalysisBuilt] = useState(false);

  useEffect(() => {
    void api.studyConfig().then(setCfg);
  }, []);
  useEffect(() => {
    void api.studyTexts(i18n.language).then(setTexts);
  }, [i18n.language]);
  useEffect(() => {
    if (runningSince === null) return;
    const id = window.setInterval(() => setTick((x) => x + 1), 500);
    return () => window.clearInterval(id);
  }, [runningSince]);

  const seconds = accumulated + (runningSince !== null ? (Date.now() - runningSince) / 1000 : 0);
  const taskId = cfg?.tasks[index] ?? "";
  const meta: StudyTaskMeta | undefined = cfg?.task_meta.find(
    (m) => m.set === session?.set && m.task_id === taskId,
  );
  const brief = texts && session ? texts.briefs[`${taskId}_${session.set}`] : "";
  const title = texts && taskId ? texts.tasks[taskId]?.title : "";

  const start = async (participant?: string) => {
    setError("");
    try {
      const s = await api.studyStart({
        condition,
        set: taskSet,
        participant,
        profile: participant
          ? undefined
          : {
              consent,
              age_band: ageBand,
              gender,
              field_of_study: field,
              stats_experience: experience,
              languages,
            },
      });
      setSession(s);
      if (s.tasks.length >= (cfg?.tasks.length ?? 5)) {
        setPhase("questions");
      } else {
        setIndex(Math.min(s.tasks.length, (cfg?.tasks.length ?? 5) - 1));
        setPhase("tasks");
      }
    } catch (e) {
      setError(String((e as Error).message ?? e));
    }
  };

  const openTask = async () => {
    if (!meta) return;
    const st = useWorkflow.getState();
    if (meta.template) {
      const p = await api.template(meta.template);
      st.loadProject(p, null);
      return;
    }
    if (meta.dataset) {
      const reader = meta.dataset.endsWith("survey.csv") ? "survey.read_survey" : "io.read_csv";
      st.loadProject(
        {
          format: "statflow-project",
          format_version: 1,
          title: `${t("study.title")} — ${taskId}`,
          workflow: {
            nodes: [
              {
                id: "read",
                type: reader,
                params: { path: meta.dataset },
                position: { x: 80, y: 120 },
              },
            ],
            edges: [],
          },
          result_hashes: {},
          ui: {},
        },
        null,
      );
    }
  };

  const startTimer = () => {
    if (runningSince !== null) return;
    setPastAtStart(useWorkflow.getState().past.length);
    setStartedAt(Date.now());
    setRunningSince(Date.now());
    setCheck(null);
    setFinishedTask(false);
  };

  const finishTask = async () => {
    if (!session || !meta) return;
    const total = accumulated + (runningSince !== null ? (Date.now() - runningSince) / 1000 : 0);
    setRunningSince(null);
    setAccumulated(0);
    const st = useWorkflow.getState();
    const hashes: Record<string, string | null> = {};
    for (const [id, r] of Object.entries(st.results).sort(([a], [b]) => a.localeCompare(b))) {
      hashes[id] = r.hash;
    }
    let result: StudyCheck | null = null;
    try {
      if (session.condition === "statflow") {
        result = await api.studyCheck({ task_id: taskId, set: session.set, workflow: st.toWorkflow() });
      }
    } catch (e) {
      setError(String((e as Error).message ?? e));
      return;
    }
    const record: StudyTaskRecord = {
      task_id: taskId,
      set: session.set,
      started_at: iso(startedAt),
      finished_at: new Date().toISOString(),
      seconds: Math.round(total * 10) / 10,
      interactions: Math.max(0, st.past.length - pastAtStart),
      methods: result?.methods ?? [],
      result_hash: JSON.stringify(hashes),
      success: result?.success ?? false,
      identical_rerun: result?.identical_rerun ?? null,
    };
    try {
      const updated = await api.studyUpdate(
        session.participant,
        {
          tasks: session.tasks.some((r) => r.task_id === taskId)
            ? session.tasks.map((r) => (r.task_id === taskId ? record : r))
            : [...session.tasks, record],
        },
        session.condition,
      );
      setSession(updated);
      setCheck(result);
      setFinishedTask(true);
      setStartedAt(null);
    } catch (e) {
      setError(String((e as Error).message ?? e));
    }
  };

  const nextTask = () => {
    setCheck(null);
    setFinishedTask(false);
    if (index + 1 >= (cfg?.tasks.length ?? 5)) setPhase("questions");
    else setIndex(index + 1);
  };

  const submitQuestions = async () => {
    if (!session) return;
    // A NASA-TLX scale the participant never moved is a missing answer, not a 50.
    const tlxScales = Object.keys(texts?.tlx.scales ?? {});
    if (
      sus.some((v) => v < 1) ||
      transparency.some((v) => v < 1) ||
      tlxScales.some((k) => tlx[k] === undefined)
    ) {
      setError(t("study.answersMissing"));
      return;
    }
    setError("");
    const tlxFull = Object.fromEntries(tlxScales.map((k) => [k, tlx[k]]));
    try {
      const updated = await api.studyUpdate(
        session.participant,
        {
          questionnaire: { sus, tlx: tlxFull, transparency, quiz, quiz_answers: quizAnswers },
          finished: true,
        },
        session.condition,
      );
      setSession(updated);
      setPhase("done");
    } catch (e) {
      setError(String((e as Error).message ?? e));
    }
  };

  const exportCsv = async () => {
    if (!session) return;
    try {
      const out = await api.studyExport([session.participant]);
      downloadText("study_merged.csv", out.merged_csv, "text/csv");
      setExported(true);
    } catch (e) {
      setError(String((e as Error).message ?? e));
    }
  };

  const buildAnalysis = async () => {
    if (!session) return;
    try {
      const out = await api.studyAnalysis([session.participant]);
      downloadText("study_analysis.sflow", JSON.stringify(out.project, null, 2));
      downloadText("study_analysis.R", out.r_script, "text/plain");
      setAnalysisBuilt(true);
    } catch (e) {
      setError(String((e as Error).message ?? e));
    }
  };

  if (phase === "start" || !session) {
    return (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40" onClick={onClose}>
        <div
          role="dialog"
          aria-modal="true"
          aria-label={t("study.title")}
          className="surface flex max-h-[85vh] w-[42rem] max-w-[95vw] flex-col overflow-hidden rounded-2xl shadow-2xl"
          onClick={(e) => e.stopPropagation()}
          data-testid="study-start"
        >
          <header className="flex items-center gap-3 border-b border-base px-5 py-3">
            <ClipboardList size={20} className="text-[var(--color-accent-text)]" aria-hidden />
            <h2 className="flex-1 text-lg font-semibold">{t("study.title")}</h2>
            <button type="button" aria-label={t("study.close")} onClick={onClose}>
              <X size={18} />
            </button>
          </header>
          <div className="space-y-3 overflow-y-auto p-5 text-sm">
            <p className="text-muted">{t("study.subtitle")}</p>
            <section className="space-y-1">
              <h3 className="font-medium">{texts?.consent.title ?? t("study.consent")}</h3>
              <p className="text-xs leading-relaxed">{texts?.consent.text}</p>
              <label className="flex items-start gap-2 text-xs">
                <input
                  type="checkbox"
                  checked={consent}
                  onChange={(e) => setConsent(e.target.checked)}
                  data-testid="study-consent"
                />
                {texts?.consent.accept ?? t("study.consentAccept")}
              </label>
            </section>
            <div className="grid grid-cols-2 gap-3">
              <Field label={t("study.condition")}>
                <select className="input" value={condition} onChange={(e) => setCondition(e.target.value)}>
                  <option value="statflow">{t("study.conditionStatflow")}</option>
                  <option value="external">{t("study.conditionExternal")}</option>
                </select>
              </Field>
              <Field label={t("study.set")}>
                <select className="input" value={taskSet} onChange={(e) => setTaskSet(e.target.value)}>
                  {["A", "B"].map((x) => (
                    <option key={x} value={x}>
                      {t("study.setOption", { name: x })}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label={texts?.profile.age_band ?? t("study.age")}>
                <select className="input" value={ageBand} onChange={(e) => setAgeBand(e.target.value)}>
                  <option value="">—</option>
                  {AGE_BANDS.map((x) => (
                    <option key={x} value={x}>
                      {x}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label={texts?.profile.gender ?? t("study.gender")}>
                <select className="input" value={gender} onChange={(e) => setGender(e.target.value)}>
                  <option value="">—</option>
                  {GENDERS.map((x) => (
                    <option key={x} value={x}>
                      {x}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label={texts?.profile.field ?? t("study.field")}>
                <input className="input" value={field} onChange={(e) => setField(e.target.value)} />
              </Field>
              <Field label={texts?.profile.stats_experience ?? t("study.experience")}>
                <select className="input" value={experience} onChange={(e) => setExperience(e.target.value)}>
                  <option value="">—</option>
                  {EXPERIENCE.map((x) => (
                    <option key={x} value={x}>
                      {t(`study.experienceOptions.${x}`)}
                    </option>
                  ))}
                </select>
              </Field>
            </div>
            <Field label={texts?.profile.languages ?? t("study.languages")}>
              <div className="flex gap-3 text-xs">
                {["en", "fr", "ar"].map((l) => (
                  <label key={l} className="flex items-center gap-1">
                    <input
                      type="checkbox"
                      checked={languages.includes(l)}
                      onChange={(e) =>
                        setLanguages(e.target.checked ? [...languages, l] : languages.filter((x) => x !== l))
                      }
                    />
                    {l.toUpperCase()}
                  </label>
                ))}
              </div>
            </Field>
            {error && <p className="text-xs text-[var(--color-err)]">{error}</p>}
            <div className="flex items-center gap-3">
              <button
                type="button"
                className="btn btn-primary"
                disabled={!consent}
                onClick={() => void start()}
                data-testid="study-begin"
              >
                {t("study.begin")}
              </button>
              <span className="flex items-center gap-1 text-xs text-muted">
                <input
                  className="input w-32"
                  placeholder="P-XXXXXX"
                  value={resumeCode}
                  onChange={(e) => setResumeCode(e.target.value)}
                  aria-label={t("study.participant")}
                />
                <button
                  type="button"
                  className="btn"
                  disabled={!resumeCode.trim()}
                  onClick={() => void start(resumeCode.trim())}
                >
                  {t("study.resume")}
                </button>
              </span>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="fixed bottom-4 end-4 z-40 w-[27rem] max-w-[95vw]" data-testid="study-panel">
      <div className="surface flex max-h-[80vh] flex-col overflow-hidden rounded-2xl shadow-2xl">
        <header className="flex items-center gap-2 border-b border-base px-4 py-2 text-sm">
          <ClipboardList size={16} className="text-[var(--color-accent-text)]" aria-hidden />
          <span className="font-semibold">{t("study.title")}</span>
          <code className="rounded bg-[var(--color-accent-soft)] px-1.5 text-xs">{session.participant}</code>
          <button type="button" className="ms-auto" aria-label={t("study.close")} onClick={onClose}>
            <X size={16} />
          </button>
        </header>
        <div className="space-y-3 overflow-y-auto p-4 text-sm">
          {phase === "tasks" && (
            <>
              <div className="text-xs text-muted">
                {t("study.progress", { n: index + 1, total: cfg?.tasks.length ?? 5 })} ·{" "}
                {t("study.setOption", { name: session.set })}
              </div>
              <h3 className="font-semibold">{title}</h3>
              <p className="text-xs leading-relaxed">{brief}</p>
              {session.condition === "external" && (
                <p className="text-xs text-muted">{t("study.externalNote")}</p>
              )}
              <div className="flex items-center gap-2">
                <button type="button" className="btn" onClick={() => void openTask()}>
                  {t("study.openTask")}
                </button>
                <span className="ms-auto font-mono text-lg" data-testid="study-timer">
                  {mmss(seconds)}
                </span>
              </div>
              <div className="flex items-center gap-2">
                {runningSince === null ? (
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={startTimer}
                    disabled={finishedTask}
                  >
                    <Play size={13} /> {t("study.startTimer")}
                  </button>
                ) : (
                  <button type="button" className="btn" onClick={() => void finishTask()}>
                    <Square size={13} /> {t("study.finishTask")}
                  </button>
                )}
                {finishedTask && (
                  <button type="button" className="btn btn-primary ms-auto" onClick={nextTask}>
                    {index + 1 >= (cfg?.tasks.length ?? 5) ? t("study.toQuestions") : t("study.nextTask")}
                  </button>
                )}
              </div>
              {check && (
                <p
                  className={`text-xs ${
                    check.success ? "text-[var(--color-ok)]" : "text-[var(--color-warn)]"
                  }`}
                  data-testid="study-check"
                >
                  {check.success ? t("study.check.success") : t("study.check.failed")}
                  {check.identical_rerun !== null &&
                    ` ${check.identical_rerun ? t("study.check.identical") : t("study.check.different")}`}
                </p>
              )}
              {finishedTask && !check && session.condition === "external" && (
                <p className="text-xs text-muted">{t("study.externalScored")}</p>
              )}
            </>
          )}

          {phase === "questions" && (
            <>
              <h3 className="font-semibold">{t("study.questions.title")}</h3>
              <section className="space-y-1">
                <p className="text-xs font-medium">SUS</p>
                <p className="text-xs text-muted">{texts?.sus.instruction}</p>
                {texts?.sus.items.map((item, i) => (
                  <div key={i} className="flex items-start gap-2 text-xs">
                    <span className="flex-1">
                      {i + 1}. {item}
                    </span>
                    <Scale5
                      label={`SUS ${i + 1}`}
                      value={sus[i]}
                      onChange={(v) => setSus(sus.map((x, j) => (j === i ? v : x)))}
                    />
                  </div>
                ))}
              </section>
              <section className="space-y-1">
                <p className="text-xs font-medium">NASA-TLX</p>
                <p className="text-xs text-muted">{texts?.tlx.instruction}</p>
                {Object.entries(texts?.tlx.scales ?? {}).map(([key, label]) => (
                  <label key={key} className="flex items-center gap-2 text-xs">
                    <span className="flex-1">{label}</span>
                    <input
                      type="range"
                      min={0}
                      max={100}
                      value={tlx[key] ?? 50}
                      aria-label={label}
                      aria-valuetext={tlx[key] === undefined ? t("study.notRated") : String(tlx[key])}
                      className={tlx[key] === undefined ? "opacity-50" : ""}
                      onChange={(e) => setTlx({ ...tlx, [key]: Number(e.target.value) })}
                      onClick={(e) => setTlx({ ...tlx, [key]: Number(e.currentTarget.value) })}
                    />
                    <span className="w-8 text-end font-mono">{tlx[key] ?? "—"}</span>
                  </label>
                ))}
              </section>
              <section className="space-y-1">
                <p className="text-xs font-medium">{t("study.transparency.title")}</p>
                <p className="text-xs text-muted">{texts?.transparency.instruction}</p>
                {texts?.transparency.items.map((item, i) => (
                  <div key={i} className="flex items-start gap-2 text-xs">
                    <span className="flex-1">
                      {i + 1}. {item}
                    </span>
                    <Scale5
                      label={`Transparency ${i + 1}`}
                      value={transparency[i]}
                      onChange={(v) => setTransparency(transparency.map((x, j) => (j === i ? v : x)))}
                    />
                  </div>
                ))}
              </section>
              <section className="space-y-1">
                <p className="text-xs font-medium">{t("study.quiz.title")}</p>
                <p className="text-xs text-muted">{texts?.quiz.instruction}</p>
                {texts?.quiz.items.map((item, i) => (
                  <div key={i} className="space-y-1 border-b border-base pb-2 text-xs">
                    <div className="flex items-center gap-2">
                      <span className="flex-1">
                        {i + 1}. {item}
                      </span>
                      <label className="flex items-center gap-1">
                        <input
                          type="checkbox"
                          checked={quiz[i] === 1}
                          onChange={(e) =>
                            setQuiz(quiz.map((x, j) => (j === i ? (e.target.checked ? 1 : 0) : x)))
                          }
                        />
                        {t("study.quiz.correct")}
                      </label>
                    </div>
                    <textarea
                      className="input min-h-10 w-full"
                      value={quizAnswers[i]}
                      aria-label={`${t("study.quiz.answer")} ${i + 1}`}
                      onChange={(e) =>
                        setQuizAnswers(quizAnswers.map((x, j) => (j === i ? e.target.value : x)))
                      }
                    />
                  </div>
                ))}
              </section>
              {error && <p className="text-xs text-[var(--color-err)]">{error}</p>}
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => void submitQuestions()}
                data-testid="study-submit"
              >
                {t("study.questions.submit")}
              </button>
            </>
          )}

          {phase === "done" && (
            <>
              <h3 className="font-semibold">{t("study.done.title")}</h3>
              <p className="text-xs text-muted">{t("study.done.text")}</p>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => void exportCsv()}
                  data-testid="study-export"
                >
                  {t("study.export.csv")}
                </button>
                <button
                  type="button"
                  className="btn"
                  onClick={() => void buildAnalysis()}
                  data-testid="study-analysis"
                >
                  {t("study.analysis.build")}
                </button>
                <button type="button" className="btn ms-auto" onClick={onClose}>
                  {t("study.finish")}
                </button>
              </div>
              {exported && <p className="text-xs text-[var(--color-ok)]">{t("study.export.done")}</p>}
              {analysisBuilt && <p className="text-xs text-[var(--color-ok)]">{t("study.analysis.done")}</p>}
            </>
          )}
        </div>
      </div>
    </div>
  );
}

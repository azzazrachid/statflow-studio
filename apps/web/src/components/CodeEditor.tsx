import { useEffect, useRef } from "react";
import { monaco } from "../lib/monaco";

/** Read-only Monaco view (editable only for a custom node), with lines to highlight. Loaded lazily. */
export default function CodeEditor({
  code,
  language,
  highlight,
  dark,
  label,
  readOnly = true,
  onChange,
}: {
  code: string;
  language: "python" | "r";
  highlight: number[];
  dark: boolean;
  label: string;
  readOnly?: boolean;
  onChange?: (code: string) => void;
}) {
  const host = useRef<HTMLDivElement>(null);
  const editor = useRef<monaco.editor.IStandaloneCodeEditor | null>(null);
  const decorations = useRef<monaco.editor.IEditorDecorationsCollection | null>(null);
  const change = useRef(onChange);
  change.current = onChange;

  useEffect(() => {
    if (!host.current) return;
    const ed = monaco.editor.create(host.current, {
      value: code,
      language,
      readOnly,
      automaticLayout: true,
      minimap: { enabled: false },
      scrollBeyondLastLine: false,
      fontSize: 12,
      lineNumbersMinChars: 3,
      wordWrap: "off",
      renderLineHighlight: "none",
      occurrencesHighlight: "off",
      selectionHighlight: false,
      ariaLabel: label,
      theme: dark ? "vs-dark" : "vs",
    });
    editor.current = ed;
    decorations.current = ed.createDecorationsCollection();
    const sub = ed.onDidChangeModelContent(() => change.current?.(ed.getValue()));
    return () => {
      sub.dispose();
      ed.getModel()?.dispose();
      ed.dispose();
      editor.current = null;
    };
    // created once; the effects below follow the props
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const ed = editor.current;
    if (!ed || ed.getValue() === code) return;
    const top = ed.getScrollTop();
    ed.setValue(code);
    ed.setScrollTop(top);
  }, [code]);

  useEffect(() => {
    const model = editor.current?.getModel();
    if (model) monaco.editor.setModelLanguage(model, language);
  }, [language]);

  useEffect(() => monaco.editor.setTheme(dark ? "vs-dark" : "vs"), [dark]);
  useEffect(() => editor.current?.updateOptions({ readOnly, ariaLabel: label }), [readOnly, label]);

  useEffect(() => {
    const ed = editor.current;
    if (!ed || !decorations.current) return;
    const lines = highlight.filter((n) => n >= 1 && n <= (ed.getModel()?.getLineCount() ?? 0));
    decorations.current.set(
      lines.map((n) => ({
        range: new monaco.Range(n, 1, n, 1),
        options: { isWholeLine: true, className: "code-hl", linesDecorationsClassName: "code-hl-gutter" },
      })),
    );
    if (lines.length) ed.revealLinesInCenterIfOutsideViewport(lines[0], lines[lines.length - 1]);
  }, [highlight, code]);

  return <div ref={host} className="h-full min-h-0 w-full" data-testid="code-editor" />;
}

import { MathText } from "./MathText";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import type { GlossaryTerm } from "../api/types";

/** Glossary entries per language, fetched once (simplicity contract §5.4: plain language first). */
const cache = new Map<string, Promise<Record<string, GlossaryTerm>>>();

function load(lang: string): Promise<Record<string, GlossaryTerm>> {
  let p = cache.get(lang);
  if (!p) {
    p = api
      .glossary(lang)
      .then((g) => g.terms)
      .catch(() => ({}));
    cache.set(lang, p);
  }
  return p;
}

/**
 * Terms to look for and their definitions. Result text is written by English templates, so terms are
 * matched in English and defined in the interface language.
 */
export function useGlossary(): GlossaryTerm[] {
  const { i18n } = useTranslation();
  const [terms, setTerms] = useState<GlossaryTerm[]>([]);
  useEffect(() => {
    let live = true;
    void Promise.all([load("en"), load(i18n.language)]).then(([en, local]) => {
      if (!live) return;
      setTerms(
        Object.entries(en).map(([key, t]) => ({
          term: t.term,
          definition: local[key]?.definition ?? t.definition,
        })),
      );
    });
    return () => {
      live = false;
    };
  }, [i18n.language]);
  return terms;
}

const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** Searchable forms of a term: "Significance level (α)" → "Significance level". */
export function termForms(term: string): string[] {
  const main = term.replace(/\s*\(.*?\)\s*/g, " ").trim();
  return main.length >= 3 ? [main] : [];
}

interface Piece {
  text: string;
  def?: string;
}

/** Split ``text`` so the first mention of each glossary term carries its definition. */
export function annotate(text: string, terms: GlossaryTerm[]): Piece[] {
  const forms = terms
    .flatMap((t) => termForms(t.term).map((f) => ({ form: f, def: t.definition })))
    .sort((a, b) => b.form.length - a.form.length);
  if (!forms.length || !text) return [{ text }];
  const re = new RegExp(
    `(?<![\\p{L}\\d])(${forms.map((f) => escape(f.form)).join("|")})(?![\\p{L}\\d])`,
    "giu",
  );
  const seen = new Set<string>();
  const out: Piece[] = [];
  let last = 0;
  for (const m of text.matchAll(re)) {
    const key = m[0].toLowerCase();
    if (seen.has(key)) continue;
    const def = forms.find((f) => f.form.toLowerCase() === key)?.def;
    if (!def) continue;
    seen.add(key);
    if (m.index > last) out.push({ text: text.slice(last, m.index) });
    out.push({ text: m[0], def });
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push({ text: text.slice(last) });
  return out;
}

export function GlossaryText({ text }: { text: string }) {
  const terms = useGlossary();
  return (
    <>
      {annotate(text, terms).map((p, i) =>
        p.def ? (
          <abbr
            key={i}
            title={p.def}
            tabIndex={0}
            className="cursor-help no-underline decoration-dotted underline-offset-2 [text-decoration-line:underline]"
          >
            {p.text}
          </abbr>
        ) : (
          <MathText key={i} text={p.text} />
        ),
      )}
    </>
  );
}

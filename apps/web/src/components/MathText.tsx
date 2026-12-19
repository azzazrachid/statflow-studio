import { Fragment } from "react";
import { formulaRuns } from "../lib/bidi";

/** Plain text whose formulas keep left-to-right order inside right-to-left sentences. */
export function MathText({ text }: { text: string }) {
  return (
    <>
      {formulaRuns(text).map((r, i) =>
        r.ltr ? (
          <span key={i} dir="ltr" className="inline-block">
            {r.text}
          </span>
        ) : (
          <Fragment key={i}>{r.text}</Fragment>
        ),
      )}
    </>
  );
}

# Design rationale — from research findings to concrete rules

This document links each design rule of StatFlow to the research that motivates it (§4 of the master
specification; references below). It is updated at each phase gate with the **implementation status** and
where to find the implementation. Status: ✅ implemented · 🟡 partial · 🔜 planned.

| Research finding | StatFlow rule | Status (v0.1.0) and implementation |
|---|---|---|
| **Technology Acceptance Model** — perceived usefulness and ease of use drive adoption (Davis, 1989) | Useful result in the first minute; never an empty screen | 🟡 Home screen with "Try with sample data" builds Read CSV → Describe and runs it in one click (`App.tsx → trySample`). Time-to-first-value measured from Phase 2. |
| **Cognitive Load Theory** (Sweller, 1988); **worked-example effect** (Sweller & Cooper, 1985) | Progressive disclosure; templates as worked examples | 🟡 Parameters have `level: beginner|expert`; expert ones are folded under "Advanced settings" (`Inspector.tsx`). Templates 🔜 P3. |
| **Hick–Hyman law** (Hick, 1952; Hyman, 1953) | ≤ 5–7 primary actions per screen; 3 suggested next nodes before the full list | 🟡 Home: 3 choices. "Suggested next" capped at 3 (`Inspector.tsx → Suggestions`). Toolbar groups ≤ 7. |
| **Fitts's law** (Fitts, 1954) | Large targets for frequent actions; handles ≥ 24 px hit area | 🟡 Large home cards and Run button; node handles 14 px visual. ⚠ Hit area to be enlarged to 24 px (P2 accessibility pass). |
| **Response-time limits** (Nielsen, 1993; Doherty & Thadani, 1982) | UI feedback < 100 ms; previews < 1 s; progress + cancel > 1 s | 🟡 Local state updates are immediate; previews limited to 100 rows; content-hash cache avoids recomputation. Progress/cancel for long jobs 🔜 P1 (WebSocket). |
| **Nielsen's heuristics** (1994); **Shneiderman's golden rules** (2016) | Visible status, undo everywhere, error prevention, plain errors with a fix | ✅ Node state badges; undo/redo (Ctrl+Z/Y, toolbar, toast "Undo"); incompatible connections refused; every node error has *what / why / how to fix* (`NodeError`). |
| **Self-Determination Theory** (Deci & Ryan, 2000) | Autonomy (user approves AI plans), competence (mastery), relatedness (sharing) | 🔜 AI plans P2; Academy P3; sharing via open `.sflow` files ✅. |
| **Flow** (Csikszentmihalyi, 1990) | Clear goals, immediate feedback, challenge matched to skill | 🟡 Immediate feedback via live re-run. Journey bar (goals) 🔜 P2. |
| **Scaffolding / ZPD** (Wood, Bruner & Ross, 1976) | Guidance fades with competence | 🔜 P2–P3 (profiles, hints disappearing after 3 correct uses). |
| **Self-efficacy** (Bandura, 1977) | First tasks succeed; errors framed as fixable | 🟡 Sample-data path cannot fail; errors always propose a fix. Celebration 🔜 P3. |
| **Minimalist instruction / training wheels** (Carroll, 1990; Carroll & Carrithers, 1984) | Learn by doing on real tasks; block advanced features in tutorials | 🔜 P3 (Academy). |
| **Fogg Behavior Model** (Fogg, 2009) | Increase ability, timely prompts, never interrupt | 🟡 One-click sample; suggestions only in the inspector (never modal). |
| **Hook model** (Eyal, 2014) — ethical version | Discoveries as variable reward; saved work as investment; no manipulative triggers | 🔜 Discoveries P3; ✅ no notifications, no account. |
| **Goal-gradient** (Kivetz et al., 2006); **endowed progress** (Nunes & Drèze, 2006) | Journey progress bar; "Connect" pre-completed with sample data | 🔜 P2. |
| **Zeigarnik effect** (1927) | "Continue where you left off" card | 🔜 P2. |
| **IKEA effect** (Norton, Mochon & Ariely, 2012) | Users assemble their own workflow, with help | ✅ Users build the canvas themselves; suggestions assist. |
| **Peak-end rule** (Kahneman et al., 1993) | End sessions with a summary and a beautiful report | 🔜 P3. |
| **Aesthetic-usability effect** (Kurosu & Kashimura, 1995) | Polished design system, beautiful defaults | 🟡 Design tokens, light/dark themes, Inter + Noto Kufi Arabic fonts ([DESIGN_SYSTEM](../design/DESIGN_SYSTEM.md)). |
| **Multimedia learning** (Mayer, 2009); **testing effect** (Roediger & Karpicke, 2006) | Teach me = short text + illustration; missions end with 2 questions | 🟡 "What does this node do?" plain-language help in every node. Illustrations/quizzes 🔜 P3. |
| **Gamification evidence** (Hamari, Koivisto & Sarsa, 2014) | Light, optional, learning-only gamification; never for statistical choices | 🔜 P3 (by design: no gamification in v0.1). |
| **Trust calibration** (Lee & See, 2004); **Human-AI guidelines** (Amershi et al., 2019) | AI shows what/why/confidence; easy to correct, dismiss, undo | 🔜 P2. Foundation ✅: interpretations come only from templates filled with computed values. |
| **Dark patterns** (Gray et al., 2018) | Explicit ban list (§6.3), reviewed at each gate | ✅ Reviewed for v0.1: no guilt messages, urgency, notifications, telemetry, sign-up or lock-in. |
| **HEART framework** (Rodden, Hutchinson & Fu, 2010) | Local opt-in metrics: happiness, engagement, adoption, retention, task success | 🔜 P4 (local telemetry). |

## References
See Appendix H of the master specification (`STATFLOW_MASTER_PROMPT_v2.md`) for full references:
Amershi et al. (2019); Bandura (1977); Bangor, Kortum & Miller (2009); Brooke (1996); Carroll (1990);
Carroll & Carrithers (1984); Csikszentmihalyi (1990); Davis (1989); Deci & Ryan (2000); Doherty & Thadani
(1982); Eyal (2014); Fitts (1954); Fogg (2009); Gray et al. (2018); Hamari, Koivisto & Sarsa (2014);
Hart & Staveland (1988); Hick (1952); Hyman (1953); Kahneman et al. (1993); Kivetz, Urminsky & Zheng (2006);
Kurosu & Kashimura (1995); Lee & See (2004); Mayer (2009); Nielsen (1993, 1994); Norton, Mochon & Ariely
(2012); Nunes & Drèze (2006); Rodden, Hutchinson & Fu (2010); Roediger & Karpicke (2006); Shneiderman et al.
(2016); Sweller (1988); Sweller & Cooper (1985); Wood, Bruner & Ross (1976); Zeigarnik (1927).

# Plan — Multi-agent Method Advisor and AI code workspace

Brief: the user's "Multi-Agent Method Advisor & AI Code Workspace" prompt (2026-12-20). Approved
2026-12-20. All rules of `CLAUDE.md` and `STATFLOW_NEXT_PHASE_PROMPT_v2.md` still apply. Stage 7 of the
next phase (new statistical nodes) is paused until this work is done.

Versions: app `0.6.0-N`, core `0.6.0aN`, tag `v0.6.0-N`, GitHub pre-release per stage (the download
button stays on the last regular release).

## Audit (2026-12-20)
- **Reused as is:** Method Advisor and knowledge base (ADR 0014), data profile, plan parser, check nodes
  and assumption checks (Stage 6), pitfall rules and unsound-request rules, the Guide's tools, number
  grounding, privacy guard, providers (Ollama, OpenAI-compatible, Claude), hardware detection, change sets.
- **Benchmark baseline** (50 scenarios, `docs/benchmarks/guide_eval_2026-12-19_*`): Advisor only 98 %
  appropriate method and 5/6 warnings; single agent (qwen2.5:3b) 54 % and 0/6, about 131 s per scenario.
- **Ceiling risk:** the existing scenarios are nearly solved by the Advisor, so they cannot show a
  multi-agent gain. Stage 4 adds harder scenarios (ambiguous designs, leakage, small n, multiple testing,
  causal wording, repeated measures), reported separately from the original 50.
- **Hardware risk:** 8 GB RAM, no GPU. Local agents share one loaded model and take turns; a full debate
  can take many minutes. Auto setup shows the estimate and suggests the Fast preset or a cloud model.
- **Gap:** no panel, time-series or causal-design methods. The Econometrician flags such designs and says
  they are not available in StatFlow; it never recommends unverified methods.

## Design (ADR 0028)
- Package `guide/agents/`: roles, message schema, evidence ledger, deterministic agents, model agents,
  moderator, debate runner.
- **Every role has a deterministic part** (so AI-off mode still works) and, when a model is configured,
  a model part that argues with the same tools and evidence:
  Data Analyst (profile), Methodologist (knowledge base), Assumption Checker (check nodes; deterministic
  only), Econometrician (design flags; active only when flagged), Critical Reviewer (pitfall and
  unsound-request rules, plus model objections), Moderator (deterministic consensus; the model may only
  phrase the summary, grounded).
- **Messages** are schema-validated: role, round, claim, method, plan changes, evidence references to the
  ledger, confidence, objections. An invalid message is asked again once with the errors, then dropped and
  recorded. Every number goes through the grounding validator; evidence must exist in the ledger.
- **Evidence ledger:** every fact computed by StatFlow in this run (profile values, Advisor options and
  checks, node results, rule findings), each with a stable reference such as `check:t_test_independent:
  normality`. It is the only source of numbers.
- **Consensus:** a (plan, method) pair is accepted only if the Advisor verifies it and no check is red.
  Among accepted pairs, evidence-backed support decides; a vote count alone never does. The Advisor's
  recommendation wins any tie. Unanswered blocking objections stay on the card as unresolved.
- **Output:** a recommendation card (method, parameters, alternatives labelled verified or not, check
  lights, arguments for and against, unresolved points, warnings) and Apply as a validated change set.

## Stages
1. **Agent framework:** schema, ledger, roles, deterministic agents, model agent with structured replies
   and one retry, Moderator (single round), `POST /api/agents/recommend`, demo script with a real
   transcript. Tests with scripted providers.
2. **Debate protocol:** up to 3 rounds, early stop, plan disagreements evaluated by the Advisor,
   recommendation card in the assistant, debate in history and report appendix (collapsed in the UI).
3. **Configuration:** modes AI off / single agent (default) / multi-agent (opt-in), auto setup from
   hardware and preference, presets Fast / Balanced / Rigorous, a model per agent, time and cost estimate.
4. **Benchmark:** three modes on the 50 scenarios and the new harder set →
   `docs/benchmarks/agents_<date>.md`; multi-agent mode stays only if it beats single-agent mode on
   method accuracy or warnings at acceptable cost.
5. **Code workspace:** OpenCode study and ADR 0029 first (licence, embedding, local models; prefer an
   optional external tool to a fork), then editor, console, variables, plots and AI help; code saved as a
   custom node with parameters and seed.

Each stage: tests, docs with screenshots, pre-release, then stop for "continue".

**Update 2026-12-20:** at the user's request, the OpenCode study (start of Stage 5) was done after Stage 2.
Findings and the proposed integration are in ADR 0029 (optional external tool driven over ACP, isolated,
every write approved). ADR 0029 was accepted the same day (the user asked for the best decision for low-RAM PCs). The code
workspace with the optional OpenCode Agent is therefore the next stage (v0.6.0-3), before configuration
and the benchmark.

## Update 2026-12-21: code workspace released ahead of Stage 3
The code
workspace with the optional OpenCode agent shipped as v0.6.0-3 (ADR 0029, accepted). Stage 3
(configuration) is next and should include the agent settings: OpenCode path, default model, and the
low-RAM suggestion of a hosted model with no retention. Stage 4 (benchmark) follows.

## Update 2026-12-21: Stages 3 and 4 done (v0.6.0-4)

Stage 3 (configuration) is implemented in the working tree. Stage 4 ran the benchmark
(`scripts/agents/benchmark.py`; `docs/benchmarks/agents_2026-12-21_*.md/.csv`): paired single-vs-multi
on 18 scenarios (all 12 harder H scenarios + 6 original), qwen2.5:3b, multi at the fast preset. Multi
beat single on method (67% vs 22%) and warnings (89% vs 0%) at comparable mean time (100.7 s vs 82.5 s),
so the Stage 4 keep rule is met; but multi matched the rules-only debate on every paired scenario, so
multi-agent mode stays opt-in Preview (off by default beyond the single assistant). Next: unpause
next-phase Stage 7.

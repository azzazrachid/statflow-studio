# Multi-agent Method Advisor (Preview)

!!! note "Preview — Stage 2 of 5"
    You can run a debate from the assistant with `/debate <question>`
    ([tutorial](../how-to/multi-agent-debate.md)). The engine API is `POST /api/agents/recommend` (and
    `/recommend/stream`). Setting up a model per agent, presets and a time and cost estimate come in
    Stage 3 ([plan](../plans/multi-agent.md)).

In multi-agent mode, specialised agents discuss which statistical method suits your question. They
argue; StatFlow computes; the Method Advisor has the final word ([ADR 0028](../decisions/0028-multi-agent-method-advisor.md)).

## The agents

| Agent | Looks at | Takes part |
|---|---|---|
| Data Analyst | rows, types, levels, missing values | always |
| Methodologist | the methods StatFlow's knowledge base lists for the plan | always |
| Assumption Checker | the assumption checks computed on the data (no model: it computes, it does not argue) | always |
| Econometrician | repeated units, time, panels, causal claims | only when the data or the question show one of these |
| Critical Reviewer | p-hacking requests, causal wording, small samples, uncorrected multiple tests | always |
| Moderator | everyone's messages; writes the recommendation | always |

Every agent has a **rules part** built from computed facts, so the debate also works with AI off. When a
model is set up, the agents that argue (all but the Assumption Checker and the Moderator) add a message
of their own.

## What keeps the debate honest

- **Evidence ledger.** Before anyone speaks, StatFlow computes the facts: the data profile, the plan, the
  Advisor's methods and their checks, rule findings and design signs. Each fact has a reference such as
  `check:welch_t:normality_groups`. Agents may cite only these references.
- **Checked messages.** A message must be valid JSON in the agreed shape. Its references must exist and
  every number in it must appear in the facts. An invalid message is sent back once with the reasons, then
  dropped and listed. When StatFlow has to read a message charitably (a confidence written as 85 instead of
  0.85, a method named only through the one knowledge-base entry it cites, a position without a method
  kept as information), the change is recorded on the message.
- **Advisor-gated decision.** A method can be recommended only if the Advisor lists it for the plan and
  none of its checks is red. Among those, the agents that support it with evidence count, minus those that
  oppose it with evidence, and the Advisor's own choice wins ties. **A majority alone never decides.** In
  the tests, four agents pushing Pearson's correlation, which has a red check, do not change the
  recommendation (Spearman), and the card shows the disagreement.
- **Rounds.** A debate has at most three rounds. After each round the Moderator decides; the debate
  stops when everyone who took a position agrees and nothing is unresolved, or when a round changes
  nobody's position. In the next round, the agents with a model see the Moderator's open points; a
  role's latest message replaces its earlier ones, so an objection can be answered and withdrawn. When an
  agent proposes a change to the plan with evidence, the Advisor evaluates the changed plan and the
  Assumption Checker reports its checks in the next round.
- **Warnings and unresolved points** stay on the card. Methods outside the knowledge base are listed as
  *not in knowledge base*, never recommended.
- **Apply** is a change set that adds the recommended node; you confirm it. Agents never change nodes.
- **Privacy:** agents receive the facts and the messages, wrapped as data, under your sharing level;
  never data rows.

## What we saw in the first real runs

The [demo transcripts](agents_stage1_demo.md) are real runs on the sample data:

- With AI off, each debate takes well under a second and reaches the Advisor's method with cited evidence.
  The causal question brings in the Econometrician, and the card carries two warnings.
- With the local model qwen2.5:3b on the CPU, one debate took 82 and 100 seconds in the last two runs
  (earlier runs with retries took up to about 5.5 minutes).
  The model's messages passed the checks, but **they mostly repeated each other and the rules
  messages**. In the run shown, the Methodologist, Econometrician and Critical Reviewer wrote the same
  sentence, and the Critical Reviewer did not challenge anything. In earlier runs, before StatFlow
  kept a position without a method as information, 2 and then 4 of the 4 model messages were rejected. A small local model
  adds little here; Stage 4 measures whether larger or cloud models do better.

# Let several agents debate the method (Preview)

!!! note "Preview"
    The multi-agent debate works and is tested, but it is a Preview: how the agents are set up (a model
    per agent, presets, an estimate of time and cost) comes in the next stage. Today every agent uses the
    model chosen in the assistant settings, or no model when AI is off.

You can ask StatFlow to have several specialised agents discuss which statistical method suits your
question. They argue; StatFlow computes every fact they use; the Method Advisor has the final word. You
decide whether to apply the result. See [how it works](../research/multi-agent.md) for the rules that keep
the debate honest.

## 1. Ask with `/debate`

Open the assistant (**Ctrl+L**), type `/` and choose **/debate**, then write your question after it:

```
/debate Does tutoring cause better final grades?
```

![The /debate command in the assistant's command list](../assets/screenshots/debate-command.png)

If you type `/debate` alone, StatFlow uses the question of your current analysis, if there is one, or
explains how to ask.

While the agents work, their messages appear one by one, with the name of the agent that is writing.
With AI off, the rules part of each agent speaks and the debate takes well under a second. With a model,
each agent's turn takes as long as the model needs (see [what to expect](#what-to-expect-from-a-model)).
**Stop** ends the debate between two turns; the card then says it was stopped.

## 2. Read the recommendation card

![The recommendation card: method, checks, warnings and alternatives](../assets/screenshots/debate-card.png)

The card shows:

- **the method** with its traffic light, and whether the agents agree or not;
- **the assumption checks** computed on your data (green, amber, red, grey);
- **warnings** that stay true whatever method you pick. Here: *the question says "cause", but the
  data are observational*;
- **unresolved points**: a serious objection that nobody answered;
- **arguments for and against**, each with the agent that made it;
- **alternatives**. A method an agent named that is not in StatFlow's knowledge base is labelled
  *not in StatFlow's knowledge base* and is never recommended.

A method can only be recommended if the Method Advisor lists it for your question and none of its checks
is red. A majority of agents cannot change that.

## 3. Apply, if you want

Below the card, **Apply** adds the recommended analysis to your workflow as a change you review first,
like any other change from the assistant. It is one step in the history, so **Undo** takes it back.
Nothing changes until you click.

## 4. Look at the whole debate

The debate is collapsed under the card. **Show the debate** lists every message by round: who wrote it,
whether it came from the rules (**Rules**) or from a model (**AI**), its position, its text, and the
evidence it cites. Hover over a piece of evidence to see the computed value behind it. Messages that did
not pass StatFlow's checks are listed as rejected, with the reason.

![The full debate, by round, with cited evidence](../assets/screenshots/debate-transcript.png)

A debate has at most three rounds. It stops earlier when everyone who took a position agrees and nothing
is unresolved, or when a round changes nobody's position. In later rounds, the agents with a model answer
the Moderator's open points, and the Assumption Checker reports the checks for any change to the plan
that an agent proposed (for example, comparing by another group).

## 5. Keep it in the report

Each debate is kept for the report unless you untick **Include in the report appendix** on the card. The
**Report** tab lists the kept debates under **Method decisions**, where you can remove them too.

![Kept debates in the Report tab](../assets/screenshots/debate-report.png)

In the exported report, the appendix reproduces each debate: the question, the recommendation, how the
debate ended, and every message with the evidence it cited. Messages written by a model are marked **AI**,
and the report's *Use of AI assistance* statement mentions the debate.

## What to expect from a model

We ran the causal question with the small local model qwen2.5:3b on a laptop processor (8 cores, 7.7 GB
of memory, no graphics card). The [transcripts](../research/agents_stage2_demo.md) are real runs.

- **Time.** One round with four model agents took 129 to 216 seconds. A debate that went all three rounds
  took 506 seconds (12 model calls).
- **What the model added.** In most runs, the model agents agreed with the rules agents in round 1, often
  in nearly the same sentence, and the debate stopped. In one run, the Critical Reviewer and then the
  Econometrician argued against the t-test because of the causal wording. The recommendation stayed
  Welch's t-test, since its checks pass, and the card showed the disagreement.
- **A problem that run revealed, now handled.** The model agents proposed the t-test and, in the same
  message, raised a blocking objection that only repeated the causal warning. That kept the debate
  open until the round limit. StatFlow now records such an objection as a warning, and says so on the
  message.

With a small local model, expect the debate to mostly confirm what the rules agents found, and to be slow.
Whether larger or cloud models do better is measured in the next stages.

# 0019 — Academy missions are checked on the real workflow

**Context.** §6.2 asks for short missions that teach statistics by doing, with mastery badges, and §6.3
forbids rewards that are earned by clicking, guilt or loss messages, and anything that rewards running
more tests.

**Decision.** Missions live in `knowledge/academy/missions.yaml` (20 missions over seven concepts, en/fr/ar).
Each step has a check that `statflow_core.academy.evaluate()` runs on the user's own workflow after the
engine has run it:

- `node`: a node of the given type(s) whose parameters include the given values (`"*"` = any non-empty
  value), and which ran without error;
- `after`: a node of type *then* that has an upstream node of type *first*, both run;
- `value`: a number in a report's `values` compared with a threshold (e.g. α ≥ .70);
- `event`: an action the app records (exporting code); never a "mark as done" button.

The UI (`POST /api/academy/check` after each run) ticks steps, and a mission completes only when every step
holds at the same time. Progress (completed missions with their dates) is stored in `localStorage` only.
Mastery per concept is the share of its missions completed. A learning-days counter exists, is **off by
default**, counts distinct days and never shows a broken streak. Running extra tests earns nothing: a step
asks for a specific analysis or an order, not a count.

A unit test builds the intended solution for every mission, checks that it runs without errors and
completes every step, and checks that a starter with only the data node completes none.

**Consequences.** Missions can only use nodes and sample data that ship with the app; changes to node
parameters must keep `tests/unit/test_academy.py` green. Missions are read-only teaching content; personal
missions are out of scope for v0.4.

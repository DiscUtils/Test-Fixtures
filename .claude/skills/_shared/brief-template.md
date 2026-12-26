# Writing a unit brief

The orchestrator writes briefs, run-facts, lessons and decisions, and nothing else about a unit's method. The method of a unit is
in the `corpus-unit` skill (`.claude/skills/corpus-unit/SKILL.md`, the common part, and `kinds/<kind>.md`); a brief refers to it.
Anything a unit or the orchestrator would do more than once (gates, merges, commits, packets, status, counts, sampling, sibling
scans, ready checks, `PROGRESS.md` lines) is a script in `tools/corpus/common/`, printing one status or count line (conventions
section 0, "Running the queue").

## The brief

`.corpus-work/<fs>/briefs/<step>-<unit>.md` (git-ignored), normally under 12 lines:

```
kind: elaborate                 (-> corpus-unit/kinds/elaborate.md)
fs: <fs>
step / unit: elaborate / volume-3
goal: one line
inputs: only what the kind file says the brief supplies (area, paths, anchor slice, record IDs, tags)
gates: only if different from the step's gates in run-plan.json
notes: only what is specific to this unit
```

One brief per step is enough where units differ only by what the driver line already carries (records, packet). Do not restate
the method, the common rules, the sources, the shells or the versions.

## A fan-out with no shipped kind

When a step needs many units of a kind the skill does not ship (a one-off check, a format-specific pass), write its method once as
`.corpus-work/<fs>/kinds/<kind>.md`, in the shape of a shipped kind file, and give each unit the short brief above with
`kind: <kind>`. Units read the run's kind file where the skill's table has none. Never paste the method into each brief. When the
run ends, a run kind that would serve another format goes into the skill as `kinds/<kind>.md`; note it in the run's skill issues.

## Run-facts

`.corpus-work/<fs>/run-facts.md`, from [run-facts-template.md](../corpus-unit/run-facts-template.md): the shells and tool paths, the source cache and the sources are written at step 1
(before the fetch; the driver hands out no worker before the file exists), the versions, writers and their roles, vocabulary and
standing decisions at pre-flight, and a fact is updated when it changes. Units read it after the brief.

## Lessons

`.corpus-work/<fs>/lessons/<kind>.md`: after a review round, append a few bullet lines of what the re-reviews found most often for
that kind (a fault, how to check for it). Units of that kind read it. Keep it short; drop a line once it stops recurring.

## Driver-made units

Review batches, re-reviews, settles, reworks, repairs and the other units `driver.py` and `dispatch.py` make themselves have no
hand-written brief. `dispatch.py` takes, in order: the plan's `briefs` entry for the step, `<work>/briefs/<step>-<kind>.md`, the run's
`<work>/kinds/<kind>.md`, then the shipped `.claude/skills/corpus-unit/kinds/<kind>.md`. Write a step brief only to add a run-specific note.
Every unit the driver makes carries rief_was (the brief of the step's root unit, whose kind: names the kind file of the method that wrote
the records) and step in its JSON line, so a review, re-review, settle or rework finds the step's method from them; a rework gets no brief and
reads kinds/fix.md.

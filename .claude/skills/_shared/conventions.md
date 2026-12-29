# Corpus conventions

Shared by all `corpus-*` skills. `<fs>` is the lowercase format name (`ext4`, `btrfs`, `xfs`, `ntfs`, `vhdx`, ...), `<FS>` its
uppercase form in IDs. Every term used here is defined in [glossary.md](glossary.md); the records, their vocabulary, placement and
the general rulings are in [record-format.md](record-format.md).

**What the corpus is.** A reader test plan for disk formats, not an encyclopedia. Phase 1 discovers the scenarios a reader can meet,
with enough structure for Phase 2 to build each one. Phase 2 builds every scenario with the official programs on a running system and
observes what the official reader and checker do; what is right is decided by the order of truth (section 5). So a wrong Phase 1 claim is cheap
(Phase 2 builds it, observes, and corrects it), while a missed scenario is expensive (nothing downstream finds it). Spend Phase 1
effort on recall, not on proving claims.

**The goal of the case set: no image in the wild falls outside it.** Cases are designed so that, once all are covered, we can
reasonably say we will not meet an image with a longer name, a casing, a directory format or any other variation we have never seen.
Completeness is judged against the variation a reader can meet, object by object (`variation.tsv`, corpus-discover step 5), not
against the sources read.
**The goal has a limit.** Classes come from what the sources define or produce: the specification, the reference reader and writers,
and known writers. A variant no source documents and no known writer produces is not hunted for, and nobody searches the wild for
sample images. Such a variant is indistinguishable from corruption and may be treated as corruption: it is an invariant (the reader
rejects or ignores it), not a case.

## 0. Roles, units and the run

Every `corpus-*` skill runs as an orchestrator with workers: a single context that reads kernel source, debugs scripts and then
merges hundreds of records runs out of room exactly when the merge needs it.

**The checklist.** A catalog frozen at the end of Phase 1 is the source of the checklist
(`catalog/<fs>/checklist.tsv`, made by `checklist.py`) and its marks.
- **No review rounds or audit waves in Phase 2.** Review, settle units and audit waves, described below, apply to a format's
  Phase 1 only; a frozen catalog stays as it is. Phase 2 does not update the records.
- **The catalog is a checklist**: one row per form with its case rule, its home fixture and three marks (a fixture contains it; the
  parser reads it; the parser's own output contains it and reads back).
- **Fixtures are dense and placed by rule**: one base fixture made with the format tool's defaults, topic fixtures for an option or
  state the defaults cannot hold, volume-wide fixtures (one per state) and gap fixtures from the coverage report. A case's home is
  the base fixture if the defaults can hold it, else the topic fixture of the option or state it needs (corpus-build, "Where a case
  goes"). The tally says which cases each fixture holds (section 5).
- **No per-case trigger or proof scripts are written** (section 4): a fixture is built freely through the logger, and its log is the
  recipe.
- **Write is in scope, as a minimal test**: the parser writes, then reads back what it wrote; the tally of its output fills the
  write mark. No portable checker and no live oracle for now.

**The orchestrator** is the session that loaded the skill. It runs the pre-flight (corpus-discover step 2c), writes one brief per
unit, runs the queue (below), reads the driver's tables and the exceptions it reports, asks the user the questions only a person
decides as soon as they are raised, and writes the report. It does **not** read source, parse dumps, write or debug scripts, write
triggers or proofs, or build images: reading a worker's summary, a driver table or a script's output is fine; reading the raw
material a worker was given is not. When something needs looking up in the source, it dispatches a worker. It delegates any reading, checking or writing to a unit: the orchestrator writes briefs, run-facts, lessons and decisions only.

**The orchestrator never rules.** Scope comes from section 7 and the frozen rules file. A question they do not answer goes to the
user; the records it touches carry it in `open` until the answer comes. The orchestrator does not settle it by choosing, not even
by taking its own recommended option. An answer the user delegates is marked "(orchestrator, delegated by the user, <date>)" and
counts as the user's; an inference the orchestrator makes without that goes to the user as a question.

**A worker** is a subagent with one bounded unit. It gets a brief and only the inputs that unit needs, writes its result to the files
the brief names, and returns one summary of a few lines: what it wrote, counts, and what it could not do. Then it writes an empty
`DONE` file in its folder and stops; it does not send the summary again. A worker:

- writes only inside its own folder, `.corpus-work/<fs>/<step>/<unit>/`, and never deletes or rewrites a file it did not create.
  Temporary files go in `<unit>/tmp/`, never in `$TEMP`, `/tmp` or another shared place;
- never triggers a prompt or an interactive answer (an administrator prompt, a `sudo` password, a confirmation dialog). The
  standard build host may be set up once by a person so that the unit's account runs the format's reader and checker without one (a
  VM, or membership of Hyper-V Administrators);
- starts no background process that outlives the unit; `driver.py done` kills what is left of the processes the unit recorded;
- appends to `log.md` as it works, in the format of corpus-unit ("Log as you go"); its context may be compacted mid-unit,
  and `coverage.py` reads the log's `READ` lines;
- runs the gates its brief names before `DONE`.

**Working material is not committed.** It lives in `.corpus-work/<fs>/`, which is git-ignored:

```
.corpus-work/<fs>/run-plan.json                   the run plan driver.py reads (below)
.corpus-work/<fs>/PROGRESS.md                     the run's state: decisions, open questions, one line per wave (wave.py)
.corpus-work/<fs>/briefs/<step>-<unit>.md         one brief per unit
.corpus-work/<fs>/<step>/<unit>/out.jsonl         the unit's output, merged into the catalog files by merge.py
.corpus-work/<fs>/<step>/<unit>/log.md            the worker's log, appended as it works
.corpus-work/<fs>/<step>/<unit>/tmp/              the worker's temporary files
.corpus-work/<fs>/<step>/<unit>/DONE              written once the worker has sent its summary
.corpus-work/<fs>/<step>/<unit>/packet/          the unit's packet: packet-<n>.md and context.md (packets.py, by the driver)
.corpus-work/<fs>/<step>/<unit>/given.jsonl       settle and fix units: the records the unit was given (by the driver)
.corpus-work/<fs>/<step>/<unit>/fix-list.txt      settle and fix units: the record IDs it may change (`+ID` for a new record)
.corpus-work/<fs>/<step>/<unit>.review-<i>/       review batch i of the unit's output; its out.jsonl holds the answers
.corpus-work/<fs>/<step>/<unit>.settle/           the settle of that output; <unit>.re-review/ its one re-review (sampled or not)
.corpus-work/<fs>/driver/                         driver.py's queue, locks and event log
```

A brief is a reference to a kind of the `corpus-unit` skill (`.claude/skills/corpus-unit/`), not a copy of its method; how to write one, the run-facts and the lessons are in [brief-template.md](brief-template.md).

### Running the queue

**Anything reusable is a script.** Gates, merges, commits, packets, status, counts, sampling, sibling scans, ready checks and
`PROGRESS.md` lines are done by the scripts in `tools/corpus/common/`, never by hand; a step that an agent or the orchestrator would
repeat becomes a script there. Every script prints as little as the job needs: one status or count line on stdout, details to a file
read only when needed.

`tools/corpus/common/driver.py` holds the queue, so the orchestrator's context holds decisions, not bookkeeping. The orchestrator
writes `run-plan.json`, runs `driver.py init --plan .corpus-work/<fs>/run-plan.json` once and `driver.py add` per unit, then loops:

1. `driver.py next`: the units ready to run, one JSON line each (unit, kind, folder, brief, model, packets). It runs ready gates
   itself and builds each unit's packet (`packet/` in its folder) when its step's plan names one. The orchestrator never runs `next`
   itself: it holds the units it hands out for `CORPUS_RECLAIM_AFTER` (300 s) and blocks dispatch; `dispatch.py` runs it.
2. `python tools/corpus/common/dispatch.py --fs <fs> [--runner work] --step-loop --wave "--step <step> --into <catalog file> --message <text>"`
   runs the loop by script, every wave of the step in one run (`--step-loop`). It starts each unit (`driver.py start`) as a headless `corpus-worker` (`claude -p --agent corpus-worker
   --model <model> --strict-mcp-config`, or `work_claude.py run` on the work account). When the worker exits, it writes
   `<folder>/run.json` (turns, usage, session) and calls `driver.py done` (a re-review adds `--errors-file`, and `--disputes-file`
   when there is one) or `driver.py fail`. It stops on the first failure or open question, runs `wave.py` when the queue is
   empty, and with `--step-loop` goes on with what that wave queued (sampled re-reviews, reworks, settles) until nothing is open.
   It prints one line. The orchestrator acts only when that line says it stopped.
3. By hand, only for a unit that dispatch.py cannot run: dispatch it as an Agent of type `corpus-worker` (judges `corpus-judge`;
   never `general-purpose`, whose tools and instructions add about 30k tokens to every turn), then `driver.py start`, `done` or
   `fail` as above. After a failed gate is fixed in the unit, `driver.py retry-gate <unit>` reruns the gates.
4. When a wave's units are done: `wave.py --fs <fs> --step <step> --into <catalog file> --message <text>` merges them, runs the sibling
   scan, commits, draws the re-review sample and appends one line to `PROGRESS.md`; it prints that line.
5. `driver.py status --short`: one line per step and one per kind of exception; plain `status` gives the tables when a line needs
   explaining.

**The orchestrator reads status lines, not outputs.** Every orchestrator turn re-reads its whole context, so its cost is turns times
context, and in measured runs it was a quarter to a third of the run, most of it spent reading files. It reads the lines above and
the workers' one-line replies. It never opens a unit's `out.jsonl`, `run.out`, `log.md`, `errors.tsv` or review answers,
`dispatch.log`, or a whole lint report:
- When dispatch.py stops on a failure, it has run `triage.py`, which writes `<work>/triage.md`: one short section per failed unit
  (reason, the gate's last output lines, the worker's last log lines) ending in a `next:` command. The orchestrator reads that file
  and acts on it.
- When `triage.md` is not enough to decide, it does not read further itself. It requeues the unit with
  the corpus-unit kind [repair](../corpus-unit/kinds/repair.md) on Sonnet (`driver.py requeue <id> --brief .claude/skills/corpus-unit/kinds/repair.md --model sonnet`).
  A failed gate cannot be requeued (its unit is done). The orchestrator writes a two-line brief `<work>/briefs/repair-<unit>.md`
  (the folder of the output that failed; "follow `.claude/skills/corpus-unit/kinds/repair.md`"), adds a script unit with it
  (`driver.py add --kind script --step repair --area <area> --unit <unit> --brief <that file> --model sonnet`, no `--after`), and
  runs `driver.py retry-gate <gate>` once that unit is done.
- Lint problems: it reads `lint-catalog.py`'s one line. More than a handful go to a Haiku fix unit with the report as its packet.
- It does not debug tools by reading them. A tool that fails twice goes to a Sonnet script unit with the failing command line.

**Wait, don't look.** Run dispatch.py with `--step-loop` in the background and wait for its exit notice: one wake-up per step,
or per exception. Don't poll, tail logs or run `status`
between notices; each such turn costs a full context read. This holds for an orchestrator that is itself an agent: it ends its turn while
dispatch.py runs in the background, and the exit notice resumes it. A brief for one says so and never forbids it; no one waits in the foreground,
where a long command is cut or moved to the background.

**Report rarely.** Whoever started a session or agent is woken by every message and every ended turn, and reads its whole context each time.
So work through to the end of a step, and report only: a step's end, a question that only they can answer and that blocks all other work, a
breach of a rule, a stall you can't clear, or a report that a skill names (a format's first fixture). Say nothing of progress within a step, of waiting, or that something was received. Put
findings and small questions in one file and send them together with the step's report. The wait for
dispatch.py ends the turn, as above; its exit notice wakes only you. A brief says which reports it wants; without that, one per step.

**A loop stops by itself.** A script that starts something again compares the outcome with the last one: two runs in a row that finish
nothing, or stop for the same reason, end it with that reason and a non-zero exit code, so that its owner is woken. No loop retries for ever.

**Keep the context small.** The orchestrator's session holds decisions, not history. At the end of each step (a fixed point, so no session has to
judge its own size), it brings `PROGRESS.md`'s "Resume here" section up to date: the step and wave,
the next command, open decisions, and anything a fresh session needs that is not in the run plan or the driver's state. Then it
ends its turn with the line `context: start a fresh session from PROGRESS.md`. The session that started it (or the user) starts
the next orchestrator session from `PROGRESS.md`, the run plan and `driver.py status --short`. Briefs and the rules file are
files, so a fresh session loses nothing that matters. The repository's `.claude/settings.json` sets `autoCompactWindow` to 250000
tokens as a safety net; compaction loses detail, so the fresh session is the rule and compaction the fallback.

**Unit kinds.** `produce` writes records and goes through its step's review (below); `settle` is queued by the driver when an output's
reviews are back; `fix` changes the records on its list; `xref` is queued by the driver for the owning area of each `ref:`
placeholder and writes `resolved.tsv` (`<placeholder><TAB><ID>`); a placeholder into an area with no record in the catalog yet makes no unit: it is held in
`xref-held.tsv`, and `merge.py` turns it into a `(cross-area <area>: ...)` note; `script` writes or runs a script (fetch, an extractor, an anchor
map, an assembler such as `merge.py`) with no gates and no review. `done` of a settle or fix unit runs `check-fix-scope.py` against
`given.jsonl`.

**`run-plan.json`:** `concurrency`, `trailer` (the line `wave.py` ends its commit messages with, as the session's rules for commits ask), and per step `units` and `hours` (its budget), `gates` (command lines; `{out}`, `{unit}`, `{fs}`,
`{work}` are filled in), `output` (`"none"` for a step whose units write no `out.jsonl`, such as writers, which edits `sources.json`,
or dups, which write decisions elsewhere: the unit goes gate -> end with no review or sample, and its gates name the files they
check, not `{out}`), `review` (`full`, the default, or `sample`), `review_batches`, `packet` (`rules`: the sections
its units need, a number for a `rules.md` section and `rf<n>` for record-format section n; `traces`: true to add the trace sections
their records name; `add --trace-match` gives a unit its area's sections), and `briefs` (`{"<kind>": "<brief>"}` or
`{"<kind>": ["<brief>", "<model>"]}`: the brief and model of the review batches, re-reviews, settles and reworks the driver
creates; `init` and `replan` refuse a malformed entry).

**Driver commands for exceptions.** `requeue <id> [--brief B] [--model M]` queues a failed unit again (its old brief becomes
`brief_was`); `dismiss <id> --by <rerun>` closes a failed unit whose work another unit did; `done <id> --again` reruns the scope check
of a settle or fix unit after its output was repaired; `retry-gate <gate>` reruns a failed gate; `set-brief --step S --kind K
--brief B [--model M]` gives queued driver-made units a brief; `replan` takes a changed run plan (`--concurrency 0` pauses the
hand-out). `triage.md` names the one to use.

**What the driver does not do:** dispatch agents (dispatch.py does), read briefs or outputs, message workers, or decide anything.
A failed gate, a failed unit or a question stops that output, and dispatch.py, until the orchestrator acts.

**Unit sizes.** Small units fit a small model's context, fail cheaply and hold few errors. Cost is context size times turns, so a
unit reads its packet, not whole files (corpus-unit, "Read your packet, not whole files"). Defaults: elaboration 10 to 15 records; a
review batch about 20 records; a settle one area or about 8 change points; a fix unit the records on its list. A unit that runs far
past its siblings is split, not waited on.

**Merges are scripts.** `merge.py` merges finished units into the catalog files under a lock, once per record ID (a rerun skips what
is already in), checks each unit's record count against its log, replaces the `ref:` placeholders the xref units resolved, and ends
with `lint-catalog.py --fix-symmetric`. It refuses while an xref unit of the step is open.

**Models.** The orchestrator's decisions run in Opus sessions and never do unit work. The queue loop above (`next`, dispatch,
`done`, `wave.py`) is dispatch.py, a script, run in the background; no model session runs it. Every unit names its model:
dispatch.py runs a unit without one on Sonnet, and the driver gives the review batches it creates Haiku unless the step's
`briefs` entry names another. Briefs and run plans name a model by its alias (`sonnet`, `opus`, `haiku`); `MODEL_ENV` in dispatch.py
pins the version an alias means, for every worker. No program a run starts opens a window on the user's desktop: scripts pass
`creationflags=NO_WINDOW` (dispatch.py), and a detached PowerShell start uses `Start-Process -WindowStyle Hidden`. Use the smallest model that does the job:

| Work | Model |
|---|---|
| Orchestration decisions: pre-flight, briefs, the rules file, questions to the user, triage, the report | Opus (orchestrator sessions only) |
| The queue loop | dispatch.py (no model) |
| corpus-audit's judges | Opus |
| Writing and checking: enumerating, tracing, elaborating, check units, the variation step, settling, re-reviews, fix units, auditors | Sonnet |
| Writing and debugging scripts: fetchers, extractors, walkers, build and observe scripts | Sonnet |
| Mechanical units: review batches against a packet, coverage skims, map gap filling, text cleanup, lint fixes, script units that only run a shipped tool | Haiku |

Never dispatch an Opus worker; a unit that seems to need one is too large or too vague. The one exception is corpus-audit's judges,
whose rulings on auditors' findings are the quality gate of Phase 1. A worker that ran short of room has its unit split and the rest
rerun. Report units per model in each step's summary.

### The rules file

One frozen, versioned rules file, `catalog/<fs>/rules.md`, is shared by every worker, reviewer and settler of the run, beside the
shared [record-format.md](record-format.md), whose version it names. It holds only what the record format leaves to the format
(record-format section 13). It starts from [rules-template.md](rules-template.md), is filled in at pre-flight from the default scope
(section 7), the known questions (record-format section 12), the pilot's format-specific exceptions and the user's answers, and is
frozen as version 1 before production starts. Every brief names its version and the record-format version.

After the freeze it changes only by a user decision: a new version, which the orchestrator sends to running workers as an addendum; a
script unit migrates the finished records, and a fix unit re-reviews the records the migration changed. A reviewer or settler who
finds a gap writes a question, not a ruling.

### State and budget

`.corpus-work/<fs>/PROGRESS.md` stays short: a "Resume here" section at the top (section 0, "Keep the context small"), steps done,
the user's decisions and open questions, the rules file version, known problems, and the line `wave.py` appends per wave. The steps, budgets and gates are in `run-plan.json`; the queue is in the driver's files. A paused run resumes from all three.

Reaching a step's budget ends the step: the driver hands out nothing new in it, running units finish and merge, and the report says
what is left. A usage budget the user sets (a stop line) works the same way across the run, with a margin for the running units. A
budget comes from the user in the orchestrator's own session.

### Review rounds

Review asks two questions of a step's output: **could a real image fall outside every class listed here** (a yes is a missing
case), **and can each record be built** from what it says. It does not ask whether a pointed-to line says exactly what the record
says; Phase 2 finds that out by building and observing. Every step that writes records or enumeration stubs uses one pipeline: the unit's own completeness check, then the
sampled re-review. A step with `"output": "none"` has the first alone.

**A format's first fixture** has no batch to review: one Environment unit builds it end to end (corpus-build, Workers). The user
reviews its report instead (the scripts, the observe route, the view keys and the registry, the compare result, and the skill and
spec problems it met), and the registry is ratified with it.

**Sampled re-review** (`review: sample`): for records checked against the traces while they are written and for corpus-audit's fix units. The unit's own check replaces the review and the
settle. Produce or fix, then gates, and the output waits for its wave. **The first dispatch of a step queues only a small first wave** (a few units
per area, never the whole step), so that the whole re-review of that wave and the decision on its correction rate come before the rest of the
step is queued; the rest is queued once the rate is below 10% (or after the brief or lessons are fixed), and `dispatch.py --step-loop` runs it. The step's first wave is re-reviewed whole (`wave.py` passes
`driver.py sample --whole`); its correction rate (records corrected over records re-reviewed) decides the rest. Below about 10%, `wave.py` (through `driver.py sample --every 4`) picks one in four of each later wave's units, at
least one per area, and queues a Sonnet re-review of a few records of each, with the trace sections in its packet. At 10% or more,
the brief or the traces are fixed before the next wave, which is re-reviewed whole again (`wave.py --whole`). The re-review writes `errors.tsv`
(`ID<TAB>what is wrong`, empty when none) for `driver.py done --errors-file`: a sample with errors queues a re-review of the whole
unit, and a whole-unit re-review with errors queues the unit's `rework` fix unit with those records. A unit whose sample is clean
ends there. Every fix unit, an audit fix unit included, goes through the driver, can run the scripts its brief names, and is
re-reviewed once.

**What a reviewer does** (copied into each re-review brief; the unit's own check asks the same question of its own records). For each
object in the batch, with its rows of `variation.tsv`: **could a real image fall outside every class listed here?** Go through the
dimensions of record-format section 11, and check each boundary has a class on both sides. Each yes is a missing case: one line,
with the object, the dimension, the class and a pointer or the reasoning. Only classes some source defines or a known writer
produces count (the limit at the top of these conventions).

Do not judge whether a pointed-to line states the claim word for word; that is Phase 2's job. One JSON line per answer: `id` (or
`new`), `answer`, `detail`. Do not start agents; do not read worker logs; run no format program. Reply once with the counts, write
the `DONE` file, and stop. In a whole-unit re-review, also write `disputes.tsv` (`ID<TAB>question`, one line per disagreement still
standing). A sampled re-review (records checked against the traces) asks the unit's own check questions of its records against the
trace sections in the packet, recomputes the unit's worked numbers, and writes `errors.tsv` (`ID<TAB>what is wrong`, empty when
none); the errors go back to the unit, not to the user.

**Disputes.** A disagreement still standing after the re-review is not sent round again. The re-review lists them in a file, one
`ID<TAB>question` per line; the orchestrator passes it to `driver.py done <unit> --disputes-file <file>`, and the driver queues a fix
unit whose only allowed change is an `open` entry of kind `dispute` on those records. `next` hands that unit out with its
`set-open.py` command, which the orchestrator runs (the same script writes `open` entries of kind `user`), then `done`. `confidence`
is left as it is.

**Fix units, never redos.** No area or unit is redone from scratch: a redo brings as many new errors as it removes. Every change
after the first pass is a fix unit with an explicit list of record IDs in `fix-list.txt`; `check-fix-scope.py` compares the records
before and after and fails on any change outside the list.

**What is reported.** Per step: records reviewed, scenarios the review added, records completed, retired, left disputed; and
the per-area matched, only-pass-1 and only-pass-2 counts after the duplicate units' decisions (corpus-discover step 3), which measure
recall (`union.py`'s own counts do not). No rate is a gate.

**Calibration happens between runs:** a few one-off tests (a script removes known scenarios or offsets from a packet and counts what
reviewers catch) improve the skills. A run does not seed errors or wait on a measured rate.

### Reviewing ends

Someone who reads the same material again finds something again: readers differ, and part of every finding is judgement. So an empty report is never the
condition for stopping. This holds for every kind of review in every phase (re-reviews, audit waves, blind and sampled reviews, reviews of images and of
`expect`).

- **The end is set before the start.** Whoever starts a review writes down what it covers, what counts as a serious finding (a plausible reader gets it wrong
  and nothing in the set shows it; a value, layout or expected behaviour that is wrong) and how many rounds it may have. The limits named for a kind of review
  (the wave limit in `rules.md`, the re-review after a high sample rate, the targeted wave after a fix round) are its end and stand as they are. A review
  without one gets one round over everything and one over the parts where serious findings clustered. The checks a review's own steps name belong to it;
  beyond them no review starts another, and more rounds are the user's decision, asked with the numbers below.
- **Each round has a reason to be smaller.** It reads what changed, what the changes touch, and the parts that gave the most. A repeat over everything needs a cause that was
  repaired in between.
- **The numbers decide, not the feeling.** Count serious findings against the material read, and keep faults that the last fixes brought in apart from old ones. When a round over comparable
  material finds clearly no less than the one before, or fixes bring in about as many faults as they remove, more of the same won't help: look for the cause in the
  brief, the rules or the step that makes these faults, repair it, and read the affected part once more. If that pass is no better, stop and tell the user that this part is not
  accepted, with its rate; Known gaps says so too. A kind of fault that returns becomes a check in a script.
- **A disagreement is not an error.** Where the sources decide, the judge's ruling stands. Where they are silent, unclear or contradict each other, the rules file or the user
  decides (Disputes, above). Then the record says what each side rests on, `expect` accepts the other answer where a right reader may give it, and the question is closed. Only new
  evidence opens it again: a source nobody had read, an observation, a real disk. Another reader's opinion is not new evidence.
- **What is left is written down, not chased.** Minor findings and open doubts go into the README's Known gaps, with the rounds' numbers and what was not read.
- **After the end only evidence opens a record, and only that record:** a build or an observation that contradicts it, or a bug in a real reader that no image caught. Such an
  error is always fixed. The fix gets its own check, no round or wave.

## 1. Repository layout and sources

Which branch holds what, and where a change to a shared file goes: "Branches" in [../README.md](../README.md).

```
catalog/<fs>/                 the committed catalog, flat, text only
  README.md                   the entrypoint and living state: format, current as of, state, known gaps, feature registry
  rules.md                    the frozen scope and format-specific rulings, with version history and the record-format version
  sources.json                sources at pinned versions and the authority; `writers` (record-format section 9); `survey`, the
                              version cut-off and the releases the version survey read
  cases.jsonl                 the cases: one on-disk form a reader must handle per line
  invariants.jsonl            the invariants: one rule every valid image obeys per line, with its break (corpus-invariants)
  writer-recipes.jsonl        operations and writer behaviour that are not on-disk forms, kept for Phase 2 (record-format section 2)
  traces/<tool>.md            what each tool's code does per option: guards, defaults, writes, base layouts (corpus-discover 3b)
  ledger.jsonl                format changes over time, one per line, with what each decides
  variation.tsv               per object, dimension and class: the case or invariant IDs (the completeness table)
  map.tsv                     list, key, cases, not_relevant_reason: every extracted list item to record IDs or a reason
  dups-decided.tsv            a, b, decision: duplicate candidates find-dups.py proposed, as decided
  sources-skipped.tsv         files under the source paths set aside by triage, with the reason
  -- added by Phase 2, absent until it starts --
  fixture-plan.*              the fixture plan: the fixtures and the cases each aims at, by ID (ext4: fixture-plan.tsv and .md)
  designs/<slug>.json         a fixture's build as a design: format options and steps
  case-rules.tsv, facts.md    one rule per case over the tally's facts; the fact list, generated from the format's tally part
  checklist.tsv, coverage.md  one row per case and invariant with its marks (checklist.py); the coverage report
  expect.tsv                  answers for the manifests' `expect` that no other source has (fixture.md section 3.1), when there are any
  not-covered.md              cases left out of every fixture, with the reason
  triggers/<CASE-ID>.sh,      data of the fixtures built per case (and packing.json, their packing); no new ones are written
  proofs/<CASE-ID>.sh
.claude/skills/corpus-<fs>/   the format's own skill: SKILL.md with what is particular to the format, and scripts/:
  scripts/plugin.py           what the common tools need to know about the format's git trees (releases, include
                              roots, block-I/O patterns), below; a spec-only format needs none
  scripts/anchors/            the scripts that extract the anchor lists
  scripts/invariants/         the scripts that extract the invariant lists
  scripts/phase2.py           what the Phase 2 engine needs to know about the format (corpus-build section 6)
  scripts/observe.py          only for a format whose origin driver is not in the build VM: writes a fixture's view, dump and
                              observation on the origin's host, in place of the engine's
.claude/skills/corpus-base-setup/, corpus-host-setup/   recreate the build machine, rerunnable, with a smoke test per format (shared; environments.md)
tools/corpus/
  README.md                   setup on a fresh machine, and every tool with what it checks
  requirements.txt            Python packages for every kept script
  common/                     format-independent tools. Queue and assembly: driver.py, merge.py, apply-pass-review.py, union.py, assemble-stubs.py,
                              number-stubs.py, case-to-rule.py,
                              packets.py, variation.py, set-open.py, relink-retired.py. Gates: relink-retired.py {out} --ref
                              the catalog (first: a unit's links to records other units retired), lint-catalog.py, check-citations.py, check-fix-scope.py, results-check.py,
                              find-dups.py. Recall: follow-includes.py, spec-anchors.py, coverage.py, triage-uncovered.py,
                              unmapped-anchors.py. Versions: change-points.py, checkpoints.py. IDs: renumber.py.
                              Fixtures: new-fixture.py, fixture-log.py and .ps1, tally.py, replay.py, regen-fixture.py,
                              unlock-fixture.py, lint-fixture.py, verify-manifest.py, checklist.py, migrate-build-log.py,
                              compare.py, prove.py, expect.py.
                              Nothing format-specific: that is in the format's skill above, except its tally part, tally_<fs>.py
  phase2/                     the Phase 2 engine: prepare.py, build.py, observe.py, vmjob.py, build-design.sh; formats.py is the
                              plug-in contract
images/<fs>/                  the fixtures, flat (_shared/fixture.md); every file starts with the fixture's slug
  (no images)                 the images live in the image store (CORPUS_IMAGE_STORE, default images/<fs> of the main checkout)
  <slug>.manifest.json, .tally.json, .view.jsonl, .dump.txt, .build.json, .readme.md, and .keys.json for an unlocked fixture
schemas/                      the JSON Schema of every JSON sidecar format, <name>-<version>.schema.json (fixture.md section 2)
.corpus-work/<fs>/            git-ignored: run plan, briefs, worker outputs and logs, review rounds, driver files, scratch images
  lists/{on-disk,recipe,invariant}/<list>.tsv   extracted lists, regenerated by the extract scripts each run
  ledger-candidates.jsonl     version-dependent items seen during discovery, input to the version survey
```

`catalog/<fs>/` holds only the files listed. Every `.jsonl` file there is sorted by ID. Questions for the user are not committed:
they are answered first, and the answers land in the records, in `rules.md` or in `README.md`.
**What is committed.** A file is committed when it is the product, or when comparing it over time in git is useful: the records,
the map, the variation table and the decisions a rerun must not ask again. A file used only for work (extracted lists, candidates,
briefs, worker output) is regenerated from scratch each run in `.corpus-work/<fs>/` and never committed: the scripts that make it
are committed instead, and the pinned versions in `sources.json` make it reproducible.

**A catalog is a workable product, not a ledger.** Someone opening `catalog/<fs>/` cold reads `README.md` and can start
the next phase from the records without reading any history. `README.md` always describes the catalog as it is now; history is in
git, never in the README (no "Round 3" or "Amendment" sections).

**`README.md`** is the catalog's one living document, and the only prose file besides `rules.md`. Every skill that changes the
catalog updates the sections it owns before it finishes, and rewrites them rather than appending. Sections, in this order:

1. **Format.** One paragraph: what the format is, the authority (`sources.json`), and that the cases are the forms a reader must
   handle. Phase 1 (corpus-discover).
2. **Current as of.** The source versions the catalog covers, as `sources.json` pins them (name and tag per source, the
   specification revision for a document), and the date of the run. Phase 1 is never finished for good: a format gains releases,
   and a later run against newer tags brings the catalog up to date. This line is what "done" means: the catalog is complete for
   these versions. It is written only when the run's checks pass (corpus-pipeline, "Work out the state"); a paused run leaves the
   previous line and says so under Known gaps. Phase 1 (corpus-discover).
3. **State.** Counts as they are now: cases by status and confidence, invariants by area and by expected reader action, objects and
   classes in `variation.tsv`, anchor keys mapped and not-relevant, ledger rows; the `rules.md` version in force (one line, the
   rulings stay in `rules.md`); from Phase 2 on, fixtures built and cases held in a fixture.
   Each skill rewrites the counts it changes.
4. **Known gaps.** What the catalog does not yet cover for the versions in "Current as of", and for a paused run what is left, in
   enough detail to resume from the repository alone (`.corpus-work/` may be gone): the README never sends the reader to a work
   file; open-question groups and decisions a resumer needs are written here or in `rules.md`. Stated per class, not per record ("21
   superblock cases still one per value", not 21 lines); the detail is in the records' `open` and `notes`. Each skill rewrites what
   it left and removes what it closed.
5. **For the next phase.** Build environments and older writers needed, foreign-creator tools, images to keep before a migrating
   mount, the writer recipes, rules whose behaviour depends on a mount option or setting; the cut-off and the checkpoints from the
   version survey. Phase 1 writes it; Phase 2 removes what it has done.
6. **Features.** The feature registry: one line per case feature prefix (`EXT4-SYMLINK`) and per invariant area (`EXT4-INV-DIR`),
   with the area that owns it and what it covers in a few words. A run that adds a prefix adds its line. No counts and no file list.
7. **See also.** Links to `rules.md`, the record format, the glossary and these conventions.

Sections 1 to 5 together stay under about 150 lines; a section that grows past that is listing records instead of classes.

**The plug-in contract.** `.claude/skills/corpus-<fs>/scripts/plugin.py` is a module of plain names that the common tools load
(`gitrel.load_plugin(<fs>)`); a format with no git trees needs none. A tool's header lists the names it reads. Needed for a format
with git sources:

- `TREES`: a dict of the format's git trees, each `{"re": release-tag regex, "prefix": text written before a tag in a release
  string ("" for exactly one tree, the primary), "cutoff": default cut-off tag}`, optionally `name_rev_refs` and `name_rev_exclude`
  (globs for `git name-rev`) and `cache` (cache folder when it differs from the tree name). `sources.json` `survey.cutoff` overrides
  the cut-off. Needed by `change-points.py` (through `gitrel.py`), the one tool that asks release questions; `checkpoints.py` reads
  its `releases.json` and needs no plug-in. A tree's cache folder (its `TREES` key, or its `cache`) equals the `name` of its
  git source in `sources.json` (`gitrel.cache_name`; normally the last part of the repository URL), since the fetcher writes
  `<name>/<tag>` and `Git.repo` reads the newest checkout under that folder.

Optional; a missing one gives a default or weaker triage, not an error:

- `INCLUDE_ROOTS`: per tree, the directories that project headers are searched in (`follow-includes.py`; default: the tree's top
  level and `include/`).
- `release_of_tag(tree, tag, releases)`: the release a tag stands for, or None (default: an `-rc` tag stands for its release).
- `BLOCK_IO`: regex of block-I/O calls (`coverage.py --presort`, `triage-uncovered.py`).
- `LIBRARY_API`: regex of calls into the format's library; a file using them touches on-disk structures (`triage-uncovered.py`).
- `WRITER_COMMAND`: regex of a writer program run with arguments in a script or test (`triage-uncovered.py`).
- `SAMPLE_FILE`: regex of file names that are on-disk sample images (`triage-uncovered.py`).
- `derived_names(item, group)`: prose spellings of an anchor item, such as a feature's name or a field without its struct
  (`triage-uncovered.py`).
- `STRUCT_COLUMN`: the column of the on-disk lists that names the structure of a field row, `"group"` (default) or `"item"`
  (`lint-catalog.py --done`, the struct membership of `variation.tsv`).
- `CONFIG_PROBLEM(requires)`: why a configuration cannot be built, or None (`pack.py`).

Needed by `checklist.py` (phase 3); a missing one is an error:

- `CORE_WRITERS`: writer-name fragments of the format's own tools; a case built by any other writer is origin `foreign`.
- `VOLUME_KINDS`: `applies_to` fragments of volume-wide structures; a rule on only these is scope `volume`.

`checklist.py` also needs `tools/corpus/common/tally_<fs>.py` for `VOLUME_PREFIXES`, the prefixes of the tally's volume
fact names (a rule whose keys all start with one is scope `volume`).

**Where scripts live.** A format's own scripts and guidance are in skills named by its catalog
(`corpus-<fs>`, more where needed), so another machine can reproduce the project's shape; the setup skills are shared, and so are the tools in
`tools/corpus/common/`; the triggers and proofs that exist are data in `catalog/<fs>/`.

**Which scripts are kept.** The extractors, the common tools (the fetcher among them) and the plug-in are committed: a later run reruns them on a new
release (extract, diff against `map.tsv`, and the difference is the features with no case yet). Helpers tied to one run stay in
`.corpus-work/`. A format-specific copy of a common tool is not kept: the difference goes into the plug-in. A change to a common tool
is its own unit, tested on the formats already in the repository.

**Kept scripts run on another machine.** No machine paths: source trees come from `${CORPUS_SRC:-$HOME/.cache/corpus-src}`, repository
paths are relative to the repository root, and both are arguments. Each script's header says how to run it and what it needs; every
Python package is in `tools/corpus/requirements.txt`. A script fails with a non-zero exit on anything it cannot do. A script that
checks many records batches its git calls; it never starts one process per record.

**Sources.** Every source is a set of text files at a version, kept outside the repository in
`${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<version>/`, filled by the one shared fetcher
`tools/corpus/common/fetch-sources.sh --fs <fs>` from `catalog/<fs>/sources.json`. The script fetches the git sources only (a
catalog with none exits 0 with nothing to fetch), with one lock per checkout. The cache is shared by every catalog: a tree two
catalogs read is one checkout, and a fetch only adds the paths of its catalog to a checkout's sparse set, never removes another's.
Documents and tarballs are downloaded once by a worker into the cache at `<name>/<version>/`. **Standing approval (user):** git
repositories, release tarballs and published specifications from upstream Linux-community projects and standards bodies (kernel.org,
the format's tools projects, util-linux, distribution source archives, ECMA, OSTA and the like), and Ubuntu archive packages
installed into the WSL distro, are fetched without asking; each is still named in `sources.json` or `run-facts.md`. Anything else
(a program for the host itself, a site behind a login, a paid document) is asked first.
Its `kind` is one of:

- `git`: a git tree at a tag (an open-source driver and its tools). `<name>` is the last part of the repository URL (`linux`,
  `e2fsprogs`), `<version>` the tag. Fetched with history, so the era of a form can be found.
- `archive`: a release older than the project's git history, unpacked as plain files by a worker.
- `document`: documents at a published version (specifications, vendor documentation, release notes), downloaded by a worker and
  converted to plain text. A specification's revisions and errata are one source with a `revisions` list.
- `observed`: a closed driver's programs, `{"name": "windows", "kind": "observed", "builds": [], "writers": [...]}`; Phase 2 fills
  `builds` with the OS builds it observes them on.

**The authority.** `sources.json` names one `authority`, the source that decides what the format is when others disagree, with its
class: `reference-implementation` (an open driver's code at its tag), `specification` (a vendor's published specification), or
`reverse-engineered` (no vendor specification: DMG, registry hives, VDI; the best available description, such as a libyal document).
Under a `reverse-engineered` authority a record is `confidence: sourced` only when two independent descriptions state it; otherwise
it is `hypothesis`.

```json
{"authority": {"name": "linux", "class": "reference-implementation"},
 "sources": [
  {"name": "linux", "kind": "git", "repo": "https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git", "tag": "v7.3",
   "commit": "<filled by the fetcher>", "paths": ["fs/ext4/", "fs/jbd2/", "include/linux/jbd2.h"],
   "writers": [{"writer": "ext4 driver", "role": "reference-writer", "paths": ["fs/ext4/"]},
               {"writer": "ext4 driver", "role": "reference-reader", "paths": ["fs/ext4/"]},
               {"writer": "ext3 driver", "role": "reference-writer", "paths": ["fs/ext3/"], "until": "v4.3"}]}]}
```

A path that exists only at older tags (a predecessor driver) carries its range (`until`) and is fetched at a tag where it exists.

**Never the machine the session runs on.** Phase 1 reads published sources only. Nothing on the session's machine is run, queried
or read as evidence (no vendor tool, cmdlet help, registry key or installed SDK header): its versions are unrecorded and running
official programs has side effects. Observing the official programs is Phase 2's job, on an environment with a recorded build
(`environments.md`).

## 2. IDs and format families

- Feature: `<FS>-<FEATURE>`, e.g. `EXT4-EXTENTS`.
- Case: `<FS>-<FEATURE>-<NNN>`, e.g. `EXT4-EXTENTS-003`. Three digits (wider only past 999), consecutive within the feature.
- Invariant: `<FS>-INV-<AREA>-<NNN>`.
- Ledger row: `<FS>-V-<NNN>`.
- Writer recipe: `<FS>-R-<NNN>`.

Enumeration passes write provisional keys (`P1-<n>`, `P2-<n>`); `union.py` allocates the IDs (corpus-discover step 3), and
elaboration allocates none. **IDs are consecutive**: Phase 1 keeps each prefix numbered 001 to N, and a new
record takes the lowest free number. Phase 1 ends with `renumber.py catalog/<fs>`: it deletes the retired records, numbers each
prefix's live records 001 to N in their current order, rewrites every reference in the catalog and removes links to deleted
records; with `--keep-map` its id-map is committed as `catalog/<fs>/renumbered.tsv`, and git history keeps the old records. IDs are
fixed from the start of Phase 2, gaps included: images hold them as names of files, folders, volumes and groups, so a renumbering after the
first image makes a name on disk point at another record. Never renumber a catalog that has images. **Write every ID in full**, never `DIR-007, -014` or `(021)`: a renumbering follows full IDs only,
so `renumber.py` refuses to run while short forms are left.

**Format families.** One catalog per format. A family shares one catalog only when its members are really similar (variants of one
format are one catalog if their structures differ only in a few fields). A format keeps its own extensions (ISO 9660 with Joliet, Rock
Ridge and El Torito) unless an extension is large enough to be a format of its own. There are no shared sub-catalogs: a format's
payload is opaque blocks (section 7). A codec is catalogued with the format that uses it; that is the orchestrator's call, which the
user may overrule.

## 3. The records

The case and invariant records, their vocabulary, build routes, `requires` / `excludes` / `variants`, the expected-result words
with their tests, placement ("Where a form goes"), writers and their roles, and what Phase 2 builds and observes are defined once in
[record-format.md](record-format.md), at the version the catalog's `rules.md` names. They are not repeated here or in `rules.md`.
A brief names the record-format sections its unit needs; a run plan's packet names them as `rf<n>` (section 0).

What stays here is process:

- **Who writes which field.** Phase 1 writes the record. Phase 2 writes no record field: a form's status lives in the checklist
  (record-format section 2), and what a fixture holds is in its tally. `open` entries are written only by `set-open.py`;
  `interacts_with` and `supersedes` / `superseded_by` mirrors only by `lint-catalog.py --fix-symmetric`.
- **The writers list** (`writers` in `sources.json`) is small and written by one worker (corpus-discover step 2b), no script;
  `lint-catalog.py` checks the header and that every writer a build route names is in it.
- **A gap in the record format** is a question for the user, raised on the records it touches as an `open` entry of kind `user`,
  never settled by a worker, reviewer, settler or the orchestrator (section 0).

### Where cases come from: on-disk meaning

Cases come from what a reader parses, not from what a tool can set. The case sources are the structures, fields, flags and enum
values on disk.

- **A field** gets one case per value class that changes how a reader interprets the structure: its layout, its size, which other
  fields are valid, which algorithm applies. Plain-data values (counts, timestamps, UUIDs, labels) are parsed by the same code: one
  representative case, plus the edges (minimum, maximum, unknown or reserved value).
- **An enum** gets one case per value only where the reader branches on the value; otherwise one representative value, and an
  invariant for unknown values.
- **Tool options, configuration keys, environment variables, mount options and ioctls** are build recipes and recall hints. They fill
  a case's `build` ("produced by mke2fs -O metadata_csum") and may point at a meaning not yet listed; they do not get a case each and
  are not counted in anchor coverage. An option that only reaches a meaning another option already reaches adds a recipe to the
  existing case. An option with no on-disk effect (a runtime mount option, checker configuration, an environment variable that only
  changes tool behaviour) is out of scope.

## 4. Script contracts

**No per-case trigger or proof scripts are written.** A fixture is built freely through the logging wrapper, from a list of steps
(a design file `catalog/<fs>/designs/<slug>.json`: the format options and the steps), and the **fixture log is the recipe**:
`replay.py` rebuilds a fixture from it (corpus-build section 2, fixture.md section 5). The steps may run only the content generator,
`fsop.py` (the ioctl operations no tool does: fs-verity, fscrypt, many files or links in one step) and a short allow-list of tools, so a
log can later be translated into a writer's calls. The command list is `formats.STEP_TOOLS` and the format's `phase2.py`; the table below only shows its shape (ext4's):

| Where | Example (ext4) |
|---|---|
| In the build VM, on the mounted volume | `mkdir mv rm rmdir ln truncate setfattr chattr setfacl touch chown chmod mknod mkfifo fallocate sync mount umount` (mount and umount only of the fixture's device at `$MOUNT`), `$CONTENT`, `$FSOP` |
| On the host, on the unmounted image (volume states) | `tune2fs debugfs e2fsck resize2fs e2label` (the format's offline tools), with `$IMG` |

Objects keep the `cases/<CASE-ID>/subject` layout, so a failed read points at one path; each step is tagged with the case IDs it
aims at (`--case`, the entry's `cases_introduced`). No `control` object is needed: the image tally (`tally.py`) says which forms the
image holds. The contracts below describe the triggers and proofs that exist; they are data of the fixtures they built
(corpus-build, "Existing triggers and proofs"), and the observe script runs a fixture's proofs where its build had them.

Triggers and proofs are small shell scripts so that people and agents can run them one at a time.

**Trigger** `catalog/<fs>/triggers/<CASE-ID>.sh`

- Input: `$MNT`, the mount point of a freshly formatted filesystem; `$SEED`, the fixture's slug; `$CONTENT`, the command of the
  content generator (`python3 tools/corpus/common/content.py`, fixture.md section 4). Format-time needs are not the trigger's job;
  they go in `requires`.
- Writes everything under `$MNT/cases/<CASE-ID>/`. The object that carries the case is named `subject`.
- Where it makes sense, also writes `control`: the nearest object that does *not* have the case. The proof is tested against it.
- File content comes from `$CONTENT write <file> --seed "$SEED" --identity /cases/<CASE-ID>/<name> (--size N | --ranges ...)`,
  never from host files; the identity is the file's path in the volume.
- Ends with `sync`. Leaves the filesystem mounted.
- **A case the volume carries** (a superblock or journal state the driver never writes on its own, such as ERROR_FS with no error
  record) writes only the directory `$MNT/cases/<CASE-ID>/` and has a **host step** `catalog/<fs>/triggers/<CASE-ID>.post.sh`.
  The build runs it on the host after the driver has unmounted, with `$IMG` (the image) and `$SEED`, and the format's offline
  tools on `PATH`. It edits the image (a field edit of the record's route, `checksum` as the route says) and prints what it
  changed: the structure, the byte offset, the old and new values. The build logs it as a `run` with the case tag, then a
  note. A line `# after: mount` in the script asks the build to mount the image read-write with the driver once
  more and unmount it, logged with the case tag, for a state the driver itself finishes from the edit (ERROR_FS from a journal
  `s_errno`). Such a case's tally entry is at `volume` (fixture.md section 8).

**Proof** `catalog/<fs>/proofs/<CASE-ID>.sh`

- Input: `$IMG`, the unmounted image, and `$OBJ`, the path of the object inside it (default `/cases/<CASE-ID>/subject`).
- Uses the offline dumper only (`debugfs`, `dumpe2fs`, `btrfs inspect-internal`, `xfs_db`, ...). It does not mount.
- Exit 0: the case is present. Exit 1: absent. Exit 2: the proof could not run.
- Prints the dump lines it relied on, so a reviewer sees why it decided what it did; observe copies them into the case's tally
  entry as `proof.contains`.
- Starts with a comment line `# view-fields: <key> [<key> ...]`: the keys that show the case (`mtime atime`,
  `ext4:extent_depth content`), of the view line or of the tally's facts at the case's object, or of the volume. Observe copies
  them into the case's tally entry as `proof.fields`.

A proof must exit 0 on `subject` and 1 on `control`. A proof that passes on both proves nothing: the observation records both exit
codes, and compare fails a case whose control passes. A case the volume carries has no control object: observe runs its proof on
the copy the checker repaired (when the repair changed it) and records that as the control (`control_from: checked`, fixture.md
section 7), so its proof must tell the repaired state from the case's.

**Image formats** (VHDX and other formats that are not mounted as a file tree). A build step is a writer command (`New-VHD`,
`qemu-img create`) or a field edit on a named base, run through the logger with the image under `$WORK` and no `$MOUNT`. A proof of
an existing fixture is a structure dump of `$IMG` (the format's dumper, or a script over the spec layout) plus the reader's and the
checker's verdicts (record-format section 10); `subject` and `control` are two images, the case's and its base's. The environments
are in [environments.md](environments.md).

## 5. Rules that keep agent work honest

- **Search only in folders you can name.** Never from `/`, `/mnt`, a drive's root or a home folder (`find /`, `grep -r /`), in WSL, in a VM with shared folders or on Windows: the user's
  own drives are mounted there. Put this line in every brief that allows a shell.
- **Recall first.** A scenario a reader can meet is recorded even when no source states it outright: with `confidence: hypothesis`
  and a note saying what it is inferred from.
- **Label honestly.** `confidence` says how the scenario is known. Something remembered rather than read is `hypothesis`, never
  `sourced`. A pointer must exist (`check-citations.py`).
- **Exact where Phase 2 runs it as written.** Field-edit offsets, sizes and checksum handling, option keys and values, and the files
  an image consists of. Everything else may be approximate and says so in prose.
- **Workers stop rather than invent structure.** A worker that cannot find an offset or an option a build needs writes the scenario
  anyway and names what is missing in `notes`; it does not make up an offset.
- **Scripts fail loudly.** Every script exits non-zero on anything it cannot do: a missing source file, a structure it cannot parse, a
  count that disagrees with its self-check. It never prints an empty result in place of an error. The one explicit absence is an
  extractor's "not present at <tag>" row for an input it declares as required only from a later tag.
- **Anchor lists come from scripts.** Never retype a flag list from memory. Every anchor row has a `key` column holding the full
  `item|group|value` (empty parts allowed), and the maps and every check join on it. Only the on-disk lists must have
  every key mapped to a case or set aside with a reason; the recipe lists are recall hints and build-recipe vocabulary.
- **Source coverage is a recall aid, not the measure of completeness** (the variation table is: see the top of this file).
  `coverage.py` (corpus-discover step 8) finds structures and meanings not yet listed; every file is triaged once, with set-aside
  reasons in `sources-skipped.tsv`.
- **Files outside the sources.** When a worker needs a file outside the `paths`, it names it in its summary; the orchestrator adds and
  fetches it. `follow-includes.py` finds most such files before discovery starts.
- **The order of truth.** What a right reader answers is decided before the disk is built, by the first of these that says it:
  1. *written*: what the build's commands ask for: names, bytes, sizes, owners, modes, attributes, link targets, set times, as far as the format can store them.
     Not what the writer chooses itself (the time of a write, an allocation), and not a part that an edit changed afterwards;
  2. *defined*: the source that defines the format, the `authority` of `sources.json`: a specification where there is one that the format's owner published,
     else the reference code. It is about what is stored on the disk, not about how an operating system's interface shows it;
  3. *agreed*: that source is silent, and several programs with no common code agree;
  4. *single*: one program alone. A hint, not a truth: the case stays open until a person has decided it.
  The reference reader then checks the disk. Where it answers otherwise, find out why before the fixture counts as done: the disk is not what was asked for, the
  answer was wrong, or the reader is. In the last case its listing stays as observed and `expect` corrects it (fixture.md section 3.1).
  **One definitive answer for each case.** The only split is a strict answer (the fault is reported) and a lenient one (the reader reads on, with exact values), and a checksum that does not
  match is always one. There is no list of interpretations, and another reader's habit adds no answer. One object can be marked as one that may be missing (`optional`), only by a decision of the user (SI-142). A field that nothing defines leaves the comparison on that disk (fixture.md section 3.1). The answer belongs to the case and holds on every disk that contains it.
- **Write recipes and assertions, never observed values** in views or tallies: their content comes only from oracle tools. What is right where they are wrong goes in
  `catalog/<catalog>/expect.tsv`, with its reason.
- **Schema first.** A change to a sidecar format (manifest, build record, tally, view line, keys file, observation) starts
  with its JSON Schema in `schemas/`; then the writers, the readers and lint, then fixture.md. Derived files are regenerated
  (`regen-fixture.py`); build records are migrated (`migrate-build-log.py`). Every process that writes or edits sidecars validates
  each file it wrote once, as its last step (`fixturelib.validate_written`); a file that does not validate fails the process
  (fixture.md section 2).
- **Coverage is decided by the tally**: a form is contained in a fixture when its case rule (`catalog/<fs>/case-rules.tsv`) holds on
  the fixture's facts (`tally.py`), not by an agent's statement and not by a step's tag. A form the dumps cannot show (rule `-`)
  counts only as `claimed` from the build record. The exit codes of the proofs of fixtures built per case stand for those fixtures.
- **Clean environment per build.** A scratch image from an earlier attempt is not reused.

## 6. Fitting in with the existing dataset

This repository already holds NTFS and ReFS datasets built by `tools/lab` in `dataset/<provider>/`, with their own per-image
`<stem>.manifest.json` schema and a provider inventory `dataset/<provider>/manifest.json` that the DiscUtils test loader reads. Do not
change those.

- Corpus fixtures live in `images/<fs>/` ([fixture.md](fixture.md)), apart from `dataset/`, so nothing collides; a fixture that
  changes after it was published gets a new slug.
- After adding or removing files in a `dataset/` provider folder, regenerate its inventory (`lab-orchestrator manifest --path dataset/<fs>`).
- Whether the two manifest schemas should merge is an open question in DESIGN.md. Until it is settled, keep both.

## 7. Default scope of Phase 1

Naming a format implies this scope. The pilot (corpus-discover step 2c) only adds format-specific exceptions, each a user decision
recorded in `rules.md`.

1. **In:** every on-disk form a reader can meet in an image of the format, whoever wrote it: the reference driver and tools,
   predecessor drivers of the same format, and common (peer) writers; and crash, interrupted-operation and corrupt states.
2. **In:** volumes migrated or converted from an older version of the same format.
3. **Out:** any other format that wraps or carries this one (qcow2, e2image, Android sparse, a container holding a filesystem). Each
   is its own run. A format's payload is opaque blocks: a VHDX holding NTFS, or an ext4 file that is itself a VHDX, is catalogued for
   its own structures only. A container is just a container: no case or invariant depends on what the payload holds (a filesystem,
   an image file, any bytes), and no record names another catalog's IDs. Catalogs never reference each other.
   **Telling formats apart is out:** the caller chose the parser, so no record asks a reader to notice that the bytes are really another
   format, or that another format was written over this one (SI-136).
   **A container's own layers are in:** structures a reader needs to find or assemble the data are the container's own, even where a
   lower layer has its own on-disk format. Data that only steers a writer's policy and never changes what a reader returns is
   out, like item 4.
4. **Out as cases:** writer behaviour a reader cannot observe on disk (allocation policy, ordering, timing) and operations (resize,
   compact, convert). They go to `writer-recipes.jsonl` for Phase 2.
5. **Cases come from on-disk meaning** (section 3); tool, mount and configuration options are build recipes, and options with no
   on-disk effect are out of scope.
6. **Reserved or unused fields:** one record per field group, never per field or per value: a case where the reference reader and
   checker ignore non-zero bytes there, an invariant where either refuses or repairs them (record-format section 8).
7. **Time:** from the first public release of the format the sources cover (git history, release tarballs or dated documents) to the
   pinned latest. That is the default cut-off; a later one (for example where no current reader or tool reads the older versions) is
   a user decision made at pre-flight and recorded in `rules.md`. A cut-off is a real tag (`checkpoints.py` indexes it). For a format
   older than its tags it is the oldest release tag (one the tree's `TREES` `re` matches) in the git history of the reference writer
   or reader; older forms are cases from the specification, not survey checkpoints. Where a tree has no tag that writes the cut-off
   version, its tree cut-off is the first tag that does, and a form only the untagged releases wrote is built from a release
   tarball.
8. **Compression is encoding:** the internal bytes of a codec stream (an LZ4, zstd or deflate stream, a Huffman table) are out of scope;
   the format's own framing around it (block headers, sizes, flags, which blocks are stored raw) is in scope. One small sample per
   algorithm, data and metadata, is a case; a lead about stream internals is held, not stubbed.
9. **Authority and `expected`:** the order of truth (section 5) decides. The Linux driver and the format's Linux tools are the reference reader and checker, also for
   formats that began elsewhere: they show whether the disk is what it should be, and `expected` records what they do. Where the source that defines the format says
   otherwise, that is the right answer, `notes` name the difference, and the manifest corrects the listing. Such a form is a case built by a field edit where
   no Linux writer makes it. A pre-flight track per other system names its differences.
10. **Reader failures are results:** a valid form the reader under test does not support (encryption, a newer feature) is a case like
   any other; its failing is the finding, not a reason to drop the case.
11. **Anything else** is a question for the user, asked at once; the records it touches note the question until it is answered. In an
   unattended run (corpus-pipeline, "Unattended runs") the orchestrator instead takes the more inclusive option, records it in
   `PROGRESS.md` under "Open decisions" with the alternative, and goes on.

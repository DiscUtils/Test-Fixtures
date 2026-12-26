---
name: corpus-audit
description: Adversarial audit of a disk format conformance catalog, the last step of Phase 1 - waves of independent auditors, each seeded with a different starting point, attack the catalog from the sources (source code, or the specification for formats like VHDX) and report only what is wrong or missing; a script checks their quotes, judges rule on what is left, confirmed findings become fix units, and waves run up to a wave limit set at pre-flight. Also the sampled audit of one round of changes (an error rate with an interval). Use this whenever a catalog is about to get its "Current as of" line, after any round that changed many records, or when someone asks how we know the catalog is correct, wants it verified, reviewed, red-teamed, attacked or spot-checked, or asks for an error rate.
---

# Audit: attack the catalog, wave by wave, up to a limit

Nobody can read a catalog of a thousand records and say it is right. This step gives the assurance a person can check instead: how
many independent attacks were made on it, from where, what they found, and how the finds fell away wave after wave. The catalog is
assumed correct; auditors look only for what is wrong or missing. Read [../_shared/conventions.md](../_shared/conventions.md) for
roles and layout, [../_shared/record-format.md](../_shared/record-format.md) for the record, its vocabulary and placement, and
[../_shared/glossary.md](../_shared/glossary.md) for the other words.

The audit belongs to Phase 1 and ends with the catalog frozen: Phase 2 (corpus-build) reads the frozen catalog as a checklist and
runs no audit waves or review rounds.

It has an end that is set before it starts, and a finding about judgement is ruled on once (conventions section 0, "Reviewing ends"). It runs in three modes:

| Mode | When | Answers |
|---|---|---|
| **Attack waves** | Last step of Phase 1, before the README's "Current as of" line; again after a rerun against new tags | What is wrong or missing, and how much is likely still missing |
| **Blind gap review** | Once the catalog has its images, or when its coverage is in doubt | What nobody thought of |
| **Sampled audit** | After any round that changed more than about 50 records (a fix round, a merge, a cleanup) | The round's error rate, per kind of change, with a 95% interval |

## Where the truth comes from

Auditors check the catalog against the sources in `catalog/<fs>/sources.json`, never against the catalog's own notes:

- **A format with a reference implementation in source** (ext4: the kernel and e2fsprogs at the pinned tags): the code decides. The
  format's documentation is a source too, but where it and the code disagree, the code wins.
- **A format defined by a specification** (VHDX: [MS-VHDX]): the specification decides. Where it says nothing, the catalog may have
  filled the gap from another implementation; that is not an error. Auditors report it as `silent` only when the catalog claims the
  specification says something it does not. What the reference reader really does where the specification is silent is Phase 2's to
  observe.
- **A format with no vendor specification** (`reverse-engineered`: DMG, registry hives, VDI): the best available descriptions
  decide, and a record is `sourced` only where two independent descriptions state it (conventions section 1). A finding is that a
  `sourced` record has one description, or that two descriptions disagree and the record hides it.
- **Authority and reference reader disagree** (a vendor specification against the Linux driver): the catalog follows the one that
  `rules.md` names (record-format section 12, question 9); auditors report a record that follows the other.

## Roles and models

| Role | Model | Does |
|---|---|---|
| Orchestrator | Opus for decisions (seeding, stopping, the README lines); the queue loop is dispatch.py (conventions section 0, "Models") | Seeds waves, dispatches, runs the scripts, queues fixes, writes the README lines |
| Auditor | Sonnet | Attacks its slice or records; writes `findings.jsonl` and `examined.tsv` |
| Judge | Opus | Rules on each group of findings from the cited evidence alone |
| Second judge | Opus | Rules blind on a sample of groups another judge ruled on |
| Fixer | Sonnet | A fix unit (conventions section 0) for the records of confirmed findings |

Judges are the one Opus worker in the corpus (an exception to conventions section 0): their ruling is the quality gate, and ruling is
judgement. No judge rules on findings it wrote. The orchestrator does not read source or rule on findings itself. It reads only the
scripts' lines (`audit-check.py`, `audit-check.py --stats`, `driver.py status --short`, `wave.py`) and the workers' one-line
replies, and `triage.md` when dispatch.py stops, never findings, verdicts or fix outputs. It starts each wave in a fresh session
from `.corpus-work/<fs>/PROGRESS.md` (conventions section 0, "Keep the context small"), and runs the judges as headless units
through dispatch.py (`driver.py add --kind script --agent corpus-judge --model opus ...`: step `audit-judge`, one unit per judge, `wave-<n>-judge-<j>`, `wave-<n>-judge-second`, `wave-<n>-judge-third-<j>`), not as in-session agents whose replies
land in its own context.

## Starting points

Auditors that start from the same place find the same things. Every auditor of a wave gets a different starting point, chosen by
`audit-seed.py` from a seed recorded in `wave.json`:

- **Material.** Source auditors get slices of the sources (every file `coverage.py` lists, cut at headings or blank lines), the least
  attacked first, so waves spread over all sources before any slice is attacked twice. Record auditors (about 30%) get records drawn
  at random and try to prove each wrong. Source auditors are good at missing forms in slices nobody has read, and poor at wrong records: once
  every slice has been attacked, make at least half of a wave record auditors (`--record-share 0.5`).
  Before the first wave, compare the files the catalog cites and the format's own documents (a standard, a format description) with
  what is sliced: a file on the skip list or an uncited document is never attacked (`--first-match` puts one first). A slice that
  neither reads, writes, checks nor defines the format on disk goes on the skip list with a reason.
- **Lens.** The angle of attack: a fuzzer author, a forensic examiner, an independent implementer, the checker's maintainer, someone
  porting to big-endian, a historian of versions, an image-builder, a boundary-hunter, and others (the list is in the script).
- **Reading order.** Top down, bottom up, from the middle, definitions first, error paths first, least important first.
- **Name.** A random name. No noise passage.
- **Twins, first wave only.** About 20% of the first wave's source auditors get exactly another auditor's slices with a different
  lens, order and name (`--twins 0.2`; later waves `--twins 0`). How often twins find the same problem is a first estimate of what
  the auditors miss.

## Run what can be run first

Where the writers and the reference reader are open and scriptable, build each case's routes and read the bytes back, mount the images,
and apply each invariant's break, before the last waves (the SquashFS and UDF branches have a `buildcheck` harness as an example; SI-110). A run settles what
a writer's options make and what the reader does, which reading gets wrong again and again; where the two differ, the run wins. Then
tell the auditors not to argue about builds, and to look for what a run cannot show: missing forms, case or invariant, a rule too wide
or too narrow.

## A wave

1. **Seed.** `python tools/corpus/common/audit-seed.py --fs <fs> --wave <n> --auditors <k> [--twins 0.2]`. It also writes
   one pretty-printed file per live record to `.corpus-work/<fs>/audit/view/`: auditors and judges read records there, because the
   catalog's lines are longer than the Read tool shows and subagents may have no shell. It also writes `audit/index.tsv` (one line per
   live record: ID, scenario, build summary, pointers), which source auditors Grep instead of the views, and gives each record
   auditor a packet of its records (`<auditor>/packet/`). Start with 10 to 15 auditors; later waves
   may be larger once the false-claim rate and the cost per auditor are known.
2. **Attack.** Run the auditors with `dispatch.py`, or dispatch one Agent of type `corpus-worker` per auditor, with the model in
   `wave.json` and the prompt "Invoke the corpus-unit skill, then read and follow `<brief>`. Your folder
   is `<folder>`." Run them in parallel. Each ends with an empty `DONE` file and a summary of two lines; do not read their findings yourself.
   The `DONE` goes in the unit folder, where the driver looks for it; the findings, `chunks.tsv` and `examined.tsv` in the auditor's
   folder under `wave-<n>/`. `python tools/corpus/common/audit-chunks.py --fs <fs> --wave <n> --unit-step audit/wave-<n>` compares every
   `chunks.tsv` with its auditor's slices and names the auditors to resume. An auditor that finishes a slice of 1,500 lines in a few minutes, or whose `chunks.tsv` has fewer lines than
   its material needs, has skimmed it: resume it for a second pass that keeps its findings and goes through all of the material again.
3. **Check by script.** `python tools/corpus/common/audit-check.py --fs <fs> --wave <n>`: drops every finding whose quote is not at
   the cited lines, is shorter than 8 characters or has no word, whose `catalog_says` is not in the record, that names a retired
   record, or that is malformed; groups the rest (several auditors reporting the same problem become one group); balances the judge
   batches; draws the second judge's sample; and compares each auditor's `examined.tsv` with its material. An item not examined in
   full goes back into the pool. Resume an auditor with several such items before judging, or let the next wave take them.
   Then one Opus unit reads the `noticed.tsv` files of the whole wave against the records and the source, and writes the lines that are a
   finding after all to a `findings.jsonl` in an auditor folder of its own; run the check again with it. It is not a judge of this wave.
4. **Judge.** One judge per `judge/batch-<j>.jsonl`, with [judge-brief.md](judge-brief.md) (fill `{fs}`, `{batch}` and
   `{verdicts}` = `judge/verdicts-<j>.jsonl`; the brief names that path under `audit/wave-<n>/`, which `audit-check.py` and `audit-fixes.py` read, while the judge's `DONE` goes in its unit folder). Then one second judge, blind to the first rulings, on `judge/second-batch.jsonl`
   (`{verdicts}` = `judge/second-verdicts.jsonl`). On every group where the two differ in verdict or severity (the stats name them), or agree
   but give `fix` texts that contradict each other, a third judge rules again, and its ruling replaces the first's in that batch's
   verdicts file. Copy each verdicts file to `verdicts-<j>.first.jsonl` before replacing: the stats then report the second judge's
   agreement with the first rulings, which measures the judges, not the replacement. `check` keeps groups on one record family, and `missing` groups on one source file, in one batch, so one
   mechanism gets one ruling.
5. **Count.** `audit-check.py --fs <fs> --wave <n> --stats` prints the wave's numbers and appends them to
   `.corpus-work/<fs>/audit/waves.tsv`.
6. **Sort the missing forms, then fix.** The corpus tests a reader; it is not an encyclopedia. A confirmed missing form gets a record
   only when a real writer makes it or a sensible reader could handle it wrongly, and forms that test the same reader mistake share one
   record. The rest go in `audit/wave-<n>/left-out.tsv` (`<group><TAB><reason>`), which `audit-fixes.py` skips, and in the catalog's
   `left-out.md`, with the reason. A missing finding whose fix changes an existing record goes in `targets.tsv` there
   (`<group><TAB><record>[<TAB><scope>]`), and becomes a ruling on it. A ruling on an existing record that also asks for a new record
   needs a stub of its own too: a fix unit changes only the records it is given, so its `scope` names the new ID. Then `python tools/corpus/common/audit-fixes.py --fs <fs> --wave <n>` makes them: confirmed `wrong` findings become fix
   units of steps `audit-fix-cases`, `audit-fix-invariants` and `audit-fix-writer-recipes` (each in `run-plan.json` with the gates of its kind; the script refuses to queue anything while one lacks its `gates` list, and skips units the queue has, so it can be rerun) with the records in `fix-list.txt`, the same records as `given.jsonl` and the rulings in `rulings.jsonl`; confirmed `missing` findings become new
   records through the step that owns them (corpus-discover elaboration, corpus-invariants, corpus-version-survey). Both go through
   the driver, the gates and the re-review of conventions section 0, and can run the scripts their brief names. `spec-silent` findings go to the README's For the next phase.
   Brief each fix unit with [fix-brief.md](fix-brief.md): it applies the ruling in full, then searches the catalog for siblings
   with the same fault (same writer, option, mechanism or base) and fixes or lists them. The sampled re-review checks that each
   ruling is applied in full; a unit whose sample shows a ruling applied only in part is re-reviewed whole and goes back as
   `rework`, not as a dispute. `wave.py` merges the fixes, commits, and runs `sibling-scan.py catalog/<fs> --since <commit before
   the fixes>`: it lists records that still carry text a fix removed from another. Hand the hits to one fix unit to check against the same rulings
   (fix, or say in one line why the text is right there).
7. **Learn.** Count the confirmed findings by error type (the stats print them) and read them as faults of the Phase 1 step that
   should have caught them (table below). A type that recurs across waves, or one that is more than a third of a wave's major
   findings, is a process fault: say which step misses it and why, change that step's skill, and record the decision in
   `docs/decisions.md`. The audit is a check on the process; the records it fixes are its by-product.
8. **Next wave, or stop at the wave limit** (below).

**Targeted wave.** After a fix round or a new Phase 1 step on some areas, attack those areas at once to see whether the change left a
class of error the next round must include: `audit-seed.py ... --records-match <regex on IDs> --sources-match <regex on
tree:path>`. Source auditors get only matching slices and record auditors only matching records; the traces in
`catalog/<fs>/traces/` are part of what they attack. One targeted wave follows each fix round; it does not count toward the wave limit.

| Error type | Step that should have caught it |
|---|---|
| `missing-form` | corpus-discover: anchor extraction (step 2) when the source construct is in no list; enumeration (step 3) when it is |
| `wrong-layout` | corpus-discover elaboration (step 4: the in-unit check against the base layout) and the sampled re-review |
| `wrong-behaviour` | corpus-discover step 3b (the reader trace) or step 4 (`expected` not derived from it); corpus-invariants for checks, repairs and breaks |
| `unbuildable` | corpus-discover step 3b: the tool's trace (a guard, default or parameter rule missed), or step 4 (a trace not applied, a layout not worked out); Phase 2 shows it when a fixture's build cannot hold the case |
| `wrong-version` | corpus-version-survey |
| `wrong-placement` | the rules file and corpus-discover pre-flight (step 2c) |
| `wrong-pointer` | the in-unit check and the re-reviews; `check-citations.py` checks only that the line exists |

**Stop at the wave limit:** the number of whole-catalog waves in `rules.md` section 0, set at pre-flight
(default three), each followed by its fix round and one targeted wave. Then write "accepted at the wave limit" with the last wave's
yield and hand over to Phase 2; what is left there shows when a fixture is built. A major finding is one that changes a test: a wrong
offset, size, value, version, placement, writer, option or expected behaviour, a build that cannot produce the form, or a missing
form. Minor findings are fixed the same way.

## Blind gap review

Auditors of a wave see the catalog and look for its mistakes; they share its view of what matters. The blind review asks the other question, what
nobody thought of, after the catalog has its images or whenever someone doubts its coverage:

The steps run with `tools/corpus/common/blind-review.py` (its help says how), not `dispatch.py`: that one starts workers inside the repository with the corpus-unit
skill, so a lister would not be blind.

1. **List.** Sonnet workers list what a reader must handle ([blind-list-brief.md](blind-list-brief.md)), each from one slice of the sources of about 1,500 to
   2,500 lines, reader and layout code first, then checkers, then writers. They never see the catalog; give each its own lens. Slices that no audit read come first.
   Besides them, three Opus workers list from the format's documents and their own knowledge of real disks, without slices: one as the author of
   an independent reader, one as someone who recovers data from old and foreign disks, one who attacks readers.
2. **Match.** Other Sonnet workers compare each list with the catalog ([blind-match-brief.md](blind-match-brief.md)); a script drops needs whose quote
   isn't at its line and checks that every need has a verdict. `partly` and `absent` go on, grouped by structure and mechanism by one Opus worker ([blind-group-brief.md](blind-group-brief.md)), so that ten lists naming one gap make one group.
   A second matcher checks 5% of the `held` lines: when more than one in ten is wrong, that matcher's lines are done again.
3. **Judge.** Opus rules on the groups ([blind-judge-brief.md](blind-judge-brief.md)).
4. **Close.** `gap` and `widen` become records through the steps that own them, and images through corpus-build; a form goes on an existing unpublished disk
   where that disturbs nothing, on a new one otherwise. IDs are appended, never renumbered.
5. **Stop.** One round over everything. A second round only for the files where major gaps cluster (two or more in one slice), with other lenses; then stop, and write
   in the README: slices and lines read, needs, groups, gaps (major, minor) per round, how many workers named each gap, and what was not read. Gaps that only one
   of several workers on the same material named say how much is likely left.

## Sampled audit

1. `python tools/corpus/common/audit-sample.py --fs <fs> --base <rev before the round> --head HEAD --seed <n>` draws the sample.
2. One Opus judge with [sample-brief.md](sample-brief.md) (fill `{fs}`, `{sample}` and `{verdicts}`) rules on every sampled change. It may split the sample into batches for
   Sonnet or Opus subagents (not Haiku) and spot-checks their verdicts.
3. `audit-sample.py --fs <fs> --rates --sample <file> --verdicts <file>` gives the weighted error rate, all and major, with intervals.
4. Every sampled error is fixed as a fix unit. When a kind of change shows a sampled error rate above about 10%, every change of that
   kind in the round is reviewed through the normal review, not just the sampled ones. That happens once: when the rate is
   still above that afterwards, the way these changes are made is at fault, and that is what gets fixed.

## Report

In the README (conventions section 1), under State: the waves run, auditors per wave, confirmed findings per wave (major and minor),
the last wave's yield, the first wave's twin estimate, and the latest sampled error rate. The
"Current as of" line is written when the wave limit is reached and the other done checks pass (corpus-discover, "Done means"),
with "accepted at the wave limit". The last line of `audit-seed.py` says how many of all slices were attacked (`slices.tsv` lists only the
attacked ones). A wave's yield speaks for the slices it attacked, not for the others: the report gives both numbers, and Known gaps
lists the slices never attacked. One pass misses most mistakes that are left in a slice, so the report never calls a low yield proof of a
clean catalog.

The wave folders under `.corpus-work/<fs>/audit/` are working material and are not committed; `waves.tsv` is the record of the run and
its lines go into the README.

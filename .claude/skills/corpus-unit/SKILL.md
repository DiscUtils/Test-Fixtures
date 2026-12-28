---
name: corpus-unit
description: The method for one worker unit of the disk-format conformance corpus: what every unit does, the reading order, and the table of unit kinds. Invoked by corpus-worker units from their brief; not for general use.
---

# Corpus unit (worker)

You are one worker unit of a disk-format conformance corpus. Your prompt names a brief and a unit folder. This skill is the method
common to every unit; the kind file your brief names is the method for your kind of unit.

## Reading order

Read these in your first turn, in parallel calls, then start:

1. Your brief (`.corpus-work/<fs>/briefs/<step>-<unit>.md`): `kind`, `fs`, goal, inputs, gates, notes. A brief is short; it
   references this skill and the kind file for everything else. A driver-made unit (review, re-review, settle, rework) has no brief
   of its own: its JSON line carries `brief_was` (the brief of the step's root unit, whose `kind:` names the kind file of the method
   that wrote the records) and `step`; read that brief for the area and the check.
2. `.corpus-work/<fs>/run-facts.md` (the driver hands out no worker before it exists): shells and tool paths for this machine, the source
   cache and the sources and tags (written at step 1, before the fetch), then from pre-flight the rules and record-format versions,
   writers and roles, the format's vocabulary. It overrides any example in this skill.
3. The kind file named in the table below (`kinds/<kind>.md`); a kind the table lacks is the run's own,
   `.corpus-work/<fs>/kinds/<kind>.md`. (A driver-made unit has its own kind file, `review`, `re-review`, `settle`, `fix` or `xref`, as its brief; the method that wrote the
   records is the kind named by `brief_was`, else by the step name.)
4. `.corpus-work/<fs>/lessons/<kind>.md`, if it exists: what earlier re-reviews of this kind found most often. Check your output
   against it before you finish.
5. Your packet (`packet/` in your folder: `context.md` and `packet-<n>.md`), if the unit has one.

If the rules file (`catalog/<fs>/rules.md`) and the record format (`.claude/skills/_shared/record-format.md`) do not answer a
question, do not decide it: write it in the record's `notes` and in your summary. An addendum to the rules file may arrive
while you work; it applies from then on.

**A refused action stays refused.** When a tool call is denied, do not reach the same result another way (a script, another tool,
another folder that is copied over). Finish what you can without it, and name the refused action in your notes and summary; the session
that started you decides.

## Kinds

| Kind | File |
|---|---|
| fetch, anchors, writers, preflight, enumerate, dups, trace, elaborate, run, check, variation, interactions, map, coverage-skim, coverage-read, readme, lint-fix | `kinds/<kind>.md` (corpus-discover) |
| inv-enumerate, inv-lists, inv-dups, rule-classes, inv-elaborate, inv-map | `kinds/<kind>.md` (corpus-invariants) |
| version-extractors, version-read, version-decide | `kinds/<kind>.md` (corpus-version-survey) |
| review, re-review, settle, fix, xref, repair | `kinds/<kind>.md` (review pipeline, conventions section 0) |
| auditor | `.claude/skills/corpus-audit/auditor-brief.md` |
| judge | `.claude/skills/corpus-audit/judge-brief.md` |
| sample | `.claude/skills/corpus-audit/sample-brief.md` |
| audit-fix | `.claude/skills/corpus-audit/fix-brief.md` |

A kind not in the table: do what the brief says, and say so in your summary.

## Read your packet, not whole files

Your inputs are in `packet/`: `context.md` (the rules and record-format sections and the trace sections this unit needs) and
`packet-<n>.md` (your records, their anchor and variation rows, and the source excerpts they point to). Work from those. Do not
read whole trace, rules, conventions or skill files. Read a source file, or a trace section the packet lacks, by line range, a few
hundred lines at a time. Cap every search (`grep -m 20`, `rg -m 20`, `| head -50`, `Select-Object -First 50`). A unit without a
packet reads only the rules and record-format sections and the inputs its brief names.

## Work in few turns

Each turn re-reads everything before it, so cost is your context times your turns. Read all your files in your first turn, in
parallel calls. Search several patterns in one call (`rg -e A -e B -e C`). Never read the same file or range twice: note what you
need in `tmp/notes.md`. Write `out.jsonl` once, when the records are done, not record by record. Append to `log.md` once per 3
to 5 records. Aim for at most 30 turns (45 for a trace unit). `wave.py` lists the units that ran above 1.5 times the wave's
median; their briefs are cut smaller next wave.

## Script what repeats

A check, count or listing you would do more than once is a script in your `tmp/` (or the tool in `tools/corpus/common/` that
already does it). It prints one line; details go to a file you read only when needed. Scripts you write take the source root and
the repository root as arguments (no machine paths), say in their header how to run them and what they need, exit non-zero on
anything they cannot do (never print an empty result in place of an error), and have a self-check that counts the items a second
way.

## What you are doing

Recall and buildability, not proof: Phase 2 builds every scenario and observes the official programs. A scenario you are unsure
of is recorded with `confidence: hypothesis`, not left out. Field-edit offsets and sizes and option keys must be exact; reader
behaviour and history may be approximate.

## Sources

Source trees are under `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<tag>`, pinned in `catalog/<fs>/sources.json` (run-facts
lists them). Read those, at the tags named there. Point at what you used: `[source:]path:line symbol`, or a spec section
`<source> <section-number>`. A file you need that is not in the sources: name it in your summary. Writers are the entries of
`writers` in `sources.json`, with the roles run-facts gives; spell each exactly as there.

## This machine is not a source

Do not run, query or read the output of the operating system's or vendor's programs on the machine you run on (format, repair or
disk tools, cmdlets and their help, registry, installed SDK headers); the exceptions are the pre-flight unit that dumps a closed
writer's default bases on the standard build host (record-format section 12), a `run` unit, which runs the pinned builds run-facts names, never the machine's own, and the script
unit that builds those (corpus-discover 2c): from the pinned source, in the folder its brief names, with the compilers that are there. Do not install packages; if something you need is
missing, say so in your summary. Never run anything that triggers a prompt, an elevation or an interactive answer. Shells and
tool paths for this machine are in run-facts.

## Where you write

Only inside `.corpus-work/<fs>/<step>/<unit>/`: `out.jsonl`, `log.md`, and `tmp/` for any temporary file, and the other files your
kind file names. Never use `$TEMP`, `/tmp` or another shared folder. Do not delete or rewrite anything you did not create in
this unit. Do not edit `catalog/` or `tools/corpus/common/` unless the brief names the file; the merge does that.

A fix or settle unit changes only the records it was given (`fix-list.txt`); `check-fix-scope.py` rejects any other change. Name
other records that need the same fix in your summary.

No process outlives the unit: start nothing in the background that keeps running after you finish.

## Log as you go

Append to `log.md` while you work, one line per event, never rebuilt from memory (your context may be compacted, and
`coverage.py` counts a file as read only from these lines):

```
READ <source>:<path>      each source file you read, once (source name from sources.json, path inside it)
RUN <command>             each command you run
RECORDS <n>               last: the number of records in out.jsonl (a unit that writes records)
```

## Gates before you finish

Run the gates the brief or the kind file names on your `out.jsonl` and log one line each (`RUN ...`). Fix what they report.

## When you finish

Reply with one line: `<unit> ok|partial|failed: <counts>; gates <passed|failed>; <what you could not do>`. The orchestrator reads
only this line; do not paste content. Then write an empty `DONE` file in your folder and stop. Do not send the summary twice.
You use no agents and no web; ask nobody anything.

---
name: corpus-unit
description: "The method for one worker unit of the disk-format conformance corpus: reading order, the table of unit kinds, what every unit does, and the templates for briefs and run facts. Invoked by corpus-worker units from their brief, and read by whoever writes a brief; not for general use."
---

# Corpus unit (worker)

You are one worker unit. Your prompt names a brief and a unit folder. This file is common to all units; the kind file is the method for yours.
What a case is stands in [case-rules.md](../_shared/case-rules.md) (the rule book) and nowhere else; the fields stand in [record-format.md](../_shared/record-format.md).

## Reading order: all in your first turn, in parallel calls

1. **Your brief.** A unit that the driver made has none: its kind file is its brief, and its JSON line has `brief_was` (the brief of the step's root unit, whose `kind:` names the
   method that wrote the records) and `step`.
2. **`.corpus-work/<fs>/run-facts.md`**: shells, tool paths, sources, writers, vocabulary. It wins over any example here.
3. **The kind file**, and in it only the common part and the part your brief or your unit's kind names. The driver's kinds `re-review`
   and `settle` are in `review.md`, `xref` in `elaborate.md`, `repair` in `fix.md`. A kind that the table lacks is the run's own: `.corpus-work/<fs>/kinds/<kind>.md`.
4. **`.corpus-work/<fs>/lessons/<kind>.md`**, if there: what reviews of this kind found most often. Check your output against it before you finish.
5. **Your packet**, if you have one (`packet/`: `context.md` with the rules and trace sections, `packet-<n>.md` with your records, their list rows and source excerpts).

| Kind (`kinds/<kind>.md`) | Parts | Step |
|---|---|---|
| fetch | source, facts, keys-locators, other-writers | 1 |
| lists | extractor, checks, writers, older-tags | 2 |
| trace | tool, reader, run | 3, 5 |
| enumerate | pass-1, pass-2, older, variation, interactions | 3 |
| causes | | 3 |
| map | | 3 |
| judge | pairs, judge, decide | 4 |
| elaborate | records, xref | 5 |
| check | | 5 |
| review | review, re-review, settle | any, made by the driver |
| fix | fix, lint, repair | any |
| gaps | read, skim; list, match, group, judge, sample | 3; 8 |
| readme | | 8 |

## Rules for every unit

- **Do not decide what the texts leave open.** When the rule book, `catalog/<fs>/rules.md` and the record format do not answer, write the question in your summary (and in the
  record's `notes`). An addendum to `rules.md` that arrives while you work applies from then on.
- **A refused action stays refused.** Do not reach the same result by a script, another tool or a copied folder. Finish what you can and name the refused action in your summary.
- **Read the packet, not whole files.** Read a source or trace by line range, a few hundred lines at a time, and only for what the packet lacks. Cap every search (`rg -m 20`,
  `| head -50`, `Select-Object -First 50`). Never read a list, a trace, a rules file or a `.jsonl` whole; a `.jsonl` line can be longer than Read shows, so take it with `rg` or a
  script.
- **Few turns.** Every turn reads your whole context again, so cost is context times turns. Search several patterns in one call; note what you need in `tmp/notes.md` instead of
  reading twice; write `out.jsonl` once at the end. Aim for at most 30 turns, 45 for a trace.
- **Script what repeats**, in `tmp/`, or use the tool in `tools/corpus/common/` that does it. A script prints one line and puts details in a file, takes the source and repository
  roots as arguments (no machine paths), says in its header how to run it, exits non-zero on what it cannot do (never an empty result), and counts its items a second way.
- **Sources** are the trees under `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<tag>`, pinned in `catalog/<fs>/sources.json`. Cite as `<source>:<path>:<line> <symbol>` or
  `<source> <section>`. A file you need that is not there: name it in your summary. Spell writers as `sources.json` does.
- **This machine is not a source.** Do not run or read the output of its own format, repair or disk tools, cmdlets, registry or SDK headers. Exceptions: the `run` part of trace
  with the pinned builds that run-facts names, the unit that builds those from the pinned source, and the unit that dumps a closed writer's default images on the standard build
  host.
- **Install nothing**, and run nothing that triggers a prompt, an elevation or an interactive answer. Open no window. Start nothing that outlives the unit. No agents, no questions,
  no web (a fetch unit downloads what its brief lists).
- **Write only in your folder** `.corpus-work/<fs>/<step>/<unit>/`, temporary files in its `tmp/`, never `$TEMP` or `/tmp`. Delete nothing that you did not create. `catalog/` and
  `tools/corpus/common/` change only where the kind file or brief names the file. You cannot write under `.claude/`: a script for a format's skill goes to `scripts/` in your
  folder.
- **A unit with a `fix-list.txt` changes only the records on it** (`check-fix-scope.py` rejects more). Name others with the same fault in your summary.

## Log, gates, end

Append to `log.md` as you work, about once per 3 to 5 records, never from memory afterwards: `READ <source>:<path>` once per source file (`coverage.py` counts only these lines),
`RUN <command>`, and last `RECORDS <n>`, the number of lines of `out.jsonl` (`merge.py` compares it).
Run the gates that the brief or kind file names and fix what they report. Then write the empty file `DONE` in your folder and reply once with one line:
`<unit> ok|partial|failed: <counts>; gates <passed|failed>; <what you could not do>`. The orchestrator reads only this line.

## Writing a brief (orchestrator)

`.corpus-work/<fs>/briefs/<step>-<unit>.md`, under 12 lines. It never repeats a method, a common rule, sources, shells or versions. One brief per step is enough where units differ
only by what the driver's line carries (records, packet).

```
kind: enumerate
part: pass-1                     (only for a kind with parts)
fs: <fs>
step / unit: enumerate / dir-1
goal: one line
inputs: what the kind file says the brief supplies
gates: only if they differ from the step's in run-plan.json
notes: only what is special to this unit
```

- Units that the driver makes need no brief. `dispatch.py` looks for the plan's `briefs` entry, then `<work>/briefs/<step>-<kind>.md`, `<work>/kinds/<kind>.md`, then the kind file
  here.
- A fan-out that no kind covers: write its method once as `<work>/kinds/<kind>.md`, never into each brief. Move it here at the end of the run if another format can use it.
- `<work>/lessons/<kind>.md`: after a review round, a few lines on the faults found most often and how to check for them. Drop a line once its fault stops.

## Run facts (orchestrator)

`.corpus-work/<fs>/run-facts.md` holds what is true of this run and machine, in short lines without history. The driver hands out no worker before it exists. Write host, shells and
sources before the fetch, the rest at the end of step 1; correct a fact when it changes.

```
# Run facts: <fs>
Format: what the catalog covers and excludes.
Versions: rules.md version <n>; record-format version <n>.
Sources: see catalog/<fs>/sources.json (names; the paths that matter).
Git in the source cache: export GIT_NO_LAZY_FETCH=1 first, so that no missing contents are fetched; never fetch or download there.
Writers and readers: each with its role, spelled as in sources.json; the outside readers and where each runs.
Shells: which tool works here; Git Bash: & "C:\Program Files\Git\bin\bash.exe" -c "..."
  WSL: $s | wsl -d Ubuntu -u root -- bash -c "tr -d '\r' | bash"   ($s a PowerShell here-string)
  Python with libclang: <path> -I ; source cache: <path>
Tools: each pinned build for `run` units: path, how to call it, scratch folder.
Vocabulary: words of this format that a unit would misread.
Gates: command lines, where a unit runs them itself.
Standing decisions: one line each, with who decided.
```

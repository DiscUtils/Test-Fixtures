---
name: corpus-discover
description: Phase 1 of the disk format conformance corpus - discover the scenarios a reader of a filesystem or disk format can meet, and write them as a catalog of numbered cases with enough structure for Phase 2 to build each one. Use this when asked to find, list or enumerate the features, on-disk structures, scenarios or test cases of a format (ext4, Btrfs, XFS, NTFS, VHDX, ...), to start a catalog for a new format, to extend a catalog with missed scenarios, or to rerun discovery against a newer driver version. Also use it when asked "what should we test for <format>?".
---

# Discover: find every scenario a reader can meet

Produce `catalog/<fs>/cases.jsonl`: every form the format can take on disk that a reader might meet and have to handle, each as a
numbered case that says how to build it. Do not look at any parser's code to decide what is worth listing; a case exists because the
format has it. The goal, its limit, and why recall beats proof are at the top of
[../_shared/conventions.md](../_shared/conventions.md); completeness is measured by `catalog/<fs>/variation.tsv` (step 5).

Read the conventions first: roles, running the queue and review (section 0), layout (section 1), where cases come from
(section 3), the default scope (section 7). The record, its vocabulary and placement are in
[../_shared/record-format.md](../_shared/record-format.md).

## Workers

You are the orchestrator. You choose the sources, write briefs, run the queue, read the driver's tables and exceptions, and report.
You do not read the source yourself, and you make no rulings: a question the rules file does not answer goes to the user. You
read status lines only (`driver.py next`, `driver.py status --short`, the line `wave.py` prints and the workers' one-line replies),
and `triage.md` when dispatch.py stops, never unit outputs or logs. You run dispatch.py in the background and wait for it, and you
start a fresh session from `.corpus-work/<fs>/PROGRESS.md` at each step's end (conventions
section 0, "Running the queue").

| Step | Unit (kind) | Writes (worker output under `.corpus-work/<fs>/`) | Model |
|---|---|---|---|
| 1. Sources | (orchestrator) | `catalog/<fs>/sources.json` | - |
| 1. Fetch | one script unit per source: `tools/corpus/common/fetch-sources.sh --fs <fs> --source <name>`; the driver's source also `follow-includes.py` | the cache, headers to add | Sonnet |
| 2. Anchors | one script unit per anchor list | extractor in its unit folder (`<unit>/scripts/`; the orchestrator installs it in `.claude/skills/corpus-<fs>/scripts/anchors/`: headless workers cannot write under `.claude/`), its TSV, a self-check | Sonnet |
| 2b. Writers | one produce unit | `writers` in `catalog/<fs>/sources.json` | Sonnet |
| 2c. Pre-flight | (orchestrator), then the pilot: two areas through steps 3-5 | `catalog/<fs>/rules.md`, `run-plan.json` | - / Sonnet |
| 3. Enumerate | one produce unit per area (two, sliced differently, in the pilot areas) | `enumerate-<pass>/<area>/out.jsonl` (stubs, provisional keys) | Sonnet |
| 3. Union | script unit: `union.py`, then `find-dups.py --all-areas --decisions`; one produce unit per area decides the pairs and merges the stubs | IDs, `catalog/<fs>/dups-decided.tsv`, `dups/<unit>/merged.jsonl` (the area's merged stubs: the input of `assemble-stubs.py`) | Haiku / Sonnet |
| 3a. Reader test | one unit per area that has rule stubs (kind `rule-classes`), before `assemble-stubs.py --seed` | `rule-classes/<area>/classes.tsv` | Sonnet |
| 3b. Trace | one trace unit per tool area and per reader area | `catalog/<fs>/traces/<tool>.md` | Sonnet |
| 4. Elaborate | one produce unit per 10-15 stubs, written and checked against the traces | `elaborate/<unit>/out.jsonl` | Sonnet |
| 4a. Run | one script unit per writer | `runs/<writer>/results.tsv` | Sonnet |
| 4b. Check (rerun path) | one check unit per 10-15 records written before their traces existed | `trace-check/<unit>/out.jsonl` | Sonnet |
| 5. Variation | one produce unit per object; script unit `variation.py` | `variation/<object>/rows.tsv`, then `catalog/<fs>/variation.tsv` | Sonnet / Haiku |
| 6. Interactions | one produce unit per shared resource | `interactions/<resource>/out.jsonl` | Sonnet |
| 7. Map | script unit `unmapped-anchors.py`; one produce unit per list with unmapped keys | `map/<list>/out.tsv` | Haiku |
| 8. Coverage | script units `coverage.py`, `triage-uncovered.py`; a skim per directory; one reading unit per flagged group | `coverage/...` | Haiku / Sonnet |
| Review | every step that writes records or enumeration stubs, except where its `"output"` is `"none"` (variation): the unit's completeness check, then the re-review, whole in the first wave and sampled after (conventions section 0, "Review rounds") | `<step>/<unit>.re-review/`, `<step>/<unit>.review-<i>/` | Sonnet |
| Waves | `wave.py` per wave of a step: merge, sibling scan, commit, sample, one status line; `set-open.py` for disputes and user questions | the catalog files, `PROGRESS.md` | script |

Every unit is a worker that follows [../corpus-unit/SKILL.md](../corpus-unit/SKILL.md) (packets, few turns, citations, where it
writes, log lines, gates, the reply line) and the method of its kind file in `../corpus-unit/kinds/`. A brief is a reference:
`kind: <kind>` plus what that kind file says the brief supplies, nothing the kind file already says; a unit the driver makes
(review, re-review, settle, fix) needs no hand brief. Units read a packet the driver builds from `run-plan.json` (`packet`: the
rules sections; `traces`), not whole files; give each unit of steps 4 and 4b its area's `--trace-match`.

## 1. Authority, sources and writers (orchestrator), then fetch (script unit)

**Name the authority** and its class (conventions section 1). **Name the writers and readers with their roles** (record-format
section 9): reference writers including predecessor drivers of the same format, common writers whose forms a reader will
meet, foreign creators, and the reference reader. Write `catalog/<fs>/sources.json` with each source at an exact version, each
writer's role and its source paths, and the authority. On a rerun, keep the old content as `previous`.

**Work off now.** The newest non-rc mainline tag of the driver, the newest release of the tools, the documentation at the driver's
tag. Older versions come in through past forms (step 4) and `corpus-version-survey`. Fetch with history (`--filter=blob:none`).

**Paths.** Each kind applies where the format has it. A run names, per source, the paths a reader's behaviour depends on: the
driver's own directory, its journal or log code, the headers that define its on-disk structures and ioctls (including `uapi`),
shared code it calls (encryption, verity, name folding, xattrs, quota, code pages), the format documentation and release notes, the
format specification, and the tools' structure header and format, tune, check and debug programs. `sources.json` holds the
concrete list and `rules.md` the scope decisions about it (what is in or out). Each writer brings its paths: a predecessor
driver's code (`until: <tag>`) is fetched at a tag where it exists, and only its files that write on-disk structures need
coverage. Where one catalog covers several variants of a format, how a variant is told apart is a `rules.md` ruling, and the
record carries it as a setting in `requires` and `variants` or as a `prose` variant (record-format section 6).

**A closed driver** (a driver only one vendor's OS ships) has only documents: specifications and vendor documentation at recorded revisions.
Nothing on the session's machine is a source. What the documents do not say about the reader is `unobserved`; Phase 2 observes it.

**The plug-in.** `.claude/skills/corpus-<fs>/scripts/plugin.py` tells the common tools about the format's git trees (release tags, include roots,
block-I/O patterns). Only `change-points.py` needs it (`TREES`); `follow-includes.py`, `coverage.py` and `triage-uncovered.py` use
defaults for what it leaves out, and `checklist.py` needs `CORE_WRITERS` and `VOLUME_KINDS` (conventions section 1). A tree's cache
folder equals its git source's `name`. A spec-only format needs no plug-in.

**Fetch** (brief: kind `fetch`; it supplies the source, the downloads the user approved and the versions still to pin). One unit per source, so that a slow
server holds up only its own: a unit of a later step waits (`driver.py add --after`) for the sources it reads, not for all. The worker runs
`tools/corpus/common/fetch-sources.sh --fs <fs> --source <name>`, the one fetcher of every catalog: it reads `catalog/<fs>/sources.json`, fetches
git sources into `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<repo>/<tag>`, writes the resolved commit back, fails if a path is missing,
and fetches an older tag on request (`--tag v3.16`). A document source (a specification) is downloaded once, with the user's
approval, into `<name>/<version>/`. The cache is shared by every catalog: a fetch only adds this catalog's paths to a checkout's
sparse set. The unit of the driver's source also runs `follow-includes.py` and writes the plug-in; the headers it lists are added before that source's anchors.

## 2. Extract the anchor lists by script (one script unit per list)

Research alone cannot tell you what it missed. Anchor lists can. A headless worker cannot write under `.claude/`: it writes its extractor (and the plug-in, in step 1) into its unit folder as `scripts/<name>.py`, runnable from the skill folder, and the orchestrator copies it into `.claude/skills/corpus-<fs>/scripts/` and commits it. Every row has a `key` column with the full `item|group|value` (empty
parts allowed: `mkfs.ext4|-O|bigalloc`, `feature-flags|incompat|EXTENTS`) and a pointer; the maps and every check join on the key.

- **`.corpus-work/<fs>/lists/on-disk/*.tsv` are the case sources**: fields of every on-disk struct; feature flag bits with their class;
  inode or file-record flags and file types; enum values; the format's extension points (xattr namespaces, attribute and stream
  types). Every key maps to a case or a reason (step 7).
- **`.corpus-work/<fs>/lists/recipe/*.tsv` are hints**: format-time and tune options, debugging-tool commands, mount options, ioctls,
  configuration keys, environment variables. They give `build` and `requires` their vocabulary and may point at a meaning no on-disk
  list shows yet. They are not mapped. The keys records may spell are committed as `catalog/<fs>/keys.tsv` at pre-flight
  (record-format section 6); the lint checks every key against it.
- **For a specification**, `spec-anchors.py` writes the layout-table rows (field, offset, size) to `lists/on-disk/spec-layout.tsv`,
  the struct-field list and the source of field-edit offsets, and the MUST, SHOULD and MAY sentences to
  `.corpus-work/<fs>/lists/invariant/spec-rules.tsv` for corpus-invariants.

Brief: kind `anchors`, supplying the list, its destination, its groups, sources and oldest tag. The kind file holds what every
extractor must do (real parser, non-zero exit on a missing input, a self-check, `--at-tag`, `REQUIRED_FROM`, exact offsets).

## 2b. Write the writers (one worker)

One worker (brief: kind `writers`, supplying the candidates and the format's open questions about them) writes `writers` in
`catalog/<fs>/sources.json` (record-format section 9): an entry per writer the sources name, with its role, coarse era and a
pointer, plus option entries where a form needs an older writer. Peer writers a reader meets (another OS's driver, an independent
formatter) are `common-writer` entries, each traced like any writer. Records spell writers as the list does; `lint-catalog.py`
checks it. The unit edits `sources.json` and writes no `out.jsonl`, so its step in the run plan has `"output": "none"` (gate, then done; no review) and its `gates` name that file, not
`{out}`: `lint-catalog.py catalog/<fs>/sources.json --kind sources --catalog catalog/<fs>` and `check-citations.py
catalog/<fs>/sources.json --sources catalog/<fs>/sources.json` (each pointer one `<source>:<path>:<line>` or a path with a symbol,
never a list of files).

## 2c. Pre-flight: scope, pilot, frozen rules (orchestrator)

0. **A rerun of a format starts from the last run.** When `catalog/<fs>/` exists from an earlier attempt, pre-flight
   copies its frozen `rules.md` (and its rulings), the record-format version it names, `keys.tsv`, `locators.tsv`, and `writers`
   and `sources.json`. Items 1 to 3 then only check them against the new sources, and item 4 pilots one area, not two. Records,
   stubs and traces are written fresh: the earlier catalog is a reference for the pilot's recall count, never copied.
1. **Scope.** The default scope is conventions section 7: naming the format implies it. Write `catalog/<fs>/rules.md` from
   [../_shared/rules-template.md](../_shared/rules-template.md), naming the current record-format version. Decide the format
   family (conventions section 2).
2. **Known questions.** Go through the checklist of record-format section 12 (the checker and its verdict mapping, the log and
   what a replay counts as, the writers, peer writers and debugging tools, the reference kinds and edit values, the key spelling,
   the standard build host, the objects and granularity, the compressed structures, authority against reader). Fill in each answer the sources give into the `rules.md` section the
   checklist names; the others join the scope questions of item 5. Copy `keys.tsv` and `locators.tsv` from the folder of the `keys-locators` unit into
   `catalog/<fs>/`, name the pinned environment
   in `sources.json` `environment`, set the audit wave limit in `rules.md` section 0, and for a closed writer queue the script unit
   that dumps its default bases (record-format section 12, item 6).
   **Tools.** Install the format's open writers and checker at their pinned releases in WSL now, not in Phase 2: the format's part of `corpus-host-setup` when it has
   one, else a script unit that builds them in a folder of the user's own, without root (a build dependency that is missing is a question to the user, not an install). Write the paths into run-facts. A `run` unit then gives the exit code of the
   checker's repair command on a fresh, sound volume, before the verdict mapping goes into `rules.md`.
3. **Run plan.** Write `.corpus-work/<fs>/run-plan.json` (conventions section 0, "Running the queue"): the commit `trailer`, the steps, the areas, a
   budget per step, the gates and review batches; steps 4 and 4b with `"review": "sample"` (the first dispatch of each step queues a small first wave, a few units per area, which is re-reviewed whole before the rest is queued) and `"packet": {"rules": ["rf2",
   "rf4", "rf5", "rf6", "rf7", "rf8", "2", "3", "4", "5", "7"], "traces": true}` for case units and `["rf3", "rf4", "rf5", "rf7",
   "rf8", "2", "3", "4", "5", "7"]` for invariant units (record-format sections as `rf<n>`, then the format's own `rules.md`
   sections). The lint gate of every step that writes case records runs with `--fix-symmetric` (`lint-catalog.py {out} --kind
   cases --fix-symmetric ...`): a one-way `interacts_with` link inside a unit's output is mirrored by the gate, not by hand. The gates of steps 4 and corpus-invariants 3 include `results-check.py {out}`; the gate of the enumeration steps is
   `apply-pass-review.py --check {out}`, so that a stub without a `mistake` fails while its worker can still mend it. A changed run plan counts after `driver.py replan`. Steps
   whose units write no `out.jsonl` take `"output": "none"` from the start: anchors, writers, preflight, dups, rule-classes, run, trace, variation,
   interactions, map and coverage (their gates name the files those units do write).
4. **Pilot.** Run two areas through steps 3 to 5, traces included: one structural area and a second area of a different kind (a log,
   state, encoding or compression area), for example directories, and a journal or log. Never a tool-options area. Collect every scope
   question the format raises (a wrapper format, a peer writer, a reserved field group, a migration path) and the rules the template
   lacks, and every known question of record-format section 12 the pilot answers differently. A
   link into an area not enumerated yet makes no xref unit: the driver lists it in `xref-held.tsv` (`status` counts them). Hand those lines to that area's
   enumerate brief as leads.
5. **Ask every scope question and open known question at once.** Write each answer into `rules.md`, marked (user, date). A
   question about the record itself, not the format, is a record-format question: it goes to the user the same way, and its
   answer becomes a new record-format version, not a `rules.md` ruling.
6. **Freeze `rules.md` as version 1**, then queue the other areas. A script unit migrates the pilot's records to version 1.

## 3. Enumerate stubs (twice in the pilot) and union them

Finding scenarios and filling records are separate steps, so that recall can be measured. Briefs: kind `enumerate` (supplies the
area, pass, paths, anchor slice, output folder) and kind `dups` (the features it decides, the union folder).

**A stub** is a provisional key, its `feature` (from the area's feature list in `rules.md`; `union.py` builds the final ID from it), its `area`, its `kind` (`case`, `invariant` or `recipe`; `assemble-stubs.py` and `number-stubs.py` refuse a stub without `area`), the one-line scenario, its anchor keys (`anchors`), one pointer, and the `mistake` it catches: what a plausible reader does wrong, by the defining source or by agreement of unrelated programs (kind `enumerate`), and visibly returns. Nothing else. A form without a nameable mistake is no stub, and `number-stubs.py` and `assemble-stubs.py` refuse a case or a rule without one. Pass 1 writes keys
`P1-<n>`, pass 2 `P2-<n>`.

**Two passes in the pilot, one after it.** The pilot areas run both passes. If the pass-2-only stubs after the duplicate units' decisions are under 10% of
the union in every pilot area, the other areas get one pass, sliced by on-disk anchor list: `union.py` still allocates their IDs (its `--pass2` is an empty
file), and the area's duplicate unit still decides the text matches inside it and writes its `dups/<unit>/merged.jsonl`. Otherwise
every area runs both.

**Two passes, sliced differently.** Pass 1 takes each area by on-disk anchor list (its structs, fields, flags, enums); pass 2 by
source file (the files the area's code and documents live in). Neither sees the other's output. Both spell `anchors` as keys of
the anchor lists: pass 2 finds its forms in the files, then looks each form's keys up in the lists (a lookup, not a source to
enumerate from); a form with no key gets none. `union.py` matches the passes by
anchor key and scenario similarity, joins the few pairs worded alike, and allocates the IDs `<FS>-<FEATURE>-<NNN>`
(`<FS>-INV-<FEATURE>-<NNN>` for a stub of kind invariant). Independently worded stubs rarely reach its text ratio: recall is counted by the duplicate units. `find-dups.py --all-areas --decisions catalog/<fs>/dups-decided.tsv` proposes the text matches it
left (inside an area too); one unit per area (or per group of its features) decides them into that file, then pairs each
only-pass-2 stub with the only-pass-1 stubs by meaning, merges the pairs (the survivor, the pass-1 stub where the pair spans both
passes, keeps its ID and both stubs' anchors and pointers; the other's ID stays unused until `renumber.py`), and counts matched,
only-pass-1 and only-pass-2 after its decisions, and writes the area's merged stubs to `dups/<unit>/merged.jsonl`: those counts are
the recall measure to report per area. A pair across two areas is decided
by the unit of the first stub's area.
**The reader test comes before the catalog.** A `rule-classes` unit per area judges the rule stubs of the merged files (corpus-invariants, "Which rules stay"), and a second
one looks again at those it prunes. The same holds for the rule stubs of steps 5 to 8, one unit for all of a step's.
`assemble-stubs.py --fs <fs> --name <batch> <dups/<unit> folders> --classes <classes.tsv files, the second look last> --seed` leaves out the pruned rules (they go to `pruned.tsv`), puts the merged stubs into `catalog/<fs>/cases.jsonl` and
`invariants.jsonl` by kind, with the fields lint accepts there, so the links elaboration writes resolve (merge.py replaces each stub
with its record), keeps the recipe stubs for `writer-recipes.jsonl`, and cuts the stubs of each area into the elaboration chunks
(`elab-<chunk>.jsonl`, `chunks-<batch>.tsv`) that `driver.py add --records` takes. The invariant stubs it seeds, and those it keeps
in `stubs/<batch>-invariant.jsonl`, are elaborated by corpus-invariants step 3.
**Review of the passes.** The re-review of an enumeration output writes `missing.jsonl`, `drop.tsv` and `kind.tsv` (kind `re-review`) and an
empty `errors.tsv`, so no rework unit is queued. `apply-pass-review.py <pass folders>` applies them and writes each pass's `reviewed.jsonl`, the input of
`union.py`. A broken or refused form found while enumerating is a stub of `kind: invariant` (the rule, in one line), kept in
the pass's output: `union.py` numbers it `<FS>-INV-...`, `assemble-stubs.py --seed` puts it into `invariants.jsonl`, and
corpus-invariants step 3 elaborates it. A lead too thin for a stub goes in `invariant-leads.md` in the unit's folder, which
corpus-invariants step 2 reads.
**Number cases, not features, and not options.** "Extents" is a feature. Its cases are its distinct on-disk forms: in the inode,
tree depth 1, depth 2 or more, an unwritten extent, an extent past block 2^32. Ask of each feature: in how many ways can this look on
disk, and where are the thresholds at which the reader's interpretation changes? Each such form and each side of each threshold is a
stub. Value classes follow conventions section 3, "Where cases come from: on-disk meaning"; a tool or mount option is never a
stub of its own.

**A case names an on-disk form.** An operation (resize, compact, convert) or invisible writer behaviour goes to
`writer-recipes.jsonl`; the forms it leaves on disk are stubs.

**Areas.** Areas (data layout, directories, names, links, attributes, timestamps, journal or log, allocation, quotas, encryption,
compression, snapshots, ...) are independent units. Each brief gives the area's paths, its anchor slice and its output folder.
Together the briefs cover all of `sources.json`.

**References between areas.** A worker that meets a topic another area owns does not write a stub for it. Where a record points at a
case in another area (`interacts_with`, `requires`), it writes `ref:<area>/<short description>`, never a guessed ID. The driver
turns each placeholder into an xref unit for the owning area, which resolves it to an ID or adds the stub; `merge.py` replaces the
placeholders and refuses while one is open. A placeholder is a whole list element of a record, never text inside prose and never in a stub. An area not yet
enumerated (the other areas, during the pilot) has nothing to resolve against: the elaborate unit names the topic in the record's
`notes` as `(cross-area <area>: <description>)` instead; where one wrote `ref:` all the same, the driver makes no unit, lists it in `xref-held.tsv`, and `merge.py` writes that note. Once that area's stubs have IDs, the orchestrator finds these notes
(`rg -F '(cross-area <area>:'`) and queues one fix unit per area holding them, which turns each note into the ID of the matching
stub or a `ref:` placeholder.

## 3b. Trace the builds and the readers (one trace unit per tool area and per reader area)

Half the major errors an audit finds are builds that cannot produce their form (an option whose code has a precondition the
build left out, a parameter not allowed in that mode, a base whose layout differs from what the build assumed, a field edit that
breaks a second rule), and the next largest class is what the reader does. A record written without its trace is mostly rewritten
once the trace is read. So the traces come before elaboration: the union's stubs, their anchors and
pointers name the tools, options, bases and reader areas to trace.

**Trace units** (brief: kind `trace`, Sonnet, one per tool area: a tool and the options the area's stubs use; supplies the
items to trace and the tags). For each option or operation the worker records, with a pointer for every claim, the path to the
write, every guard, every default taken from elsewhere, what it writes (to the write that puts it on disk, not an in-memory
setter) and the parameter rules. A closed tool is traced from its documentation, each claim `documented`; what nothing states is
`unobserved` for Phase 2. A build with an `older:` era is traced at its tag, else `unobserved`.

**Sections.** A trace has one `##` heading per option, operation, base or reader check, named by its option key, value, case ID
or check, so that `packets.py --traces` hands each unit only the sections its records name and those its area's `--trace-match`
selects.

**Base layouts.** The trace of the writer of every base a field edit starts from gives its layout (each structure with offset,
size and checksum, and the file length). A base needs a named writer and options. A base whose only writer is closed and
`unobserved`, with no base dump (`traces/base-<writer>.md`), is replaced by an open writer's base where the form allows it;
otherwise the edit locates the structure by a reference kind and its `locators.tsv` row (record-format section 5), never a literal
offset.

**Reader traces** (kind `trace`, one per reader area: the reader code the area's `expected` results and invariant checks rely on)
follow the reader branch by branch into `traces/<reader>.md`; the checker is a reader for this purpose. For a closed reference
reader the trace is the specification's reader rules plus every outcome the vendor documents, and the rest is `unobserved`.

## 4. Elaborate against the traces (10 to 15 records per unit)

Each unit fills the record fields of record-format section 2 for 10 to 15 stubs of one area, from its packet: the stubs, the trace
sections they name and those of the area, the rules sections, and the source excerpts. It adds no IDs: a scenario it finds without
a stub goes in its summary as a lead and becomes a stub by the same route as a cross-area reference. A stub whose tool or reader
has no trace yet waits for its trace unit.

Brief: kind `elaborate` (supplies the stub IDs or chunk file and the area). The kind file holds the method: how `build`,
`requires`, `variants` and `expected` are written, the check of every route against the traces, and the errors re-reviews find
most often. What the orchestrator relies on:

- **Past forms.** When code or documents say "in the past we did X" and no writer in `writers` still produces it at its latest
  release, the unit records the past form and the current form, linked by `supersedes` / `superseded_by`, the past one with an
  `older:` era. A form the latest writer still writes is live, however deprecated.
- **Version-dependent items** go to `ledger-candidates.jsonl` in the unit's folder (the line `change-points.py` reads); the
  orchestrator collects the units' files into `.corpus-work/<fs>/ledger-candidates.jsonl` for the version survey.
- **A seeded stub elaboration drops** stays live in `cases.jsonl` and fails `lint --done`, so the unit retires it in `out.jsonl`
  (`duplicate`, `out-of-scope`, `wrong`).
- **A stub that turns out to be an invariant** is left out of `out.jsonl` and listed in `invariant-leads.md` in the unit's folder. After the wave,
  `case-to-rule.py --fs <fs> --out .corpus-work/<fs>/dups/moved-<n> <leads.tsv> --classes <classes.tsv>` (the leads of all units in one file, `case ID<TAB>rule<TAB>mistake`, after a `rule-classes` unit has judged them) numbers and seeds the rules
  and retires the cases as `moved-to-invariant`; `assemble-stubs.py` without `--seed` cuts that folder into chunks. A case whose rule fails the test (the script names them) is retired as `out-of-scope` by a
  fix unit. A lead that a rule of the catalog already states is left out of the file and retired by a fix unit too, with that rule in `moved_to`.
- The summary counts per record `ok`, `fixed` or `unbuildable: <why>` (the list goes to `results.tsv`, which `results-check.py` gates); a form any trace shows
  and no record covers is a lead.

## 4a. Run the writers' command lines (one script unit per writer)

After the last wave of step 4, and before corpus-audit, a script unit (kind `run`; the tools are those of pre-flight) runs every complete command line of the live records for each writer that is
open and scriptable, at its pinned release, on sparse files in WSL. It takes minutes. XFS had 55 of 497 `mkfs.xfs` lines refused, after the
records had been read several times (SI-120). It writes `runs/<writer>/results.tsv` and
replies with one line of counts. The refused lines, the forms that differ and the trace differences go to fix units. Needs no mount and no root;
where the kernel module and the build VM are ready, the check of corpus-audit (mount, apply each break) can follow at once.

## 4b. Check records written before their traces (rerun path)

Records elaborated before their trace existed (an older run, a trace added or corrected since, a record of corpus-invariants or the
version survey whose tool was traced later) are brought up to date by check units (`fix` units, Sonnet, 10-15 records of one area):
step 4's check on the records as they stand (brief: kind `check`). The set is those records plus every base they start from,
whatever its area. Order the units so a base is checked before the records built on it, or give each unit the bases finished units
changed. The driver queues a check unit as `fix` with a `given.jsonl` of its records only, never the whole catalog file; the
per-record results go to `results.tsv`, which the driver does not overwrite. A first run on a new format does not need this step.

**After each wave** of step 4 or 4b, `wave.py --step <step>` merges the wave, commits it, runs `sibling-scan.py catalog/<fs> --since
<the wave's base commit>` (records that still carry text a fix removed from another; the hits go to the next wave's units, or one
unit after the last wave, to fix or clear in one line each) and draws the wave's re-review sample.

## 5. Partition each object's variation (one unit per object)

This step is the completeness criterion: transcribing the sources misses the forms where readers fail. Brief: kind `variation`
(supplies the object, its slug and features). After elaboration, one unit
per object (record-format section 11: the fixed dimensions, the boundary rule and a worked example; `rules.md` section 6: the
objects and granularity) writes the object's
rows to `variation/<object>/rows.tsv`: its member structs, then every dimension with its classes or an `n/a` reason, each class with
a case, an invariant or an `out-of-limit` invariant. A class with no ID yet gets a new stub, elaborated as in step 4: the unit
writes it to `variation/<object>/stubs.jsonl` (the stub of step 3) under a provisional key `V-<object>-<n>` (object lower case),
and names that key in the row's `ids` column. When the units are done, `number-stubs.py --fs <fs> --out .corpus-work/<fs>/dups/variation
.corpus-work/<fs>/variation/*` gives every stub its final ID (the next free number of its feature after the catalog's highest; an
invariant stub `<FS>-INV-...`), replaces the keys in `rows.tsv` and in `interacts_with`, writes `merged.jsonl` and the map
`ids.tsv`, and refuses to run again once `ids.tsv` exists; `assemble-stubs.py` then takes that folder like a duplicate unit's. Each
class goes where record-format section 8 puts it.

`variation.py` assembles `catalog/<fs>/variation.tsv` and reports objects missing a dimension, `n/a` rows without a reason and
classes without IDs; those go back to the object's unit as a fix. The step has no re-review (`"output": "none"`): the unit answers the
completeness question itself, its stubs are reviewed when they are elaborated, and the audit waves look for missing classes.

## 6. Interactions (one unit per shared resource)

Test components, not combinations: once a part is right on its own, it isn't tested again under every value of another part (every file name under every recovery mode, every tree on every
storage layout). A pair is a case only when a reader that gets both parts right alone can still get the pair wrong, and its `scenario` names that mistake.
A feature that applies to several kinds of object is one set of cases with `applies_to`. A separate interaction case exists only when
combining two features changes the on-disk form or the logic to read it: they share a field, a fixed-size area or a pointer. From the
struct-field anchors, find the fields more than one area touches, and give each such shared resource to one worker (brief: kind `interactions`, supplying the resource). A new
interaction stub goes to `interactions/<resource>/stubs.jsonl` under a provisional key `I-<resource>-<n>`, and is numbered with
`number-stubs.py --out .corpus-work/<fs>/dups/interactions` over the resource folders, as in step 5, then elaborated as in step 4. `number-stubs.py` numbers after the highest ID in the
catalog files only, so step 5's stubs are seeded (`assemble-stubs.py --seed`) before this numbering.

## 7. Map every on-disk anchor key

`catalog/<fs>/map.tsv` (columns `list key cases not_relevant_reason`) maps each key of the on-disk lists to case IDs, or to a
reason. Many keys share a case: a field of plain data maps to its representative case, an enum value the reader does not branch on
to the representative. `premap-anchors.py` first maps every key a stub named in its `anchors` to that stub's case (elaborated
records do not keep `anchors`); `unmapped-anchors.py` reports the keys left, joining on the full key. For each list with unmapped keys, one
worker (kind `map`; its brief supplies the todo file) maps each key or writes the missing stub. When the units are done, a script
unit runs `number-stubs.py` over their folders (it rewrites their `out.tsv`), then `merge-map.py --fs <fs> <unit folders>` adds
their rows to `map.tsv`. Repeat until the report is empty.

## 8. Source coverage: a recall aid

Source coverage is not the measure of completeness (step 5 is); it finds structures and meanings the other steps missed. Every file
under the `paths` is triaged once, and nothing is set aside by a rule fixed in advance, test suites included:

1. `coverage.py --logs .corpus-work/<fs>` lists every file under `paths`, marked read (a worker log's `READ` line) or pointed to.
2. `triage-uncovered.py` greps each uncovered file for the names of structures, fields, flags and enum values from the on-disk
   anchors, and for block I/O calls. Flagged files go to reading.
3. A Haiku unit per directory (kind `coverage-skim`) skims the unflagged files by name and first lines, and sets aside those that cannot affect the on-disk
   format (build glue, translations, man pages, harness code, in-memory-only code). Anything unsure goes to reading. Set-aside rows
   go to `sources-skipped.tsv`.
4. A Sonnet unit per reading group of about 10,000 lines (kind `coverage-read`) reads the flagged files, adds stubs (elaborated as in step 4), and adds any
   object or class it finds to step 5.

## Review

**Steps 4 and 4b** have no review batch and no settle: the record is checked against the traces while it is written. What checks
them:
1. the in-unit check (step 4);
2. the re-review (conventions section 0, "Review rounds"): the first dispatch of the step queues a small first wave (a few units per area),
   and that wave is re-reviewed whole, on Sonnet with the same
   questions and the same trace sections, each record's before and after side by side and the unit's worked numbers recomputed.
   Its correction rate (records corrected over records re-reviewed) decides the rest, and nothing else of the step is queued before it: below 10%, the orchestrator queues the rest of the step, `dispatch.py --step-loop` runs it, and its waves are sampled (one unit
   in four, a few records each; a unit whose sample shows errors is re-reviewed whole); 10% or more, fix the brief or the traces
   and re-review the next wave whole too (`wave.py --whole`). Errors go back as a `rework` fix unit, not as disputes;
3. corpus-audit, which measures what is left.

**Step 3** has the unit's completeness check ("could a real image fall outside every stub listed here", record-format section 11), then the
re-review of conventions section 0. **Steps 2b and 5 to 8**, and the duplicate, reader-test and run units, write no records (`"output": "none"`): the unit's own completeness check and the
scripts named in the step are their review, and their stubs are reviewed when elaborated. Later changes are fix units; no area is redone.

## Done means

The completeness criterion comes first: every object has its rows in `variation.tsv`, every class there names a case or invariant,
and each object's unit answered "no" to "could a real image fall outside every class listed here?" (or its yes became a
case). The rest is checked by script:

- `lint-catalog.py catalog/<fs>/cases.jsonl --done` reports nothing: schema and vocabulary, every link resolves and is mirrored, no
  duplicate ID, writer names from `sources.json` `writers`, every live case has a `build` and an `expected.reader`, no `open` entry
- `lint-catalog.py` on `variation.tsv` reports nothing: every ID exists, every on-disk struct belongs to exactly one object, every
  object has every dimension; `variation.py --check --done` reports nothing on the committed table (no row files needed)
- `check-citations.py` finds every pointer in `cases.jsonl` and every anchor TSV
- `find-dups.py --decisions catalog/<fs>/dups-decided.tsv --done` exits 0
- `lint-catalog.py catalog/<fs>/README.md` reports nothing: the sections of conventions section 1 in order, and a Features line
  for every case feature prefix and invariant area in use, none for one that is not
- `unmapped-anchors.py` reports nothing
- `coverage.py` reports every file under `paths` triaged: read, or in `sources-skipped.tsv` with a reason
- `driver.py status --short` shows no open unit and no unsampled wave, and every settle and fix unit passed `check-fix-scope.py`
- `rules.md` is frozen, names the current record-format version (`lint-catalog.py catalog/<fs>/rules.md` reports nothing), and
  every record was written under its current version
- `catalog/<fs>/` holds only the files listed in conventions section 1; kept scripts run from a fresh shell with only `CORPUS_SRC` set
- nothing a later phase needs exists only in a reply
- corpus-audit reached the wave limit of `rules.md` section 0 (default three whole-catalog waves, plus one targeted wave per fix
  round) and the report says "accepted at the wave limit" with the last wave's yield; it runs after corpus-invariants and
  corpus-version-survey, its fixes go back through this skill's gates, and what it leaves is Phase 2's to find
- `renumber.py catalog/<fs>` has run after the audit and been committed: no retired record and no gap in any prefix (conventions
  section 2). First the short forms it lists are written out in full; the format's own skill follows by itself, `--follow` takes other files along

A step that reached its budget first is not done: the report says so, with what is left.

## Rerunning

1. Update `sources.json`; run `fetch-sources.sh --fs <fs>`, `follow-includes.py` and the anchor scripts, and diff the lists against
   `map.tsv` by key. One worker checks `writers` in `sources.json` against the new sources.
2. Enumerate stubs for the unmapped keys and for the areas whose source changed; trace the changed tools and readers (step 3b),
   elaborate the new stubs (step 4), and bring the records whose traces changed up to date (step 4b).
3. Add new cases at the lowest free number of their prefix and retire what is wrong; the run ends with `renumber.py`
   (conventions section 2).

## Report

Before the run ends, paused or not, bring `catalog/<fs>/README.md` up to date (a unit of kind `readme`, whose brief supplies the facts no script counts) (conventions section 1): Format, Current as of (only
when the checks pass), State, Known gaps, For the next phase, and a Features line for every case feature prefix. Rewrite the
sections, never append; no earlier runs, rounds or amendments (git has them). A run that cannot finish still updates State and
Known gaps, so the next run can resume from the repository alone.

Questions for the user go to the user as soon as they arise, not into the repository.

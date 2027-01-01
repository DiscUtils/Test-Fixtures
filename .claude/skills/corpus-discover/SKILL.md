---
name: corpus-discover
description: Steps 1 to 5 and the closing checks of the disk format conformance corpus - fetch and pin a format's sources, extract its lists, collect every form a reader can meet as candidates (valid forms, older versions, damage, guards, checks), judge them against the rule book and write the records of the cases. Use this when asked to find, list or enumerate the features, on-disk structures, failure scenarios, past versions or test cases of a format (ext4, Btrfs, XFS, NTFS, VHDX, ...), to start or extend a catalog, to rerun it against newer releases, to ask "what should we test for <format>?", or to check a finished catalog for gaps and mistakes.
---

# Discover: from the sources to the records

**[../_shared/case-rules.md](../_shared/case-rules.md) alone says what becomes a case and which class it has.** Here you collect candidates widely (steps 1 to 3), judge them
strictly (4) and write the records (5). The checks that close a format (8) are at the end. Steps 6 and 7 are `corpus-build`.

No parser's code decides what is worth listing. A missed form is expensive, since nothing later finds it; a candidate too many costs one judgment. So completeness is asked of the
candidates, strictness of the cases.

Read first: [conventions](../_shared/conventions.md) sections 0 (roles and the queue), 1 (layout, sources) and 7 (default scope), and [record-format](../_shared/record-format.md).

## Workers

You are the orchestrator (conventions section 0): you choose sources, write briefs, run the queue, ask the user and report. You read status lines, not sources or unit outputs, and
you never rule: a question that the rule book and `rules.md` do not answer goes to the user.

| Step | Unit (kind) | Leaves | Model |
|---|---|---|---|
| 1 | one per source; then the known questions, keys and locators (`fetch`) | the cache, `sources.json`, the plug-in, `keys.tsv`, `locators.tsv` | Sonnet |
| 2 | one per list; one for the writers (`lists`) | extractors and their lists; `writers` in `sources.json` | Sonnet |
| 3 | one per tool or reader area (`trace`) | `traces/<tool>.md`, `traces/<reader>.md` | Sonnet |
| 3 | one per area and pass, per object, per shared field, per older release (`enumerate`) | candidates, `variation.tsv` rows | Sonnet |
| 3 | one per format (`causes`) | `causes.md` | Sonnet |
| 3 | one per list with unmapped keys (`map`); one per directory or reading group (`gaps`) | `map.tsv` rows; more candidates, `sources-skipped.tsv` | Haiku; reading Sonnet |
| 4 | two per area, blind to each other (`judge`, agent `corpus-judge`), then one that settles and compares across areas | class, sentence, cause or guard | Opus |
| 5 | one per 10 to 15 candidates (`elaborate`); one per writer that runs its command lines (`trace`) | records; `runs/<writer>/results.tsv` | Sonnet |
| 5 | made by the driver (`review`, `fix`); records older than their trace (`check`) | corrections | Sonnet |
| 8 | the blind gap check and the sample (`gaps`) | verdicts | Sonnet; grouping, judging and the sample Opus |

A unit follows [corpus-unit](../corpus-unit/SKILL.md) and its kind file; a brief says only what the kind file says a brief supplies. Merging, numbering, sampling and status are
scripts in `tools/corpus/common/`; each one's `--help` has its options.

**A headless worker cannot write under `.claude/`.** It leaves an extractor or plug-in as `scripts/<name>.py` in its unit folder, runnable from the skill folder; you copy it to
`.claude/skills/corpus-<fs>/scripts/` and commit it.

## 1. Sources

**Authority.** `catalog/<fs>/sources.json` names the source that defines the format and its class (conventions section 1), and every source at an exact version.

**Work off now.** The newest non-rc mainline tag of the driver, the newest release of the tools, the documents at the driver's tag. Older versions come in through step 3. Fetch
with history.

**Paths**, per source, are what a reader's behaviour depends on: the driver's folder, its journal or log code, headers with on-disk structures and ioctls (`uapi` too), shared code
it calls (encryption, verity, name folding, xattrs, quota, code pages), the specification, format documents and release notes, and the tools' structure header and format, tune,
check and debug programs. A predecessor driver is fetched at a tag where it exists (`until: <tag>`); only its files that write on-disk structures need reading.

**Writers and readers.** Name the reference writers with predecessor drivers, the common writers, the foreign creators and the reference reader (record-format section 8). Name also
**two outside readers for broken images** (one where it is the format's original program), neither ours nor the program under test, and the environment that runs each ([environments](../_shared/environments.md)): a format
without them cannot pass step 7, and that is better known now.

**A closed driver** has only documents, at recorded revisions. Nothing on the session's own machine is a source. What the documents do not say is `unobserved` in the traces and a row of `gaps.tsv` for a record, until step 7.

**Fetch.** One unit per source, so that a slow server holds up only the units that read it (`driver.py add --after`). `fetch-sources.sh --fs <fs> --source <name>` is the only
fetcher; it writes the commit back and fails on a missing path. Documents and tarballs are downloaded once by the unit. What may be downloaded without asking: conventions,
"Sources". The driver's unit also runs `follow-includes.py` and writes `plugin.py` (conventions section 1; a format without git trees needs little of it); the headers it finds are
fetched before that source's lists are made.

**Tools.** Install the open writers and the checker at their pinned releases in WSL now, not in step 6: the format's part of `corpus-host-setup`, else a script unit that builds
them in a folder of the user's own, without root. A missing build dependency is a question, not an install. Put the paths in run-facts. One run gives the exit code of the checker's
repair command on a fresh, sound volume, before the verdict mapping goes into `rules.md`.

## 2. Lists

Reading alone cannot tell what it missed; lists can. Each list comes from a script that uses a real parser, fails on a missing input and checks its own count (kind `lists`). Every
row has a `key`, `item|group|value` (`feature-flags|incompat|EXTENTS`, empty parts allowed), and a pointer; every map and check joins on the key.

| Lists in `.corpus-work/<fs>/lists/` | What is in them | Their keys |
|---|---|---|
| `on-disk/` | fields of every on-disk struct, feature flags with their class, inode or record flags, file types, enum values, extension points (xattr namespaces, stream types); for a specification the layout rows of `spec-anchors.py` | each maps to a case, a candidate or a reason |
| `invariant/` | the checker's problem table; each place where the driver reports corruption, and each validation function; MUST and SHALL sentences; checksummed and duplicated structures; reserved field groups; the checker's test suite (a damaged image with its expected repair) | the same |
| `recipe/` | format and tune options, debug commands, mount options, ioctls, configuration keys, environment variables | none: they are the words of `build` and `requires`; `keys.tsv` is made from them |

- SHOULD and MAY sentences are leads. A closed driver's documented error codes and event messages take the place of its checks; a format without a checker relies on the error paths
  of its readers.
- A checker's problem and a driver's check are candidates, not cases: a read-write driver checks much that a reader never opens. The other way round, that the reference reader
  misses a break is no reason to drop it: a silent wrong result is what a reader most needs a test for.
- Extractors run at older tags too (`--at-tag`). An input required only from a later tag gives a row "not present at <tag>"; one that exists in another form makes the script fail
  until it reads that form, so that a parse failure never looks like absence.
- The writers unit fills `writers` in `sources.json`. Its gates name that file: `lint-catalog.py catalog/<fs>/sources.json --kind sources --catalog catalog/<fs>`, and
  `check-citations.py`.

## Before step 3: rules, plan, pilot

1. **Rules.** Write `catalog/<fs>/rules.md` from [rules-template.md](../_shared/rules-template.md); naming a format implies the default scope. The `fetch` unit for the known
   questions answers what the sources say: the checker, its command and exit codes; the log and what a replay counts as; peer writers; reference kinds and edit values; the spelling
   of keys; the build host; objects and granularity; compressed structures; where the authority and the reference reader differ. A closed writer gets a script unit that dumps the
   layout of its default images. Write `areas.tsv` too (`area old structure`): one short, readable word per structure on the disk, `old` empty. An area never changes once a case is named,
   so the user approves the list with the scope questions.
2. **Plan.** `.corpus-work/<fs>/run-plan.json` (conventions section 0): areas, a budget per step, gates. Step 5 has `"review": "sample"` and `"packet": {"rules": ["rf1", "rf2",
   "rf3", "rf4", "rf5", "rf6", "rf8", "2", "3", "4", "5", "7"], "traces": true}`. A step whose units write no `out.jsonl` has `"output": "none"` from the start, and its gates name
   the files it does write. A changed plan counts after `driver.py replan`.
3. **Pilot.** Two areas of different kinds go through steps 3 to 5: a structural one (directories), and a log, state, encoding or compression one. Never an area of tool options.
4. **Ask every scope question at once**, with what the pilot raised, and write each answer into `rules.md` with user and date. A question about the record itself is one for the
   shared record format.
5. **Freeze** `rules.md` as version 1, then queue the other areas.

A format that was run before starts from its last `rules.md`, `sources.json`, `keys.tsv` and `locators.tsv`, checked against the new sources, and pilots one area. Its old records
serve to count what the new run misses; they are never copied.

## 3. Candidates

A candidate is a key, one line on what is on the disk, the anchor keys it covers, one pointer and the mistake of a careless reader. Nobody numbers or classes it here, and
no class is suggested, since the judges must not see one. What has no nameable mistake is left out by the unit, with the reason, and the gate `apply-pass-review.py --check {out}`
refuses a candidate without one.

**Forms, not features, and not options.** "Extents" is a feature; its forms are: in the inode, tree depth 1, depth 2 or more, an unwritten extent, an extent past block 2^32. Ask in
how many ways it can look on the disk and where a reader's interpretation changes; each side of a threshold is a form. Values of plain data share one. An operation or a writer's
inner behaviour goes to `writer-recipes.jsonl`; what it leaves on the disk are forms.

**Areas** (data layout, directories, names, links, attributes, timestamps, log, allocation, quotas, encryption, compression, snapshots, ...) are independent units, the same ones
for every kind of candidate. Together their briefs cover all of `sources.json`. A form that belongs to another area is handed over as a line in the unit's leads file, not written
twice.

### 3a. Traces first
Half of all serious errors in records were builds that cannot give their form: an option with an unmet precondition, a parameter that a mode forbids, a base with another layout, an
edit that breaks a second rule. Next came wrong claims about the reader. A record written before its trace is mostly written again.
- **Tools:** per option or operation the path to the write that reaches the disk, every guard, every default taken from elsewhere, the parameter rules; a pointer for each claim. A
  closed tool is traced from its documents. An older writer is traced at its own tag.
- **Readers**, the checker among them: the code of each area, branch by branch.
- **Base layouts:** offset, size and checksum of each structure in every base that an edit starts from, and the file length. A closed writer's base needs its dump
  (`traces/base-<writer>.md`); without one, use an open writer's base, or find the structure by a reference kind, never by a literal offset.
- One `##` heading per option, operation, base or check, named by its key: `packets.py --traces` hands a unit only the sections it names and those of its area (`--trace-match`).

A tool or reader that a candidate names later gets its trace before the candidate goes to step 5.

### 3b. Causes
`causes.md` lists what known causes leave on this format's disks (letters a to e of the rule book), each with its source: the order in which each driver and tool writes, what a
lost sector leaves, which copies can differ, bug reports, the checker's tests. It comes before the passes, since the write orders are in the traces and each state is a candidate.

### 3c. Two blind passes
Pass 1 takes an area by its lists, on-disk and invariant together; pass 2 by its source files, and looks the keys of what it found up afterwards. Neither sees the other. Both look
for every kind at once: valid forms, what the original program accepts beyond the text, the states of `causes.md`, and for each structure that a reader walks or sizes the guards of
the rule book.

After the review (`apply-pass-review.py`), `union.py` joins what is worded alike and `find-dups.py` proposes more pairs. A `judge` unit per area (part `pairs`) decides them and
counts what only pass 2 found: that is the measure of recall, not `union.py`'s own count, since the same form is rarely worded the same. When that share is under 10% in both pilot
areas, the other areas get one pass (`union.py --pass2` then takes an empty file); else two.

### 3d. Older releases
A form that no writer makes any more at its latest release needs an older writer. The question is which one builds it, not the exact date.
1. Units of step 3 write what depends on a version to `ledger-candidates.jsonl` in their folder; you collect them into `.corpus-work/<fs>/ledger-candidates.jsonl`.
   `change-points.py` makes one change point per change of a form, meaning or default. A feature that is merely new is none: older releases did not write it.
2. `checkpoints.py` picks the fewest releases that cover all of them, long-term releases first, plus the cut-off (conventions section 7), into `survey` of `sources.json`.
   `survey.cutoff`, with who decided it, overrides the plug-in's; an -rc tag stands for its release. If there is nearly one release per change point, new features were counted.
3. One `enumerate` unit per release reads the changes it covers at that tag (`fetch-sources.sh --tag`), finding code by symbol, and compares the extractors' lists with today's. A
   release older than the git history is a tarball in the cache.
4. The unit answers for each change which writer builds the old form (kind `enumerate`, part `older`): the latest one with an option where that works, since an option is far
   cheaper than an old driver; else the older one. Then the latest reader, if it still reads the form, serves as a check; if not, the older one also describes the image. An image
   is kept from before a mount that would change it; the migrated volume, one that both drivers wrote and an interrupted migration are forms too.

One row per change in `ledger.jsonl`: `id` (`<FS>-V-<NNN>`), `change_key`, `cases`, `recorded_as` (`none`, `latest-tools-option`, `latest-driver`, `older-driver`), `driver_needed`
(`latest`, `none` or the release), `migration` (`none`, `on-mount`, `on-first-write`, `explicit: <command>`), `pointers`, `notes`; "driver" means the reference writer.

Versions are mainline and upstream release tags; stable branches, distributions and back-ports are left out. A closed driver goes by the OS builds of its documentation. A format
with neither tags nor dated documents goes by format versions (`older:<writer> format-version:<value>`).

### 3e. Is the list complete?
- **Variation** is the measure (record-format section 10). One unit per object of `rules.md` writes its rows and asks per dimension: could a real image fall outside every class
  listed here? A class without a case or candidate becomes a candidate. `variation.py` assembles and checks the table.
- **Pairs.** From the struct fields, find fields, areas and pointers that several features share; one unit per shared thing. Whether a pair is a case is rule A3; most are not.
- **Map.** `premap-anchors.py` maps the keys that candidates name, `unmapped-anchors.py` reports the rest (on-disk, and `--lists-dir` for the invariant lists), `merge-map.py` adds
  the units' rows. Repeat with new units until none is left; each round runs `number-stubs.py keys` and `candidates.py <fs> add` over its own units only.
- **Coverage** is only an aid. `coverage.py` lists the files under `paths` that no pointer and no worker's `READ` line names; `triage-uncovered.py` flags those with on-disk names
  or block I/O for reading, in groups of about 10,000 lines. The rest is skimmed per directory and set aside in `sources-skipped.tsv` with a reason. Nothing is set aside by a rule
  fixed in advance, test suites included.

After the variation and map units, `number-stubs.py keys` puts each line's key where its provisional id stands in their rows. It runs before `variation.py`, `merge-map.py`
and `candidates.py <fs> add`, which puts all the candidates into `candidates.tsv`.

## 4. Judge

Two `judge` units read each batch, blind to each other, with the rule book and the cited lines. Each gives class or none, sentence, the fields of the class, and which others have
the same sentence. A third unit (part `decide`) copies what agrees, rules on what differs and compares across areas. What the rule book leaves open goes to the user, with the
candidates it touches.

- One sentence, one case: the others are merged into the one whose image shows the mistake best. `find-dups.py --all-areas` proposes pairs, also across areas; decisions go to
  `dups-decided.tsv`.
- No class, no case: the candidate stays `open` with the judge's reason. When in doubt it stays there too. Nothing is deleted, since the gap check and a later run would find it
  again.
- `lint-catalog.py` counts the limits per structure and format. Over a limit, the judge names the one that stays.
- What has a class is `wanted` until its record is written.

## 5. Record

`number-stubs.py names` gives each case its name (case-rules, "Names"), in the candidates, `variation.tsv`, `map.tsv` and `ledger.jsonl` too; then `assemble-stubs.py`, with `--lines` for the
files of the candidate lines, cuts the units' chunks for `driver.py add --records`. An elaboration unit writes the record of record-format section 1 from its packet: candidate,
judgment, traces, rules, source excerpts. It invents no name; a new form it meets is a lead for step 3.
- Every route is checked against the trace of its tool and the layout of its base, with offsets and sizes worked out. A cause decides which bytes are old, which new, and which
  checksums are stale.
- The answer comes from its authority, never from what a program happens to do. What is not known goes to `gaps.tsv` or the unit's summary; it is not made up.
- **Gates:** `lint-catalog.py {out} --kind cases`, `check-citations.py {out}`, `results-check.py {out}` (every candidate given has a record or a reason). Where the pointer of a
  broken image names a check in code, `check-citations.py --sites` wants the line of the condition or the error call, not the definition of the function.
- **Review, once**, sampled (conventions section 0, "Review rounds"): nothing beyond a small first wave is queued before that wave's correction rate is known.
- After each wave `wave.py` runs `sibling-scan.py`: records that still say what a fix removed elsewhere. The next wave's units fix or clear them.
- **Run the command lines.** After the last wave, one unit per open writer runs every complete command line of the records at the pinned release, on sparse files in WSL, without
  mount or root. It takes minutes and finds what readers do not: in one format a ninth of the `mkfs` lines was refused after several reviews. The refused ones, and forms that
  differ, go to fix units. Where a run and a reading of the code differ, the run wins.
- A record whose trace was corrected later goes to a `check` unit with the records that use it as a base, bases first.

## 8. Close

When steps 6 and 7 are through ([corpus-build](../corpus-build/SKILL.md)), two checks look at the whole set. Both have their end fixed before they start (conventions section 0,
"Reviewing ends").

### The gap check: what did nobody think of?
`blind-review.py --fs <fs> --round 1 run` runs it (kind `gaps`). It is the one step that does not use `dispatch.py`: a worker started inside the repository loads the skills and sees
the catalog, so listers run in a folder outside it, without shell, skills or memory.
1. **List.** Sonnet workers with different lenses each read one slice of 1,500 to 2,500 lines, reader and layout code first, then checkers, then writers, and list what a reader
   must get right. Three Opus workers list without slices, from the documents and what they know of real disks: the author of an independent reader, someone who recovers old and
   foreign disks, an attacker.
2. **Match.** Its step `check` (`blind-review.py --fs <fs> --round 1 check`) drops what is not quoted correctly and names listers that skipped lines: resume those (one that is through in a few minutes has skimmed). Other workers
   compare each need with cases **and candidates**; a second one repeats 5% of the "held" answers, and a matcher with more than one in ten wrong does its lines again.
3. **Group and judge.** One Opus worker groups the open needs, Opus judges rule on the groups. A need that a candidate already names with a good reason is no gap.
4. A gap becomes a candidate and goes through steps 4 to 7.

One round over everything; a second one, with other lenses, only for files where two or more serious gaps fell into one slice. Then stop.

### The sample: is what we wrote right?
One small sample per format: about 30 finished cases, drawn at random by `audit-sample.py` so that every class is in it. An Opus judge who has not worked on the format checks each
against rule book, sources and image: does the disk hold what `scenario` says, is the class right, does the answer follow from its authority, are `fails` and `still_reads` true? It
sees no notes of earlier workers.
- **Material** is a mistake that changes a test: a wrong class, offset, value, version, writer or answer, or an image that does not hold its form. Wording and weak pointers are
  not.
- No material mistake: done. Else fix it, look for the same mistake in all records with the same writer, base or mechanism, change the step that should have caught it, and draw a
  new sample. A kind of mistake that returns becomes a check in lint. If a second sample is no better than the first, stop and tell the user.

### Done means
- `lint-catalog.py --done` reports nothing for `cases.jsonl`, `variation.tsv`, `ledger.jsonl`, `rules.md` and the README; `gaps.tsv` is empty; no record has an `open` entry.
- `check-citations.py` finds every pointer in the catalog and the lists; `find-dups.py --decisions catalog/<fs>/dups-decided.tsv --done` and `variation.py --check --done` pass.
- `unmapped-anchors.py` reports nothing, `coverage.py` has every file read or set aside, every change point has its ledger row.
- `candidates.py <fs> check` passes and `candidates.py <fs> report` has written `not-covered.md`, which a person has reviewed.
- Every case has its image and its readers (`corpus-build`, step 7).
- `driver.py status --short` shows no open unit and no unsampled wave; nothing a later run needs exists only in a reply or in `.corpus-work/`.

A step that stopped at its budget is not done, and the report says what is left.

### Report
A `readme` unit rewrites `catalog/<fs>/README.md` (conventions section 1), also when a run only pauses, so that the next one can go on from the repository alone. State has the
cases per class, the candidates per state, and of both checks: slices and lines read, needs, gaps, how many listers named each gap (gaps that one of several named say how much is
likely left), sample size and mistakes. Known gaps has what was not read. A low number is never called proof. "Current as of" is written only when everything above passes.

## A newer release
1. Update `sources.json`, fetch, run `follow-includes.py` and the extractors, and compare the lists with `map.tsv` by key. One unit checks `writers`.
2. Trace what changed. Enumerate the new keys and the areas whose source changed; then steps 4 to 8 for what is new, and `check` units for records whose trace changed.

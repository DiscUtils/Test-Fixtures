# Corpus conventions

How the work is run, laid out and kept honest. `<fs>` is the lower-case format name (`ext4`, `ntfs`, `vhdx`), `<FS>` its upper-case form in names. What a case is stands in
[case-rules.md](case-rules.md), its fields in [record-format.md](record-format.md), an image and its files in [fixture.md](fixture.md), words in [glossary.md](glossary.md).

**What the corpus is.** A test plan for readers of disk formats, with the images to run it, not an encyclopedia. The steps are 1 sources, 2 lists, 3 candidates, 4 judge, 5 record,
6 build, 7 proof, 8 close ([corpus-pipeline](../corpus-pipeline/SKILL.md)). A wrong claim is cheap: building and proof find it. A missed form is dear: nothing later finds it. So
steps 1 to 3 go for recall, and steps 4 and 5 are strict.

**The goal and its limit.** No image in the wild shows a form that the candidates do not hold. Forms come from the defining source, the reference reader and writers, and known
writers. What no source documents and no known writer makes is not hunted for, and nobody searches the wild for sample images.

## 0. Roles, units and the run
One session that reads source, debugs scripts and merges records runs out of room, so an orchestrator hands out units and a script runs the queue.

- **The orchestrator** is the session that loaded the skill. It writes briefs, run-facts and lessons ([corpus-unit](../corpus-unit/SKILL.md), "Writing a brief"), starts the queue,
  acts on exceptions, asks the user and writes the report. It reads status lines, never source, dumps, unit outputs or logs; it writes no scripts and builds no images. What needs
  looking up is a unit.
- **The orchestrator never rules.** Scope comes from section 7 and the frozen rules file. A question they do not answer goes to the user, at once; the records it touches carry it
  in `open`. The orchestrator does not take its own recommended option instead. An answer that the user delegated is marked so, with the date. Unattended runs: corpus-pipeline.
- **A worker** has one unit, a brief and the inputs it needs. Its method is the [corpus-unit](../corpus-unit/SKILL.md) skill. It writes only in its own folder, triggers no prompt
  (administrator, `sudo`, dialog), leaves no process behind, runs its gates, replies with one line and writes `DONE`. What needs an administrator is set up once by a person.

```
.corpus-work/<fs>/               git-ignored
  run-plan.json, run-facts.md    the plan driver.py reads; the machine's shells, paths and versions
  PROGRESS.md                    "Resume here", decisions, open questions, one line per wave
  briefs/  lessons/  kinds/      briefs, what re-reviews found often, unit kinds of this run alone
  driver/                        the queue, its locks and event log
  lists/{on-disk,recipe,invariant}/<list>.tsv   the extracted lists
  <step>/<unit>/                 out.jsonl, log.md, tmp/, packet/, DONE, run.json; for settle and fix also given.jsonl and fix-list.txt (`+ID`: a new record)
  <step>/<unit>.review-<i>/, .settle/, .re-review/
```

### Running the queue
**Anything reusable is a script** in `tools/corpus/common/`: gates, merges, commits, packets, counts, samples. It prints one line and writes details to a file. `driver.py` holds
the queue, `dispatch.py` runs it, `wave.py` closes a wave; their `--help` has every option.

1. Write `run-plan.json`, run `driver.py init` once and `driver.py add` per unit.
2. In the background: `python tools/corpus/common/dispatch.py --fs <fs> [--runner work] --step-loop --wave "--step <step> --into <catalog file> --message <text>"`. It starts each
   unit as a headless `corpus-worker`, records `done` or `fail`, runs `wave.py` when the queue is empty (merge, sibling scan, commit, re-review sample, a line in `PROGRESS.md`) and
   goes on until nothing is open. `--runner work` uses the work account.
3. Its one line says whether it stopped: on a failed unit, a failed gate, a question, a usage limit or a spent budget. Then act and start it again.

- **Never run `driver.py next`** yourself: it reserves the units it hands out for 300 s and blocks dispatch. A unit that dispatch.py cannot run is dispatched by hand as an Agent of
  type `corpus-worker`, never `general-purpose`, whose tools and instructions add about 30k tokens to every turn; then `driver.py start` and `done` or `fail`.
- **Wait, don't look.** Dispatch's exit notice wakes the session: one wake-up per step or exception. Every look in between costs a full read of the context. Don't poll, tail logs
  or wait in the foreground, where a long command is cut off. An orchestrator that is itself an agent ends its turn while dispatch.py runs; its brief must allow that.
- **The orchestrator reads status lines, not outputs.** Its cost is turns times context and was a quarter to a third of measured runs, most of it for reading files. It reads
  dispatch's line, `driver.py status --short` and, after a stop, `triage.md` (from `triage.py`: per failed unit the reason, the last lines and a `next:` command).
  - Not enough to decide: requeue the unit with [kinds/fix.md](../corpus-unit/kinds/fix.md) on Sonnet (`driver.py requeue <id> --brief ... --model sonnet`).
  - A failed gate cannot be requeued, since its unit is done. Add a script unit that repairs the output (`driver.py add --kind script`, no `--after`), then
    `driver.py retry-gate <gate>`.
  - A worker did the job of a failed unit elsewhere: `dismiss --by`. A repaired settle or fix output: `done --again`. A changed plan: `replan`; `--concurrency 0` pauses.
  - More than a handful of lint problems: a Haiku fix unit with the report as its packet. A tool that fails twice: a Sonnet script unit with the failing command line.
- **Report rarely.** A message or an ended turn wakes whoever started the session, who then reads a whole context. Report a step's end, a question that blocks all other work, a
  breach of a rule, a stall you can't clear, or a report that a skill names. Collect findings and small questions for the step's report. Nothing about progress, waiting or receipt.
- **A loop stops by itself.** Two runs in a row that finish nothing, or stop for the same reason, end it with that reason and a non-zero exit code.
- **Keep the context small.** At the end of each step the orchestrator brings "Resume here" in `PROGRESS.md` up to date (step, wave, next command, open decisions, whatever the plan
  and the driver do not hold) and ends with the line `context: start a fresh session from PROGRESS.md`. Whoever started it starts the next one. Compaction loses detail, so
  `autoCompactWindow` is only the safety net.
- **Unit kinds of the driver**: `produce` writes records or candidates and goes through review; `settle` and `re-review` follow from it; `fix` changes the records on its list;
  `script` runs or writes a script, with no gates and no review; `gate` runs the step's checks. For a `ref:<area>/<description>` placeholder the driver queues an `xref` unit for
  the area that owns it; into an area with no record yet, the placeholder is held in `xref-held.tsv` and `merge.py` turns it into a note.
- **`run-plan.json`**: `concurrency`, `trailer` (last line of the commit messages) and per step `units` and `hours` (its budget), `gates` (commands with `{out}`, `{unit}`, `{fs}`,
  `{work}`), `review` (`full` or `sample`), `review_batches`, `packet` (`rules`: `rules.md` section numbers and `rf<n>` for record-format; `traces`), `briefs` (brief and model of
  the units the driver makes) and `output: "none"` for a step whose units write no `out.jsonl`; its gates then name the files they check.
- **Sizes.** Cost is context times turns, so a unit reads its packet, not whole files. Elaborate 10 to 15 records; a review batch about 20; a settle one area. A unit that runs far
  past its siblings is split, not waited on. `wave.py` lists the units above 1.5 times the median turns: cut the next wave's briefs for such work smaller.

**Models.** Every unit names its model, by alias; `MODEL_ENV` in dispatch.py pins the version. The smallest that does the job:

| Work | Model |
|---|---|
| Orchestrator sessions; the judges of step 4 (`corpus-judge`), whose rulings nothing later repairs; grouping, judging and the sample of the gap check, and its three listers without slices | Opus |
| Enumerate, trace, causes, elaborate, check, settle, re-review, fix, the other parts of gaps; writing and debugging scripts | Sonnet (dispatch.py's default) |
| Review batches against a packet, map filling, text and lint fixes, running a shipped tool | Haiku (the driver's default for review batches) |

- No other unit runs on Opus; one that seems to need it is too large or too vague. The step's report gives the units per model.
- **No popup windows.** Nothing opens a window: `creationflags=NO_WINDOW` in Python (dispatch.py), `Start-Process -WindowStyle Hidden` in PowerShell. Stop only what you started.

### The rules file
`catalog/<fs>/rules.md` starts from [rules-template.md](rules-template.md) and holds only what the shared texts leave to the format. It is frozen as version 1 before step 3 goes
beyond the pilot; every brief names its version and that of the record format. Afterwards only a user decision changes it: a new version, sent to running workers as an addendum; a
script unit migrates the finished records and a fix unit re-reviews the changed ones. Who finds a gap writes a question, not a ruling.

### State and budget
A paused run resumes from `PROGRESS.md`, `run-plan.json` and the driver's files. A spent budget ends the step: nothing new is handed out, running units finish and merge, the report
says what is left. A usage limit that the user sets works the same way over the whole run, with a margin for running units. Only the user sets a budget.

### Review rounds
A review asks: **could a real image fall outside every form listed here** (a yes is a new candidate, with a pointer), **does the record keep the rule book, and can it be built**
from what it says? Not whether a pointed-to line says it word for word; building shows that. A reviewer reads no logs, runs no format program and settles nothing that the sources
leave open.

`review: full` is gates, review batches, settle, one re-review. **Sampled** (`review: sample`) is for records that were checked against the traces while they were written, and for
fix units: the unit's own check stands in for review and settle.
1. Queue a small first wave (a few units per area), never the whole step. It is re-reviewed whole (`wave.py --whole`).
2. Correction rate (corrected over re-reviewed records) below about 10%: queue the rest; from then on `wave.py` samples one unit in four, at least one per area. At 10% or more,
   repair the brief or the traces first, and re-review the next wave whole again.
3. A sample with errors (`errors.tsv`, `ID<TAB>what is wrong`) makes a re-review of the whole unit; errors there make one `rework` fix unit. A clean one ends the unit.
- **A format's first fixture** has no batch: one Environment unit builds it end to end, and the user reviews its report (scripts, observe route, view keys, comparison, problems
  met) and approves the view keys.
- **Disputes.** What still stands after the one re-review is not sent round again. The re-review lists it in `disputes.tsv` (`ID<TAB>question`); the driver makes a unit whose
  `set-open.py` command writes it into `open` with kind `dispute`, and the user decides.
- **Fix units, never redos.** A redo brings in as many new errors as it removes. Every later change is a fix unit with a list of records; `check-fix-scope.py` fails on a change
  outside the list. It is re-reviewed once.

### Reviewing ends
Whoever reads the same material again finds something again, so an empty report is never the condition for stopping. For every kind of review:
- **The end is set before the start**: what it covers, what counts as serious (a plausible reader gets it wrong and nothing in the set shows it; a wrong value, layout or answer),
  how many rounds. Without that: one round over all, one over the parts where serious findings clustered. More rounds are the user's decision, asked with the numbers.
- **Each round is smaller**: what changed, what the changes touch, the parts that gave the most. Reading everything again needs a cause that was repaired in between.
- **Numbers decide.** Count serious findings against the material read, and faults of the last fixes apart. If a round finds no less than the one before, look for the cause in the
  brief, the rules or the step, repair it and read the part once more. No better: tell the user that this part is not accepted, with its rate. A fault that returns becomes a
  script's check.
- **A disagreement is not an error.** Where the sources decide, the judge's ruling stands; where they do not, the rules file or the user. Only new evidence opens it again (an
  unread source, an observation, a real disk), not another reader's opinion.
- **What is left is written down**, not chased: Known gaps in the README, with the numbers. Later only evidence opens a record, and only that record; its fix gets one check.

## 1. Repository layout and sources
Branches, and where a change to a shared file goes: [../README.md](../README.md), "Branches".

```
catalog/<fs>/                 the committed catalog, flat, text only; .jsonl files sorted by ID
  README.md, rules.md         the living state (below); the frozen scope and rulings
  sources.json                pinned sources, the authority, `writers`, `environment`, the cut-off
  cases.jsonl                 the cases
  candidates.tsv, not-covered.md, gaps.tsv, areas.tsv, names.tsv, causes.md, readers.tsv     record-format sections 7 and 9
  variation.tsv, map.tsv      is the list complete: per object and dimension; per extracted list item its IDs, candidate keys or a reason
  keys.tsv, locators.tsv      option keys; structures that an edit can reach (record-format 4 and 5)
  traces/<tool>.md            what a tool's code does per option: guards, defaults, writes, layout
  writer-recipes.jsonl        what writers do that is no form on disk
  ledger.jsonl                changes of the format over its releases and the older writer each needs
  dups-decided.tsv, sources-skipped.tsv    decisions a rerun must not ask again
  designs/<slug>.json, fixture-plan.*      an image's build as options and steps; which image serves which case
  tally-rules.tsv, facts.md   when an image holds a case, over the tally's facts; the generated list of facts
  checklist.tsv, coverage.md  per case its home image and marks; the coverage report (checklist.py)
  expect.tsv                  answers that no other source has, and corrections (fixture.md 3.1)
  triggers/, proofs/          scripts of images built per case; no new ones are written
.claude/skills/corpus-<fs>/   SKILL.md with the format's particulars, and scripts/: plugin.py (below), anchors/ and invariants/ (list extractors), phase2.py (the
                              engine's plug-in), observe.py (only when the original driver is not in the build VM)
tools/corpus/                 README.md (setup, every tool), requirements.txt, common/ (shared tools and tally_<fs>.py), phase2/ (the build engine)
images/<fs>/, schemas/        the fixtures' text files, flat, their images being in the image store (fixture.md 1); the JSON Schema of every sidecar
```

**What is committed**: the product, and what is worth comparing over time, decisions included. Lists, briefs and worker output are made again from the pinned sources; their scripts
are committed instead. Questions to the user are not committed; the answers are, in the records, `rules.md` or the README. Images are never in git.

**The catalog's `README.md`** describes the catalog as it is now, for someone who opens it cold; no rounds, no amendments, no pointers into `.corpus-work/`. Each skill rewrites the
parts it changed. Its sections, in this order (lint checks them), 1 to 5 together under about 150 lines:
1. **Format**: one paragraph, with the authority.
2. **Current as of**: the source versions the catalog is complete for, and the date. Written only when the checks of step 8 pass; a paused run leaves the old line and says so under
   Known gaps.
3. **State**: counts by class, candidates by state, open gaps, images built and proven, the `rules.md` version.
4. **Known gaps**: what is missing for those versions, by kind and not by record, with enough detail to resume from the repository alone.
5. **For the next phase**: environments, older writers and foreign tools still needed, images to keep before a mount that migrates them, answers that depend on a mount option.
6. **Features**: one line per area in use: what it covers. No counts.
7. **See also**: `rules.md`, the shared texts.

**The plug-in contract.** `scripts/plugin.py` is a module of plain names that the common tools load (`gitrel.load_plugin`); a tool's header lists those it reads. A format without
git trees needs only the last two.

| Name | Needed | What |
|---|---|---|
| `TREES` | git sources | per tree `re` (release tags), `prefix` (before a tag in a release name, `""` for exactly one tree), `cutoff`; optional `name_rev_refs`, `name_rev_exclude`, `cache`. Its key, or `cache`, equals the source's `name` in `sources.json`, since the fetcher writes `<name>/<tag>` |
| `INCLUDE_ROOTS`, `release_of_tag()` | optional | where project headers are searched, per tree; the release a tag stands for |
| `BLOCK_IO`, `LIBRARY_API`, `WRITER_COMMAND`, `SAMPLE_FILE`, `derived_names()` | optional | patterns for the triage of source files; without them it is weaker |
| `STRUCT_COLUMN`, `CONFIG_PROBLEM()` | optional | list column that names a field's structure, `group` or `item`; why a configuration cannot be built (`pack.py`) |
| `CORE_WRITERS` | `checklist.py` | name parts of the format's own tools; any other writer is `foreign` |
| `VOLUME_PREFIXES` | in `tally_<fs>.py` | prefixes of facts about the whole volume |

**Kept scripts** are those a later run on a new release needs: extractors, common tools, plug-ins. They take the source and repository roots as arguments, say in their header how
to run them, and batch git calls instead of one process per record. What differs for one format goes into its plug-in, never into a copy. A change to a common tool is its own unit,
tested on the formats in the repository.

**Sources.** Text at a pinned version in `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<version>/`, outside the repository and shared by all catalogs: a fetch adds paths to a
checkout, never removes another catalog's. `fetch-sources.sh --fs <fs>` fetches the git sources of `sources.json`, with history, so the age of a form can be found; a worker
downloads the rest. `kind` is `git` (`name` is the last part of the URL, the version a tag), `archive` (a release older than the git history), `document` (converted to text;
revisions and errata are one source with `revisions`) or `observed` (a closed driver's programs, with the `builds` they were observed on). A path that exists only at older tags
carries `until` and is fetched at a tag that has it.

**Standing approval (user):** git repositories, release tarballs and published specifications of upstream Linux-community projects and standards bodies (kernel.org, the format's
tools, util-linux, distribution source archives, ECMA, OSTA and the like), and Ubuntu archive packages for the WSL distribution, are fetched without asking; each is named in
`sources.json` or `run-facts.md`. Anything else (a program for the host, a site behind a login, a paid document) is asked first.

**The authority** in `sources.json` is the one source that defines the format, with its class: `specification`, `reference-implementation` (an open driver at its tag) or
`reverse-engineered` (no specification of the owner exists). Under the second, the code wins over the format's documentation. Under the last, a form is settled only when two
independent descriptions state it; otherwise `open` says so.

```json
{"authority": {"name": "linux", "class": "reference-implementation"},
 "sources": [{"name": "linux", "kind": "git", "repo": "https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git", "tag": "v7.3", "commit": "<by the fetcher>",
   "paths": ["fs/ext4/", "fs/jbd2/"]}],
 "writers": [{"writer": "ext4 driver", "option": "", "role": "reference-writer", "era": "latest", "pointer": "linux:fs/ext4/super.c", "paths": ["fs/ext4/"]},
             {"writer": "ext3 driver", "option": "", "role": "reference-writer", "era": "older:linux v4.2", "pointer": "linux:fs/ext3/super.c@v4.2", "until": "v4.3"}]}
```

**Never the machine the session runs on.** No tool, cmdlet help, registry key or SDK header of it is evidence: its versions are unrecorded, and running such programs has side
effects. Programs are observed in an environment with a recorded build ([environments.md](environments.md)).

## 2. Names and format families
Case names and their numbers: case-rules, "Names". Others: `<FS>-V-<NNN>` in the ledger, `<FS>-R-<NNN>` in the writer recipes; a candidate has a key in words.

- **Write every name in full**, never `DIR-007, -014`: scripts that rename or link follow full names only.
- **Never renumber a set that has images.** Folders, labels and contents inside images hold the names they were built with; `names.tsv` translates them.
- **One catalog per format.** Variants share one only when their structures differ in a few fields. A format keeps its extensions (ISO 9660 with Joliet, Rock Ridge, El Torito)
  unless one is large enough to be a format. A codec belongs to the format that uses it. Catalogs never refer to each other.

## 3. The records
- **Who writes what.** Step 5 writes the record; `open` is written by `set-open.py` only; `readers.tsv`, `not-covered.md` and the checklist by their scripts. A proof that
  contradicts a record goes back to step 5 as a fix unit.
- **Candidates come from what a reader parses**: structures, fields, flags and values on disk. Options, configuration keys, environment variables, mount options and ioctls are ways
  to build and hints at a meaning not yet listed; they get no candidate of their own. Those without an effect on the disk are out.

## 5. Rules that keep agent work honest
- **Search only in folders you can name.** Never from `/`, `/mnt`, a drive's root or a home folder, in WSL, in a VM with shared folders or on Windows: the user's own drives are
  mounted there. This line goes into every brief that allows a shell.
- **A refused action stays refused**: do not reach it by another tool, script or agent. Finish the rest and name it in the report.
- **Label honestly.** Remembered is not read. A form that is inferred is a candidate that says from what; a pointer must exist (`check-citations.py`).
- **Exact where a build runs it**: offsets, sizes, checksum handling, option keys and values. A worker that cannot find an offset names what is missing and invents nothing.
- **Scripts fail loudly**: non-zero on anything they cannot do, never an empty result in place of an error, and a self-check that counts a second way. The one stated absence is a
  list's "not present at <tag>" row.
- **Lists come from scripts**, never from memory. Each row has a `key`, `item|group|value`, on which maps and checks join. Every key of an on-disk list is mapped or set aside with
  a reason; the recipe lists are hints.
- **Reading all sources is an aid to recall, not the measure.** `coverage.py` finds files nobody read; each is triaged once (`sources-skipped.tsv`). The measure is the variation
  table. A worker that needs a file outside the pinned `paths` names it; the orchestrator adds and fetches it.
- **The order of truth.** What a right reader answers is decided before the disk is built, by the first of these that says it:
  1. *written*: what the build's commands ask for (names, bytes, sizes, owners, modes, attributes, link targets, set times), as far as the format can store it. Not what the writer
     chooses itself (the time of a write, an allocation), nor a part that an edit changed afterwards;
  2. *defined*: the authority: the specification that the format's owner published, else the reference code. It says what is stored, not how a system's interface shows it;
  3. *agreed*: that source is silent, or a program in use writes what it does not allow, and several programs with no common code agree.
- **After that order**: one program alone is no basis but a gap, until a second source or a person decides. The reference reader then checks the disk. Where it answers
  otherwise, find out why before the image counts as done: the disk is not what was asked for, the answer was wrong, or the reader is. In the last case its listing stays and
  `expect` corrects it.
- **One answer for each case**, valid on every disk that holds it. The only split is strict (the fault is reported) and lenient (reads on, with exact values). There is no list of
  interpretations, and a reader's habit adds none. An object is marked `optional` by a decision of the user only. A field that nothing defines leaves the comparison (fixture.md
  3.1).
- **Observed values are never typed in**: views and tallies come from outside programs only, corrections go into `expect.tsv` with a reason.
- **Schema first** when a sidecar's form changes: fixture.md section 2 has the order.
- **The tally decides what an image holds**, by its tally rule, not an agent's word or a step's tag. A form the dumps cannot show (rule `-`) counts only as `claimed`. No build
  starts from a scratch image of an earlier attempt.

## 7. Default scope
Naming a format implies this. Exceptions come from the pilot, are decided by the user and stand in `rules.md`. What is no case at all: case-rules, A1 and E.

1. **In:** every form in an image of the format, whoever wrote it: the reference driver and tools, earlier drivers, common writers; volumes converted from an older version;
   unfinished and damaged states.
2. **Out:** another format that wraps or carries this one (qcow2, e2image, Android sparse); each is a run of its own. The payload is opaque bytes: a VHDX that holds NTFS is
   catalogued for VHDX only. **A container's own layers are in**: what a reader needs to find or put together the data, also where a lower layer has its own format.
3. **Telling formats apart is out:** the caller chose the parser. The one wrong-magic check of the rule book is all there is.
4. **Time:** from the first public release that the sources cover to the pinned latest. A later cut-off (no current reader or tool reads the older versions) is a user decision. A
   cut-off is a real tag; for a format older than its tags it is the oldest release tag of the reference writer or reader, and older forms come from the specification. In a tree
   without a tag that writes the cut-off version it is the first tag that does. A form that only an untagged release wrote is built from its tarball.
5. **Compression is encoding:** the format's own framing (block headers, sizes, flags, blocks stored raw) is in, the inside of the stream is not. One small sample per algorithm,
   for data and for metadata.
6. **The reference reader** is Linux's driver and the reference checker its tools, also for formats that began elsewhere, unless `rules.md` names others. The order of truth decides
   what is right. One preparation unit per other system names where it differs. A form that no Linux writer makes is built by a field edit.
7. **Reader failures are results:** a valid form that the program under test does not support stays a case.
8. **Anything else** is a question for the user.

The NTFS and ReFS sets of `tools/lab` in `dataset/<provider>/` have their own manifests, which DiscUtils' test loader reads. Leave them as they are; after adding or removing a file
there, run `lab-orchestrator manifest --path dataset/<provider>`.

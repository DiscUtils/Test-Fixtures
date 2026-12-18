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
never unit outputs, and you run each wave in a fresh session started from `.corpus-work/<fs>/PROGRESS.md` (conventions section 0,
"Running the queue").

| Step | Unit (kind) | Writes (worker output under `.corpus-work/<fs>/`) | Model |
|---|---|---|---|
| 1. Sources | (orchestrator) | `catalog/<fs>/sources.json` | - |
| 1. Fetch | one script unit: `tools/corpus/common/fetch-sources.sh --fs <fs>`, then `follow-includes.py` | the cache, headers to add | Sonnet |
| 2. Anchors | one script unit per anchor list | extractor in `.claude/skills/corpus-<fs>/scripts/anchors/`, its TSV, a self-check | Sonnet |
| 2b. Writers | one produce unit | `writers` in `catalog/<fs>/sources.json` | Sonnet |
| 2c. Pre-flight | (orchestrator), then the pilot: two areas through steps 3-5 | `catalog/<fs>/rules.md`, `run-plan.json` | - / Sonnet |
| 3. Enumerate | one produce unit per area (two, sliced differently, in the pilot areas) | `enumerate-<pass>/<area>/out.jsonl` (stubs, provisional keys) | Sonnet |
| 3. Union | script unit: `union.py`, then `find-dups.py --decisions`; one produce unit per area decides the pairs | IDs, `catalog/<fs>/dups-decided.tsv` | Haiku / Sonnet |
| 3b. Trace | one trace unit per tool area and per reader area | `catalog/<fs>/traces/<tool>.md` | Sonnet |
| 4. Elaborate | one produce unit per 10-15 stubs, written and checked against the traces | `elaborate/<unit>/out.jsonl` | Sonnet |
| 4b. Check (rerun path) | one check unit per 10-15 records written before their traces existed | `trace-check/<unit>/out.jsonl` | Sonnet |
| 5. Variation | one produce unit per object; script unit `variation.py` | `variation/<object>/rows.tsv`, then `catalog/<fs>/variation.tsv` | Sonnet / Haiku |
| 6. Interactions | one produce unit per shared resource | `interactions/<resource>/out.jsonl` | Sonnet |
| 7. Map | script unit `unmapped-anchors.py`; one produce unit per list with unmapped keys | `map/<list>/out.tsv` | Haiku |
| 8. Coverage | script units `coverage.py`, `triage-uncovered.py`; a skim per directory; one reading unit per flagged group | `coverage/...` | Haiku / Sonnet |
| Review | every produce step: the unit's completeness check, then the re-review, whole in the first wave and sampled after (conventions section 0, "Review rounds") | `<step>/<unit>.re-review/`, `<step>/<unit>.review-<i>/` | Sonnet |
| Waves | `wave.py` per wave of a step: merge, sibling scan, commit, sample, one status line; `set-open.py` for disputes and user questions | the catalog files, `PROGRESS.md` | script |

Every brief starts from [../_shared/brief-template.md](../_shared/brief-template.md). Units read a packet the driver builds from
`run-plan.json` (`packet`: the rules sections; `traces`), not whole files; give each unit of steps 4 and 4b its area's `--trace-match`.

## 1. Authority, sources and writers (orchestrator), then fetch (script unit)

**Name the authority** and its class (conventions section 1). **Name the writers and readers with their roles** (record-format
section 9): reference writers including predecessor drivers of the same format, common writers whose forms a reader will
meet, foreign creators, and the reference reader. Write `catalog/<fs>/sources.json` with each source at an exact version, each
writer's role and its source paths, and the authority. On a rerun, keep the old content as `previous`.

**Work off now.** The newest non-rc mainline tag of the driver, the newest release of the tools, the documentation at the driver's
tag. Older versions come in through past forms (step 4) and `corpus-version-survey`. Fetch with history (`--filter=blob:none`).

**Paths.** Each kind applies where the format has it. The driver's own directory, its journal or log code, the headers that define its on-disk structures and ioctls (including
`uapi`), shared code it calls (encryption, verity, name folding, xattrs, quota), the format documentation and release notes, and the
tools' structure header and format, tune, check and debug programs. *FAT:* the specification document, `fs/fat/`, `fs/nls/` (the code
pages), `include/uapi/linux/msdos_fs.h` (the on-disk structs), dosfstools. FAT12, FAT16 and FAT32 are one catalog: the variant
follows from the cluster count and is a setting in `requires` and `variants` where a writer option fixes it (`mkfs.fat:-F`),
otherwise a `prose` variant (record-format section 6). exFAT is a separate catalog (`fs/exfat`, exfatprogs, its own specification). *SquashFS:* `fs/squashfs/`, squashfs-tools, the format documents. For ext4: `fs/ext4/`, `fs/jbd2/`, the ext4, jbd2, fscrypt and
fsverity headers, `fs/crypto/`, `fs/verity/`, `fs/unicode/`, `fs/quota/`, `Documentation/filesystems/ext4/`; e2fsprogs `lib/`,
`misc/`, `e2fsck/`, `debugfs/`, `resize/`, `contrib/android/`, `doc/`, `tests/`. Each writer brings its paths: a predecessor
driver's code (`fs/ext3/`, `until: v4.3`) is fetched at a tag where it exists, and only its files that write on-disk structures
need coverage.

**A closed driver** (NTFS, ReFS, VHDX on Windows) has only documents: specifications and vendor documentation at recorded revisions.
Nothing on the session's machine is a source. What the documents do not say about the reader is `unobserved`; Phase 2 observes it.

**The plug-in.** `.claude/skills/corpus-<fs>/scripts/plugin.py` tells the common tools about the format's git trees (release tags, include roots,
block-I/O patterns). Only `change-points.py` needs it (`TREES`); `follow-includes.py`, `coverage.py` and `triage-uncovered.py` use
defaults for what it leaves out, and `checklist.py` needs `CORE_WRITERS` and `VOLUME_KINDS` (conventions section 1). A tree's cache
folder equals its git source's `name`. A spec-only format needs no plug-in.

**Fetch.** One worker runs `tools/corpus/common/fetch-sources.sh --fs <fs>`, the one fetcher of every catalog: it reads
`catalog/<fs>/sources.json`, fetches each source into `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<repo>/<tag>` (`git clone --branch <tag>
--filter=blob:none --sparse`, then `git sparse-checkout set --no-cone <paths>`), writes the resolved commit back, fails if a path is
missing, and fetches an older tag on request (`--tag v3.16`). It fetches git sources only; a catalog with none exits 0. A document
source (a specification) is downloaded once by a worker, with the user's approval, into the cache at `<name>/<version>/`. The cache is shared by every catalog: a tree two catalogs read is one
checkout, and a fetch only adds this catalog's paths to its sparse set, never removes another's. The same worker then runs `follow-includes.py`, which follows `#include`s one level from the driver's own
files (project headers only) and the call targets the extractors know, and lists files not yet in the paths. Add them before step 2.

## 2. Extract the anchor lists by script (one script unit per list)

Research alone cannot tell you what it missed. Anchor lists can. Every row has a `key` column with the full `item|group|value` (empty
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

Every extractor narrows by text first and parses only the files that matter, with time limits; uses a real parser for struct fields
(libclang, clang's AST dump, pycparser), not regular expressions; exits non-zero when an expected input or table is missing or a parse
fails, so a short list cannot pass as complete; has a self-check that counts the items a second way; and takes `--at-tag` so the
version survey can rerun it. It declares, per input file or table, the tag from which that input is required: before it, a missing
input gives one "not present at <tag>" row instead of a failure. Struct offsets and sizes must be exact: field edits use them.

## 2b. Write the writers (one worker)

One worker writes `writers` in `catalog/<fs>/sources.json` (record-format section 9): an entry per writer the sources name, with its role,
coarse era and a pointer, plus an option entry only where a form needs an older writer or an option from a specific era. Peer writers
a reader meets (another OS's driver, an independent formatter) are `common-writer` entries, each traced like any writer. It is small;
no script builds it. Records spell writers as the list does; `lint-catalog.py` checks it.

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
   checklist names; the others join the scope questions of item 5. Write `keys.tsv` and `locators.tsv`, name the pinned environment
   in `sources.json` `environment`, set the audit wave limit in `rules.md` section 0, and for a closed writer queue the script unit
   that dumps its default bases (record-format section 12, item 6).
3. **Run plan.** Write `.corpus-work/<fs>/run-plan.json` (conventions section 0, "Running the queue"): the steps, the areas, a
   budget per step, the gates and review batches; steps 4 and 4b with `"review": "sample"` (the first wave is re-reviewed whole) and `"packet": {"rules": ["rf2",
   "rf4", "rf5", "rf6", "rf7", "rf8", "2", "3", "4", "5", "7"], "traces": true}` for case units and `["rf3", "rf4", "rf5", "rf7",
   "rf8", "2", "3", "4", "5", "7"]` for invariant units (record-format sections as `rf<n>`, then the format's own `rules.md`
   sections).
4. **Pilot.** Run two areas through steps 3 to 5, traces included: one structural area and a second area of a different kind (a log,
   state, encoding or compression area) (ext4: directories and the journal; VHDX: the log, and the metadata region with the BAT;
   SquashFS: directories, and the fragment and compression handling; FAT: directories with long names, and the FAT chains and
   cluster state). Never a tool-options area. Collect every scope
   question the format raises (a wrapper format, a peer writer, a reserved field group, a migration path) and the rules the template
   lacks, and every known question of record-format section 12 the pilot answers differently.
5. **Ask every scope question and open known question at once.** Write each answer into `rules.md`, marked (user, date). A
   question about the record itself, not the format, is a record-format question: it goes to the user the same way, and its
   answer becomes a new record-format version, not a `rules.md` ruling.
6. **Freeze `rules.md` as version 1**, then queue the other areas. A script unit migrates the pilot's records to version 1.

## 3. Enumerate stubs (twice in the pilot) and union them

Finding scenarios and filling records are separate steps, so that recall can be measured.

**A stub** is a provisional key, its `feature` (from the area's feature list in `rules.md`; `union.py` builds the final ID from it), the one-line scenario, its anchor keys (`anchors`) and one pointer. Nothing else. Pass 1 writes keys
`P1-<n>`, pass 2 `P2-<n>`.

**Two passes in the pilot, one after it.** The pilot areas run both passes. If the pass-2-only stubs are under 10% of
the union in every pilot area, the other areas get one pass, sliced by on-disk anchor list, and `union.py` still allocates their
IDs. Otherwise every area runs both.

**Two passes, sliced differently.** Pass 1 takes each area by on-disk anchor list (its structs, fields, flags, enums); pass 2 by
source file (the files the area's code and documents live in). Neither sees the other's output. `union.py` matches the passes by
anchor key and scenario similarity, reports matched, only-pass-1 and only-pass-2 stubs (the recall measure: report the counts per
area), and allocates the IDs `<FS>-<FEATURE>-<NNN>`. `find-dups.py --decisions catalog/<fs>/dups-decided.tsv` proposes the matches
it left; one unit per area decides them into that file.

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
placeholders and refuses while one is open.

## 3b. Trace the builds and the readers (one trace unit per tool area and per reader area)

Half the major errors an audit finds are builds that cannot produce their form (an option whose code has a precondition the
build left out, a parameter not allowed in that mode, a base whose layout differs from what the build assumed, a field edit that
breaks a second rule), and the next largest class is what the reader does. A record written without its trace is mostly rewritten
once the trace is read. So the traces come before elaboration: the union's stubs, their anchors and
pointers name the tools, options, bases and reader areas to trace.

**Trace units** (Sonnet, one per tool area: a tool and the options the area's stubs use). For each option or operation, read its
code from the entry point to the write and record in `<unit>/trace.md` (the orchestrator copies it to
`catalog/<fs>/traces/<tool>.md`), with a pointer for every claim:
- the path from the option to the write: the functions on the way;
- every **guard** on that path (a refusal, an early return, a silent skip, a fallback, a clamp) and the condition that triggers it;
- every **default** it takes from elsewhere (a configuration profile, another option, the image size, the block size);
- **what it writes**: the structures and fields, their values, and the size and layout of the result (for an image creator: file
  length, where each structure lands). Follow a value to the write that puts it on disk, not to an in-memory setter (ext4: the
  on-disk size is `i_disksize`, not `i_size`), and follow helpers outside the source paths when the value goes through them;
- the **parameter rules** where the tool documents parameter sets or modes (which options combine, which are refused).
A tool with no code to read (a closed writer) is traced from its documentation the same way, each claim marked `documented`; a
behaviour nothing states is marked `unobserved` for Phase 2. A build with an `older:` era is traced at the tag it names (fetch it
into the cache); if it cannot be fetched, the build is `unobserved`, said so in the trace.

**Sections.** A trace has one `##` heading per option, operation, base or reader check, named by its option key, value, case ID
or check, so that `packets.py --traces` hands each unit only the sections its records name and those its area's `--trace-match`
selects.

**Base layouts.** For every base a field edit starts from (a case ID or a fresh image with named options), the trace of its writer
gives the layout: each structure with offset, size and checksum, and the file length. Record it in the tool's trace under the base.
"A fresh image" without a named writer and options is not a base: name them. When the only writer of a base is closed and its layout
is `unobserved` and no base dump exists (`traces/base-<writer>.md`), rebase the edit on an open writer's traced base where the form
allows it; otherwise locate the structure by one of the format's reference kinds and its `locators.tsv` row (record-format section
5), never by a literal offset.

**Reader traces** (Sonnet, one per reader area: the reader code the area's `expected` results and invariant checks rely on). For an
open reader (the reference reader, or an open common reader where the reference is closed), trace branch by branch every check,
refusal, repair and choice the area's stubs need an outcome for, into `traces/<reader>.md` like a writer trace, with compile-time
switches (a check compiled in or out) and helpers outside the source paths that decide an outcome. The checker (e2fsck,
`Test-VHD`) is a reader for this purpose. For a closed reference reader, the trace is the specification's reader rules (what a
reader MUST, SHOULD or MAY do, and its footnotes), plus every outcome the vendor documents for its closed reader and checker APIs
(error codes, validation results, such as `ValidateVirtualHardDisk`), read page by page; what none of them states is `unobserved`.

## 4. Elaborate against the traces (10 to 15 records per unit)

Each unit fills the record fields of record-format section 2 for 10 to 15 stubs of one area, from its packet: the stubs, the trace
sections they name and those of the area, the rules sections, and the source excerpts. It adds no IDs: a scenario it finds without
a stub goes in its summary as a lead and becomes a stub by the same route as a cross-area reference. A stub whose tool or reader
has no trace yet waits for its trace unit.

What matters most:

- **`build`.** How Phase 2 makes it (record-format sections 4 and 5): the writer and options and the era, or the field edit with
  exact offsets from the anchors, a reference for an allocator-placed structure, and `checksum` always. Every route reaches the
  form in `scenario`. A form no writer produces is still a case (`reader-only`, built by a field edit) or an invariant:
  record-format section 8.
- **`requires` / `excludes`** with option keys from the recipe lists, settings only (record-format section 6); `variants` in the
  machine-readable shape, never a varied setting pinned in `requires`; `files`, `device`, `reader_parameters` and `lookup` where
  they apply.
- **`expected`**: what the reader traces say the reference reader and checker do, in the words of record-format section 7 for this
  file (never `not-detected` in a case), or `unobserved`.
- **Past forms.** When code or documents say "in the past we did X" (a compatibility branch, a legacy flag, a fallback for old
  volumes) and no writer in `writers` still produces it at its latest release (record-format section 2), record the past form and
  the current form, linked by `supersedes` / `superseded_by`, the past one with an `older:` era. A form the latest writer still
  writes is live, however deprecated.
- **Version-dependent items** (a changed default, a removed option, a migration) go as a line to `.corpus-work/<fs>/ledger-candidates.jsonl` for the
  version survey.
- **`confidence`** honestly: `sourced` or `hypothesis`. A scenario without a source is still recorded.

**Check while writing.** Before `DONE`, the unit asks of each record, against the trace sections, and fixes what fails:
- **every step of every route**, the parent and base creation steps included and prose steps too: each guard, default and
  parameter rule holds for this record's options, `requires`, `variants` and the defaults they pull in; the result is the form the
  record names, not a neighbour (one extent where the case wants an empty root);
- **field edit:** work out the layout after the edits, starting from the base layout, and check it against every layout rule of the
  format (no overlap, alignment, bounds, file length, checksums to recompute), not only the rule the record is about. Every edit and
  every break names its exact target (block, offset) in its base; a range or a prose target ("data block N, N at least 2") fails;
- **every number** the record states (in `how`, `notes`, `also_breaks` too) against the base layout and the defaults, and every value
  it leaves open ("any multiple of 1 MB", "below L") against the layout rules' bounds;
- **`expected`** follows, branch by branch, from the reader traces for the image this build makes; a claim the traces cannot settle
  is `unobserved`, not guessed.
Write out the worked numbers of every route (blocks written, what a punch or split leaves, a size at a threshold) in `log.md` for
the re-review to recompute. If no tool can make the form, make it a field-edit build. Never conclude that no writer makes a form
because the traces do not show one: a path the traces do not cover is `unobserved`. A form any trace shows and no record covers goes
in the summary as a lead. The summary counts, per record, `ok`, `fixed` or `unbuildable: <why>` (the list goes to `results.tsv`).

## 4b. Check records written before their traces (rerun path)

Records elaborated before their trace existed (an older run, a trace added or corrected since, a record of corpus-invariants or the
version survey whose tool was traced later) are brought up to date by check units (`fix` units, Sonnet, 10-15 records of one area):
step 4's check on the records as they stand. The set is those records plus every base they start from, whatever its area. Order the
units so a base is checked before the records built on it, or give each unit the bases finished units changed. A record that fails
is fixed in the unit's `out.jsonl` (changed or replaced route, added `requires`, moved edit, corrected `expected`), or turned into a
field-edit build. The driver queues a check unit as `fix` with a `given.jsonl` of its records only, never the whole catalog file; the
per-record results go to `results.tsv`, which the driver does not overwrite. A first run on a new format does not need this step.

**After each wave** of step 4 or 4b, `wave.py --step <step>` merges the wave, commits it, runs `sibling-scan.py catalog/<fs> --since
<the wave's base commit>` (records that still carry text a fix removed from another; the hits go to the next wave's units, or one
unit after the last wave, to fix or clear in one line each) and draws the wave's re-review sample.

## 5. Partition each object's variation (one unit per object)

This step is the completeness criterion: transcribing the sources misses the forms where readers fail. After elaboration, one unit
per object (record-format section 11: the fixed dimensions, the boundary rule and a worked example; `rules.md` section 6: the
objects and granularity) writes the object's
rows to `variation/<object>/rows.tsv`: its member structs, then every dimension with its classes or an `n/a` reason, each class with
a case, an invariant or an `out-of-limit` invariant. A class with no ID yet gets a new stub, elaborated as in step 4. Each class
goes where record-format section 8 puts it.

`variation.py` assembles `catalog/<fs>/variation.tsv` and reports objects missing a dimension, `n/a` rows without a reason and
classes without IDs; those go back to the object's unit as a fix. Review of this step asks the completeness question directly.

## 6. Interactions (one unit per shared resource)

A feature that applies to several kinds of object is one set of cases with `applies_to`. A separate interaction case exists only when
combining two features changes the on-disk form or the logic to read it: they share a field, a fixed-size area or a pointer. From the
struct-field anchors, find the fields more than one area touches, and give each such shared resource to one worker.

## 7. Map every on-disk anchor key

`catalog/<fs>/map.tsv` (columns `list key cases not_relevant_reason`) maps each key of the on-disk lists to case IDs, or to a
reason. Many keys share a case: a field of plain data maps to its representative case, an enum value the reader does not branch on
to the representative. `unmapped-anchors.py` reports the keys left, joining on the full key. For each list with unmapped keys, one
worker maps each key or writes the missing stub. Repeat until the report is empty.

## 8. Source coverage: a recall aid

Source coverage is not the measure of completeness (step 5 is); it finds structures and meanings the other steps missed. Every file
under the `paths` is triaged once, and nothing is set aside by a rule fixed in advance, test suites included:

1. `coverage.py --logs .corpus-work/<fs>` lists every file under `paths`, marked read (a worker log's `READ` line) or pointed to.
2. `triage-uncovered.py` greps each uncovered file for the names of structures, fields, flags and enum values from the on-disk
   anchors, and for block I/O calls. Flagged files go to reading.
3. A Haiku unit per directory skims the unflagged files by name and first lines, and sets aside those that cannot affect the on-disk
   format (build glue, translations, man pages, harness code, in-memory-only code). Anything unsure goes to reading. Set-aside rows
   go to `sources-skipped.tsv`.
4. A Sonnet unit per reading group of about 10,000 lines reads the flagged files, adds stubs (elaborated as in step 4), and adds any
   object or class it finds to step 5.

## Review

**Steps 4 and 4b** have no review batch and no settle: the record is checked against the traces while it is written. What checks
them:
1. the in-unit check (step 4);
2. the re-review (conventions section 0, "Review rounds"): the step's first wave is re-reviewed whole, on Sonnet with the same
   questions and the same trace sections, each record's before and after side by side and the unit's worked numbers recomputed.
   Its correction rate (records corrected over records re-reviewed) decides the rest: below 10%, later waves are sampled (one unit
   in four, a few records each; a unit whose sample shows errors is re-reviewed whole); 10% or more, fix the brief or the traces
   and re-review the next wave whole too (`wave.py --whole`). Errors go back as a `rework` fix unit, not as disputes;
3. corpus-audit, which measures what is left.

**Steps 2b, 3 and 5 to 8** have the same shape: the unit's completeness check (for step 3 and 5, "could a real image fall
outside every class listed here", record-format section 11), then the re-review of conventions section 0. Later changes are fix
units; no area is redone.

## Done means

The completeness criterion comes first: every object has its rows in `variation.tsv`, every class there names a case or invariant,
and the review of each object answered "no" to "could a real image fall outside every class listed here?" (or its yes became a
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
  section 2)

A step that reached its budget first is not done: the report says so, with what is left.

## Rerunning

1. Update `sources.json`; run `fetch-sources.sh --fs <fs>`, `follow-includes.py` and the anchor scripts, and diff the lists against
   `map.tsv` by key. One worker checks `writers` in `sources.json` against the new sources.
2. Enumerate stubs for the unmapped keys and for the areas whose source changed; trace the changed tools and readers (step 3b),
   elaborate the new stubs (step 4), and bring the records whose traces changed up to date (step 4b).
3. Add new cases at the lowest free number of their prefix and retire what is wrong; the run ends with `renumber.py`
   (conventions section 2).

## Report

Before the run ends, paused or not, bring `catalog/<fs>/README.md` up to date (conventions section 1): Format, Current as of (only
when the checks pass), State, Known gaps, For the next phase, and a Features line for every case feature prefix. Rewrite the
sections, never append; no earlier runs, rounds or amendments (git has them). A run that cannot finish still updates State and
Known gaps, so the next run can resume from the repository alone.

Questions for the user go to the user as soon as they arise, not into the repository.

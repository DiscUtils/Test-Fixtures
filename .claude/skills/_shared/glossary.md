# Corpus glossary

The one place the corpus's words are defined. `DESIGN.md`, `conventions.md` and every `corpus-*` skill use these meanings; where a
document needs more detail it points here and adds it, it does not redefine. A term with two meanings in use today is marked
**Open** with both meanings until the user decides.

**Record vocabulary is not defined here.** The fields of a case and an invariant, their allowed values (statuses, reader and
checker words, `checksum`, retirement reasons), past forms, placement and writer roles are defined once, with the test for each
value, in [record-format.md](record-format.md); the rows below name a word and point to its section. The fixture's files are
defined in [fixture.md](fixture.md).

## Phases

| Term | Meaning |
|---|---|
| Phase 1: Discover | Read the sources; write the catalog (cases, invariants, writer recipes, ledger, variation table). Spends its effort on recall. Ends with the ID compaction (`renumber.py`). Rerun against newer source versions; never finished for good |
| Phase 2: Build | Plan the fixtures (a base fixture of the format tool's defaults, topic fixtures, volume-wide state fixtures, gap fixtures), build each through the logger, tally it, record its view and dump with the official reader, checker and debug tool, and replay its log, until every case is held in a fixture or on the not-covered list. Where truth is established; ends with the fixture set |
| Phase 3: Consume | Run a parser (DiscUtils) against the fixtures; record deviations. The only parser-specific phase |

## What is tested

| Term | Meaning |
|---|---|
| Feature | A capability of the format: extents, inline data, a differencing disk. Groups cases; not itself tested |
| Case | A catalog record: one on-disk form a reader must handle, with an ID (`EXT4-SYMLINK-004`). The unit of coverage. Names a form, never an operation. A fixture covers many cases |
| Form | What a case describes: the bytes and structures as they sit on disk. "Scenario" is the one-line text of a case's form (the `scenario` field); in prose, use case or form |
| Past form | A form no writer produces at its latest release; still a case, still built (record-format section 2) |
| State | A condition a whole image is in: clean, dirty journal, orphans present, mid-migration. A fixture holds exactly one |
| Invariant | A rule every valid image obeys (a field range, a checksum, a non-overlap); its record is in record-format section 3 |
| Break | The targeted edit that violates an invariant, applied to a copy of a base form; how Phase 2 makes the failure fixture (record-format section 4) |
| Variation | The ways an object can differ (name length, casing, directory format). `variation.tsv` lists them per object with the cases that cover each value; completeness is judged against it |
| Variant | A setting whose every value must appear in some fixture (the `variants` field, record-format section 6) |
| Reserved group | The reserved or unused fields of one structure, taken together: one record per group |

## Who acts

| Term | Meaning |
|---|---|
| Origin driver | The authoritative implementation of the format: the Linux kernel for a Linux filesystem, Windows for a Windows-only format |
| Writer | A program that produces forms. Its roles, and why a debugging tool is never one, are in record-format section 9 |
| Reader | A program that reads images. The reference reader decides where a form nobody writes goes (record-format section 8) |
| Checker | The format's consistency checker (e2fsck for ext4). Its verdict on one repair run gives its word (record-format sections 7 and 10) |
| Parser under test | The reader being tested in Phase 3 (DiscUtils). Never a source of truth |
| Oracle | A tool independent of the parser under test that reports what an image holds: the origin driver for the view, its debug tool for the dump |
| Era | When a form appeared or stopped: `latest`, or the older writer and release that still produces it |

## How things are placed

| Term | Meaning |
|---|---|
| Placement | Deciding whether a form is a case or an invariant (record-format section 8) |
| Tolerated | Accepted by both the reference reader and the checker; a case (record-format section 8) |
| Reader-only | A case no writer produces (or none creates); built by a field edit (record-format section 2, `status`) |
| Invariant by transitivity | A form that fails only below the format (e.g. at the block device); still an invariant (record-format section 8) |
| Home | The fixture whose build aims at a case (its log's `cases_introduced`): the base fixture when the format tool's defaults can hold it, else the topic fixture of the option or state it needs (corpus-build, "Where a case goes"); the checklist's `home` column |
| Packing | Placing cases into fixtures greedily: a case joins the first fixture it clashes with nothing on (corpus-build section 1) |
| Clash | Two cases that cannot share a fixture: conflicting settings, files or eras, or an observation of one that would cover the other's |

## What is made

| Term | Meaning |
|---|---|
| Catalog | `catalog/<fs>/`: cases, invariants, writer recipes, ledger, variation table, writers, rules, sources. The output of Phase 1 |
| Catalog README | `catalog/<fs>/README.md`, the catalog's one living document: format, Current as of, State, Known gaps, For the next phase, and the feature registry (one line per feature prefix and invariant area). Every skill that changes the catalog updates its sections |
| Current as of | The source versions a catalog is complete for, in its README. Phase 1 is never finished for good; this line is what "done" means |
| Rules file | `catalog/<fs>/rules.md`: the frozen scope and format-specific rulings for one format, naming the record-format version it follows, and the registry of scoped view keys |
| Record format | `_shared/record-format.md`: the one source for the record, its vocabulary, placement and the general rulings, versioned |
| Ledger | Version-survey records: format changes over time and what each decides (e.g. "older driver needed") |
| Image | One file holding one disk, volume or container: `<slug>-img<N>.<ext>` (fixture.md section 1) |
| Fixture | One built scenario, named by its slug: one or more images plus its sidecar files, in `images/<fs>/`. The product of Phase 2 |
| Slug | A fixture's name, `<catalog>-<configuration>-<content>`, never renamed once committed |
| Base fixture | The one fixture per catalog made with the format tool's defaults (ext4: `mkfs.ext4` with only the fixed label, UUID and hash seed); home of every case the defaults can hold |
| Topic fixture | A fixture that changes from the defaults only what one option, option set or volume state needs (journal mode, encryption, bigalloc, a block size, an old revision, a dirty journal); its build aims only at cases the base cannot hold |
| Gap fixture | A fixture built for forms the coverage report (`checklist.py report`) shows no fixture holds |
| Large fixture | One fixture per configuration holding many cases that share it, mostly file-level ones (the per-case route) |
| Tail fixture | A small fixture for one unique scenario: a state, a core structure, a case that clashes with everything (the per-case route) |
| Scratch image | A throwaway image made in Phase 2 to try a trigger and proof, or to isolate a failing case. Never shipped |
| Subject / control | The object with the case, and the nearest ordinary object without it; the proof must pass on one and fail on the other |
| Trigger | The script that creates a case's form (`triggers/<CASE-ID>.sh`) |
| Proof | The script that shows the form is on disk, from a dump, not from side effects (`proofs/<CASE-ID>.sh`) |
| Proven | Status of a case whose proof and comparison passed in its fixture. Other statuses: `hypothesis`, `reader-only`, `could-not-trigger`, `not-relevant`, `retired` |
| Format configuration | One set of format-time options (block size, feature flags), the `configuration` part of a slug |
| Metadata-only image | An image of a huge geometry with file data dropped (`e2image`, `xfs_metadump`) |
| Prepare | The step that makes a fixture's base: format, mount, create `/cases`, sync, unmount, all logged |
| View | `<slug>.view.jsonl`: what the mounted origin driver reports after loading the image, one line per entry; the logical contract a parser is tested against |
| Dump | `<slug>.dump.txt`: the origin's own debug tool output, raw; the structural view and the second oracle |
| Manifest | `<slug>.manifest.json`: the fixture's index: images with roles, sizes and SHA-256 (the only image hashes), views and dumps with the dependency that made each, the tally, the external tools |
| Expect | `expect` in the manifest: what a right reader does with the disk, one entry for each case or break it was built for (fixture.md section 3.1); generated by `expect.py`, corrected in `catalog/<catalog>/expect.tsv` |
| Tally | `<slug>.tally.json`: the dump tools' facts (`<catalog>:<structure>.<field>`) and, per case, where the fixture holds it (`at`, `count`, `file` when not the image, a proof's results) |
| Fact | One value the tally reads or computes from the dump tools, named `<catalog>:<structure>.<field>` (`ext4:inode.flag.extents`); listed in `catalog/<catalog>/facts.md`, generated from the format's tally part |
| Case rule | The expression over facts that says a fixture holds a case (`catalog/<catalog>/case-rules.tsv`); `tally.py rematch` recomputes a tally's cases from its stored facts |
| Schema | the JSON Schema of a sidecar format in `schemas/`, named by the sidecar's `$schema`; changed first, before the writers |
| Build record | `<slug>.build.json`: the external tools that made the image and the merged action log (each entry with its timestamp, machine role and `cases_introduced`); the recipe, and the one file of a fixture that cannot be made again |
| Regenerate | Write a fixture's derived files again from its image and build log: tally, view, dump, manifest, keys file and the readme's facts (`regen-fixture.py`) |
| Placeholder | A name a log or sidecar writes instead of an absolute path of the machine that built it, followed by a relative path: `$REPO` (the repository checkout), `$WORK` (the build's scratch folder for the fixture), `$MOUNT` (where the volume under build is mounted), `$TOOLS` (the pinned tools' install root). Their meaning per machine role is in fixture.md section 11 |
| Unlocked fixture | `<slug>-unlocked`: shares an encrypted fixture's image and is observed with its keys file loaded (fixture.md section 9) |
| Image store | `images/<catalog>/` of the main checkout (or `$CORPUS_IMAGE_STORE`), git-ignored: where the images live, never in git |
| Logger | `fixture-log.py` and `fixture-log.ps1`: record every command and note into the build record |
| Observation | What the observe script saw on the origin's host: per case present or not, the reader and checker words, the oracle's disagreements; a work file, input to `compare.py` |
| Not-covered list | `catalog/<fs>/not-covered.md`: cases left out of every fixture, with the reason; a person reviews it |
| Deviation | A recorded, known difference between the parser under test and a view |

## Recipe and build

| Term | Meaning |
|---|---|
| Build method | How a case is made: by a writer, or by a field edit (debugging tools included) |
| Field edit | A build that writes exact bytes at exact offsets into a base form (record-format sections 4 and 5) |
| Route | One way to build a case: an entry of `build` (record-format section 4) |
| Writer recipe | An operation that is not a case (resize, convert), kept in `writer-recipes.jsonl` |
| Build | Phase 2's work, building cases into fixtures; the record's `build` field is how one case is built |

## Running the work

| Term | Meaning |
|---|---|
| Orchestrator | The session that runs a `corpus-*` skill: writes briefs, runs the queue, asks the user; never rules and never reads raw sources |
| Worker | A subagent with one bounded unit, its brief and its own folder |
| Unit | One bounded piece of work for one worker |
| Round | One pass of produce, review and fix over a set of units |
| Open entry | A question on a record (`open`) that only the user or a dispute settles; no "Current as of" line is written while any remain |

## Auditing

| Term | Meaning |
|---|---|
| Audit | Phase 1's last step before the ID compaction (corpus-audit): independent agents attack the finished catalog from the sources and report only what is wrong or missing |
| Auditor | A worker of one wave with one starting point; reports findings, never fixes |
| Wave | One round of auditors seeded together, checked, judged and fixed before the next |
| Starting point | What makes auditors differ: their material (source slices or records), lens, reading order and name |
| Slice | A piece of one source file (up to about 1,500 lines, cut at a heading or blank line) given to a source auditor |
| Lens | The angle an auditor attacks from (a fuzzer author, a historian of versions, an image-builder) |
| Twin | An auditor of the first wave given exactly another's slices with a different starting point; twins' overlap is a first estimate of what auditors miss |
| Wave limit | The number of whole-catalog audit waves after which Phase 1 is "accepted at the wave limit" (`rules.md` section 0, default three; corpus-audit) |
| Finding | One claim that the catalog is wrong (`wrong`), lacks a form (`missing`) or misstates a specification (`silent`), with a verbatim source quote |
| Group | Findings of several auditors about the same problem, judged once |
| Judge | The Opus worker that rules on a group: confirmed (major or minor), rejected, or spec-silent |
| Major finding | One that would change a test: offset, size, value, version, placement, writer, option, build or expected behaviour wrong, or a form missing |
| Sampled audit | A judge's verdicts on a random, stratified sample of one round's changes, giving the round's error rate with an interval |

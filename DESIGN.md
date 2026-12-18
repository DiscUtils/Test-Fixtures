# Filesystem conformance corpus: approach and pipeline

4 December 2026

## Purpose and scope

The goal is a set of filesystem disk images, each with a machine-readable description of exactly what it contains, that any filesystem parser can be tested against. DiscUtils is the first consumer, not the only one.

DiscUtils was ported from .NET Framework to .NET Core, and its current unit tests are thin. They do not tell us whether DiscUtils reads a filesystem the way the filesystem's own driver does, and they do not protect a refactor from silently losing or inventing data. This corpus is meant to fix both.

### What it gives us

- **Parity with the original filesystem.** For each image we know what the real driver sees. Any difference between that and what DiscUtils reports is a concrete, listable gap.
- **Safe refactoring.** Once DiscUtils' output for an image is recorded, any later change that alters that output is caught.
- **A seed set for mutation fuzzing.** Valid images that exercise every feature are the best starting point for a fuzzer.
- **A check on the write path.** The same tooling, run in reverse, can verify images that DiscUtils writes.

### What it is, and is not

Strictly, this is a conformance corpus with an independent oracle, not fuzzing. Fuzzing mutates inputs and looks for crashes. This corpus holds valid images produced by real drivers, and asks whether a parser reads them correctly. The two complement each other, and fuzzing is covered at the end of Phase 3.

### Filesystems in scope

The approach is meant to work for any filesystem: ext2, ext3, ext4, Btrfs, XFS, NTFS, FAT, exFAT and others. Each filesystem gets its own catalog and fixtures. The pipeline and the fixture format are shared.

### Terms used in this document

All terms (case, invariant, image, fixture, writer, reader and the rest) are defined in one place:
[.claude/skills/_shared/glossary.md](.claude/skills/_shared/glossary.md). This document uses them with those meanings. Three
matter everywhere:

- **Image:** one file holding one disk, volume or container.
- **Fixture:** one built scenario, named by its slug. It holds one or more images plus its sidecar files.
- **Case:** a catalog record. A fixture covers many cases.

## Principles

Four principles drive every later decision. Where a phase has to make a trade-off, it is resolved by going back to these.

### 1. Features first, with no regard for the parser

Test cases are derived from what the filesystem can do, never from what DiscUtils happens to implement. A case exists because the filesystem has the feature, whether or not any parser supports it today.

Features are discovered from three sources:

- existing knowledge of the filesystem
- its documentation and on-disk format specifications
- the source code of the origin driver and its tools, where available

Images must exercise both features and their states. A half-applied journal is as much a test case as a symlink is.

### 2. Origin built

Every image comes from the true driver for its filesystem. Linux produces all ext4 images; Windows produces all NTFS images. No image is ever written by DiscUtils or any other third-party implementation, because that would test one guess against another.

- **Driver version.** The latest version is the default. Older drivers are loaded where the version survey finds a structure the newest driver no longer writes, a volume the newest driver migrates on mount, or a change that is not forward compatible. See Versions and format evolution.
- **Manipulation is a last resort.** Some states cannot be reached by official means, for example an interrupted operation. In those cases an image may be altered after the fact, as lightly as possible, and the build record must log exactly what was done.

### 3. As few images as possible

Every extra image adds test-suite complexity and storage. An image can be gigabytes in logical size, even when mostly empty.

- One image can hold one of every file type, name type, directory type, tree depth and so on. Most cases coexist happily.
- Some features or states are mutually exclusive. Those get their own fixtures, and each of those should be the smallest reproduction that still shows the feature.

### 4. Manifests from an independent source

An image may be impossible or expensive to revisit. Producing it can need a specific operating system, a specific version, or hours of work. So each fixture ships with a description that lets a test decide, with no access to the origin system, whether a parser read the image correctly.

The description has two parts:

- **How it was made.** The build record: the sequence of operations, this command, then that one, this file created, that one removed. Reproduction should be possible, even if we rarely do it.
- **What it holds.** The view: the complete list of objects and their attributes as the origin driver sees them. The contract is: you should find exactly these files, directories, names, attributes and security descriptors, and nothing else.

Two things make the second part hard, and the fixture format (Phase 2) is designed around them:

- **Choosing what to describe.** Short of dumping every structure to text, any view is a selection. A plain file listing lacks sizes. Add sizes and it still lacks SDDL strings on Windows, or symlink targets, or extended attributes. The schema has to be able to grow without invalidating what was captured earlier.
- **Independence.** DiscUtils cannot be the source of the view. The description must come from the origin driver or from tools that are independent of the parser under test.

## Pipeline overview

The work is a pipeline of three phases. Each phase produces one artefact, and the next phase consumes it.

```mermaid
flowchart LR
    V([New driver version]) -. rerun, append cases .-> P1
    P1["1 Discover<br/>Scenario catalog, failure scenarios, version ledger; IDs compacted"] --> P2["2 Build<br/>Fixtures + not-covered list"]
    P2 -. compare fails: fix the case, rebuild the fixture .-> P2
    P2 --> P3["3 Consume<br/>Deviation list + snapshots"]
    P3 -. unreached parser code or unexplained structure: a missing case .-> P1
```

Solid arrows are the forward flow; dashed arrows are feedback. Phases 1 and 2 are parser-independent; Phase 3 is per parser.

| Phase | What it does | Artefact | Nature of the work |
| --- | --- | --- | --- |
| 1. Discover | Find every scenario a reader can meet, from the sources, with enough structure to build each one | Scenario catalog, one per format: cases with build recipes, a variation table per object | Research-heavy, rerunnable; recall matters most |
| 2. Build | Plan the packing, prepare, build with logging, observe, compare, fix and rebuild, until every case is proven or on the not-covered list | The fixture set, the case records' observed behaviour, the not-covered list | Mechanical, iterative; a person reviews the not-covered list |
| 3. Consume | Run a parser against the fixtures and compare with their views | Deviation list and snapshots | Per parser; DiscUtils first |

**Phase 1 discovers; Phase 2 builds and establishes the truth.** Every fact the corpus finally asserts about a case comes from Phase 2's observation on a running system. A Phase 1 error is therefore cheap (Phase 2 builds the case, observes and corrects it), and a missed scenario is expensive (nothing downstream finds it). Phase 1 spends its effort on recall, and is exact only where Phase 2 runs a record as written: field-edit offsets and sizes, option keys, the files an image consists of.

Phase 2 is one loop because building a case, packing it, describing the result and checking it are not separable: a trigger can run without error and still not produce the structure it was meant to, and only the observation of the built fixture shows it. Packing is where the "as few images as possible" principle is enforced.

### Feedback loops

The pipeline is not one-way. Three loops keep it honest:

- **Inside Phase 2.** Compare shows a case did not materialise in its fixture, or behaved otherwise than expected. The case is fixed and the fixture rebuilt.
- **Phase 3 back to Phase 1.** Parser code that no image reaches, or a structure in an oracle dump that no case explains, points to a missing case in the catalog.
- **A new driver version back to Phase 1.** The catalog is rerun against the new version. Only new cases flow through the later phases; existing images stay as they are.

### Phases 1 and 2 are parser-independent

Nothing in Phases 1 and 2 knows about DiscUtils. Their output is a general dataset. Phase 3 is the only place a specific parser appears, which is what makes the corpus reusable.

## Phase 1: Discover

Phase 1 produces the scenario catalog: a numbered list of every form a reader can meet on disk, each with a build recipe and pointers to where it comes from. It is a research step, designed to be rerun. Its goal, that no image in the wild falls outside the case set, and the limit of that goal are stated once, at the top of `.claude/skills/_shared/conventions.md`. Completeness is judged per object a reader resolves (a directory, an inode, a log), by a fixed set of dimensions of variation, each partitioned into classes with a case or an invariant; the dimensions and the boundary rule are in `.claude/skills/_shared/record-format.md` section 11.

Cases come from on-disk meaning, not from what a tool can set: one case per value class a reader interprets differently, a representative plus edges for plain data, and a case per enum value only where the reader branches on it. Tool options, mount options and configuration are build recipes for those cases.

### Number cases, not features

"Extents" is a feature, but it is too coarse to cover. What has to be covered is each distinct form it takes on disk. The catalog therefore has three levels:

- **Feature.** A named capability, e.g. `EXT4-EXTENTS`.
- **Case.** One specific form of the feature, e.g. `EXT4-EXTENTS-003`, "extent tree of depth 2 or more". Cases are the unit of coverage. Everything downstream refers to case IDs.
- **State**, where applicable. A condition that cuts across features: clean, mid-transaction, orphaned, marked as having errors.

As an illustration, the extents feature would break down into cases such as:

- extents stored in the inode itself (tree depth 0)
- tree depth 1
- tree depth 2 or more
- an unwritten (preallocated) extent
- an extent located beyond block 2^32

### IDs are consecutive, and fixed from Phase 2

Phase 1 is never finished for good: each catalog's README says which source versions it is complete for ("Current as of"), and a later run against newer releases updates it. Phase 1 always produces consecutive IDs per feature and reuses freed numbers. It ends with a compaction script, `renumber.py`, which deletes retired records outright, numbers each feature's live records 001 to N, rewrites every reference and removes links to deleted records. No id-map is committed; git history keeps the old records. From the start of Phase 2, IDs are fixed: fixtures, triggers and deviation lists reference them (user decisions A1 and A2, 12 December 2026).

### What each case records

A record is structured where a script or Phase 2 consumes it, and prose everywhere else. The full schema is in `.claude/skills/_shared/record-format.md` sections 2 and 3.

| Field | Content |
| --- | --- |
| ID, area, scenario | ID (fixed from Phase 2), the owning discovery area, one line naming the on-disk form |
| Build | How Phase 2 makes it: a writer with its options and era (latest, or which older writer), or a field edit with exact offsets on a named base form |
| Requires, excludes | Format options and other cases it depends on or cannot coexist with |
| Expected | What the reference reader and checker do, in a fixed vocabulary (reads as valid, refuses, uses a redundant copy, ...), and what a correct reader exposes; soft in Phase 1, observed in Phase 2 |
| Files, device, reader parameters, lookup | The image's files by role, the device geometry, the reader's choices, and name-lookup vectors, where they matter |
| Confidence | Observed (on a running system, Phase 2), sourced (a source states it), or hypothesis (inferred) |
| Pointers | Where it comes from: file and line, spec section, commit, anchor key. Leads, not proofs; empty only for a hypothesis |
| Status | Hypothesis, reader-only, proven, could not trigger, not relevant, or retired, with a reason (retired records are deleted at the end of Phase 1) |
| Applies to, interacts with, supersedes | Placement, real interactions, and past and current forms |
| Notes | Prose: rationale, history, what a reader gets wrong |

Phase 2 adds the trigger, the proof and the observed behaviour. A case is not finished until it has both a trigger and a proof: a case that cannot be triggered cannot be built, and one that cannot be proven cannot be counted as covered.

The requires and excludes fields are what make the packing possible. Examples: `bigalloc` excludes certain block sizes, and `inline_data` requires a minimum inode size.

### Completeness check

Research on its own gives no signal about what it missed. Three mechanisms give one:

- **The variation table.** Per object, every dimension of variation partitioned into classes, each with a case or an invariant. Review asks of it: could a real image fall outside every class listed here?
- **Anchor lists.** On-disk lists extracted mechanically from the sources: feature flag bits, inode flags and file types, struct fields, enum values, extension points, and a specification's layout rows. Every item maps to a case or is marked "not relevant, because...". Tool options, mount options and ioctls are extracted too, but only as build-recipe vocabulary and recall hints; they are not mapped row by row.
- **Two independent enumerations.** Each area is enumerated twice, sliced differently, and the two are unioned; the difference measures recall. Source coverage, every file triaged once, is a further recall aid.

### Rerunning

The catalog records the exact sources it was built from: kernel tag, tools version (e.g. e2fsprogs), documentation commit. A rerun against a newer version then does three things:

1. Regenerates the anchor lists at the new version.
2. Looks only at anchor items that are unmapped, plus the changes to the driver's source directory since the recorded version.
3. Adds new cases. Existing cases are never rewritten, only retired.

The same rerun mechanism handles cases that were simply missed the first time. They are added as new IDs, and they flow through Phase 2 like any other new case.

### Overlapping features

Many features apply to several kinds of object. Extended attributes can sit on a file, a directory or a symlink. Listing every combination as its own case would multiply the catalog without adding information, so overlap is handled in three parts.

- **A case belongs to one feature and declares what it applies to.** The extended attribute cases live under the extended attribute feature only. Each has an "applies to" field listing the kinds of object it can sit on. There is no separate symlink-xattr, directory-xattr and file-xattr case.
- **The cross product is a placement rule in Phase 2, not more cases.** The packing guarantees that every pair of feature and object kind appears at least once somewhere in the corpus. This costs a few extra objects in the large fixture and no new IDs. Because the view lists every object with all its attributes, the pairing is checked by the ordinary conformance comparison.
- **An interaction becomes its own case only when the on-disk form or the reading logic changes.** The test is whether the two features share a resource. Such a case records "interacts with", pointing at both parents.

For ext4 the shared resources are few and can be listed:

| Shared resource | Who competes for it | Resulting interaction cases |
| --- | --- | --- |
| The 60-byte `i_block` area | Extent tree, block map, fast symlink target, inline data | Already separate cases per use |
| The inode's extra space | In-inode xattrs, inline data overflow (stored as an xattr), extra timestamp fields | Inline data plus other xattrs in one inode; an xattr pushed out to a block because inline data took the space |
| Block count field | Data blocks and the xattr block | A fast symlink that also owns an xattr block |
| The xattr block pointer | Extended attributes and ACLs | An ACL and an xattr in one block |

A directory with an extended attribute shares nothing in that table, so it gets no case of its own. A fast symlink with an external xattr block does: a reader that decides "fast or slow" from the block count being zero will misread it.

Interactions are found from two mechanical sources: struct fields used by more than one feature, which the anchor lists already extract, and places where one feature's driver code branches on file type or on another feature's flag.

### Sources of cases beyond the driver

The anchor lists catch format features. Some cases come from elsewhere and need deliberate attention:

- **Names.** Maximum-length names, names that are not valid UTF-8 (ext stores bytes), unpaired surrogates (NTFS stores UTF-16 code units), names that differ only in case, case-folded directories, trailing dots and spaces, DOS 8.3 short names, reserved device names, names in the NTFS POSIX namespace.
- **Timestamps.** Before 1970, after 2038, the limits of the extended ext4 epoch bits, sub-second precision.
- **Numeric limits.** Maximum uid and gid, maximum link count, largest file size, deepest directory tree.
- **Sparse layout.** Holes at the start, middle and end of a file; files that are entirely a hole.
- **States.** Dirty journal, orphan list, filesystem flagged with errors, interrupted resize, Btrfs mid-balance or with a log tree, NTFS with a dirty `$LogFile`.

## Versions and format evolution

Filesystems change over time, and a parser meets volumes written at every point in that history. The catalog therefore includes a version survey: where each filesystem records its version, what each value means, and which changes between versions produce cases of their own.

The survey is part of Phase 1. It is the step that decides when the latest driver is not enough and an older one has to be loaded to build an image.

### How drivers handle their own history

A driver that meets an older volume does one of four things, and each leaves a different trace on disk:

- **Reads old, writes old.** The old form is kept for as long as the volume lives.
- **Reads old, writes new.** Old structures stay where they are, and anything newly written takes the new form. The volume becomes a mix of both.
- **Migrates.** The driver or its tools convert structures, either automatically on mount or on an explicit command. Older drivers can often no longer read the result.
- **Refuses.** The driver has dropped support for the old form.

### Four ways a version is recorded

| Signal | What it looks like | Examples |
| --- | --- | --- |
| Volume version number | One number, or major and minor, in the superblock or a volume record | NTFS, ReFS, exFAT, XFS |
| Feature flag sets | Bitmasks that say which optional structures are in use, usually in three compatibility classes | ext2/3/4, Btrfs, XFS version 5 |
| Per-structure versions | A version inside one structure, independent of the volume | Journal or log format, inode version, checksum type, directory entry format |
| No signal at all | The format is the same on paper, but a newer driver makes different on-disk choices | Allocation strategy, when a structure is converted, changed format-tool defaults |

The three compatibility classes of feature flags carry real meaning for a parser, and each flag's class is recorded in the catalog:

- **Compatible.** A driver that does not know the flag may still read and write.
- **Read-only compatible.** A driver that does not know the flag may read, but must not write.
- **Incompatible.** A driver that does not know the flag must refuse the volume.

The last row of the table is the dangerous one, because nothing on disk announces the change. Test-Fixtures documents exactly this for NTFS: the version is 3.1 on every Windows build, yet the features available and the driver's on-disk choices differ per build.

### Where versions are stored

This table is a starting point written from memory. Confirming every row against the format documentation and driver source is the first task of the survey for each filesystem.

| Filesystem | Where the version lives | What it means |
| --- | --- | --- |
| ext2/3/4 | Superblock revision level and minor revision; three feature bitmasks (compatible, incompatible, read-only compatible). The journal superblock has its own version and its own feature flags | There is no single version. ext2, ext3 and ext4 are names for sets of feature flags. A volume is defined by which flags are set |
| XFS | Superblock version number (4 or 5) with feature bits; for version 5, four feature bitmasks including one for the log. Inodes carry their own version | Version 5 added metadata checksums and self-describing metadata. Version 4 is deprecated in current kernels |
| Btrfs | Three feature bitmasks in the superblock, plus a checksum-type field. No version number | Defined by flags. Some changes are migrations, such as the move from the original free-space cache to the free-space tree |
| NTFS | Major and minor version in the `$Volume` file: 1.2 (NT 4), 3.0 (Windows 2000), 3.1 (XP and later). `$LogFile` has a separate version in its restart area | 3.1 for over twenty years, so most real change is unsignalled driver behaviour. The log version does change between Windows releases |
| ReFS | Major and minor version in the volume header | Changes often. Test-Fixtures records 3.1 on Server 2016, 3.4 on Server 2019 and 3.14 on Server 2025. Windows upgrades a volume when a newer build mounts it, after which older builds cannot read it |
| FAT | No version field that matters. FAT12, FAT16 or FAT32 is determined by the cluster count | Variants are a matter of geometry, plus optional structures such as long names |
| exFAT | Revision field in the boot sector | 1.00 in practice |

### The version ledger

The survey's output is a ledger with one row per change in the filesystem's history.

| Field | Content |
| --- | --- |
| Change | What was added, altered or removed |
| Introduced in | Driver version and tools version |
| Recorded on disk as | Version number, flag and its compatibility class, per-structure version, or "not recorded" |
| Old form still writable by the latest driver? | Yes with which option, or no |
| Old form still readable by the latest driver? | Yes, read-only, or no |
| Migration behaviour | None, automatic on mount, automatic on first write, or explicit command |
| Cases | The case IDs this change gives rise to |
| Driver needed | Latest, or the specific older version that must build the image |

The ledger is built from sources that record history directly:

- the list of feature flags and the commit that introduced each one
- the driver's source history between release tags, restricted to its own directory
- release notes of the format tools, including changes to their defaults
- vendor documentation of version numbers, where it exists
- for closed drivers, observation: build the same recipe on two OS builds and compare the structure dumps

### Cases that come from versions

A change in the ledger can give rise to up to five kinds of case.

| Kind | What it is | How it is built |
| --- | --- | --- |
| Old form | A structure the newest driver reads but no longer writes by default | With the latest driver and an option if one exists; otherwise with an older driver |
| Mixed volume | Created by an old driver, then written to by a new one, so both forms coexist | Build with the old driver, continue with the new one |
| Migrated volume | Converted automatically or by command | Build old, migrate, and keep the image from before and after |
| Interrupted migration | A conversion cut off part-way | As a state, using the methods in Phase 2 |
| New form | A structure only the newest driver writes | Latest driver |

### When to load an older driver

For each row of the ledger, the questions are asked in this order:

1. Does the change alter bytes on disk? If not, there is no case.
2. Can the latest driver or format tool still write the old form through an option? If so, build with the latest. No older driver is needed.
3. If not, can the latest driver still read the old form? Then an older driver builds the image, and the latest driver can serve as a second oracle.
4. If the latest driver cannot read it at all, the older driver is needed both to build the image and to describe it.
5. Does a newer driver change the volume merely by mounting it? Then a mixed or migrated case exists, and the image from before the mount must be kept.

Anything flagged "new and different, possibly not forward compatible" lands in steps 3 to 5. That is the signal to load an older driver and produce images there.

Where the change is not recorded on disk at all, the only test is to build the same recipe on two driver versions and compare the physical dumps. A difference is a case; no difference closes the row.

### What this adds to the later phases

- **Packing.** The writer and its era are a clash next to format options: only rows that reach steps 3 to 5 earn a fixture, and where possible an old-form case is folded into an existing fixture built with an option.
- **Build.** The build environment must be able to run older drivers: older kernels in the build VM, and older Windows builds as VMs. The build record names the driver version.
- **Observe.** A fixture built by an older driver gets two views: by the driver that built it, and by the latest driver, on a read-only copy so that nothing is migrated. A difference between the two is itself a finding.
- **Consume.** A parser that reads a volume as the newest driver would, and one that reads it as the building driver would, are both defensible. As with dirty images, the parser declares which.

One question is left open here: how far back each filesystem's history is in scope. A cut-off version per filesystem keeps the ledger finite.

### Failure cases: a second Phase 1 artifact

The feature catalog covers what the driver writes. A reader also has to cope with volumes that break the format's rules. Counting bit
flips would give trillions of cases; almost every flip breaks one of a few hundred rules, so Phase 1 also produces
`invariants.jsonl`: one case per rule, with how to break it by a single targeted edit on a corpus image, and what the official
programs do when it is broken. The official driver's action (the Linux kernel for ext4, Windows for NTFS) is recorded per path
(read, write, mount) as one of: refuse the mount, mount read-only only, fail on access to the object, switch to read-only, log and
carry on, or not detect it; and with the mount option or setting it depends on. The checker's action is recorded as fix without loss, fix that discards data, report only, abort, or not
detect it; for formats that keep redundant copies, the reader may also fall back to a copy. Phase 1 points at the check site where it can; Phase 2 observes the behaviour.

The corpus records behaviour, not a reader policy. Whether a reader stops or carries on depends on what it is for: a recovery tool
reads as much as it can, a driver that aims to behave like the official one refuses where it refuses. A consumer derives its own
strict or lenient policy from the recorded facts. The rules are checked for completeness against lists extracted by script, such as
e2fsck's problem table and the driver's corruption-report sites. These failure images are the one place where editing bytes is the
point; the origin-built corpus itself never does it. Random bit flips stay with fuzzing in Phase 3.

### How history is found (revised after the first ext4 run)

Discovery works off "now", the newest driver, and nobody is asked which version to pin. Versions enter in three ways:

1. **Every case records which writer, and roughly which era, builds it** (the latest, or an older writer when the latest no longer writes the form). The era is coarse: enough to choose a build environment, not an exact release per claim.
2. **Past forms seen in today's code.** Where the current driver says "in the past we did X" (a compatibility branch, a legacy flag, a fallback for old volumes), both X and the current form become cases.
3. **Checkpoints.** The cut-off defaults to the first release that could write the format; a person may set a later one. The version-survey step reads the past forms and the version-dependent items found during discovery, derives the releases at which something changed, and reads only those releases, for only those changes, to describe the past forms. Their anchor lists are also diffed against today's.

The first ext4 run showed why: research on a single pinned release immediately met version-dependent forms (the xattr hash changed meaning in Linux 6.2), and had no place to put them.

Versions are mainline release tags for kernels and upstream release tags for tools. Stable and distribution branches are out of
scope, and back-ports are not traced: the corpus tests forms, not which build wrote them.

### Writers, and where a form goes (decided after the first ext4 run)

Writers have roles: reference writers (the format's own driver and tools, and predecessor drivers of the same format, such as ext3 for
ext4), common writers (peer writers whose forms a reader will meet), and the reference reader (whose behaviour decides where a form
nobody writes goes). A debugging tool's commands that build structures are writers; a manual field edit is a build method. DiscUtils
is never a writer of the corpus.

A form no writer produces goes by what the reference reader does with it: if the reader or checker refuses or repairs it, it is an
invariant; if the reader reads it as valid, it stays a case with status `reader-only`, built in Phase 2 by a field edit. A form is
retired only when no reader could meet it, never for lack of a writer.

Scope by default: every on-disk form a reader can meet, whoever wrote it, with crash, interrupted and corrupt states and migrated
volumes; formats that wrap or carry this one are separate runs, and a format's payload is opaque blocks; operations and invisible writer
behaviour are writer recipes for Phase 2, not cases; reserved fields are one invariant per field group.

### Recall over proof (decided after the second ext4 run and the VHDX run)

The second ext4 run cost 2.4 times the first, mostly on proving every claim from the sources (a verified quote per claim, a release per
claim, review rounds on whether a line says exactly X), while the cases grew only about 20% and the remaining problems were mainly
missing scenarios. So Phase 1 now spends its effort on recall and leaves truth to Phase 2:

- **Confidence, not proof.** A record says how its scenario is known (sourced, or a hypothesis) and points to where it came from. A
  scenario is recorded even without a source. Exactness is kept where Phase 2 runs the record as written: field-edit offsets and
  sizes, option keys, the files of an image.
- **Review asks what is missing and whether each record can be built.** A fixed pipeline per output: scripts check schema, links and
  that pointers exist; one small-model review; one settle; one re-review of what changed. Records are written against traces of the
  tools that build and read them, checked while written, and a sample of each wave is re-reviewed instead (SI-100). Anything still
  disputed goes to a person.
  There are no whole-area redos: every later change is a fix unit with an explicit list of records, checked by script.
- **A frozen scope.** A default scope implied by naming the format, a short pilot for exceptions, every scope question asked at once,
  then one frozen rules file. A budget per step ends a step that runs long, with an honest report.
- **Building is the final arbiter.** Phase 2 produces every case with the official programs and observes them.

## Phase 2: Build

Phase 2 turns the catalog into fixtures (user decisions of 12 December 2026). It builds every case with the official programs on a
running system, observes what the official reader, checker and debug tool make of it, and compares that with the case's expectation.
A case that fails is fixed and its fixture rebuilt. The observed behaviour replaces whatever Phase 1 expected. The phase ends with
the fixture set: every case proven in a fixture, or on the not-covered list with a reason.

It used to be three phases: construct and plan, build the images, describe them. They were one loop cut in three. Describing an
image is how the build is verified, and a planned image is only right once its cases have been seen in it, so planning, building,
describing and fixing now run as one loop that stops when nothing fails.

### The loop

1. **Plan the packing** from the catalog's `requires`, `excludes`, `variants`, files and eras.
2. **Prepare** each fixture's base in the pinned environment: format with the configuration's options, populate with deterministic
   content (steps tagged with case IDs), sync, unmount.
3. **Build with logging.** Run each case's trigger, then its field edits, with every action recorded.
4. **Observe** on the origin's host: load each image read-only on a copy, and write the view, the dump and the observation.
5. **Compare**, by script, each case's observation and claims with its expectation.
6. **Fix and rebuild.** A failing case is isolated for diagnosis, its trigger, proof or record is fixed, and its fixture is rebuilt.
   After a fixed number of attempts the case is `could-not-trigger` and goes on the not-covered list.

A format needs 50 to 100 fixtures, which is why observing and comparing are scripts and not an agent's reading.

### Packing: one large fixture and a long tail

Placement is greedy: a case joins a fixture only if it clashes with no case already on it, and otherwise opens a new one. Two cases
clash when their settings conflict (`requires` against `excludes`), when they need different files, devices, writers or eras, or when
one is expected to be refused or repaired, so that its observation would cover the other's. Each value of a case's `variants` is
placed as an item of its own.

The result is one large fixture per configuration with hundreds of cases, mostly file-level ones, plus a long tail of small fixtures,
each for one unique scenario: one superblock field that clashes with everything, one state, one broken rule. State and core-structure
cases (a journal, a superblock, a log) get a fixture of their own even when they could share one, because a fixture that mixes a core
element with many files is hard to debug. Isolating a case in a fixture of its own is only a diagnosis step, used when a case fails
in a packed fixture.

`pack.py` does the placement from the live records and writes the plan to `catalog/<fs>/packing.json`, which is committed: per
fixture the slug, the configuration (image size, the format command with every format-time setting explicit, mount options), the
cases and the variant value each holds. A rerun keeps the slugs. Each fixture's build record carries its configuration as a
structured object, and its manifest says which variant value each case holds.

This replaces the earlier plan of a kitchen-sink image, format variants chosen by pairwise covering, and micro-images: greedy
placement opens a new fixture exactly where a setting clashes, so configurations appear only where some case needs them. The overlap
rule stays: for each case that applies to several kinds of object, the large fixture holds one object of each kind.

**Metadata-only images for huge geometries.** Some cases need a very large filesystem, for example structures that only appear
beyond 16 TiB or beyond 2^32 blocks. These are captured as metadata-only images, which keep every structure but drop file data. A
20 TB filesystem becomes a few megabytes.

| Filesystem | Tool |
| --- | --- |
| ext2/3/4 | `e2image` |
| XFS | `xfs_metadump` |
| Btrfs | `btrfs-image` |
| NTFS | `ntfsclone --metadata` |

File data reads back as zeros, so content claims do not apply, and these are the filesystem's official tools rather than the driver
itself, a mild stretch of the origin-built principle. The fixture's readme says both.

### Prepare, and a logger instead of enforced tools

`prepare` builds a fixture's base in the pinned environment, then the triggers run and the field edits are made. Nothing forces the
build through a particular tool. Instead every action is logged, wherever it happens, by a portable logger: one Python file with no
dependencies, plus a PowerShell twin for Windows hosts and VMs.

- `log run -- <cmd>` records the command, its exit code, the host and the time.
- `log start -- <cmd>` and `log stop` record a process that runs across other entries (a VM waiting for a debugger, a FUSE mount):
  its command, start, end and exit code.
- `log note "..."` records a manual or GUI action.
- `log checkpoint` records the SHA-256 of every image file.
- Logs from VMs are merged back by time.

Agents are told to log every action. An image whose hash changed between two checkpoints with no logged action between them is
flagged by the fixture lint. The log goes into the fixture's build record.

### Recipe and environment

The script alone is not enough, because the result depends on the driver version.

- **The kernel is the driver.** For Linux filesystems a container does not pin anything useful, since containers share the host kernel. The build runs in a pinned environment with a recorded kernel version and a recorded version of the format tools.
- **A pinned kernel in a VM.** Linux filesystems are built and observed in a QEMU/KVM VM inside WSL that boots a pinned mainline kernel (v7.3 for ext4), with WSL's root read-only over 9p and the images as virtual disks (the `corpus-ext4-setup` skill builds it, `corpus-ext4` holds its runtime; user, 12 December 2026). The driver's own interfaces work there (statx, inode flags, FIEMAP), device mapper gives crash states, and `--gdb` stops the kernel for a debugger at a writer's cut point. The first ext4 fixture was built with LKL (the kernel as a userspace library, through FUSE), which lost birth times, inode flags and extent maps to FUSE; LKL is dropped (SI-102 superseded by SI-105).
- **Every format-time setting explicit.** The format command passes every setting the configuration names, and the tool's configuration file is pinned: mke2fs picks a 1 KiB block size for a 64 MiB image by its size-based defaults.
- **Windows filesystems.** NTFS, exFAT and ReFS images are built on Windows, in a VM, against a VHD or VHDX that is then converted to a raw image.

### Provenance, not bit-reproducibility

Two runs of the same build will not produce identical bytes. UUIDs, timestamps, hash seeds and allocation decisions vary. Some of this can be pinned (a fixed UUID, a fixed directory hash seed, explicit timestamps), but change time and allocation order cannot be fully controlled.

The committed fixture is therefore the artefact. The build record is provenance: the dependencies (tools with versions and pins),
when it was made, the cases covered, and the merged action log with its checkpoints. Any post-build field edit is a logged action
like the rest.

### Deterministic file content

File content is generated, not copied from anywhere. Each file's bytes are a function of a seed, the file's identity and the byte offset: `content = PRNG(seed, file id, offset)`. The generator is `tools/corpus/common/content.py`: byte `o` is byte `o mod 32` of SHA-256 over a version tag, the seed, the identity and `o div 32`; the identity is the file's path in the volume and the seed of a fixture is its slug, so nothing has to store a seed.

This has three benefits:

- The view needs only the seed, the length and the hole map. No file data is stored outside the image.
- Any reader can verify any byte range of any file, including multi-gigabyte ones, without holding a reference copy.
- Random-access reads across extent boundaries and holes become testable. A sequential whole-file checksum does not exercise those paths.

It also removes any licensing question about the content of the images.

### Producing half-applied states

States such as a dirty journal need the filesystem to be interrupted. There are semi-official ways to do this without hand-editing bytes:

| Method | What it gives |
| --- | --- |
| `dm-log-writes` | Records every write to the device and can replay up to any barrier. Yields a crash-consistent image at any chosen point. Used by xfstests and CrashMonkey |
| `dm-flakey` | A device that starts dropping or failing writes on a schedule |
| VM hard kill or block-device snapshot while mounted | The simplest route to an unclean image |
| XFS shutdown ioctl | Forces the filesystem down with the log unflushed |
| `debugfs` journal commands | Writes journal transactions into an ext image without replaying them. Part of the official e2fsprogs |
| A debugger break or a patched build at a writer's cut point | An interrupted operation at exactly the point a writer trace names (ext4, SI-102) |
| Windows VM hard power-off, or forced VHD detach | An NTFS volume with a dirty `$LogFile` |

Only where none of these reaches the required state is an image edited directly, and then the edit is a logged action.

### Pitfalls the build must handle

- **Delayed allocation.** Data and structures may not be on disk until a sync. The build syncs explicitly, and unmounts cleanly unless an unclean state is the point.
- **Thresholds.** Many structures appear only past a limit: a directory becomes an htree only when it outgrows one block; inline data applies only below a size limit. The trigger must cross the limit deliberately, and compare checks that it did.
- **Mounting changes the image.** Any later mount can replay a journal or update access times. Once built, an image is only ever read from a copy.

### Observe and compare

**Observe** is a small script per catalog that runs wherever the origin driver is: the Linux VM in WSL, a Windows host or VM, a remote
machine, or by hand. It loads each image read-only on a copy, hashes it before and after, and writes the fixture's view and dump and
an observation file that records where and with which versions it ran, with per case the proof's verdict and the reader and checker
words.

**Compare** runs locally and is fully scripted: per case, the observation and the manifest's claims against the case's expectation.
"Refused to load" counts as a pass when it is what the case expects. The proof must fail on the case's control object, or the case
fails: a proof that passes on both proves nothing. One reader mount and one checker run serve every case of a packed fixture, so a
word that differs from the expectation there is decided on an isolated scratch fixture first. Compare checks words and that the
claims resolve, not values; a value is the claim's job.

**Prove** (`prove.py`) turns a passing comparison into record updates: status, confidence, trigger, proof, who can produce the form,
and the observed words, as a merge unit.

**Record more values rather than fewer** (user, 12 December 2026). A view records every value the origin driver and the format's dump
tools expose, for every entry and the volume, not only those today's cases need: a value may be hard to produce later. The
registry lists them all, and the raw dump stays beside the view.

### The fixture

The product is a flat folder per format, `images/<format>/`, with every file prefixed by its fixture's slug. The specification,
valid for any filesystem or container, is `.claude/skills/_shared/fixture.md`, with a JSON schema, a template and a lint.

- **Names.** A slug is `<format>-<configuration>-<content>`, lowercase with hyphens, at most 40 characters, never renamed once
  committed. Images are `<slug>-img<N>.<native ext>` (`.dd` for a raw filesystem, `.vhdx` and so on for a container), N from 0;
  the manifest gives each image's role.
- **`<slug>.sha256`** lists every image in standard `sha256sum` format.
- **`<slug>.view.jsonl`**, the logical view: what the origin driver shows after loading, normalised and format-neutral, one line per
  entry. For a container it is the virtual disk: size, hashes per range, allocated ranges and the parent chain. This was the logical
  manifest.
- **`<slug>.dump.txt`**, the structural view: the origin's own debug tool output, raw. This replaces the physical manifest.
- **`<slug>.manifest.json`**, the index: images and their roles, how each view was observed, and per case a few claims that point
  into the views. The claims replace the evidence report.
- **`<slug>.build.json`**, the build record, and **`<slug>.readme.md`**, a few hand-written lines on what the fixture is and why.

**The view schema** is a first version, settled with the first ext4 prototype. What is decided:

- **Common keys and scoped keys.** Common keys are unprefixed and only for meanings every format shares: path, type, size, mode,
  owner, link count, an object id that groups hard links, the usual timestamps, extended attributes, symlink target, and content as a
  hash plus generator seed. Everything format-specific is `<scope>:<name>` (`ext4:flags`, `ntfs:si_crtime`), and each catalog's
  `rules.md` registers its scoped keys with meaning and encoding; the lint rejects any other key.
- **Names, not coded numbers.** A named value is written by its name: `"type": "file"`, flags as a list of names, modes as the
  symbolic string. A reader needs no library or lookup table. Raw numbers are kept where the value is a number.
- **Names are bytes.** ext names are byte strings with no guaranteed encoding; NTFS names are UTF-16 code units and may contain
  unpaired surrogates. The view stores the raw form beside a display form.
- **Timestamps at full precision.** Common timestamps are ISO 8601 at the format's full precision; a scoped key may keep the raw
  native value (NTFS 100 ns ticks, FAT 2-second times).
- **"Absent" and "not captured" are different values.** A key the observer asked for and did not find is `null`; a key it never
  asked for is left out. Adding a key later does not turn old views into false claims.
- **One JSON object per line**, sorted by the raw bytes of the path, the volume or disk record first. This diffs cleanly and streams.

**The closed world.** The contract is "exactly these objects and nothing else". Each entry carries a category: ordinary, created by
the driver (`lost+found`), system file (`$MFT`), orphan, or deleted but recoverable. A parser declares which categories it exposes
and is held to exactly those.

**States and old versions get a second view.** A half-applied journal is a state claim plus the view taken after the origin
replays the journal on a copy (`<slug>.replayed.view.jsonl`); a reader declares which view it implements. An image built by an older
driver also gets the view of the latest driver, on a read-only copy so nothing is migrated; a difference between the two is a
finding.

### The second oracle

Principle 4 asks for a description independent of the parser under test, and the former describe phase had two oracles that shared no code: a mounted
walker for the logical layer and an offline structure dumper for the physical layer, cross-checked. Both remain, inside the observe
step: the view comes from the origin driver, and the dump from the format's own debug tool (`debugfs` and `dumpe2fs` for ext4,
`xfs_db`, `btrfs inspect-internal`, `ntfsinfo`). Where both report the same fact (sizes, link counts, flags, extent maps, xattr
names), observe compares them and records each difference in the observation. Compare fails a fixture with a disagreement, and the
disagreement is investigated, never settled by picking one. It is no longer a separate step because both oracles must run on the
origin's host anyway, and a disagreement means the fixture is not finished.

Two refinements from the first ext4 fixture. A key may come from the dump alone when the driver's interface cannot give it on the
observe route; the registry says so, and the oracle cannot check it. And a dump can contradict itself: debugfs 1.47.4 prints the
raw 1950 timestamp `0xdb3aea00` as a 2086 date because libext2fs does not sign-extend it. Such a case is recorded as a dump
self-inconsistency with its cause and does not fail the fixture; the raw value is what is compared.

### Protecting the image

Observation always works on a copy. The image is hashed before and after, and the build log's checkpoints cover every change made
while building. A view taken as-is mounts read-only with journal replay disabled where the driver allows it.

### Storage

- **Location.** The corpus lives in this fixtures repository, in `images/<format>/`, with images stored through Git LFS. Views, dumps, manifests, build records and readmes are ordinary Git files.
- **Layout stays parser-independent.** Although the repository serves DiscUtils first, nothing in Phases 1 and 2 depends on DiscUtils, so the corpus folder can be consumed by other parsers as it is.
- **Encoding is an implementation detail.** Images may be compressed, and compressed in independently decodable blocks so tests can seek without unpacking the whole image. The choice does not affect the rest of the pipeline and is left open.
- **Raw content, whatever the wrapper.** A filesystem image is a raw `.dd`, so that filesystem tests do not depend on a parser's virtual-disk format code; a container format's fixtures are in that format.
- **Flat until it hurts.** One folder per format; the layout is revisited only at thousands of files.

### Output of the phase

- **The fixtures**, each passing lint and compare.
- **Each case record** with its trigger, proof, `producible_by` and observed behaviour, status `proven` or `could-not-trigger`.
- **The not-covered list.** Cases deliberately left out, each with a reason: cannot be triggered by official means, needs hardware we do not have. A person reviews it.

The headline number for the corpus is cases proven in a fixture out of cases in the catalog. This is feature coverage, measured
without reference to any parser.

## Phase 3: Consume

Phase 3 is where a specific parser meets the corpus. For DiscUtils it yields two kinds of test, a list of known gaps, a way to check the write path, and a seed set for fuzzing.

### A DiscUtils dumper

A single test helper opens an image with DiscUtils, enumerates the filesystem completely, and emits what it finds in the view schema. Everything below builds on that one dumper.

### Test kind 1: conformance against the view

The dumper's output is compared with the fixture's view. This answers "are we on par with the original filesystem?".

DiscUtils will not match on day one. Differences are recorded in a checked-in known-deviations file, per fixture, with a reason for each: "extended attributes on ext are not exposed", "timestamps truncated to 100 ns", and so on.

- A difference that is in the file passes.
- A difference that is not in the file fails the test.
- An entry in the file that no longer applies also fails, so the file can only shrink.

The deviations file is the parity backlog. Its length over time is the measure of progress.

### Test kind 2: snapshot (Verify-style)

The dumper's full output, including anything DiscUtils exposes that the view does not cover, is stored as a snapshot. A later run must produce identical output. This answers "did a refactor invent or lose anything?".

The two kinds differ in what they guard. Conformance compares DiscUtils with the truth. Snapshots compare DiscUtils with its earlier self. A snapshot alone would faithfully preserve existing bugs, which is why the view comparison comes first.

### Beyond enumeration

A full walk and a sequential read do not exercise every code path. The tests also cover:

- opening objects directly by path, without enumerating the parent
- random-access reads at seeded offsets, across extent boundaries and into holes, verified against the deterministic content function
- reading past end of file, and zero-length reads
- each name form the view lists for an object (long name, short name, hardlink aliases)

### Coverage as a gap finder

The corpus is designed without looking at DiscUtils code, and that stays true. But once it exists, code coverage of DiscUtils while running the corpus is a useful signal. A parser branch that no image reaches is either dead code or evidence of a missing case, and the second kind feeds back to Phase 1.

### The write path

The corpus tests reading. The same tooling can test writing by running the pipeline in reverse:

1. DiscUtils creates an image and writes a known set of objects to it.
2. The origin's checker validates it: `e2fsck -fn`, `chkdsk`, `btrfs check`, `xfs_repair -n`.
3. The image is loaded on the origin driver and its view written by the same observe script.
4. The dump is compared with what DiscUtils was asked to write.

This reuses the schema and the observe script unchanged. Checkers that work on an unmounted image run in an ordinary container; the mount step needs a VM or a Linux CI runner.

There is also an indirect benefit. Images that DiscUtils writes are read back by DiscUtils' own readers, and readers hardened against the corpus are better judges of them.

### Mutation fuzzing

Valid images that exercise every feature are the ideal seed set for a fuzzer such as SharpFuzz.

- **The invariant** is not correct output but safe failure: for any input, the parser returns or throws an expected exception type. It never hangs, never exhausts memory, never overflows the stack.
- **Checksums need fixing up.** With metadata checksums enabled, almost every mutation is rejected at the first check and nothing deeper is exercised. The fuzzer either recomputes checksums after mutating, or runs against images built without them.
- **Tail fixtures are the best seeds**, because fuzzers work faster on small inputs.

## Comparison with the LTRData guidelines and Test-Fixtures

The two upstream sources agree with this document's principles, but conflict with it on seven practical points, most sharply on where the corpus lives and what the manifest looks like.

Sources read on 4 December 2026:

- LTRData/DiscUtils, default branch: [AGENTS.md](https://github.com/LTRData/DiscUtils/blob/LTRData.DiscUtils-initial/AGENTS.md), [CONTRIBUTING.md](https://github.com/LTRData/DiscUtils/blob/LTRData.DiscUtils-initial/CONTRIBUTING.md), [IMPLEMENTATION\_GUIDELINES.md](https://github.com/LTRData/DiscUtils/blob/LTRData.DiscUtils-initial/IMPLEMENTATION_GUIDELINES.md) (sections 3, 6, 8 and 10) and [BUILD.md](https://github.com/LTRData/DiscUtils/blob/LTRData.DiscUtils-initial/BUILD.md).
- [LTRData/Test-Fixtures pull request 2](https://github.com/LTRData/Test-Fixtures/pull/2) (open, unmerged, by ldy985): its description, the READMEs at its head, the NTFS recipe, and the manifest walk, seeded content and coverage sources. The NTFS and ReFS builders themselves were not read line by line.

### What Test-Fixtures already is

It is a working version of our Phase 2 for NTFS and ReFS. Generators run on Windows lab VMs, write a scenario to an image, and read a manifest back through Windows. An orchestrator drives the VMs over SSH from JSON recipes. It has kitchen images, cluster-size and file-record-size variants, and cut-off (dirty) images. Images are stored through Git LFS. It has no Linux filesystems yet, but its README says a Linux generator can be added and a POSIX shell is already supported.

### Where the sources agree with us

- **Independent fixtures and oracles.** The implementation guide asks for fixtures "created by established implementations" with commands, tool versions and provenance, and says to prefer independent oracles over values generated by the implementation under test. This is our origin-built and manifest principles.
- **Tests designed from the contract, not the implementation.** Same as our "features first".
- **Dirty images have two views.** Test-Fixtures stores a `before` state in the manifest of a cut-off image and a separate `-readback` manifest after Windows replays it. That is our as-loaded and replayed view pair, already built.
- **Images are read-only, tests work on copies.** Stated in both sources.
- **Git LFS for images, plain Git for manifests and tools.**
- **Seeded synthetic content and a SHA-256 per image.**

### Conflicts

| # | Topic | This document | Upstream | Note |
| --- | --- | --- | --- | --- |
| 1 | Where the corpus lives | In this fixtures repository, a fork of Test-Fixtures | BUILD.md: large fixtures are "maintained separately" in Test-Fixtures. The implementation guide: keep checked-in fixtures "compact". CI is not assumed to have the dataset | No longer a conflict in substance: the corpus sits in a fixtures repository, separate from the library source, as upstream intends. What remains open is whether it is merged back into LTRData/Test-Fixtures |
| 2 | Manifest schema | A view of one JSON object per line, common keys plus scoped `<format>:` keys, names stored as bytes, sorted by raw path bytes, with a separate manifest index | One `<stem>.manifest.json` per image with a flat `entries` array, names as strings, sorted ordinally within each directory. The DiscUtils tests already read this format, and the dataset README says to preserve it | Two schemas for the same job. Either ours extends theirs, or NTFS and ReFS keep theirs and ours starts with ext4 |
| 3 | Image encoding | Compressed, possibly block-wise; raw content, no virtual-disk wrapper | Fixtures contribution guide: keep images uncompressed when consumed directly by DiscUtils; prefer compact dynamic VHDX or sized raw. Cut-off images are converted to sparse VHDX | Theirs leans on DiscUtils' own VHDX reader to open the fixtures, which is the coupling we wanted to avoid |
| 4 | Driver versions | Latest by default; older only when a case needs it | Images are built on Windows Server 2016, 2019, 2025 and a vNext preview, because the driver's on-disk choices and the ReFS version differ per build | Their evidence suggests "latest is enough" is too optimistic, at least on Windows. This revision adds the version survey, which decides case by case when an older driver is needed |
| 5 | Role of parser coverage | A gap finder only. Images are chosen from the feature catalog | The `coverage` tool measures which DiscUtils lines each image adds, and an image that adds none is moved to `unused` | Pruning by DiscUtils coverage makes the corpus parser-specific. An image a parser ignores today is exactly the one that shows a missing feature |
| 6 | Rebuilding an image | A failed compare sends the fixture back to be rebuilt; a committed slug is never renamed | Keep existing fixture names and contents stable; publish changes under a new name | Adopted: a fixture changed after publication gets a new slug |
| 7 | Driver source as a discovery source | Phase 1 reads driver code and anchors completeness on it | AGENTS.md: consult authoritative specifications, record revision and sections, and "do not infer standards from existing implementations alone" | Partly a difference in purpose. For ext4 the kernel documentation is the specification. The catalog should still mark each case as specified or observed |

### Tensions short of conflict

- **Snapshot tests.** Upstream treats values generated by the implementation under test as supplementary evidence only. Our Verify-style snapshots are exactly that. The document already ranks view conformance first; snapshots must not be presented upstream as proof of correctness.
- **Third-party samples.** Test-Fixtures holds some samples from another project that cannot be rebuilt. Our origin-built principle would exclude them, or keep them in a separate, clearly marked group.
- **Environment variable.** BUILD.md says `DISCUTILS_DATASET` points at the folder holding the provider folders. The pull request says it points at the repository checkout. The two upstream sources disagree with each other.

### Upstream requirements this document does not yet cover

These are not conflicts, but Phase 3 would not pass upstream review without them:

- tests through the generic DiscUtils APIs and detection, as well as format-specific paths
- equivalent sync and async paths exercised with the same scenarios
- all test target frameworks: net46, net48, net10.0 and net11.0. Whether the Verify library supports net46 needs checking
- skip rules: an unconfigured dataset may skip; a configured dataset with a listed file missing must fail
- a provider inventory `manifest.json` listing every image and sidecar with its length, with unique image names
- negative tests: truncated, malformed and unsupported images must fail cleanly
- core tests runnable without platform-specific dependencies, so the write-path check against a real driver must be optional
- before publishing an image, inspect it for sensitive data, including free space and deleted data

### Where this process goes further

| Area | Test-Fixtures | This document |
| --- | --- | --- |
| What to cover | Named scenarios (`kitchen`, `dedup`, `dirtydata`). No list of features the scenarios are meant to cover | A numbered catalog of cases with citations, checked for completeness against flag bits, struct fields and options, and rerunnable for new driver versions |
| Proof that a feature is present | Notes record steps Windows refused. Nothing checks that a written feature took the intended on-disk form | Each case has a proof, run against the dump, and claims compared by script. An unproven case fails the fixture |
| Oracles | One: the generator reads back through Windows | Two: the origin driver's view and its debug tool's dump, cross-checked |
| On-disk form | A few physical fields (allocated ranges, compressed size, file record size) | The origin's full structure dump per fixture |
| Closed world | The walk skips `System Volume Information` and does not list system files, orphans or deleted entries | Every category is listed explicitly, so "and nothing else" can be asserted |
| Names | Strings | Raw bytes or code units, so invalid encodings survive |
| Missing data | Not distinguished | "Absent" and "not captured" are different values, so the schema can grow |
| Content checks | Whole-file SHA-256 | Content derivable from seed and offset, so any byte range can be verified |
| Choosing images | Kitchen image times a few hand-picked format variants | Greedy packing from requires and excludes: one large fixture and a long tail |
| Known gaps in the parser | Not tracked | A deviations file that can only shrink |
| Parser independence | Manifest shaped by what the DiscUtils tests read | Phases 1 and 2 know nothing about any parser |
| Scope | NTFS and ReFS | Any filesystem, plus the write path and fuzz seeds |

Most of these differences reflect labour, not a disagreement about design. Cases, images and proofs are expensive to produce by hand, and Test-Fixtures covers what its contributors had time for. The agent approach described below is what makes the exhaustive version affordable.

### Where Test-Fixtures is ahead

- It exists and runs. Ours is a design.
- A real matrix of driver versions, with the build number checked against the recipe.
- Orchestration: parallel VMs, hash-checked transfers, per-image logs, nothing left on the VM.
- Windows-specific know-how that is easy to get wrong: running as LocalSystem for EFS, avoiding preallocation so small files stay resident, re-reading the listed size after a handle closes.

### Suggested way to fit together

Build on Test-Fixtures and do not replace it. Our ext4 builder can be a generator in their framework. Phase 1 (the catalog) and Phase 2's packing, claims and compare are the parts they do not have, and they can be added on top of the existing NTFS and ReFS recipes without rebuilding any image. The location and schema conflicts need a conversation with the maintainer and the contributor before either side builds much more.

## Building cases with agents

Producing cases, images and proofs by hand is slow, and much of what existing fixture sets lack is simply time nobody had. The process is designed so that agents can do the labour, with every result checked by a tool and not by an agent's opinion.

### Where the labour is

| Work | Why it is slow by hand | Unit an agent can take |
| --- | --- | --- |
| Finding cases | Reading format documentation and driver source for every flag, field and option | One anchor list, or one feature area |
| Version survey | Reading a checkpoint release for the changes found at it | One checkpoint release |
| Writing a trigger | Finding the sequence of operations that makes the driver produce a given structure | One case |
| Writing a proof | Working out what in a structure dump shows the case is present | One case |
| Getting a fixture right | Build, observe, compare, find the case did not materialise, adjust, rebuild | One fixture |
| Triage of differences | Deciding whether a parser difference is a bug, an oracle disagreement or a schema gap | One fixture's diff |

Every unit is independent of the others, so the work fans out. Many agents can research cases or build fixtures at the same time.

### The build loop

This loop is the core of the approach. It runs without a human until every case ends in one of two outcomes.

1. Take one case from the catalog, with its pointers.
2. Write the trigger: the step meant to produce it.
3. Write the proof: the assertion on the dump.
4. Try them once on a scratch image: the proof passes on the subject and fails on the control.
5. Build the case's fixture with everything logged, observe it, and compare.
6. If the case fails, isolate it, read the dump, work out what the driver did instead, adjust the trigger, and rebuild the fixture.
7. Stop when compare passes, or after a fixed number of attempts.

The two outcomes are "proven", with a trigger and proof that go into the catalog, or "could not trigger", with the attempts and dumps attached as evidence for the not-covered list.

### What keeps it honest

Agents make confident mistakes, and an agent asked to confirm something tends to confirm it. The process is built so that this cannot leak into the corpus.

- **Agents write triggers, proofs and claims. They never write expected values.** View, dump and manifest content comes only from the oracles, which are deterministic tools.
- **Every action is logged.** An image that changed between two checkpoints with no logged action fails the fixture lint.
- **Whether a case is covered is decided by the proof and compare, mechanically.** No agent's statement that a feature is present counts.
- **Discovery is reviewed for what is missing.** A second agent, given the sources and the variation table, is asked whether a real image could fall outside every class listed, and whether each case can be built as written.
- **The proof itself is tested.** It must fail on an image that lacks the case, as well as pass on one that has it. A proof that passes everywhere proves nothing.
- **The completeness anchors are extracted by script.** Flag lists and struct fields come from the source by a tool, so an agent cannot overlook one unnoticed.
- **Build environments are disposable.** Each build starts from a clean VM, so one run cannot contaminate another.

### What stays with a human

- review of everything marked "not relevant" or "could not trigger", and of the not-covered list
- scope exceptions to the default, and a later cut-off than the first release of the format
- which view of dirty and old-version images the parser is held to
- confirming triage results before a difference is filed as a parser bug

### How the phases map to agent work

| Phase | Agents do | Checked by |
| --- | --- | --- |
| 1. Discover | Enumerate scenarios twice per area, partition each object's variation, read the checkpoint releases for past forms | Variation table; scripted anchor mapping; review for missing and unbuildable scenarios; schema lint |
| 2. Build | Write triggers and proofs per case; build each fixture with logging; observe; investigate failures and oracle disagreements | The proof; packing by script; the logger's checkpoints; the fixture lint; compare |
| 3. Consume | Write the dumper and tests; triage differences | View comparison; a human confirms bugs |

## Turning the phases into skills

The skills live in this repository under `.claude/skills/`. The main skill, `corpus-pipeline`, holds the phases as designed and names the next skill; see [.claude/skills/README.md](.claude/skills/README.md) for the list and the order to run them in.

The intent is for each phase to become a repeatable skill, parameterised by filesystem, so the pipeline can be run for ext4, then Btrfs, then NTFS with the same steps.

| Skill | Input | Output | Notes |
| --- | --- | --- | --- |
| Discover (`corpus-discover`, `corpus-invariants`, `corpus-version-survey`, `corpus-audit`) | Format name, pinned source versions, existing catalog if any | New or extended scenario catalog, IDs compacted | The only research-heavy phase. A rerun adds |
| Build (`corpus-build`) | Catalog | Fixtures, case records with observed behaviour, not-covered list | Where truth is established; needs the origin driver's host |
| Consume (`corpus-consume`) | Fixtures | Deviation file and snapshots | One per parser |

Each catalog also has skills of its own, named by the catalog, holding its scripts and what is particular to it (user, 12 December 2026, SI-106): `corpus-ext4` (the plug-in, fetch, extractors, prepare, build, observe and the build VM runtime) and `corpus-ext4-setup` (recreates the ext4 build machine, with a smoke test), and `corpus-vhdx` (fetch, extractors, and what its Hyper-V build host needs). Shared tools stay in `tools/corpus/common/`; triggers and proofs are case data in `catalog/<fs>/`. A new machine starts from the "Starting on a new machine" section of [.claude/skills/README.md](.claude/skills/README.md).

The old Construct, Plan, Build and Describe skills are merged into `corpus-build` (SI-103). Once the first filesystem has been taken through all three phases, Build should be largely mechanical for the next one, apart from the format's prepare and observe scripts. Discover is new work every time.

## Prior art to check

These are cited from memory and should be verified before we rely on them. Several may save real work, either as sources of cases for Phase 1 or as ready-made images.

- **e2fsprogs `tests/` directory.** Hundreds of tiny crafted ext images with expected checker output. Many are deliberately corrupt, which makes them more useful for fuzz seeds than for conformance.
- **btrfs-progs test images.** The equivalent for Btrfs.
- **xfstests.** The kernel community's filesystem test suite. A source of triggers, and of the crash-consistency tooling mentioned in Phase 2.
- **libyal and dfvfs** (Joachim Metz). Independent read-only implementations of many filesystems, with format documentation and per-filesystem scripts that generate test images.
- **The Sleuth Kit.** A third-party reader usable as an extra oracle, and its body-file listing is an existing cross-filesystem manifest format worth looking at, though it is limited.
- **Forensic test image sets** such as NIST CFReDS.
- **syzkaller.** Its filesystem image corpus is a source of fuzz seeds.

## Where to start

ext4 is the first filesystem, taken end to end with two fixtures: the large fixture and one dirty-journal fixture. Everything needed is free and scriptable, and the two between them exercise every phase, including the second view of a dirty state. This prototype settles the view schema.

The view schema, however, should be designed against NTFS from the first day. NTFS has several names per file, several data streams per file, security descriptors and reparse points. A schema shaped around POSIX will not stretch to fit them later.

## Decisions so far

| Topic | Decision |
| --- | --- |
| Where the corpus lives | In the DiscUtils test fixtures repository (this repository), next to the existing NTFS and ReFS datasets |
| Large files | Git LFS, for now |
| Image encoding | An implementation detail. Compression and block-wise decompression for random seeking are options, decided later |
| LKL as a build environment | Was acceptable (the requirement is only that the original driver code wrote the image); dropped on 12 December 2026 for a QEMU/KVM VM booting the pinned kernel, which FUSE does not limit (SI-105) |
| Phases | Three: Discover, Build, Consume. Build merges the former construct, plan, build and describe phases and ends with the fixture set (12 December 2026) |
| Case IDs | Consecutive per feature; `renumber.py` deletes retired records and compacts at the end of Phase 1; fixed from Phase 2; no id-map committed |
| Packing | Greedy: one large fixture plus a long tail; state and core-structure cases on their own; isolation only to diagnose |
| Build provenance | A portable logger (Python and PowerShell) instead of enforced tools; unlogged image changes are flagged |
| Product | `images/<format>/`, flat; slug `<format>-<configuration>-<content>`, at most 40 characters, never renamed; images `<slug>-img<N>.<ext>`; `.sha256`, view, dump, manifest with claims, build record, readme (`.claude/skills/_shared/fixture.md`) |
| View keys | Common keys unprefixed; format-specific keys `<scope>:<name>`, registered in `rules.md`; named values by name, never coded numbers |

## Open questions

- [ ] Which view of a dirty image does DiscUtils aim to serve? DiscUtils is currently unclear on this. The replayed view is what normal users want: open a filesystem, have logs replayed automatically, write changes. Serving the as-is view and everything in between needs far more code. The corpus stores both views either way; the decision sets which one DiscUtils is held to.
- [ ] Which categories of the closed world (system files, orphans, deleted entries) should DiscUtils be held to?
- [ ] How do we reconcile with the existing Test-Fixtures work: manifest schema, location and image format? See the comparison section.
- [ ] Is measuring kernel-side code coverage of the driver while a recipe runs worth the effort, as a second check on the catalog's completeness?
- [ ] Which filesystem comes second, after ext4?
- [ ] The view line schema: the first version is in `fixture.md` section 4; the ext4 prototype settles it.
- [ ] How does a Phase 1 rerun compact IDs once fixtures reference them? `renumber.py` rewrites the catalog only; a compaction after Phase 2 has started would have to rewrite fixture manifests and build records too, or leave retired records in place until then.

# XFS catalog

## Format

XFS, v4 and v5 (CRC) filesystems, with the realtime device and the external log device. The authority is the Linux kernel driver
(`linux`, class `reference-implementation`, `sources.json`); xfsprogs supplies the official tools and the checker
(`xfs_repair`), and the XFS design documents describe the layout. Each case in `cases.jsonl` is one on-disk form a reader must
handle; each invariant in `invariants.jsonl` is one rule every valid volume obeys, with the edit that breaks it.

## Current as of

linux `v7.3` (c03c1a14507d), xfsprogs-dev `v7.3.0` (e02d0a8efd81) and xfs-documentation `v2025-04-08` (7d07fb949b0f), as
`sources.json` pins them (with xfstests-dev `v2026.12.07`), 2026-12-24, accepted at the wave limit. The plan allowed three
whole-catalog audit waves; two were run, and two blind readings of the reader and layout code followed.
IDs are permanent: images refer to them. Retired records stay in the files with their reason; the cases of `reduced.tsv` are
in the Git history only, and their IDs are not used again.

## State

- **Cases:** 355 records. Live 241: `hypothesis` 223, `reader-only` 18; confidence `sourced` 153, `hypothesis` 88; 4 live
  past forms (a `superseded_by` link). Retired 114: duplicate 51, out-of-scope 38, moved-to-invariant 20, wrong 5. Build
  routes: 210 by a writer, 69 by a field edit.
  - Expected reader: reads-as-valid 211, unobserved 18, warn-continue 7, refuses 4, read-only-only 1.
  - Expected checker: no-change 129, abort 62, unobserved 44, fix-no-loss 4, fix-discards-data 2.
  - By area: log 71, volume 35, attr 34, dir 33, file 26, inode 18, rt 17, shared 3, metadir 2, quota 2.
- **Reduction:** on 2026-12-27 540 cases were taken out by the rules on components and combinations, with the images that
  only they needed: [reduced.tsv](reduced.tsv) has each with its reason and the case that stays for it, and the Git history
  has the records. Their numbers are not given again. A folder on a disk keeps the name it got, so `/cases/XFS-...` can name
  a case that is gone.
- **Invariants:** 959 records. Live 367: confidence `sourced` 283, `hypothesis` 84. By area: log 76, dir 64, inode 57, volume
  50, attr 44, file 38, rt 21, metadir 9, quota 4, shared 4. Retired 592: out-of-scope 426, duplicate 126, moved-to-case 36,
  wrong 4.
  - Reader actions (entries of live invariants): error-on-access 178, refuses 176, not-detected 150, warn-continue 9, unobserved
    7, goes-read-only 6, hangs 4, read-only-only 1, crashes 1.
  - Checker actions: fix-discards-data 191, fix-no-loss 179, abort 102, not-detected 21, report-only 3, unobserved 1.
- **Breaks:** every live invariant has a break file in `breaks/` (index `breaks/index.tsv`): 569 files for 367 invariants, one
  per break element, run on kernel 7.3 with xfsprogs 7.3.0 (the unrun ones are under Known gaps). The `needs` column
  lists what a break needs beyond the format.
  158 of the 569 elements are retired because no reader of files goes wrong on them, 411 are in use; a retired one keeps its
  number, its `how` begins with "Retired" and `pruned.tsv` has the reason. 116 rules have no break in use and stay for the
  reader test.
- **Images (Phase 2):** 150 valid and 186 broken ones in `images/xfs`, for 241 cases and 187 breaks. The expected words are what
  Linux 7.3 and xfsprogs 7.3.0 did with the images; `word-differs.tsv` has the places where an observation shows another word, with
  who is right and why. Other reasonable answers stand beside Linux's in the notes. `checklist.tsv` and `coverage.md` list what
  each image holds.
- **Fewer images:** on 2026-12-24 16 valid images were taken out, because they showed nothing about reading files that another image does
  not. Their cases have a home in another image; 12 that no image holds any more are retired (`pruned.tsv`).
- **Pruning:** 467 invariants that a reader test showed to be the same mistake or without effect are retired (`pruned.tsv`,
  which also lists the 158 retired break elements).
- **Duplicates:** a last pass (2026-12-23) judged the 504 undecided pairs, a second judge checked every merge, 52 records were
  retired into another one and 0 pairs are undecided (`dups-decided.tsv`).
- **Variation:** 1240 rows over 28 objects: 773 classes held by a case, 207 by an invariant, 204 not applicable, 56 out of limit.
- **Map:** 7941 keys over 6 lists, 4679 to records and 3262 not-relevant. A key whose rule was pruned names the rule kept for the
  same reader mistake, not a rule with the same text (`pruned.tsv` has the old rule).
- **Ledger:** 38 rows; recorded as latest-tools-option 21, older-driver 15, latest-driver 1, none 1.
- **Writer recipes:** none committed.
- **Rules:** `rules.md` version 2.
- **Audit:**
  - Wave 1: 15 auditors, 151 findings in 138 groups, 132 confirmed (112 major, 20 minor), 6 rejected; the second judge agreed on
    14 of 14. Twin auditors found 11 and 6 problems, 2 in common, so many were missed.
  - Targeted wave after the first fixes: 12 auditors, 91 findings in 83 groups, 79 confirmed (64 major, 15 minor), 4 rejected;
    second judge 9 of 9. One auditor's 25 records counted as not examined; the 16 still live were checked in wave 2.
  - Wave 2: 71 auditors (52 on sources, 19 on records), 229 findings in 215 groups, 132 confirmed (96 major, 36 minor), 83
    rejected; second judge same verdict 29 of 29. Material mistakes: 31 in 466 records examined (6.7 per 100). Major findings
    per 100 source slices: 5.9 where the catalog cites the slice, 7.0 where it does not. Main types: missing form 38, build that
    does not work 34, wrong layout 10.
  - After wave 2 one more look went to the 204 cases that share a recurring fault; 93 were corrected. Every complete `mkfs.xfs`
    line of the live cases (497) was run on 7.3.0: 495 make a filesystem, the other two hold a placeholder in prose. The 174
    lines with a prototype file or a placeholder were not run.
  - Blind reading (2026-12-24): 63 readers that never saw the catalog went through 131,388 lines of reader and layout code, the
    parts first that no wave had attacked, and wrote down 3,855 things that a reader needs. 2,007 were found held at once; judges
    ruled on the others and looked again at 1,924 of the held ones. The gaps that were real and not in an image already gave 9 new
    cases, 7 new broken images and one image rebuilt with data (BMAP-008). Of the small ones one was
    built (INV-DIR-042), the others are closed with a reason.
  - Second blind reading (2026-12-24), over the slices where the first one had found the most: 14 readers, 32,129 lines, 576 things
    that a reader needs. It found 12 real gaps and 3 small ones. Three were in an image already. One is closed with a
    reason. The others gave 4 new cases (one new sound image, one rebuilt) and 6 new broken images; the second form of INV-DIR-042, a
    small gap, is a seventh. Two more broken forms were built and dropped, since no reader goes wrong on them.
  - Lines that no wave had read: 82,098 of 227,827 before the two readings, 40,112 after them. Most of those run only in a writer, a
    cache or a transaction.
  - No sampled error rate was measured after the last fixes.

## Known gaps

- **Audit reach:** the format documents and the code that reads were read at least once. What only a writer, a memory cache or a tool's screen
  runs was not read: reservations, defer and transaction code, the log's write side, discard, sysfs, the buffer cache, most of
  `xfs_icache.c`, `xfs_reflink.c`, `xfs_rtalloc.c` and `xfs_zone_alloc.c`, and the xfsprogs commands besides `xfs_db`'s and
  `xfs_repair`'s reading parts.
- **Small gaps of the blind readings:** looked at one by one and closed; `not-covered.md` has the reason of each. Version 1 directories
  are out of scope: no current reader reads them.
- **Error rate:** the rate after the last fixes is unknown (see State).
- **Unrun breaks:** XFS-INV-ZONED-013, 016, 020 and 023 were never run (they need a zoned device); their breaks are
  retired. The `needs` column also marks
  13 break elements `NOT SHOWN`.
- **Disputes:** 42 disputed questions were settled by the inclusive default. Among the defaults, a dirty log that replays
  normally is `reads-as-valid` (`rules.md` section 3; the alternative is `warn-continue`), still for the user to confirm.
- **Claims from memory:** some block, version and layout claims rest on memory, not on the sources; among them the directory
  layout of superblock version 1 (XFS-INV-SB-003). The records that do so say it.
- **Try and record differ:** the try of INODE-073 (element 0) lowers the count of a list of extents, the record that of a tree; its
  expected words are from Phase 1. INODE-072 has the image for this mistake.
- **Not in an image:** some forms and some breaks; `not-covered.md` has the reasons.
- **Scope:** forms only IRIX wrote are in the `notes` of the nearest record; the xfs_metadump image format is out.

Checks behind "Current as of": `lint-catalog.py --done` on cases and invariants, `variation.py --check --done`, `find-dups.py
--done`, `unmapped-anchors.py` on both lists and the lint of `map.tsv` and `ledger.jsonl` and `check-citations.py`
report 0 problems.

## For the next phase

- **Older writers:** live cases name `older:` eras: xfs driver v2.6.12, v2.6.20, v3.10 (also an i386 build), v4.1, v5.4 and
  v6.17; mkfs.xfs v1.3.0, a build from xfsprogs-dev commit 906b762f, and a release with `h_size` fixed at 32768 (not identified).
  The v5 images for linux v3.10 need the 906b762f build; no tagged release works. The ledger's `driver_needed` names linux
  v2.6.12, v2.6.24, v3.10, v4.1 and v5.4 and xfsprogs v1.1.0; for XFS-V-037 the xfsprogs release is not identified.
- **Zoned device:** zoned cases and breaks need a zoned block device; loop devices on files report no zones.
- **Mount options:** check the `depends_on` of an invariant and the mount options of a build; some results depend on them.
- **Break needs:** besides the zoned device, some breaks need an operation in the mounted volume or a long fill loop
  (`breaks/index.tsv`, `needs`).
- **Writer recipes:** there is no `writer-recipes.jsonl` yet. Seven writer operations found by the coverage pass need one:
  `xfs_repair` reconnecting an orphan into `lost+found`, the form of the `lost+found` it makes, its link count repair, its quota
  block repair, a log checkpoint near half the log, and `mkfs.xfs` configuration files (the shipped presets and a hand-written
  profile).
- **Version survey:** cut-off linux v2.6.12 and xfsprogs v1.1.0 (the first releases the sources cover); checkpoints linux v3.10
  and xfsprogs v5.14.2.

## Features

Case features (owning area from `rules.md` section 0):

- `XFS-SB` (volume): primary and backup superblocks, version and feature words, geometry.
- `XFS-AG` (volume): AGF, AGI, AGFL, allocation group geometry and the short last group.
- `XFS-ALLOC` (volume): free space btrees.
- `XFS-INODE` (inode): inode core versions, flags, fork offsets, timestamps and large counters.
- `XFS-INOBT` (inode): inode btrees and sparse inode chunks.
- `XFS-BMAP` (file): data and attr fork formats, unwritten extents and holes.
- `XFS-SYMLINK` (file): local and remote symlinks.
- `XFS-SPECIAL` (file): device, FIFO and socket inodes.
- `XFS-DIR` (dir): shortform, block, leaf and node directories, ftype, case-insensitive hashing.
- `XFS-ATTR` (attr): shortform, leaf and node attribute forks, remote values, namespaces.
- `XFS-PPTR` (attr): parent pointers.
- `XFS-ACL` (attr): the on-disk ACL form.
- `XFS-RMAP` (shared): reverse-mapping btree.
- `XFS-REFLINK` (shared): refcount btree, shared extents, copy-on-write staging extents.
- `XFS-QUOTA` (quota): quota inodes, dquot blocks and quota flags.
- `XFS-LOG` (log): internal and external log, record headers, items, intents, dirty and clean states.
- `XFS-RT` (rt): realtime device, bitmap, summary, rtgroups and realtime btrees.
- `XFS-ZONED` (rt): zoned realtime.
- `XFS-METADIR` (metadir): the metadata directory tree and its inodes.

Invariant areas:

- `XFS-INV-SB` (volume): superblock field bounds and consistency.
- `XFS-INV-AG` (volume): allocation group header rules.
- `XFS-INV-ALLOC` (volume): free space btree rules.
- `XFS-INV-INODE` (inode): inode field bounds and flag combinations.
- `XFS-INV-INOBT` (inode): inode btree and chunk rules.
- `XFS-INV-BMAP` (file): extent and fork mapping rules.
- `XFS-INV-SYMLINK` (file): symlink length and block rules.
- `XFS-INV-SPECIAL` (file): special inode rules.
- `XFS-INV-DIR` (dir): directory block and entry rules.
- `XFS-INV-INV-DIR` (dir): further directory rules, under a doubled prefix.
- `XFS-INV-ATTR` (attr): attribute fork rules.
- `XFS-INV-PPTR` (attr): parent pointer rules.
- `XFS-INV-ACL` (attr): ACL value rules.
- `XFS-INV-RMAP` (shared): reverse-mapping rules.
- `XFS-INV-REFLINK` (shared): refcount and sharing rules.
- `XFS-INV-QUOTA` (quota): quota file rules.
- `XFS-INV-LOG` (log): log header, item and replay rules.
- `XFS-INV-RT` (rt): realtime structure rules.
- `XFS-INV-ZONED` (rt): zoned realtime rules.
- `XFS-INV-METADIR` (metadir): metadata directory rules.

## See also

- [`rules.md`](rules.md): scope and placement rulings for this catalog.
- [Record format](../../.claude/skills/_shared/record-format.md), [glossary](../../.claude/skills/_shared/glossary.md) and
  [conventions](../../.claude/skills/_shared/conventions.md).

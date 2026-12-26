# ext4 catalog

## Format

ext4, the Linux extended filesystem (with its jbd2 journal and the ext3 forms the ext4 driver still reads). The authority is the
Linux kernel driver (`linux`, class `reference-implementation`, `sources.json`); e2fsprogs supplies the official tools and the
checker. Each case in `cases.jsonl` is one on-disk form a reader must handle; each invariant in `invariants.jsonl` is one rule
every valid volume obeys, with the edit that breaks it.

## Current as of

linux `v7.3` (c03c1a14507d) and e2fsprogs `v1.47.4` (7ee1d505ef3b), as `sources.json` pins them, with the version cut-off at linux
v2.6.28 and e2fsprogs v1.41.0. Checks passed on 2026-12-10. IDs are permanent from here on: a later run appends and retires.

## State

Counts from the records after the record-format 2 migration and the follow-up (`rules.md` version 5 in force; the audit line below
predates the migration).

- **Cases** (1033 since the blind gap review added 88; the counts of this line are from before it): 1442 records. Live 945: 841 `hypothesis`, 104 `reader-only`; confidence `sourced` 817, `hypothesis` 128; 41 live
  past forms (a `superseded_by` link). Retired 497: duplicate 216, out-of-scope 190, moved-to-invariant 87, wrong 4. Build
  routes: 2086 by a writer, 415 by a field edit. One case (QUOTA-004) carries an `open` entry, kept by design.
- **Invariants:** 459 records. Live 314: ALLOC 22, BLOCKMAP 4, CONVERT 1, CRYPT 13, CSUM 5, DIR 21, EXTENTS 23, FASTCOMMIT 8,
  HTREE 24, INLINE 9, INODES 24, JOURNAL 35, LAYOUT 32, LINKS 11, MMP 5, OWNER 1, QUOTA 16, STATE 14, SUPERBLOCK 11, VERITY 8,
  XATTR 27. Retired 145: duplicate 71, moved-to-case 67, out-of-scope 5, wrong 2.
  - Reader actions (entries of live invariants): error-on-access 235, not-detected 178, refuses 83, warn-continue 33,
    goes-read-only 22, read-only-only 13, unobserved 9.
  - Checker actions: fix-no-loss 202, fix-discards-data 130, abort 40, not-detected 34, report-only 20, unobserved 9.
- **Writer recipes:** 97 (`writer-recipes.jsonl`).
- **Ledger:** 94 rows; recorded as latest-tools-option 43, older-driver 35, latest-driver 8, none 8.
- **Variation:** 1659 rows over 14 objects (superblock 277, directory 165, inode 159, file mapping 158, journal 156, xattr set 121,
  allocation 112, encryption 89, fast commit 89, file name 88, orphan 73, quota 69, verity 57, mmp 46). Every live case is named
  in a row.
- **Map:** 3252 rows over 10 lists. On-disk lists (6): 1510 keys, 1337 to records, 173 not-relevant. Invariant lists (4): 1742
  keys, 885 to records, 857 not-relevant. Recipe lists are not mapped.
- **Audit:** five waves (10, 10, 10, 12, 12 auditors) confirmed 13, 35, 22, 11 and 3 findings (major 7, 28, 16, 7, 1). The stop
  rule (two waves in a row with no confirmed major finding) is not met; see `.corpus-work/ext4/phase1-stop.md`.
- **Coverage of the waves:** the five waves logged 42,687 lines read, of about 255,000 in the kernel's and e2fsprogs' ext4 sources (54 files). They had
  not read, among others, `xattr.c`, `inline.c`, `indirect.c`, `fast_commit.c`, most of `fs/jbd2`, `fs/crypto`, `fs/verity`, and e2fsck's passes 2 to 5.
- **Blind gap review (2026-12-24, two rounds; corpus-audit):** 66 listers who never saw the catalog, 160,266 lines in 63 slices (reader and layout code, checker,
  writers, the e2fsprogs tests) and three without slices: 4,224 needs, 942 of them open after matching, judged in 360 groups. Major gaps 48 (4 without any
  record, 44 with a record whose disk was too weak), minor 85. Major gaps named by one lister 11, by two 11, by three 7, by four or more 19. 44 of the 48 have a disk now:
  34 new disks and an unlocked view of one, for 32 new cases and 8 breaks of old rules. 73 of the 85 minor ones have one too: 54 more fixtures (52 disks, 2 with an unlocked view as well), several valid forms per
  disk and one break per broken disk; what has none is in `not-covered.md` with its reason. A second look at 164 `held` needs found 12 wrong (7%), so more gaps of the "record is there, its disk is too weak"
  kind are likely. Not read: mballoc, the extent status cache, dquot.c, most of the kernel's VFS side, tdb and other helpers.
- **Blind gap review, second round:** new listers with other points of view read 21 of the slices with three or more major gaps again (45,123 lines): 1,341 needs, 256 open, 178 groups. Major gaps 7 (named by one
  lister 5, by two 1, by four 1), all with a disk; minor 29, 17 with a disk. 19 more disks and an unlocked view. A second look at 53 `held` needs found 3 wrong (6%). Majors fell from 48 to 7, but most of the 7 were
  seen by one lister only, so single ones are still to be found, above all in combinations of old features. The other 42 slices were read once.
- **Disks that did not show their case (2026-12-25):** 6 cases (EXT4-INV-DIR-019, EXT4-INV-XATTR-015, EXT4-BG-005, EXT4-BG-001, EXT4-FC-054, EXT4-FC-062: four disks built
  again, two new ones and an unlocked view) and 4 disks for 5 cases without one of their own (EXT4-EXTENTS-018, EXT4-EXTENTS-019, EXT4-HTREE-015, EXT4-JOURNAL-088, EXT4-VERITY-020). 740 fixtures now, 1349 of 1350 forms contained. These VMs
  ran on QEMU's emulation (TCG), not on KVM; the kernel and the tools are the pinned ones.
- **One answer per case, disks looked at again (2026-12-26, SI-127):** 23 cases and EXT4-INV-HTREE-017 moved to 13 new disks that show them, 7 disks built again under their name, 4 disks
  retired (`fixture-plan.md`, last section). 749 fixtures now.
- **Refused disks made small (2026-12-26, SI-127):** 12 disks with one wrong superblock field built again under their name with 8 objects in place of 11,620, so that each has its whole listing as
  the lenient answer (`fixture-plan.md`, last section); two of them, LAYOUT-005 and SUPERBLOCK-005, only the label and the UUID, for the lost size is stored nowhere else. Still 749 fixtures. Known gap: EXT4-LINK-008 (`ext4-4k-links-wrapped`) has no lenient answer; its inode reads whole, but each of its 65,536 names would need rows.
- **One view per disk (2026-12-26, SI-129):** the 100 disks whose log holds something have the view after its replay, and no other. Few of them differ from the disk as it lies in
  a name or in content; the disks of EXT4-JOURNAL-102 to EXT4-JOURNAL-111 were built to differ.
- **Decisions:** 1061 duplicate pairs decided (`dups-decided.tsv`); 142 source files set aside (`sources-skipped.tsv`).
- **Phase 2 fixtures (2026-12-13, after wave 2):** 145 fixtures in `images/ext4/` (lint 0 problems, every manifest verified).
  749 of 945 cases are in a fixture (570 by a rule, 179 claimed without one); 757 of 1259 forms (`coverage.md`, 146 uncovered
  forms with a rule). Wave 2 built 100 planned fixtures and rebuilt 2, including the crash states (orphan list, orphan file,
  journal and fast-commit replay).
- **Phase 2 fixtures (2026-12-13, after wave 3):** 281 fixtures in `images/ext4/` (lint 0 problems, all 281 manifests
  verified). 889 of 1259 forms contained (653 by a rule, 236 claimed without one; `coverage.md`, 72 uncovered forms with a
  rule). Wave 3 built 133 fixtures with aimed cases (144 aimed: 86 held by a rule, 58 claimed without one, none missed) and
  re-derived ext4-4k-edit-dir for DIR-018: external journal devices, quota-tools, interrupted e2fsprogs runs (TEST_IO cut
  points), crashes followed by host edits, a per-step writer kernel, a non-root mke2fs, fuse2fs, and images up to 4 GiB.
- **Phase 2 fixtures (2026-12-14, after wave 4):** 602 fixtures, all stored as dynamic VHDX (lint 0 problems, all 602
  manifests verified). 1241 of 1259 forms contained (716 by a rule, 525 claimed without one; `coverage.md`). Wave 4 built
  20 gap fixtures for 39 of the 50 cases no fixture held, and 290 break fixtures (one per invariant: a parent design plus
  debugfs host edits, built by `.corpus-work/skills-edit17/brk.py`). The 18 forms left (11 cases, 7 invariants) are in
  `not-covered.md` with their reasons.

## Known gaps

Known limits for the versions above, for a later run to take up:

- Build traces (corpus-discover step 4b) cover every area: `traces/` holds 13 writer traces and 12 reader traces, and every live
  case and invariant was checked against them (rules version 4). 83 cases and 14 invariants carry an `open` question for the user
  (18 question groups: the checker value of a journal replay, fix-no-loss against fix-discards-data, field edits naming an
  allocator-chosen block, `requires` without a slot for a value or an absent option, whether a field-edit record inherits its
  base's `requires`, and others); each is in the record's `open` entry. EXT4-INV-LAYOUT-025 has no build. The traces could not
  follow quota-tools (`quotacheck`, `quotaon`, `setquota`).
- Phase 2 (wave 3) not built: images over 4 GiB, left for the user's decision on huge images (ext4-4k-huge 17-40 TiB,
  huge-no64 16 TiB, edit-blockmap 9 and 16 TiB, huge-fast-commit over 4 TiB, journal-max 10-80 GiB, journal-dev-huge 9.8 GiB,
  journal-2g and e2fsprogs-1-42-journal-2g 4.1-5 GiB) or over about 1 GiB of real data (largedir-huge, VERITY-021/022);
  the verity signature cases (no CONFIG_FS_VERITY_BUILTIN_SIGNATURES); the v2.6.28 writer (its VM userspace dies: executable
  pages from the 9p root read corrupt; a block-device root is the next route); DIR-020 (e2fsck -D 1.41.0 loops); VERITY-010
  (a 64 KiB-page guest); CONVERT-008 (chattr +e leaves a file e2fsck flags). The wave-3 tool changes to the skills are staged in
  `.corpus-work/skills-edit15` (STAGED.md says how to apply them and fix the build records' script path).
- `variation.tsv` lists lazy_bg and snapshot_bitmap under EXT4-SB-050, but EXT4-INV-SUPERBLOCK-009 says e2fsck refuses them; the
  row should name the invariant.

- `sources.json`: the per-source `writer_notes` still describe debugfs as a writer (pre-version-3 text); the top-level `writers`
  entries carry `paths` (and `until` for the ext3 driver).
- Tooling: `variation.py --check --done` and `lint-catalog.py` do not report a live case named in no `variation.tsv` row; this
  catalog was checked for it by a script of its own (none left).
- Not re-checked: whether the invariants beside four forms placed as cases in the variation table (EXT4-FC-064, EXT4-INV-DIR-018,
  EXT4-BG-033, EXT4-BG-034) describe the same bytes and need narrowing; and the checker result of the depth-5 extent trees at
  1 KiB blocks (EXT4-EXTENTS-009, EXT4-JOURNAL-093 give the 4 KiB repair).
- Release dating: `since_recheck.py` left lines on 176 cases and 26 invariants. 21 are citation errors: SB-001, -007, -013, -015,
  -018, -019, -020, -033, -034, -035, -038, -039, -043, -061, -065, -066, -067, -069, -070, -081, -089 cite commits 3839e6572377,
  50e1e10fa0ac or f3db3566b5e1 `at v1.40`, first in `E2FSPROGS-0_5B`. 19 cases (BLOCKMAP-001..007, FILESIZE-008/009,
  SPARSE-001..007/012) cite 30fab293065b `at PQ_SNAPSHOT_971103`, first released in `E2FSPROGS-1_12`.
- Ledger rows V-067 to V-075 carry line numbers not re-checked by hand; V-067 to V-078 have no change-point entries.
- Invariant `since`: QUOTA-002/003/007/008 not swept; CRYPT-010's since v4.1 rests on a weak partial check. 72 invariant claims
  were "cannot tell" at re-review.
- Review error rate: first-pass confirmed rates were above 1% in most areas; the catalog does not claim to be below 1%.
- Not established: the VFS meaning of a `security.capability` value (`security/commoncap.c` is outside the source paths).
- Settled scope, for the record: reserved fields only a byte edit can set follow `rules.md` section 1 (one record per field group,
  a case where driver and e2fsck ignore them, an invariant where either refuses or repairs); container formats (e2image, qcow2,
  Android sparse) are out (conventions section 7 item 3).

The checks behind "Current as of": `lint-catalog.py --done` on every structured file and on this README, `variation.py --fs ext4
--check --done`, `unmapped-anchors.py --fs ext4` (also with `--lists-dir .corpus-work/ext4/lists/invariant`), `check-citations.py`
on the `.jsonl` files, `find-dups.py --done --decisions dups-decided.tsv` on cases and invariants, after regenerating the lists
with the scripts in `tools/corpus/ext4/anchors/` and `invariants/`.

## For the next phase

- **Words of the stored observations against the records** (settled on 2026-12-23). `observe-again.tsv`: the words that the first engine's
  observations had wrong, with the right one. `word-differences.tsv`: what still differs from the records after that. `word-decisions.tsv`: the
  decision for each difference: `corrected` or `entry added` (the record changed, its `notes` say what was seen), `record right` (the word is
  the mount's own, or comes from another object, the base volume or the volume's state) and
  `not observed`. The checker words of disks that several cases share and that only
  say `fix-no-loss` or `abort` where the record says `no-change` have no row there: e2fsck's exit is for the whole volume, so they say nothing of one case.
- **Unknown words.** ext4-4k-huge (EXTENTS-013, -014, XATTR-032, -055) and ext4-64k-e2fsprogs-1-41-htree (DIR-020) are too large to observe again;
  FC-008: the kernel does not know the mount option of ext4-4k-fc-debug-force, where observe stops, as on ext4-4k-fast-commit-tune2fs-crash.
  EXTENTS-008's checker word is from the sources (not-covered.md).
- **CSUM-017's case rule** holds on every metadata_csum volume with a folder of two blocks, so 450 tallies count the case; only ext4-1k-dir-no-tail has the form.
  Make the rule `-` when all tallies are published again anyway.
- **Columns.** `word-differences.tsv`: `image` is `shared` when the disk holds several cases; `likely` is the tool's guess and is replaced by `word-decisions.tsv`.
  `observe-again.tsv`: `reason` begins with "checker word" for the checker's word, else it is the reader's; `engine` is the commit of the engine that saw it, `-` when worked out from the stored files.
- **Writers** (`writers` in `sources.json`): the ext4 driver (reference writer and reader), the ext3 driver up to v4.3, mke2fs,
  tune2fs, e2fsck, resize2fs, e2fsdroid, fuse2fs, e4defrag, e2undo. debugfs and byte editors are build methods, never writers.
- **Foreign creator:** quota-tools `quotacheck` makes the starting quota files of the QUOTA reader-only cases.
- **Older writers:** 79 live past forms name an `older:` era: ext4 driver releases from v2.6.28 to v6.19, the ext3 driver (v2.6.28
  and v4.2, 13 cases), and mke2fs, tune2fs, e2fsck, resize2fs and fuse2fs releases from v1.41.0 to v1.47.3. The ledger's `driver_needed`
  names linux v2.6.28, v2.6.30, v2.6.39, v3.1, v3.6, v4.0, v4.3, v4.19, v5.15, v6.1, v6.12, v6.19 and e2fsprogs v1.41.6,
  v1.42.4, v1.42.11, v1.42.13, v1.43.9, v1.44.2, v1.45.4, v1.45.5, v1.45.7, v1.46.3.
- **Version survey** (`survey` in `sources.json`): cut-off linux v2.6.28, e2fsprogs v1.41.0; checkpoints linux v3.1, v3.16,
  v5.2, v5.15 and e2fsprogs v1.42.4, v1.43.3, v1.47.3.
- **Migrating mounts:** keep an image of every before-case whose after-case is reached by mounting or checking it; the after-cases'
  notes name them.
- **Mount-option dependence:** invariants whose result depends on a mount option carry it in `depends_on` (mostly `errors=`).
- **Build notes:** debugfs (v1.43 to v1.47.4) copies the journal UUID with the wrong stride (`debugfs/do_journal.c:355-357`), so it
  cannot write the journal-v3 UUID form (JOURNAL-027); the orphan-file clamp is 8 blocks, not 8 MiB (unparenthesised macros).
  The CRYPT-002 break needs the patched debugfs of `tests/f_bad_encryption/mkimage.sh`. EXTENTS-030 is refused from v4.8: read it
  with an older kernel. JOURNAL-024/026 may need `open -w -f` for journal_dev images. Blocks above the host page size (8 KiB to 64 KiB on a 4 KiB page
  host) mount from linux v6.19 with CONFIG_TRANSPARENT_HUGEPAGE, never with encrypt; older kernels need a 64 KiB page host
  (EXT4-R-097).
- **Writer recipes** (`writer-recipes.jsonl`): operations (resize, convert, defragment, undo, populate) whose resulting forms are
  cases.

## Features

Case features (owning area from `rules.md` section 0):

- `EXT4-SB` (superblock): superblock fields, feature words, counts, limits and their values.
- `EXT4-GEOM` (superblock): volume geometry: block size, blocks and inodes per group, descriptor size, volume size limits.
- `EXT4-BG` (superblock): group descriptors, their size, flags and backup placement (meta_bg, sparse_super).
- `EXT4-MMP` (superblock): multi-mount protection block and its states.
- `EXT4-STATE` (superblock): clean, error and orphan-pending volume states and error records.
- `EXT4-RESIZE` (superblock): online-resize reservations (resize inode, reserved GDT blocks) and grown volumes.
- `EXT4-BIGALLOC` (superblock): cluster allocation.
- `EXT4-SPECIAL` (superblock): reserved inodes: bad blocks, root, boot loader and the reserved range.
- `EXT4-INODE` (inode): inode record size, extra fields, flags and generation.
- `EXT4-TIME` (inode): timestamps, extra epoch bits, nanoseconds and creation time.
- `EXT4-OWNER` (inode): uid, gid and their high halves.
- `EXT4-HURD` (inode): volumes with the Hurd as creator OS and their inode fields (translator, author, mode high).
- `EXT4-FILESIZE` (inode): file sizes, huge files and block counts.
- `EXT4-SPECIALFILE` (inode): device, FIFO and socket inodes.
- `EXT4-EXTENTS` (mapping): extent trees, depths, unwritten extents.
- `EXT4-BLOCKMAP` (mapping): indirect block maps.
- `EXT4-SPARSE` (mapping): holes and preallocated ranges.
- `EXT4-INLINE` (mapping): inline data of files (and the shared inline-data forms).
- `EXT4-DIR` (directory): linear directory blocks, entries, rec_len and checksum tails.
- `EXT4-HTREE` (directory): hashed directory indexes, hash versions and depths.
- `EXT4-NAME` (directory): file name bytes, lengths and encrypted names.
- `EXT4-CASEFOLD` (directory): case-insensitive directories and their encoding.
- `EXT4-LINK` (directory): hard links and link counts.
- `EXT4-SYMLINK` (directory): fast, slow, inline and encrypted symlinks.
- `EXT4-XATTR` (xattr): in-inode, block and EA-inode extended attributes.
- `EXT4-ACL` (xattr): POSIX ACL values.
- `EXT4-JOURNAL` (journal): jbd2 journal superblock, blocks, tags, revokes and replay states.
- `EXT4-FC` (journal): fast-commit area and tags.
- `EXT4-ORPHAN` (journal): orphan list and orphan file.
- `EXT4-ALLOC` (alloc): block and inode bitmaps, flex groups, allocation placement.
- `EXT4-CSUM` (csum): checksum seeds, algorithms, metadata_csum and gdt_csum forms.
- `EXT4-CRYPT` (crypt): encryption policies, contexts and encrypted contents.
- `EXT4-VERITY` (verity): verity descriptors and Merkle trees.
- `EXT4-QUOTA` (quota): quota inodes and quota file format.
- `EXT4-CONVERT` (convert): forms left by feature changes, migrations and interrupted conversions (tune2fs, extent migration).

Invariant areas (owning area from `rules.md` section 0; the records' `area` slug in brackets):

- `EXT4-INV-SUPERBLOCK` (superblock, `superblock`): superblock field bounds and consistency.
- `EXT4-INV-LAYOUT` (superblock, `layout`): group layout, descriptor placement and metadata overlap.
- `EXT4-INV-STATE` (superblock, `state`): volume state and error-record rules.
- `EXT4-INV-MMP` (superblock, `mmp`): MMP block rules.
- `EXT4-INV-INODES` (inode, `inodes`): inode field bounds and flag combinations.
- `EXT4-INV-OWNER` (inode, `owner`): ownership field rules.
- `EXT4-INV-EXTENTS` (mapping, `extents`): extent tree shape, bounds and ordering.
- `EXT4-INV-BLOCKMAP` (mapping, `blockmap`): indirect block map bounds.
- `EXT4-INV-INLINE` (mapping, `inline`): inline data size and xattr rules.
- `EXT4-INV-DIR` (directory, `dir`): directory entry and block rules.
- `EXT4-INV-HTREE` (directory, `htree`): hash index shape and bounds.
- `EXT4-INV-LINKS` (directory, `links`): link counts and reachability.
- `EXT4-INV-XATTR` (xattr, `xattr`): xattr entry, block and EA-inode rules.
- `EXT4-INV-JOURNAL` (journal, `journal`): journal superblock, block and replay rules.
- `EXT4-INV-FASTCOMMIT` (journal, `fastcommit`): fast-commit tag rules.
- `EXT4-INV-ALLOC` (alloc, `alloc`): bitmap and free-count consistency.
- `EXT4-INV-CSUM` (csum, `csum`): checksum seed and algorithm rules.
- `EXT4-INV-CRYPT` (crypt, `crypt`): encryption context and policy rules.
- `EXT4-INV-VERITY` (verity, `verity`): verity descriptor and Merkle tree rules.
- `EXT4-INV-QUOTA` (quota, `quota`): quota file and usage rules.
- `EXT4-INV-CONVERT` (convert, `convert`): rules on converted volumes.

## See also

- [`rules.md`](rules.md): scope and placement rulings for this catalog.
- [Glossary](../../.claude/skills/_shared/glossary.md) and [conventions](../../.claude/skills/_shared/conventions.md).

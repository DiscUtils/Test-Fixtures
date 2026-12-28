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

Counts of 2026-12-27, after the reduction. IDs have gaps: an ID that went is never given again.

- **Cases:** 475 (`hypothesis` 369, `proven` 55, `reader-only` 51). Build routes: 673 by a writer, 143 by a field edit.
- **Invariants:** 318: ALLOC 22, BLOCKMAP 4, CONVERT 1, CRYPT 14, CSUM 5, DIR 21, EXTENTS 23, FASTCOMMIT 8, HTREE 24, INLINE 9, INODES 24, JOURNAL 36,
  LAYOUT 33, LINKS 12, MMP 5, OWNER 1, QUOTA 16, STATE 14, SUPERBLOCK 11, VERITY 8, XATTR 27.
- **Fixtures:** 593 in `images/ext4/`. 789 of the 793 forms are contained (`coverage.md`); `not-covered.md` names what has no disk of its own, with the reason.
- **Reduction (2026-12-27):** 558 of the 1033 cases went by the rules of the shared branch, 534 of them dropped, 23 folded into a case that stays (as a variant of it) and one moved
  to a rule (EXT4-INV-CRYPT-014); 159 fixtures held nothing else and went too. `reduced.tsv` has a row for each: its reason and the case that covers it now, `-` where none is needed.
  Where a case that went was the base of a build or a break, the record now writes that base out. The answers of the disks that stay are the same but for the entries of the cases that went, the folds, the disks
  built again and the links (`fixture-plan.md`, last section). Where a disk would have lost a lenient answer, or its
  last readable case, the credit moved to a live case (`ext4-4k-nojournal-edit`, `ext4-4k-kernel-4-19`).
- **Writer recipes:** 97 (`writer-recipes.jsonl`). **Ledger:** 94 rows.
- **Variation:** 1576 rows over 14 objects. Every case is named in a row.
- **Map:** 3252 rows over 10 lists: 2080 keys to records, 1172 not relevant.
- **How complete:** five audit waves confirmed 13, 35, 22, 11 and 3 findings (major 7, 28, 16, 7, 1). A blind gap review in two rounds (2026-12-24: listers who never saw the
  catalog) found 48 and then 7 major gaps; all but the ones in `not-covered.md` have a disk. Most of the last 7 were seen by one lister only, so single gaps are still to
  be found, above all in combinations of old features. Not read by the review: mballoc, the extent status cache, dquot.c, most of the kernel's VFS side, tdb and other helpers.
- **One answer per case** (SI-127, SI-129): each disk has one view, after the replay of its log where it has one. Known gap: EXT4-LINK-008 (`ext4-4k-links-wrapped`) has no
  lenient answer; its inode reads whole, but each of its 65,536 names would need rows.
- **Decisions:** 336 duplicate pairs decided (`dups-decided.tsv`); 142 source files set aside (`sources-skipped.tsv`).

## Known gaps

Known limits for the versions above, for a later run to take up:

- Build traces (corpus-discover step 4b) cover every area: `traces/` holds 13 writer traces and 12 reader traces, and every live
  case and invariant was checked against them (rules version 4). The traces could not follow quota-tools (`quotacheck`, `quotaon`, `setquota`).
- Not built: `not-covered.md`. The verity signature forms have no kernel support here (no CONFIG_FS_VERITY_BUILTIN_SIGNATURES).
- `variation.tsv` lists lazy_bg and snapshot_bitmap under EXT4-SB-050, but EXT4-INV-SUPERBLOCK-009 says e2fsck refuses them; the
  row should name the invariant.
- `sources.json`: the per-source `writer_notes` still describe debugfs as a writer (pre-version-3 text); the top-level `writers`
  entries carry `paths` (and `until` for the ext3 driver).
- Tooling: `variation.py --check --done` and `lint-catalog.py` do not report a live case named in no `variation.tsv` row; this
  catalog was checked for it by a script of its own (none left).
- Release dating: `since_recheck.py` left lines on 176 cases and 26 invariants before the reduction, 21 of them citation errors.
- Ledger rows V-067 to V-075 carry line numbers not re-checked by hand; V-067 to V-078 have no change-point entries.
- Invariant `since`: INV-QUOTA-002/003/007/008 not swept; CRYPT-010's since v4.1 rests on a weak partial check. 72 invariant claims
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
- **Unknown words.** ext4-4k-huge (EXTENTS-013, EXTENTS-014, XATTR-032) is too large to observe again.
- **CSUM-017's case rule** holds on every metadata_csum volume with a folder of two blocks, so 425 tallies count the case; only ext4-1k-dir-no-tail has the form.
  Make the rule `-` when all tallies are published again anyway.
- **Columns.** `word-differences.tsv`: `image` is `shared` when the disk holds several cases; `likely` is the tool's guess and is replaced by `word-decisions.tsv`.
  `observe-again.tsv`: `reason` begins with "checker word" for the checker's word, else it is the reader's; `engine` is the commit of the engine that saw it, `-` when worked out from the stored files.
- **Writers** (`writers` in `sources.json`): the ext4 driver (reference writer and reader), the ext3 driver up to v4.3, mke2fs,
  tune2fs, e2fsck, resize2fs, e2fsdroid, fuse2fs, e4defrag, e2undo. debugfs and byte editors are build methods, never writers.
- **Older writers:** 33 live past forms name an `older:` era: ext4 driver releases from v2.6.28 to v6.19, the ext3 driver (v2.6.28
  and v4.2), and mke2fs, tune2fs, e2fsck, resize2fs and fuse2fs releases from v1.41.0 to v1.47.3. The ledger's `driver_needed`
  names linux v2.6.28, v2.6.30, v2.6.39, v3.1, v3.6, v4.0, v4.3, v4.19, v5.15, v6.1, v6.12, v6.19 and e2fsprogs v1.41.6,
  v1.42.4, v1.42.11, v1.42.13, v1.43.9, v1.44.2, v1.45.4, v1.45.5, v1.45.7, v1.46.3.
- **Version survey** (`survey` in `sources.json`): cut-off linux v2.6.28, e2fsprogs v1.41.0; checkpoints linux v3.1, v3.16,
  v5.2, v5.15 and e2fsprogs v1.42.4, v1.43.3, v1.47.3.
- **Migrating mounts:** keep an image of every before-case whose after-case is reached by mounting or checking it; the after-cases'
  notes name them.
- **Mount-option dependence:** invariants whose result depends on a mount option carry it in `depends_on` (mostly `errors=`).
- **Build notes:** debugfs (v1.43 to v1.47.4) copies the journal UUID with the wrong stride (`debugfs/do_journal.c:355-357`), so it
  cannot write the journal-v3 UUID form (JOURNAL-027); the orphan-file clamp is 8 blocks, not 8 MiB (unparenthesised macros).
  The EXT4-INV-CRYPT-002 break needs the patched debugfs of `tests/f_bad_encryption/mkimage.sh`. JOURNAL-026 may need `open -w -f` for journal_dev images. Blocks above the host page size (8 KiB to 64 KiB on a 4 KiB page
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

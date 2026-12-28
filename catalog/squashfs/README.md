# squashfs catalog

## Format

SquashFS 4.0, the compressed read-only filesystem of Linux. The authority is the Linux kernel driver (`linux` `fs/squashfs/`,
class `reference-implementation`, `sources.json`); squashfs-tools (mksquashfs, sqfstar, unsquashfs) and squashfs-tools-ng
(gensquashfs, tar2sqfs, libsquashfs, rdsquashfs, sqfs2tar) are the writers and the other readers, and
`squashfs-tools-ng:doc/format.adoc` is an independent description used as a pointer, never as the authority. Each case in
`cases.jsonl` is one on-disk form a reader must handle; each invariant in `invariants.jsonl` is one rule every valid image obeys,
with the edit that breaks it and what the kernel does then. SquashFS has no checker.

## Current as of

linux `v7.3` (c03c1a14507d), squashfs-tools `4.7.5` (708c59ae8085) and squashfs-tools-ng `v1.3.2` (667faf69cc35), as
`sources.json` pins them, with the cut-off at format 4.0 (linux v2.6.29, squashfs-tools 4.4, squashfs-tools-ng v0.1). The audit
stopped after seven waves, not because a wave came back clean (below); a blind gap review followed on 2026-12-24; the catalog was reduced on 2026-12-27 (below). The IDs were
compacted on 2026-12-22, after the retirements of Phase 1, and are permanent from here on. `renumbered.tsv` maps every earlier ID to its record
of today, or to the one that took over from it; IDs from before the first compaction (2026-12-19, commit `cae8d9aa`) are not in it. It is kept as it
was: some of the records it leads to are gone since, and `reduced.tsv` says which. The 44 retired records are in git at commit `41fbcd93`.

## State

`rules.md` version 3 in force (record format 5).

- **Cases:** 166 live (139 `hypothesis`, 27 `reader-only`); confidence `sourced` 119, `hypothesis` 47; no past forms
  (the cut-off is the first 4.0 release). Build routes: 273 by a writer, 55 by a field edit. No case has an open question.
- **Reduced** (2026-12-27): 418 of the then 584 cases went, with 372 of the 641 images, because each showed no reader mistake of its own on a
  disk a reader meets. `reduced.tsv` gives the reason for each and the record that tests the same mistake, if one does; the records are in git
  before that date. One of them, a folder that holds a folder above it, became SQUASHFS-INV-DIRECTORY-018 and kept its image, squashfs-dir-040.
- **Invariants:** 92 live, 17 retired: PACKING 16, VOLUME 24, DIRECTORY 17, XATTR 16, INODE 10, DATA 9; 118 breaks. What the
  kernel does, one entry per rule and path: error-on-access 52, refuses 38, not-detected 35, warn-continue 6. `break-order.tsv` says, for the 21 rules
  with several breaks, which to build first and which others really fail differently.
- **Pruned:** 37 whole rules and 8 single breaks of rules that stay, 51 breaks in all, because each tested no reader mistake of its own;
  `pruned.tsv` gives the reason for each of the 45, and the text of each rule. 17 of the rules and 4 of the single breaks (24 breaks)
  went after Phase 2 had built the images; their records stay, retired.
- **Corrected from the built images** (2026-12-23, Linux 7.3): the reader words of 9 records, stale texts, and in the notes, as
  "Another right reading", what other readers may do where the format lets them; the word expected is always Linux's.
- **Ledger:** 3 rows: latest-tools-option 1 (LZMA, compression id 2, written by squashfs-tools-ng), older-driver 1 (the unused
  field of the xattr id table, mksquashfs 4.4), none 1 (the xattr table start before squashfs-tools 4.1).
- **Variation:** 552 rows over 10 objects (xattr 88, inode 85, file data 80, fragment 62, superblock 61, directory 55, id table 35,
  metadata block 31, compression options 29, export table 26).
- **Map:** on-disk lists (2): 766 keys, 612 to records, 154 not-relevant. Invariant lists (2): 485 keys, 227 to records, 258
  not-relevant. Recipe lists are not mapped.
- **Audit:** seven waves (`rules.md` section 0; the limit was raised from 4 on request). Waves 1 to 6 attacked every one of the 343 source slices
  at least once, 340 of them at least twice.

  | Wave | Auditors | Confirmed | Major | Minor |
  |---|---|---|---|---|
  | 1 | 12 | 20 | 11 | 9 |
  | 2 | 12 | 11 | 9 | 2 |
  | 3 | 12 | 11 | 7 | 4 |
  | 4 | 8 | 6 | 3 | 3 |
  | 5 | 58 | 131 | 86 | 45 |
  | 6 | 40 | 62 | 34 | 28 |
  | 7 | 12 | 4 | 1 | 3 |

- **Blind gap review** (2026-12-24): 15 readers (Sonnet 5.6) went through 36,299 lines of the sources in 15 slices, and three (Opus 5.6) wrote
  from their own knowledge, each without the catalog: what must a test set for a SquashFS reader hold? They named 1734 needs. 17 matchers
  (Sonnet) held them against the catalog: 1377 held, 259 partly, 15 absent, 63 ruled out, 20 no need. Six judges (Opus) decided the 274 partly held and
  absent ones, in 210 groups: 14 were real, once the same ones were put together, 9 major and 5 minor. All 14 are built, as five new cases
  (SQUASHFS-NAME-017, -018, -019, SQUASHFS-FILE-046, SQUASHFS-SYMLINK-019), two changed ones (SQUASHFS-SB-026, SQUASHFS-XATTR-004) and eight breaks.
  9 of the 14 were named by one of the 18 readers alone, so another round would probably find a few more.
  A second look at 69 of the 1377 needs marked held put 2 wrong (3%), both explained under "Known gaps"; for all of them that makes about 40 needs
  that are not quite held (95% sure: 5 to 140), most of them details of a form that is there.
  Not read: the rest of `mksquashfs.c`; the action, pseudo, tar, sort and reader sources of squashfs-tools; the headers of the tools, compatibility
  code, tests and option parsing; `unsquash-1.c` to `unsquash-3.c`. One reader (slice 8) saw 31 lines of another's list in a shared folder and used none.
- **Checked by running,** on 2026-12-22 before the last fix rounds and the pruning: 1135 of the then 1149 build routes made their
  form with the real writers; of 1146 images mounted on linux v7.3, 1098 agreed with the record, 12 differed and led to corrections,
  and the rest had no stated result to compare or were not run; all 163 breaks of that time were applied and mounted. Routes and
  breaks changed since then were rerun only in part. The six breaks added after that run (the second of SQUASHFS-INV-DIRECTORY-016,
  SQUASHFS-INV-VOLUME-001, SQUASHFS-INV-VOLUME-015 and SQUASHFS-INV-VOLUME-016, and the second and third of SQUASHFS-INV-PACKING-005)
  were mounted the same evening, and all six did what the record says.
  After the ID compaction every route was built again: 1163 of the 1170 made their form, and the other 7 need a special tool build or
  an image of several gigabytes. Nothing was mounted in that run.
- **Decisions:** 89 duplicate pairs decided (`dups-decided.tsv`); 86 source files set aside (`sources-skipped.tsv`).

- **Phase 2:** 269 images. 40 cases about single files and folders stand on 11 shared disks, each in `/cases/<ID>/` (`merged.tsv`; the
  folders of cases that were removed later are still on them); the others have an image for each case or variant, and each break has its own. A case whose form
  is the whole volume, or whose wrong reader also errs on other cases' files, keeps its own. `checklist.tsv` and `coverage.md` say what they
  hold, `not-covered.md` what they do not. Each case and break names a reader with one mistake (`case-shows.tsv`, `break-shows.tsv`), or says why
  nobody can visibly go wrong. `reader-siblings.tsv` names, for each such reader, a volume with the same structure and without the case's value on
  which it is right; without one (`NO SIBLING`) the image shows that the reader is wrong, not that it is the case that makes it so.
  `linux-differs.tsv` lists where the sound reader of the proofs and Linux differ, and who is right; `word-differs.tsv` the observed words that
  the records do not state (none; `word-differs.py` checks it). A few breaks are `judged`: the mistake is plausible, and no reader proves it.
  `check-citations.py` names 22 tables of this folder as problems: they have no column for a source pointer, and need none.

## Known gaps

- **Wave 7's low count does not show that the catalog is nearly free of mistakes.** Its 12 auditors (Sonnet 5.6) read source
  slices and records and all four confirmed findings came from one of them, a record auditor. As a control, pairs of
  auditors got the catalog as it was before wave 6, with 13 mistakes in it that wave 6 had found. On the same brief a Sonnet 5.6
  pair found 1 of them and an Opus 5.6 pair 2. Two more Sonnet pairs got only the seven slices that hold the 13: with the same brief
  they found 0, and with the facts first written down by someone who had not seen the catalog also 0. The samples are small, but one
  pass over a slice misses most mistakes of this kind. The list also favours wave 6: 8 of the 13 were found there by auditors who
  were reading records or other files, not these slices. The second of those pairs had noted 57 facts without a record and dropped
  them; checked afterwards, they held one missing form (SQUASHFS-INV-PACKING-005) and one wrong note. What wave 7 shows is only that one more pass
  found little. The last wave that found many is wave 6 (34 major, 22 of them a form without a case), and after
  its fixes only wave 7 looked again. Expect Phase 2 to find more missing forms and wrong claims, and treat a route's stated
  flags and layout as a hypothesis until a fixture's tally confirms it.
- **Two needs of the blind review have no image of their own.** An all-zero block that is stored and has data behind it: whether a block is a
  hole follows from its size word, and no plausible reader looks at the content instead.
  An xattr id table that starts in the padding after `bytes_used`: the padding is zeros, so the table has zero ids, which SQUASHFS-INV-XATTR-001 breaks.
- **Forms left out on purpose**, because another case tests the same reader mistake or no writer makes them: a 65537-byte entry
  name written with a wrapped length, duplicate names of 256 bytes (SQUASHFS-NAME-010 has the shorter ones), the link count of a
  directory filtered by a glob (SQUASHFS-INODE-008 has a stored count that is not the counted one), bits 48 to 63 of the xattr references
  (SQUASHFS-SB-058), an lz4 fragment stored longer than its content (SQUASHFS-COMP-031), inode number 0xFFFFFFFF (no writer makes it), and
  a directory index count of 65,535 or one that wraps (images with it take Linux more than 30 minutes to walk). `reduced.tsv` has the others.
- **Compression.** By the scope ruling, only one sample per compressor id (gzip, lzma, lzo, xz, lz4, zstd; data and metadata), the
  options-block framing and the option fields the kernel reads are cases; encoder settings and stream internals are out.
- **Readers that are not graded.** Where squashfs-tools-ng readers or unsquashfs differ from the kernel, records say so in
  `notes` only (for example the tools-ng readers ignore xattrs under NO_XATTRS and refuse unknown xattr prefixes).
- **Vendor forks** (OpenWrt and firmware mksquashfs variants) are not sources; their forms are treated as corruption.

## For the next phase

- **Build host:** WSL Ubuntu 24.04 with mainline linux v7.3 in the QEMU/KVM build VM (`/opt/corpus/vm/vm-run.sh`, as for ext4),
  its kernel built with every squashfs compressor, xattrs, XZ BCJ decoders, `CONFIG_SQUASHFS_FILE_CACHE` and the default
  decompressor mode; squashfs-tools 4.7.5 (gzip, lzo, lz4, xz, zstd) and squashfs-tools-ng v1.3.2 (with lzma) built into
  `/opt/corpus`. A case whose `reader_parameters` names `kconfig:<SYMBOL>` (for example `kconfig:SQUASHFS_XATTR` off) needs a second
  kernel of the same tag.
- **Older writers:** mksquashfs 4.4 (SQUASHFS-XATTR-033), built as the routes say; lzma images come from squashfs-tools-ng (ledger SQUASHFS-V-001), and the v7.3 kernel refuses them.
- **Recipes:** the writer traces in `traces/` (`mksquashfs.md`, `gensquashfs.md`, `squashfs-driver.md`) hold the rules each route
  relies on; build-time defaults matter (squashfs-tools is built with `XATTR_DEFAULT=1`). Option keys are rows of `keys.tsv` (made
  by `.claude/skills/corpus-squashfs/scripts/make_keys.py`); lint checks latest-era routes against it.
- **Reader run:** `mount -t squashfs -o ro,loop`, then read every file, link and xattr of the subject; also run
  `unsquashfs -d <dir> <image>` on each fixture and keep its result (not graded).
- **Cut-off checkpoints:** linux v2.6.29, squashfs-tools 4.4, squashfs-tools-ng v0.1 (`sources.json` `survey`).

## Features

Cases:

- `SQUASHFS-SB` (volume): superblock fields, flags, version, sizes, table start fields and their order.
- `SQUASHFS-ID` (volume): the uid/gid id table.
- `SQUASHFS-INODE` (inode): the common inode header, inode numbers, basic and extended types, nlink.
- `SQUASHFS-TIME` (inode): inode and superblock times.
- `SQUASHFS-OWNER` (inode): uid and gid through the id table index.
- `SQUASHFS-SYMLINK` (inode): symbolic links and their targets.
- `SQUASHFS-DEV` (inode): block and character devices.
- `SQUASHFS-IPC` (inode): fifos and sockets.
- `SQUASHFS-DIR` (directory): directory headers, entry runs, empty directories.
- `SQUASHFS-DIRIDX` (directory): the directory index of extended directories.
- `SQUASHFS-NAME` (directory): entry names, lengths and bytes.
- `SQUASHFS-FILE` (data): regular file inodes, sizes, block lists, block size.
- `SQUASHFS-SPARSE` (data): holes and zero blocks.
- `SQUASHFS-DUP` (data): duplicate files and shared blocks.
- `SQUASHFS-COMP` (packing): the compressor id, its options block and stored-uncompressed blocks.
- `SQUASHFS-META` (packing): the metadata block encoding.
- `SQUASHFS-FRAG` (packing): fragments, the fragment table, tail ends.
- `SQUASHFS-XATTR` (xattr): the xattr tables, id table, prefixes, out-of-line values.

Invariants: `SQUASHFS-INV-VOLUME`, `SQUASHFS-INV-INODE`, `SQUASHFS-INV-DIRECTORY`, `SQUASHFS-INV-DATA`, `SQUASHFS-INV-PACKING` and
`SQUASHFS-INV-XATTR`, one per area above, for the rules on the structures that area owns.

## See also

[rules.md](rules.md), the [record format](../../.claude/skills/_shared/record-format.md), the
[glossary](../../.claude/skills/_shared/glossary.md) and the [conventions](../../.claude/skills/_shared/conventions.md).

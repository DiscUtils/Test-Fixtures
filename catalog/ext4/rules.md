
# Rules for `ext4` records

**Version:** 5, frozen 2026-12-12. **Record format:** version 6. **Changes:**
- 2026-12-30, no rule change: the header names record-format version 6 (areas and names by `areas.tsv`, SI-144).
- 2026-12-12, no rule change (fixture 2): the header names record-format version 5. Its migrations were already in: IDs renumbered
  and section 8 added (3), the Source column and the Phase 2 fields of the pilot's cases (4), the 19 `see` variants and the
  triggers and proofs in `catalog/ext4/` (5). Section 8's note on `/proc/fs/ext4/<dev>/` put right.
- 5, 2026-12-12 (user: "Apply proposed and fables edits" and "Apply all of it"): the record format moved to
  `.claude/skills/_shared/record-format.md` version 2 and this file keeps only what is specific to ext4 (the general
  rulings of versions 2 to 4, the record, placement, the variation dimensions and the reviewer and settler text are there now).
  Filled in the parts the record format leaves to a format: checker verdict mapping (section 3), key mapping and edit-value
  notation (sections 4 and 5), reference kinds (section 5), `keys.tsv` and `locators.tsv`, quotacheck as a `foreign-creator`
  (section 2). Wording fixes from Fable's review of past decisions (section 7). Migration: `migrate-reader-words.py`,
  `migrate-checksum.py`, `migrate-requires.py`, `migrate-variants.py`, `migrate-structures.py` and the fix units on the 99
  `open` entries; report `.corpus-work/ext4/migration-v2-report.md`.
- 4, 2026-12-11 (user, after the step 4b pilots): a build route may carry its own `requires` / `excludes`; a form the text
  forbids, with no writer, is placed by what the reader does. These are in record-format sections 4, 6 and 8 now.
- 3, 2026-12-08: debugfs is never a writer (record-format section 9).
- 2, 2026-12-08: placement when programs disagree (record-format section 8).
- 1: fixed by the pilot (directory and journal areas); it fixed the granularity rule of section 6.

A rule marked (user, date) is a user decision and is not reopened by a worker, reviewer or settler.

## 0. Run facts

- Sources: `linux` `v7.3` and `e2fsprogs` `v1.47.4` under `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<tag>` (older tags of
  the same trees for past forms, `@tag` in the pointer). Authority: `linux`, class `reference-implementation`.
- Cut-off: linux v2.6.28 (first ext4 release) and e2fsprogs v1.41.0 (user, 2026-12-05). The ext3 driver (until v4.3) is a
  predecessor reference writer: its forms are in, from the eras it shares with ext4.
- Areas (the `area` field) and the features they own:
  superblock (SB, GEOM, BG, MMP, STATE, RESIZE, BIGALLOC, SPECIAL); inode (INODE, TIME, OWNER, HURD, FILESIZE, SPECIALFILE);
  mapping (EXTENTS, BLOCKMAP, SPARSE, INLINE); directory (DIR, HTREE, NAME, CASEFOLD, LINK, SYMLINK); xattr (XATTR, ACL);
  journal (JOURNAL, FC, ORPHAN); alloc (ALLOC); csum (CSUM); crypt (CRYPT); verity (VERITY); quota (QUOTA); convert (CONVERT).
- Cross-area owners: a checksum field belongs to the area of its structure (csum owns only the checksum seeds, algorithm choice and
  the metadata_csum/gdt_csum feature forms); inline data in a directory belongs to directory, in a file to mapping; an encrypted or
  casefolded name to directory (NAME, CASEFOLD), the encryption context xattr to crypt; the journal inode and its placement to
  journal; the orphan list in the superblock and inodes to journal (ORPHAN); a migrated or converted volume's resulting forms to
  the area of the structure, the past form to the same area, the operation to `writer-recipes.jsonl`.
- Audit wave limit: whole-catalog waves as decided at the run's pre-flight (the audit's README State holds the count), plus one
  targeted wave on what each fix round touched.
- Build environment (Phase 2; `sources.json` `environment`): the ext4 driver of linux v7.3 in a QEMU/KVM VM inside WSL
  (`/opt/corpus/vm/vm-run.sh`, `.claude/skills/corpus-base-setup/scripts/vm/`), with e2fsprogs v1.47.4 built in WSL for formatting, checking and
  dumping. Section 4 names the routes.

## 1. Scope

The default scope is conventions section 7, and the goal and its limit are at the top of the conventions.

Format-specific exceptions (from the pilot, each answered by the user):

- Cut-off linux v2.6.28 / e2fsprogs v1.41.0 (user, 2026-12-05).
- Container formats (e2image files, qcow2 images from e2image -Q, Android sparse images from e2fsdroid or img2simg) are out:
  default scope item 3 (user, 2026-12-08: "answered by the default scope"). Their raw payload (an ext4 image) is in.
- Reserved and unused fields (s_reserved, i_osd2 padding, l_i_reserved, bg_reserved, ...): one record per field group, not
  per field: default scope item 6 (user, 2026-12-08). The record is a case where the driver and e2fsck both ignore non-zero
  bytes, an invariant where either refuses or repairs them (user, 2026-12-08, EXT4-HTREE-017).
- The Hurd's defined osd2 fields (h_i_mode_high and the like) are fields, not reserved bytes: cases (user, 2026-12-08,
  EXT4-VAL-INODE-010).

## 2. Writers

Record-format section 9. The entries are `writers` in `catalog/ext4/sources.json`.

- Reference writers: the ext4 driver and the ext3 driver (until v4.3, a predecessor), and e2fsprogs' mke2fs (the tool key
  `mkfs.ext4`), tune2fs, e2fsck, resize2fs, e2fsdroid, fuse2fs, e4defrag and e2undo.
- Common writers: none.
- Foreign creators: `quotacheck` of quota-tools (user, 2026-12-12, C2): it creates the visible `aquota.user` and `aquota.group`
  files that the kernel then maintains (QUOTA-010 to QUOTA-013, past forms of the quota files). Its cases are `reader-only` for
  their creation, built from a starting file made by quotacheck or by a field edit. The quota-tools source is pinned in
  `sources.json` (v4.11, user approved the download 2026-12-12) and its writes are traced in `traces/quotacheck.md`.
- Reference reader: the ext4 driver (`reader` entry).
- Debugging tools (never writers; build methods): debugfs (every command: write, mkdir, link, journal_write, set_*), zap_block
  and any binary editor (a byte write at an offset). A form only they make is "no writer produces it" and is placed by
  record-format section 8 (user, 2026-12-08).

## 3. Checker and verdict mapping

Record-format sections 7 and 10.

- Checker: e2fsck. Repair run Phase 2 observes: `e2fsck -f -y <image>` (the check run of a checker that cannot repair is not needed;
  e2fsck repairs).
- Verdicts (`e2fsck/unix.c` exit values, `FSCK_*` in `e2fsck/e2fsck.h:84-87`):

| Verdict | e2fsck result |
|---|---|
| clean | exit 0 |
| fixed | exit 1 (errors corrected), exit 2 (corrected, reboot advised) |
| problem left | exit 4 |
| aborted | exit 8 and above (8 operational error, 16 usage, 32 cancelled, 128 library) |

- Edges: e2fsck exits 1 whenever `EXT2_VALID_FS` was clear in `s_state` and the filesystem is valid after the run
  (`unix.c:2082-2083`), so two `s_state` variants of one state can take different words: a case that builds a state with the
  flag clear expects `fix-no-loss` where the same state with the flag set expects `no-change` (user, 2026-12-12; Fable's
  record-format review, change 18(c)).
- The log: jbd2. A replay by the reader (the mount of a read-write volume with a dirty journal) and by the checker (the repair
  run replays before it checks) is not a fix: a run that replays and ends with exit 0 is `no-change`, the replay named in
  `logical_effect` (record-format section 7, A1).
- The reader's open step and read (record-format section 7): the ext4 driver's mount (read-write unless the case says
  otherwise) of the image through a loop device on the standard build host, then `stat`, `readdir`, file reads and `getxattr` of
  the subject; the kernel log is read for `warn-continue`.
- Where the checker's and the reader's leniency matters: an invariant records the reader's leniency as
  `expected.reader: not-detected` (175 entries when this version was written) and as a fact in `notes`; Phase 2 observes it on
  the same image (Fable's review of past decisions, section 4).

## 4. Key mapping and build host

Record-format sections 4 and 6.

- Option keys: `<tool>:<option>` for `mkfs.ext4` (the mke2fs program, whatever its name on the host), `tune2fs`, `e2fsck`,
  `resize2fs`, `e2fsdroid`, `fuse2fs`, `e4defrag`, `e2undo`: the getopt letter or long option as passed (`mkfs.ext4:-O`,
  `tune2fs:-E`), the argument split into one entry per token (`^name` to clear). Rows of `catalog/ext4/keys.tsv`, made by
  `.claude/skills/corpus-ext4/scripts/make-keys.py` from `.corpus-work/ext4/lists/recipe/`.
- Environment keys: `<tool>:env` with the value `NAME=value` for `mkfs.ext4`, `tune2fs`, `e2fsck`, `resize2fs`, `e2undo`,
  `debugfs`, `fuse2fs` and `libext2fs` (variables the library reads, such as `E2FSPROGS_FAKE_TIME`, belong to `libext2fs`).
  Configuration keys: `<file>:<key>` for `mke2fs.conf` and `e2fsck.conf` (`mke2fs.conf:default_mntopts`, `e2fsck.conf:options/...`).
  Mount options: `{"mount": "<option>"}`; the key `mount` stands for every mount option.
- Settings that look like actions, and actions that look like settings: the e2fsck run flags (`-f`, `-y`, `-D`, `-E`) are the
  checker's repair run, an action, and are named in `how`, not `requires`, except where a case needs the flag to reach the form;
  an ioctl, a mount during a tool run, `e2label`'s new label and a debugfs command are actions (record-format section 4, C3).
- Standard build host (user, 2026-12-12; `sources.json` `environment`; first used by `ext4-4k-pilot`): Windows 11 with WSL2
  (Ubuntu 24.04.4) as the host; the driver is mainline linux v7.3 (`uname -r` 7.3.0) booted in QEMU/KVM inside WSL by
  `/opt/corpus/vm/vm-run.sh`, which shares WSL's root read-only and attaches the image as `/dev/vda`; e2fsprogs v1.47.4 is built in
  `/opt/corpus/e2fsprogs-1.47.4` with `MKE2FS_CONFIG` pinned to its own `mke2fs.conf`. Routes: `mkfs.ext4` runs on the WSL host
  with every format-time setting explicit; the triggers, the read-only view (`-o ro,noload`) and the reader's read run inside the
  VM; `e2fsck -f -y`, `dumpe2fs` and `debugfs` run on the WSL host on copies. `Host:` conditions are judged against this
  environment. LKL, the first direction, is dropped. Crash and timing routes use the same VM: device mapper (`dm-log-writes`,
  `dm-flakey`) is built into its kernel, and `vm-run.sh --gdb` breaks at a traced cut point (SI-102). Set up once by
  `setup-wsl-tools.sh`, `setup-vm-kernel.sh` and `install-vm.sh` of the corpus-base-setup skill as root in WSL.
- Closed-writer base dumps: none (every ext4 writer is open).

## 5. Reference kinds

Record-format section 5. The closed list of references a field edit may use to locate an allocator-placed structure
(`catalog/ext4/locators.tsv` names each structure and its kind):

- `fixed`: a position the geometry gives (the primary superblock at byte 1024, group descriptor g, a block number b).
- `field-block`: the block named by a field of an inode or descriptor of the built base (`bg_inode_table` of group g, `i_file_acl`
  of inode n, `ei_leaf_lo` of the extent index of inode n, `s_mmp_block`).
- `file-offset`: the block mapping file offset `<n>` of inode `<n>` (a directory block, a journal block, a quota file block, an
  orphan file block, a fast-commit block).
- `in-inode`: bytes inside the inode record (the in-inode xattr area after `128 + i_extra_isize`, `i_block`).

Edit values: integers in decimal or `0x` hexadecimal, stored little-endian as the field is on disk (the Hurd's fields included);
byte strings as `0x` followed by the bytes in disk order; fills as "`<n>` bytes of `0x<nn>`". A value may be an expression of
named fields of the base (`block size + 4`, `low 32 bits of <block number>`, `s_blocks_count / 2`) with integer arithmetic only;
Phase 2 resolves it on the built base and records the number in `trigger` (confirmed, user, 2026-12-12).

## 6. Objects and granularity

Record-format section 11.

**ext4 objects** (each struct of `.corpus-work/ext4/lists/on-disk/` goes to exactly one; the variation unit of the object lists its members):
superblock (superblock, group descriptors, backup copies, feature words), mmp, allocation (block and inode bitmaps, flex groups,
bigalloc clusters), inode (the inode record, its size and extra fields, flags, timestamps, ownership, special files), file mapping
(extent tree, block map, inline data of files, holes and unwritten extents), directory (linear, htree, inline directories, dirent
tail), file name (name bytes, encoding, casefold, encrypted names), xattr set (in-inode and block xattrs, EA inodes, ACL values),
encryption (policy contexts, encrypted contents), verity (descriptor and Merkle tree), journal (jbd2 superblock, descriptor, commit,
revoke blocks, block tags), fast commit (fast-commit area and tags), orphan (orphan list and orphan file), quota (quota inodes and
quota file format).

**Granularity (fixed by the pilot).** A case is one class of one dimension of one object.
- Two forms are one class when the reference reader parses them with the same code path and the same field layout. They are
  different classes when the layout, the size, which fields are valid, the algorithm, or a reader branch differs, or when a field
  width or a stated limit is reached there.
- Values inside a class share one representative case; the other values go into that case's `variants` (or `notes`), not into
  cases of their own. Example: the dirent file-type byte is one class (one case, the type values as variants), not one case per
  inode type. Example: writer default sizes (orphan file, journal) are one class with variants; only the stated minimum and maximum
  are classes.
- A volume-wide or per-structure setting that selects a table or an algorithm without changing the layout (hash version and
  signedness, checksum type, filename cipher mode) is one case with `variants` listing every value. A setting that changes the
  layout (journal block-tag size 8/12/16 and the csum v2/v3 tag forms, dirent with or without file type, the hash stored after
  an encrypted casefolded name) is a class per layout.
- An edge (minimum, maximum, one byte short of room) is a class of its own only where a representation changes or a limit is hit;
  the far side of a maximum is an `out-of-limit` invariant. Block-size geometry gives classes only at such an edge.
- A past form is a class apart from its current form; a past-form class names the superseded case, and the current class names a
  live case.
- A reader difference between the kernel and e2fsck on the same bytes is not a class: it is noted in the case and in `expected`.
- A class row has one `kind`: a case and an invariant for the same class are two rows. An ID may appear in rows of several objects
  when the form sits on both; each struct is a member of exactly one object. Name bytes, their encoding, casefolding and encrypted
  names belong to the file-name object; dirent and dx structures, `.`/`..`, link counts and hash-tree shape to directory; the
  journal inode's mapping to file mapping (journal rows point there).

## 7. Format-specific rulings

- Placement examples of record-format section 8 (user, 2026-12-08): an e2fsck abort or refusal on a form no writer produces makes
  it an invariant, even when the driver mounts it (EXT4-INV-SUPERBLOCK-007, EXT4-VAL-GROUP-038); a form that can only fail
  below ext4 (a journal target past the end of the device) is an invariant by transitivity (EXT4-GRD-JOURNAL-065); a form the driver
  and e2fsck both tolerate is a case, and the reader must tolerate it (EXT4-HTREE-017, EXT4-VAL-INODE-010); the getxattr 64 KiB call
  limit is not a driver refusal: an EA-inode value up to EXT4_XATTR_SIZE_MAX is a case and the reader returns it whole
  (EXT4-VAL-XATTR-021).
- "Refuses or repairs" for e2fsck is the verdict of record-format section 8: a repair run that ends with exit 1, 2, 4 or 8 and above
  refuses or repairs the form, so e2fsck's `fix-no-loss`, `fix-discards-data`, `report-only` and `abort` all count; `no-change`
  does not. For the driver, `refuses` and every word of record-format section 7 other than `reads-as-valid` and `warn-continue`
  counts; `warn-continue` does not (Fable's review of past decisions, section 4; user, 2026-12-12).
- `requires` lists only settings without which the form cannot arise and keeps one even when it is the tool's default (user,
  ext4 run, before 2026-12-08: the exact date was not recorded); a setting that `variants` also varies is never listed there
  (record-format section 6, user, 2026-12-12).
- The one exception an invariant keeps for a writer-made case: EXT4-INV-JOURNAL-013 names mke2fs and EXT4-VAL-JOURNAL-005 (user,
  2026-12-12, C4).
- **The checklist plan** (user, 2026-12-12, approved `.corpus-work/plan/ext4-checklist-plan-approved.md`):
  - The catalog is frozen: no more review rounds, settling or audit waves; `cases.jsonl` and `invariants.jsonl` stay as they are,
    IDs included. The 15-fixture sample finished under the old rules and joins the fixture set.
  - The catalog is worked as a reduced checklist, `checklist.tsv` (record-format section 2), with three marks: a fixture contains
    the form; DiscUtils reads it; DiscUtils' own output contains it and reads back. Build routes, tool recipes and writer eras stay
    in the frozen records only.
  - No new trigger or proof scripts. A fixture is built from a design file through the logging wrapper (`catalog/ext4/designs/`;
    corpus-build "Build from a design"). The fixture log is the recipe, and `replay.py` rebuilds from it. Steps are limited to the
    content generator, `fsop.py` and the allow-list of conventions section 4. New fixtures need no `control` object.
  - Coverage is decided by the image tally (`tally.py`, keys in `tally-keys.tsv`), not by proofs.
  - The fixture set is dense fixtures per format-option set, volume fixtures per volume-wide state, then gap fixtures
    (`fixture-set.md`). Images are at most 64 MiB, and smaller is better.
  - Write is in scope as a minimal test: DiscUtils writes, then reads back. There is no portable checker and no live oracle for now.

## 8. Scoped view keys

The fixture view's keys that only ext4 has (`_shared/fixture.md` section 4), one row per key. Written 2026-12-12 by the first ext4
fixture (`ext4-4k-pilot`, a prototype), rebuilt on the QEMU/KVM build VM; not yet reviewed by the user. The table is generated by
`tools/corpus/phase2/observe.py` (`registry_rows`, written to `.corpus-work/ext4/observe/<slug>.registry.md`) and pasted here; a key
the observer adds goes in both.

- **Record more values rather than fewer** (user, 2026-12-12). The view records every value the origin driver and the e2fsprogs
  dump tools expose, for every entry and for the volume: every `dumpe2fs -h` superblock and journal line (`ext4:sb.*`,
  `ext4:jsb.*`), every group descriptor (`ext4:groups`), every `debugfs stat` inode field (`ext4:inode.*`, raw, lines it cannot
  parse in `ext4:inode.unparsed`), the extent tree (`debugfs ex`), and what the driver gives through statx, `FS_IOC_GETFLAGS`,
  `FS_IOC_GETVERSION`, `FS_IOC_FSGETXATTR`, `FS_IOC_FIEMAP`, statfs, mountinfo and `/sys/fs/ext4/<dev>/`. The raw dump stays as well.
- **Kind** is `named` (a word or a list of flag names, `unknown_0x<bit>` for a bit with no name), `number` (a size, count, block
  number or raw word), `text` (a string printed as is: a label, a path, a date the tool formats) or `object` (a structure: a list
  of extents, a raw time {base, extra}, the group descriptors). `lint-fixture.py` checks `named` only; `text` and `object` are not
  in rules-template section 8 yet (proposed in the fixture 1 report).
- **Source** is `reader` (the ext4 driver of the pinned kernel in the build VM, read-only mount, `noload`) or `dump` (`dumpe2fs` /
  `debugfs` of the pinned e2fsprogs on the host). The second oracle compares the pairs named in the Meaning column (a `pairs with`
  note); a `dump` key without a pair has no second source.

| Key | Meaning | Kind | Encoding | Source |
|---|---|---|---|---|
| `ext4:blksize` | Entry: statx stx_blksize | `number` | bytes | `reader` |
| `ext4:blocks` | Entry: statx stx_blocks; pairs with ext4:inode.blockcount | `number` | 512-byte units | `reader` |
| `ext4:extent_depth` | Entry: eh_depth of the in-inode extent root (debugfs `ex`, the level-0 line); null without an extent tree | `number` | 0 to 5 | `dump` |
| `ext4:extent_tree` | Entry: debugfs `ex`, one object per line; null when the inode has no extent tree | `object` | list of {level, depth, entry, entries, logical [first, last], physical [first, last] (last null on an index line), length, flags (named)} | `dump` |
| `ext4:fiemap` | Entry: FS_IOC_FIEMAP of the data; file and dir only; pairs with the leaves of ext4:extent_tree | `object` | list of {logical, physical, length} in bytes with flags (FIEMAP_EXTENT_* names, lowercase); null with the line's `errors` naming `FS_IOC_FIEMAP: OVER_65536_EXTENTS` past the observer's cap of 65536 extents (a block map that loops) | `reader` |
| `ext4:fiemap_xattr` | Entry: FS_IOC_FIEMAP with FIEMAP_FLAG_XATTR (the xattr storage); file and dir only; pairs with ext4:inode.file_acl | `object` | as ext4:fiemap | `reader` |
| `ext4:flags` | Entry: FS_IOC_GETFLAGS (i_flags masked by EXT4_FL_USER_VISIBLE); file and dir only, null otherwise; pairs with ext4:inode.flags | `named` | list of EXT4_*_FL names without prefix and suffix, lowercase; unknown_0x<bit> | `reader` |
| `ext4:fsx_cowextsize` | Entry: FS_IOC_FSGETXATTR fsx_cowextsize; file and dir only | `number` | bytes | `reader` |
| `ext4:fsx_extsize` | Entry: FS_IOC_FSGETXATTR fsx_extsize; file and dir only | `number` | bytes | `reader` |
| `ext4:fsx_nextents` | Entry: FS_IOC_FSGETXATTR fsx_nextents; file and dir only | `number` | count | `reader` |
| `ext4:generation` | Entry: FS_IOC_GETVERSION (i_generation); file and dir only; pairs with ext4:inode.generation | `number` | u32 | `reader` |
| `ext4:groups` | Volume: dumpe2fs, one object per group descriptor block of its output | `object` | list of {group, blocks [first, last], csum, flags (named, lowercase), superblock {kind, block}, gdt, reserved_gdt, block_bitmap, block_bitmap_rel, block_bitmap_csum, inode_bitmap, inode_bitmap_rel, inode_bitmap_csum, inode_table, inode_table_rel, free_blocks, free_inodes, directories, unused_inodes, free_block_ranges, free_inode_ranges, other (lines not parsed)} | `dump` |
| `ext4:inode.atime` | Entry: debugfs `stat`: i_atime raw (`atime:`); pairs with atime | `object` | {base: the 32-bit word, extra: the _extra word or null}; null when debugfs prints no line | `dump` |
| `ext4:inode.blockcount` | Entry: debugfs `stat`: i_blocks (`Blockcount:`); pairs with ext4:blocks | `number` | 512-byte units (fs blocks with huge_file) | `dump` |
| `ext4:inode.checksum` | Entry: debugfs `stat`: i_checksum (`Inode checksum:`); null without metadata_csum | `number` | u32 | `dump` |
| `ext4:inode.crtime` | Entry: debugfs `stat`: i_crtime raw (`crtime:`); pairs with btime | `object` | {base: the 32-bit word, extra: the _extra word or null}; null when debugfs prints no line | `dump` |
| `ext4:inode.ctime` | Entry: debugfs `stat`: i_ctime raw (`ctime:`); pairs with ctime | `object` | {base: the 32-bit word, extra: the _extra word or null}; null when debugfs prints no line | `dump` |
| `ext4:inode.device` | Entry: debugfs `stat`: device numbers (`Device major/minor number:`) | `text` | as printed | `dump` |
| `ext4:inode.dtime` | Entry: debugfs `stat`: i_dtime raw (`dtime:`); pairs with nothing | `object` | {base: the 32-bit word, extra: the _extra word or null}; null when debugfs prints no line | `dump` |
| `ext4:inode.extra_isize` | Entry: debugfs `stat`: i_extra_isize (`Size of extra inode fields:`); null on a 128-byte inode | `number` | bytes | `dump` |
| `ext4:inode.fast_link_dest` | Entry: debugfs `stat`: the target of a fast symlink (`Fast link dest:`); pairs with target | `text` | as printed | `dump` |
| `ext4:inode.file_acl` | Entry: debugfs `stat`: i_file_acl, the external xattr block (`File ACL:`) | `number` | block number, 0 for none | `dump` |
| `ext4:inode.flags` | Entry: debugfs `stat`: i_flags, every bit (`Flags:`) | `named` | list of EXT4_*_FL names, lowercase; unknown_0x<bit> | `dump` |
| `ext4:inode.fragment_address` | Entry: debugfs `stat`: obsolete fragment address (`Fragment: Address:`) | `number` | raw | `dump` |
| `ext4:inode.fragment_number` | Entry: debugfs `stat`: obsolete fragment number (`Number:`) | `number` | raw | `dump` |
| `ext4:inode.fragment_size` | Entry: debugfs `stat`: obsolete fragment size (`Size:` on the Fragment line) | `number` | raw | `dump` |
| `ext4:inode.generation` | Entry: debugfs `stat`: i_generation (`Generation:`) | `number` | u32 | `dump` |
| `ext4:inode.gid` | Entry: debugfs `stat`: group (`Group:`) | `number` | u32 | `dump` |
| `ext4:inode.inline_size` | Entry: debugfs `stat`: inline data size (`Size of inline data:`) | `number` | bytes | `dump` |
| `ext4:inode.links` | Entry: debugfs `stat`: i_links_count (`Links:`); pairs with nlink | `number` | count | `dump` |
| `ext4:inode.map` | Entry: debugfs `stat`: the block map debugfs prints, one token per item | `text` | list of tokens as printed (`(0-8):32768-32776`, `(IND):2`) | `dump` |
| `ext4:inode.map_kind` | Entry: debugfs `stat`: which block map debugfs prints (`EXTENTS:` or `BLOCKS:`) | `named` | extents, blocks or null | `dump` |
| `ext4:inode.mode` | Entry: debugfs `stat`: permission bits as printed (`Mode:`); pairs with mode | `number` | the octal number as an integer | `dump` |
| `ext4:inode.mtime` | Entry: debugfs `stat`: i_mtime raw (`mtime:`); pairs with mtime | `object` | {base: the 32-bit word, extra: the _extra word or null}; null when debugfs prints no line | `dump` |
| `ext4:inode.number` | Entry: debugfs `stat`: inode number (`Inode:`); pairs with object | `number` | u32 | `dump` |
| `ext4:inode.projid` | Entry: debugfs `stat`: i_projid (`Project:`) | `number` | u32 | `dump` |
| `ext4:inode.size` | Entry: debugfs `stat`: i_size (`Size:`); pairs with size | `number` | bytes | `dump` |
| `ext4:inode.type` | Entry: debugfs `stat`: file type (`Type:`); pairs with type | `named` | file, dir, symlink, chardev, blockdev, fifo, socket, other | `dump` |
| `ext4:inode.uid` | Entry: debugfs `stat`: owner uid (`User:`) | `number` | u32 | `dump` |
| `ext4:inode.unparsed` | Entry: debugfs `stat`: debugfs stat lines this observer does not parse yet | `text` | list of the raw lines, or null | `dump` |
| `ext4:inode.version` | Entry: debugfs `stat`: i_version, high and low words (`Version:`) | `number` | hi × 2^32 + lo | `dump` |
| `ext4:inode.xattrs` | Entry: debugfs `stat`: the attributes debugfs lists (`Extended attributes:`); pairs with xattrs | `object` | {name: {bytes, shown}}: the value length and debugfs' rendering of the value | `dump` |
| `ext4:jsb.fast_commit_length` | Volume: dumpe2fs `Fast commit length:` | `number` | integer | `dump` |
| `ext4:jsb.journal_checksum` | Volume: dumpe2fs `Journal checksum:` | `number` | integer | `dump` |
| `ext4:jsb.journal_checksum_type` | Volume: dumpe2fs `Journal checksum type:` | `named` | as printed | `dump` |
| `ext4:jsb.journal_features` | Volume: dumpe2fs `Journal features:` | `named` | list of names as dumpe2fs prints them | `dump` |
| `ext4:jsb.journal_sequence` | Volume: dumpe2fs `Journal sequence:` | `number` | integer | `dump` |
| `ext4:jsb.journal_start` | Volume: dumpe2fs `Journal start:` | `number` | integer | `dump` |
| `ext4:jsb.max_transaction_length` | Volume: dumpe2fs `Max transaction length:` | `number` | integer | `dump` |
| `ext4:jsb.total_journal_blocks` | Volume: dumpe2fs `Total journal blocks:` | `number` | integer | `dump` |
| `ext4:jsb.total_journal_size` | Volume: dumpe2fs `Total journal size:` | `number` | KiB | `dump` |
| `ext4:mount_options` | Volume: the superblock options /proc/self/mountinfo shows for the view mount (ro,noload) | `named` | list of option words as the driver prints them | `reader` |
| `ext4:projid` | Entry: FS_IOC_FSGETXATTR fsx_projid; file and dir only; pairs with ext4:inode.projid | `number` | u32 | `reader` |
| `ext4:rdev` | Entry: statx rdev major and minor, for a device node; null otherwise | `number` | [major, minor] | `reader` |
| `ext4:sb.block_count` | Volume: dumpe2fs `Block count:` | `number` | integer | `dump` |
| `ext4:sb.block_size` | Volume: dumpe2fs `Block size:` | `number` | integer | `dump` |
| `ext4:sb.blocks_per_group` | Volume: dumpe2fs `Blocks per group:` | `number` | integer | `dump` |
| `ext4:sb.character_encoding` | Volume: dumpe2fs `Character encoding:` (casefold volumes) | `text` | as printed (`utf8-12.1`) | `dump` |
| `ext4:sb.check_interval` | Volume: dumpe2fs `Check interval:` | `number` | the number before the parenthesis | `dump` |
| `ext4:sb.checksum` | Volume: dumpe2fs `Checksum:` | `number` | integer | `dump` |
| `ext4:sb.checksum_seed` | Volume: dumpe2fs `Checksum seed:` | `number` | integer | `dump` |
| `ext4:sb.checksum_type` | Volume: dumpe2fs `Checksum type:` | `named` | as printed | `dump` |
| `ext4:sb.default_directory_hash` | Volume: dumpe2fs `Default directory hash:` | `named` | as printed | `dump` |
| `ext4:sb.default_mount_options` | Volume: dumpe2fs `Default mount options:` | `named` | list of names as dumpe2fs prints them | `dump` |
| `ext4:sb.desired_extra_isize` | Volume: dumpe2fs `Desired extra isize:` | `number` | integer | `dump` |
| `ext4:sb.directory_hash_seed` | Volume: dumpe2fs `Directory Hash Seed:` | `text` | as printed | `dump` |
| `ext4:sb.errors_behavior` | Volume: dumpe2fs `Errors behavior:` | `named` | as printed | `dump` |
| `ext4:sb.filesystem_created` | Volume: dumpe2fs `Filesystem created:` | `text` | time as ISO 8601 UTC | `dump` |
| `ext4:sb.filesystem_features` | Volume: dumpe2fs `Filesystem features:` | `named` | list of names as dumpe2fs prints them | `dump` |
| `ext4:sb.filesystem_flags` | Volume: dumpe2fs `Filesystem flags:` | `named` | list of names as dumpe2fs prints them | `dump` |
| `ext4:sb.filesystem_magic_number` | Volume: dumpe2fs `Filesystem magic number:` | `number` | the raw integer | `dump` |
| `ext4:sb.filesystem_os_type` | Volume: dumpe2fs `Filesystem OS type:` | `named` | as printed | `dump` |
| `ext4:sb.filesystem_revision` | Volume: dumpe2fs `Filesystem revision #:` | `named` | the name in parentheses | `dump` |
| `ext4:sb.filesystem_state` | Volume: dumpe2fs `Filesystem state:` | `named` | as printed | `dump` |
| `ext4:sb.filesystem_uuid` | Volume: dumpe2fs `Filesystem UUID:` | `text` | as printed | `dump` |
| `ext4:sb.filesystem_volume_name` | Volume: dumpe2fs `Filesystem volume name:` | `text` | as printed | `dump` |
| `ext4:sb.backup_block_groups` | Volume: dumpe2fs `Backup block groups:` (sparse_super2 volumes; s_backup_bgs) | `number` | the group numbers as printed (one or two) | `dump` |
| `ext4:sb.cluster_size` | Volume: dumpe2fs `Cluster size:` (bigalloc volumes) | `number` | bytes | `dump` |
| `ext4:sb.clusters_per_group` | Volume: dumpe2fs `Clusters per group:` (bigalloc volumes) | `number` | integer | `dump` |
| `ext4:sb.first_block` | Volume: dumpe2fs `First block:` | `number` | integer | `dump` |
| `ext4:sb.first_error_block` | Volume: dumpe2fs `First error block #:` (errors recorded) | `number` | integer | `dump` |
| `ext4:sb.first_error_function` | Volume: dumpe2fs `First error function:` (errors recorded) | `text` | as printed | `dump` |
| `ext4:sb.first_error_inode` | Volume: dumpe2fs `First error inode #:` (errors recorded) | `number` | integer | `dump` |
| `ext4:sb.first_error_line` | Volume: dumpe2fs `First error line #:` (errors recorded) | `number` | integer | `dump` |
| `ext4:sb.first_error_time` | Volume: dumpe2fs `First error time:` (errors recorded) | `text` | time as ISO 8601 UTC | `dump` |
| `ext4:sb.first_inode` | Volume: dumpe2fs `First inode:` | `number` | integer | `dump` |
| `ext4:sb.flex_block_group_size` | Volume: dumpe2fs `Flex block group size:` | `number` | integer | `dump` |
| `ext4:sb.fragment_size` | Volume: dumpe2fs `Fragment size:` | `number` | integer | `dump` |
| `ext4:sb.fragments_per_group` | Volume: dumpe2fs `Fragments per group:` | `number` | integer | `dump` |
| `ext4:sb.free_blocks` | Volume: dumpe2fs `Free blocks:` | `number` | integer | `dump` |
| `ext4:sb.free_inodes` | Volume: dumpe2fs `Free inodes:` | `number` | integer | `dump` |
| `ext4:sb.fs_error_count` | Volume: dumpe2fs `FS Error count:` (errors recorded) | `number` | integer | `dump` |
| `ext4:sb.group_descriptor_size` | Volume: dumpe2fs `Group descriptor size:` | `number` | integer | `dump` |
| `ext4:sb.group_quota_inode` | Volume: dumpe2fs `Group quota inode:` (quota volumes) | `number` | integer | `dump` |
| `ext4:sb.inode_blocks_per_group` | Volume: dumpe2fs `Inode blocks per group:` | `number` | integer | `dump` |
| `ext4:sb.inode_count` | Volume: dumpe2fs `Inode count:` | `number` | integer | `dump` |
| `ext4:sb.inode_size` | Volume: dumpe2fs `Inode size:` | `number` | integer | `dump` |
| `ext4:sb.inodes_per_group` | Volume: dumpe2fs `Inodes per group:` | `number` | integer | `dump` |
| `ext4:sb.journal_backup` | Volume: dumpe2fs `Journal backup:` | `named` | as printed | `dump` |
| `ext4:sb.journal_inode` | Volume: dumpe2fs `Journal inode:` | `number` | integer | `dump` |
| `ext4:sb.last_checked` | Volume: dumpe2fs `Last checked:` | `text` | time as ISO 8601 UTC | `dump` |
| `ext4:sb.last_error_block` | Volume: dumpe2fs `Last error block #:` (errors recorded) | `number` | integer | `dump` |
| `ext4:sb.last_error_function` | Volume: dumpe2fs `Last error function:` (errors recorded) | `text` | as printed | `dump` |
| `ext4:sb.last_error_inode` | Volume: dumpe2fs `Last error inode #:` (errors recorded) | `number` | integer | `dump` |
| `ext4:sb.last_error_line` | Volume: dumpe2fs `Last error line #:` (errors recorded) | `number` | integer | `dump` |
| `ext4:sb.last_error_time` | Volume: dumpe2fs `Last error time:` (errors recorded) | `text` | time as ISO 8601 UTC | `dump` |
| `ext4:sb.last_mount_time` | Volume: dumpe2fs `Last mount time:` | `text` | time as ISO 8601 UTC | `dump` |
| `ext4:sb.last_mounted_on` | Volume: dumpe2fs `Last mounted on:` | `text` | as printed | `dump` |
| `ext4:sb.last_write_time` | Volume: dumpe2fs `Last write time:` | `text` | time as ISO 8601 UTC | `dump` |
| `ext4:sb.lifetime_writes` | Volume: dumpe2fs `Lifetime writes:` | `number` | KiB | `dump` |
| `ext4:sb.maximum_mount_count` | Volume: dumpe2fs `Maximum mount count:` | `number` | integer | `dump` |
| `ext4:sb.user_quota_inode` | Volume: dumpe2fs `User quota inode:` (quota volumes) | `number` | integer | `dump` |
| `ext4:sb.mmp_block_number` | Volume: dumpe2fs `MMP block number:` (mmp volumes) | `number` | integer | `dump` |
| `ext4:sb.mmp_update_interval` | Volume: dumpe2fs `MMP update interval:` (mmp volumes) | `number` | integer (seconds) | `dump` |
| `ext4:sb.mount_count` | Volume: dumpe2fs `Mount count:` | `number` | integer | `dump` |
| `ext4:sb.next_check_after` | Volume: dumpe2fs `Next check after:` (a check interval is set) | `text` | time as ISO 8601 UTC | `dump` |
| `ext4:sb.mount_options` | Volume: dumpe2fs `Mount options:` (s_mount_opts, when set) | `named` | list of the options as printed | `dump` |
| `ext4:sb.orphan_file_inode` | Volume: dumpe2fs `Orphan file inode:` | `number` | integer | `dump` |
| `ext4:sb.overhead_clusters` | Volume: dumpe2fs `Overhead clusters:` | `number` | integer | `dump` |
| `ext4:sb.project_quota_inode` | Volume: dumpe2fs `Project quota inode:` (quota and project volumes) | `number` | integer | `dump` |
| `ext4:sb.required_extra_isize` | Volume: dumpe2fs `Required extra isize:` | `number` | integer | `dump` |
| `ext4:sb.reserved_block_count` | Volume: dumpe2fs `Reserved block count:` | `number` | integer | `dump` |
| `ext4:sb.reserved_blocks_gid` | Volume: dumpe2fs `Reserved blocks gid:` | `number` | the number before the parenthesis | `dump` |
| `ext4:sb.reserved_blocks_uid` | Volume: dumpe2fs `Reserved blocks uid:` | `number` | the number before the parenthesis | `dump` |
| `ext4:sb.reserved_gdt_blocks` | Volume: dumpe2fs `Reserved GDT blocks:` | `number` | integer | `dump` |
| `ext4:statfs_bavail` | Volume: statfs f_bavail | `number` | blocks | `reader` |
| `ext4:statfs_bfree` | Volume: statfs f_bfree; pairs with the sum of ext4:groups free_blocks | `number` | blocks | `reader` |
| `ext4:statfs_blocks` | Volume: statfs f_blocks; pairs with ext4:sb.block_count minus ext4:sb.overhead_clusters | `number` | blocks | `reader` |
| `ext4:statfs_bsize` | Volume: statfs f_bsize; pairs with ext4:sb.block_size | `number` | bytes | `reader` |
| `ext4:statfs_ffree` | Volume: statfs f_ffree; pairs with the sum of ext4:groups free_inodes | `number` | inodes | `reader` |
| `ext4:statfs_files` | Volume: statfs f_files; pairs with ext4:sb.inode_count | `number` | inodes | `reader` |
| `ext4:statfs_flags` | Volume: statfs f_flag of the read-only view mount | `named` | list of ST_* names, lowercase | `reader` |
| `ext4:statfs_frsize` | Volume: statfs f_frsize | `number` | bytes | `reader` |
| `ext4:statfs_namemax` | Volume: statfs f_namemax | `number` | bytes | `reader` |
| `ext4:statx_attributes` | Entry: statx stx_attributes (masked by stx_attributes_mask) | `named` | list of STATX_ATTR_* names, lowercase | `reader` |
| `ext4:sysfs_errors_count` | Volume: /sys/fs/ext4/<dev>/errors_count (s_error_count) | `number` | count | `reader` |
| `ext4:sysfs_first_error_block` | Volume: /sys/fs/ext4/<dev>/first_error_block (s_first_error_block) | `number` | block number, 0 for none | `reader` |
| `ext4:sysfs_first_error_errcode` | Volume: /sys/fs/ext4/<dev>/first_error_errcode (s_first_error_errcode) | `number` | errno code, 0 for none | `reader` |
| `ext4:sysfs_first_error_func` | Volume: /sys/fs/ext4/<dev>/first_error_func (s_first_error_func) | `text` | function name as stored | `reader` |
| `ext4:sysfs_first_error_ino` | Volume: /sys/fs/ext4/<dev>/first_error_ino (s_first_error_ino) | `number` | inode number, 0 for none | `reader` |
| `ext4:sysfs_first_error_line` | Volume: /sys/fs/ext4/<dev>/first_error_line (s_first_error_line) | `number` | source line | `reader` |
| `ext4:sysfs_first_error_time` | Volume: /sys/fs/ext4/<dev>/first_error_time (s_first_error_time) | `number` | seconds since the epoch, 0 for none | `reader` |
| `ext4:sysfs_last_error_block` | Volume: /sys/fs/ext4/<dev>/last_error_block (s_last_error_block) | `number` | block number, 0 for none | `reader` |
| `ext4:sysfs_last_error_errcode` | Volume: /sys/fs/ext4/<dev>/last_error_errcode (s_last_error_errcode) | `number` | errno code, 0 for none | `reader` |
| `ext4:sysfs_last_error_func` | Volume: /sys/fs/ext4/<dev>/last_error_func (s_last_error_func) | `text` | function name as stored | `reader` |
| `ext4:sysfs_last_error_ino` | Volume: /sys/fs/ext4/<dev>/last_error_ino (s_last_error_ino) | `number` | inode number, 0 for none | `reader` |
| `ext4:sysfs_last_error_line` | Volume: /sys/fs/ext4/<dev>/last_error_line (s_last_error_line) | `number` | source line | `reader` |
| `ext4:sysfs_last_error_time` | Volume: /sys/fs/ext4/<dev>/last_error_time (s_last_error_time) | `number` | seconds since the epoch, 0 for none | `reader` |
| `ext4:sysfs_lifetime_write_kbytes` | Volume: /sys/fs/ext4/<dev>/lifetime_write_kbytes (s_kbytes_written plus this mount's writes) | `number` | KiB | `reader` |
| `ext4:xflags` | Entry: FS_IOC_FSGETXATTR fsx_xflags; file and dir only | `named` | list of FS_XFLAG_* names, lowercase | `reader` |

Open tasks of the observe route: the extent depth and tree come from the dump only (`ext4:extent_depth`, `ext4:extent_tree`); no
driver interface gives the tree's index levels (FIEMAP gives the leaves, which the oracle compares). The superblock, journal and
group descriptor fields come from the dump only; the driver gives the volume counts through statfs and sysfs, which the oracle
compares. The mount options come from `/proc/self/mountinfo`; `/proc/fs/ext4/<dev>/options` and `mb_groups` exist only while the
volume is mounted (the first fixture looked after unmounting and reported them missing; corpus-ext4, "Known pitfalls"), and the
view does not read them yet.

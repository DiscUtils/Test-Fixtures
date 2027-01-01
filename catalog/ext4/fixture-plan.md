# ext4 fixture plan: every case and the fixture that will hold it

The set to build from scratch under the checklist plan. Each of the 945 cases of `checklist.tsv` (kind `case`) has exactly one
home in [fixture-plan.tsv](fixture-plan.tsv) (`id`, `home`, `needs`, `method`, `note`). Nothing here is built yet. The existing
fixtures were used only as evidence: their tallies show where a case was held before. The `note` column gives that, or the
reason for a placement.

**Reduced on 2026-12-27.** 558 of 1033 cases went (`reduced.tsv` says why, and which case holds each), and with them 159 disks. Rows and
corrections of what went are out of this file. The counts below (in the tables, too) are those of the day they were written; `checklist.tsv` and `coverage.md` have today's.

## Totals

- **269 fixtures**: 1 base, 181 topic, 87 combination. 174 of them hold a single case.
- **942 cases placed**, **3 unbuildable** at that time, 945 in all.
- The base holds 213 cases. The biggest topic fixtures are
  `ext4-val-4k-encrypt` (30), `ext4-val-4k-fast-commit-replay` (29), `ext4-val-4k-blockmap` (22), `ext4-val-group-008` (22), `ext4-val-4k-inline` (20), `ext4-val-4k-verity` (19).
- Methods: writer 406, field-edit 131, mkfs 121, crash 89, tune2fs 45, older-writer 40, e2image 22, debugfs 19, debugfs-journal 15, quota-tools 14, interrupt 11, e2fsck 7, ioctl 6, mount 5, resize2fs 3, online-resize 3, foreign-writer 2, chattr 1, freeze 1, fuse2fs 1.

Most single-case fixtures come from three rules: a volume-wide value is exclusive (one superblock value per image), a state
(recovery, errors, orphans, an interrupted tool) is a fixture of its own, and a past form needs the writer version that
made it. Field edits share an image only within one area topic (`edit-sb`, `edit-inode`, `edit-xattr`, ...) and only when
the edited fields do not overlap.

## The base: mkfs.ext4 defaults of e2fsprogs 1.47.4

`mke2fs.conf` of the pinned e2fsprogs, the `[defaults]` and `ext4` stanzas:

- base_features `sparse_super,large_file,filetype,resize_inode,dir_index,ext_attr`;
- ext4 features `has_journal,extent,huge_file,flex_bg,metadata_csum,metadata_csum_seed,64bit,dir_nlink,extra_isize,orphan_file`
  (`metadata_csum_seed` and `orphan_file` default from v1.47.0, commit fe341d59ee96);
- `blocksize = 4096`, `inode_size = 256`, `inode_ratio = 16384`; default mount options `user_xattr acl`.

What the image then carries: the 16 features above, 4 KiB blocks, 256-byte inodes (`i_extra_isize` 32), flex group size 16,
64-byte group descriptors, `half_md4` default hash with the signed-hash flag, crc32c checksums, journal features
`journal_64bit journal_checksum_v3`, and an orphan file in inode 12. Sources: ledger row EXT4-V-067 (the feature list by
release) and the `dumpe2fs` header of the near-default pilot (`images/ext4/ext4-4k-pilot.dump.txt`). The WSL host could not
be reached from this job (tool calls into WSL were refused), so `/opt/corpus`'s `mke2fs.conf` was not read directly and no
option set below has been test-formatted. Do both before the first build.

**Base command:** `mkfs.ext4 -b 4096 -I 256 -i 16384 -U <uuid> -E hash_seed=<uuid> -L boot <image> <size>`. The size type
of `mke2fs.conf` would turn a volume under 512 MiB into `small` (1 KiB blocks, inode ratio 4096), so the base spells out the
`[defaults]` values. With 4 KiB blocks a 64 MiB image is a single short group (a group is 128 MiB) and its default journal is
1024 blocks (`ext2fs_default_journal_size`), the smallest journal. Cases that need several groups go to
`ext4-val-group-008` (`-g 256`).

Every topic and combination command below adds its options to the base command, or replaces the base value it names
(`-b 1024` replaces `-b 4096`). The older-writer fixtures use that release's mke2fs with the same pinned values. Images use `auto` size unless a number is
given. "(e2image)" means the volume is a large sparse file captured with `e2image`, whose content claims do not apply
(corpus-build section 1).

## Base

| Slug | Format (against the defaults) | Volume state | Image (MiB) | Cases | Purpose |
|---|---|---|---|---|---|
| `ext4-val-4k-default` | (defaults, written out) | clean | 32 | 192 | Every form the mkfs.ext4 defaults can hold: files, directories, htrees, extents, xattrs, ACLs, links, names, times, the default journal and orphan file |

## Topic fixtures

One option or one state each, against the defaults.

| Slug | Format (against the defaults) | Volume state | Image (MiB) | Cases | Purpose |
|---|---|---|---|---|---|
| `ext4-val-4k-encrypt` | -O encrypt | clean | 16 | 30 | Encrypted files, directories, symlinks and policies (observed without keys; an -unlocked twin shares the image) |
| `ext4-val-4k-fast-commit-replay` | -O fast_commit; VM killed after fsyncs | needs recovery (fast commits) | 16 | 29 | Every fast-commit tag the kernel writes, left for replay |
| `ext4-val-4k-blockmap` | -O ^extent -J size=8 | clean | 16 | 22 | Block-mapped files, directories, symlinks, journal and orphan file |
| `ext4-val-group-008` | -g 256 -E lazy_itable_init=0 | clean | 32 | 23 | Multi-group layout at 4 KiB: backups, UNINIT flags, flex groups, descriptor table over one block |
| `ext4-val-4k-inline` | -O inline_data | clean | 8 | 20 | Inline files, directories and symlinks at every size edge |
| `ext4-val-4k-verity` | -O verity | clean | 16 | 19 | fs-verity files: tree depths, hashes, salts, signatures, holes |
| `ext4-4k-quota` | -O quota | clean | 8 | 17 | Hidden quota inodes 3 and 4 and their quota trees, limits and usage |
| `ext4-val-4k-edit-inode` | (defaults); field edits | clean (edited) | 8 | 21 | extra_isize values, unknown flags, reserved bytes, projid without project, unnormalised nanoseconds |
| `ext4-val-4k-journal-debugfs` | -O ^64bit; debugfs journal open/write/close | needs recovery | 8 | 15 | Descriptor, revoke and commit layouts only debugfs writes |
| `ext4-val-4k-state-recovery` | (defaults); VM killed after many transactions | needs recovery | 16 | 15 | Unreplayed transactions: descriptors, revokes, commits, wrap, uncommitted tail |
| `ext4-4k-bigalloc` | -O bigalloc -g 256 | clean | 16 | 14 | Cluster allocation with the default 16-block cluster |
| `ext4-val-4k-edit-xattr` | (defaults); field edits | clean (edited) | 8 | 13 | ACL headers and order, long names, magic, hashes, refcounts, duplicates |
| `ext4-val-4k-huge` | -m 50 on a 32 TiB sparse volume, -N near 2^32 | clean | 40 (e2image) | 12 | Block numbers, counts and positions above 2^32 |
| `ext4-val-super-024` | (defaults); field edits | clean (edited) | 8 | 11 | Undefined and unused superblock fields and bits, s_errors 0, zero max mount count |
| `ext4-val-4k-casefold` | -O casefold | clean | 8 | 10 | Casefolded directories under utf8-12.1 with flags 0 |
| `ext4-val-4k-hurd` | -o hurd | clean | 8 | 9 | Hurd inodes: 32-bit ids, translator, mode high, author, gnu. xattrs |
| `ext4-val-4k-inode128` | -I 128 | clean | 8 | 9 | Inodes without extra fields: 32-bit times, no crtime, xattrs only in blocks |
| `ext4-4k-mmp` | -O mmp | clean | 8 | 7 | MMP block written by mke2fs and the kernel, host names |
| `ext4-val-4k-ea-inode` | -O ea_inode | clean | 16 | 7 | Values in EA inodes, shared EA inodes, 64 KiB values |
| `ext4-val-4k-no-csum` | -O ^metadata_csum,^metadata_csum_seed | clean | 8 | 7 | Volume without metadata_csum or uninit_bg |
| `ext4-4k-nojournal-edit` | -O ^has_journal; field edits | not clean (edited) | 4 | 7 | Journal-less cut points: directory growth, extent splits, htree splits, xattr blocks, orphan chain |
| `ext4-4k-sb-limits` | (defaults); tune2fs -c -i -E mount_opts,stride,test_fs -m 50; many mounts | clean | 8 | 7 | Mount counts past the maximum, check interval, mount options, RAID hints, half reserved |
| `ext4-val-extent-005` | (defaults); field edits | clean (edited) | 8 | 8 | Hand-made depth-4 and depth-5 trees, eh_max below capacity, unmerged neighbours |
| `ext4-val-1k-blocks` | -b 1024 | clean | 40 | 7 | Block-size thresholds that need 1 KiB blocks: s_first_data_block 1 and extents of 32768 blocks inside the size cap |
| `ext4-val-crypt-022` | -O encrypt; field edits | clean (edited) | 8 | 5 | Malformed encryption metadata: algorithm slots, special files, missing contexts, zero blocks, 149-byte names |
| `ext4-val-4k-journal-dev` | fs: -J device=; journal: mke2fs -O journal_dev | clean | 8+4 (two images) | 5 | A volume using an external journal device with 4 KiB blocks |
| `ext4-val-4k-journal-edit` | (defaults); journal superblock and inode edits | clean (edited) | 8 | 5 | s_maxlen below the file, unknown compat bits, reserved fields, s_head out of range, unwritten journal extents |
| `ext4-val-xattr-020` | -b 65536 | clean | 8 | 4 | The largest block size: 64 KiB directory records, xattr offsets, blocks-per-group and inodes-per-group caps |
| `ext4-val-extent-001` | -t ext3 -O ^sparse_super -g 256, then tune2fs -O extent,uninit_bg,flex_bg,sparse_super | clean | 16 | 4 | Block-mapped and extent files side by side, flex_bg with log 0, sparse_super set late |
| `ext4-val-dir-001` | (defaults), then tune2fs -O ^dir_index,^filetype,^resize_inode | clean | 8 | 4 | Former htrees, type bytes and resize inode left behind |
| `ext4-4k-csum-off` | (defaults), then tune2fs -O ^metadata_csum | clean | 8 | 4 | Stale checksum bytes and type left after the feature was cleared |
| `ext4-grd-fastcommit-025` | -O fast_commit; VM killed; tags added by field edit, CRC recomputed | needs recovery (edited) | 16 | 4 | ADD_RANGE/DEL_RANGE of length 0, CREAT for special files, tags for free inodes |
| `ext4-val-group-005` | -O meta_bg,^resize_inode -g 256 | clean | 128 | 4 | Descriptor blocks per metablock group, with flex_bg |
| `ext4-val-super-009` | (defaults); 16-byte non-ASCII label, zero UUID, 64-byte last-mounted path | clean | 8 | 4 | Superblock strings without terminators |
| `ext4-4k-state-errors` | (defaults); error fields by debugfs ssv | errors | 8 | 4 | ERROR_FS with full first and last error records |
| `ext4-4k-state-orphan-file` | (defaults) -g 256; VM killed with many open unlinked files | orphans | 8 | 4 | orphan_present with entries over several orphan blocks |
| `ext4-4k-ea-inode-edit` | -O ea_inode; field edits | clean (edited) | 8 | 3 | Lustre-style EA inodes, values over 64 KiB, offsets on EA-inode entries |
| `ext4-4k-edit-bg` | (defaults) -g 256; field edits | clean (edited) | 8 | 3 | Reserved bytes, undefined flags and stale counts in descriptors |
| `ext4-val-dir-011` | (defaults); field edits | clean (edited) | 8 | 4 | Long name lengths, INDEX_FL cleared over dx blocks, interrupted renames |
| `ext4-val-4k-ext3` | -t ext3 | clean | 8 | 3 | Block maps without huge_file, 8-byte tags, no checksums, no flex_bg or 64bit |
| `ext4-4k-groups-badblocks` | (defaults) -g 256 -l <list> | clean | 8 | 3 | Bad block inode listing backup and descriptor blocks |
| `ext4-dmg-csum-011` | -b 1024 -O ^metadata_csum,^orphan_file,^dir_index; then tune2fs -O metadata_csum | clean | auto | 1 | A folder block with no room for its checksum |
| `ext4-4k-encrypt-no-context` | -O encrypt; field edit | clean | auto | 1 | An encrypted file without its context |
| `ext4-val-4k-extent-tail-root` | (defaults); field edits | clean | auto | 2 | Smaller eh_max in a leaf; old bytes in the extent root |
| `ext4-val-fastcommit-021` | -O fast_commit | unreplayed log | 256 | 2 | ADD_RANGE tags of unwritten blocks; a CREAT name that is not UTF-8 |
| `ext4-val-journal-005` | -O ^64bit,^metadata_csum -J v1_superblock | clean | 8 | 1 | Version 1 journal superblock that the driver accepts |
| `ext4-dmg-link-003` | (defaults); mke2fs -d | clean | auto | 1 | 65536 names of one file, link count 0 |
| `ext4-val-link-002` | -N 70000 | clean | 40 | 3 | Directory link count overflow under dir_nlink |
| `ext4-val-4k-no-64bit` | -O ^64bit | clean | 8 | 3 | 32-byte descriptors, 16-bit bitmap checksums, 16-byte tags without 64bit |
| `ext4-4k-no-huge-file` | -O ^huge_file | clean | 8 | 3 | 32-bit i_blocks; huge_file flag ignored |
| `ext4-val-inode-019` | -O project | clean | 8 | 3 | Project IDs and PROJINHERIT without quota |
| `ext4-val-csum-003` | -O ^metadata_csum,^metadata_csum_seed,uninit_bg -g 256 | clean | 16 | 3 | gdt_csum on 64-byte descriptors, lazy inode tables |
| `ext4-val-group-017` | -O bigalloc -C 268435456 | clean | 20 (e2image) | 2 | The largest clusters; sparse volume captured with e2image |
| `ext4-4k-convert-csum` | -O ^metadata_csum, then tune2fs -O metadata_csum | clean | 8 | 2 | Full htree nodes and orphan blocks without room for checksums |
| `ext4-val-blockmap-006` | -O ^extent; field edits | clean (edited) | 8 | 2 | Block pointers of 2^31 and 0xFFFFFFFF |
| `ext4-val-htree-012` | (defaults); field edits | clean (edited) | 8 | 3 | dx block high bits, unused root flags |
| `ext4-val-super-011` | (defaults); debugfs feature imagic_inodes, dir_prealloc; flag edits | clean (edited) | 8 | 2 | Obsolete compat features and the IMAGIC flag |
| `ext4-val-inode-015` | -I 4096 | clean | 16 | 2 | Inode records larger than 256 bytes, up to the block size |
| `ext4-val-journal-025` | -J size=40000 | clean | 30 (e2image) | 2 | Journal of 10,240,000 blocks (also over 4 GiB) |
| `ext4-val-super-012` | -O ^64bit; superblock field edits | clean (edited) | 8 | 2 | High words and a 64-byte s_desc_size without 64bit |
| `ext4-val-super-020` | -O ^has_journal; VM killed | not clean | 4 | 2 | s_state without VALID_FS; unlinked inode left holding its mode |
| `ext4-4k-os-freebsd` | -o freebsd | clean | 8 | 2 | Non-Linux creator: inode checksums not checked |
| `ext4-val-super-006` | -r 0 | clean | 4 | 2 | GOOD_OLD_REV: no feature words, zero reserved inodes |
| `ext4-val-super-010` | (defaults); debugfs feature shared_blocks, blocks shared by field edit | clean (edited) | 8 | 2 | Deduplicated blocks under shared_blocks |
| `ext4-val-group-016` | -O bigalloc -C 4096 | clean | 8 | 1 | bigalloc with a cluster ratio of 1 |
| `ext4-val-4k-casefold-nofallback` | -O casefold; flag set by EXT4_IOC_SET_TUNE_SB_PARAM | clean | 8 | 1 | The no-compat-fallback encoding flag |
| `ext4-val-super-002` | -O ^metadata_csum; tune2fs -O metadata_csum stopped midway | interrupted | 8 | 1 | Half the metadata carrying checksums |
| `ext4-val-csum-014` | -O ^metadata_csum,metadata_csum_seed (tune2fs if mkfs refuses) | clean | 8 | 1 | Seed feature on a volume without checksums |
| `ext4-val-csum-013` | (defaults), then tune2fs -O ^metadata_csum_seed | clean | 8 | 1 | Stale s_checksum_seed |
| `ext4-val-4k-desc128` | -E desc_size=128 | clean | 8 | 1 | Descriptor padding past 64 bytes |
| `ext4-val-group-003` | -g 256, then s_blocks_per_group edited to 8 on a hand-sized volume | clean (edited) | 4 | 1 | The smallest group e2fsprogs accepts |
| `ext4-4k-edit-fc-crc` | -O fast_commit; TAIL CRC edited | needs recovery (edited) | 16 | 1 | TAIL with the right tid and a wrong CRC |
| `ext4-val-fastcommit-026` | -O fast_commit; field edit of the area | needs recovery (edited) | 16 | 1 | A second fast commit right after a short TAIL |
| `ext4-val-fastcommit-024` | -O fast_commit; recovery flag restored after replay | needs recovery (edited) | 16 | 1 | Fast-commit area already applied once |
| `ext4-val-crypt-019` | -O encrypt, then debugfs feature -encrypt | clean (edited) | 8 | 1 | Encrypted inode on a volume without the encrypt feature |
| `ext4-val-fastcommit-016` | -O fast_commit; VM killed mid fast commit | needs recovery | 16 | 1 | A valid fast commit followed by one without a valid TAIL |
| `ext4-dmg-fastcommit-018` | -O fast_commit; VM killed mid fast commit | needs recovery | 16 | 1 | Fast-commit blocks without a valid TAIL |
| `ext4-4k-fast-commit-csum-v2` | -O fast_commit; crash; journal superblock edited to CSUM_V2 | needs recovery (edited) | 16 | 1 | Checksum v2 journal with a fast-commit area |
| `ext4-val-fastcommit-019` | (defaults), tune2fs -O fast_commit; VM killed | needs recovery | 8 | 1 | Dirty log whose journal superblock lacks INCOMPAT_FAST_COMMIT |
| `ext4-val-fastcommit-001` | (defaults), mount -o fc_debug_force; VM killed | needs recovery | 16 | 1 | Fast-commit data in a journal of a volume without fast_commit |
| `ext4-4k-groups-backup-mount` | (defaults) -g 256; mounted with -o sb= | clean | 8 | 1 | Backups newer than the primary |
| `ext4-val-htree-011` | (defaults); s_hash_seed zeroed before populating | clean (edited) | 8 | 1 | Hashes from the built-in default seed |
| `ext4-val-journal-020` | mount -o journal_async_commit; VM killed | needs recovery | 8 | 1 | Last async commit block failing its checksum |
| `ext4-4k-journal-dev-48` | journal device with 48 attached volumes | clean | 4 (device image) | 1 | JBD2_USERS_MAX users |
| `ext4-val-journal-007` | (defaults); journal feature cleared by field edit | clean (edited) | 8 | 1 | The older journal form without INCOMPAT_64BIT |
| `ext4-val-journal-027` | (defaults); tune2fs -O ^has_journal, fragment, tune2fs -j | clean | 16 | 1 | Journal inode with a depth-1 extent tree |
| `ext4-val-super-001` | (defaults); VM killed; tune2fs -f -f -O ^has_journal | needs recovery, no journal | 8 | 1 | needs_recovery left on a volume without has_journal |
| `ext4-val-group-043` | -N 32768 | clean | 16 | 1 | 32768 inodes in one 4 KiB group |
| `ext4-val-super-003` | -O mmp; e2fsck stopped | interrupted (MMP fsck) | 8 | 1 | Sequence e24d4d50 |
| `ext4-val-csum-005` | -O ^metadata_csum_seed | clean | 8 | 1 | Checksum seed derived from the UUID |
| `ext4-4k-no-dir-index` | -O ^dir_index | clean | 8 | 1 | Linear multi-block directories |
| `ext4-4k-no-extra-isize` | (defaults), then tune2fs -O ^extra_isize | clean | 8 | 1 | s_want_extra_isize kept without the feature |
| `ext4-val-dir-003` | -O ^filetype | clean | 8 | 1 | Directory entries without the type byte |
| `ext4-val-journal-002` | -O ^has_journal | clean | 4 | 1 | Volume without a journal |
| `ext4-val-journal-034` | (defaults); first log block edited | needs recovery (edited) | 8 | 1 | Dirty journal whose first block is invalid |
| `ext4-val-journal-032` | (defaults); field edit after the live log | needs recovery (edited) | 8 | 1 | Older transaction with a bad commit after the live log |
| `ext4-val-journal-031` | (defaults); VM killed; commit block tail zeroed | needs recovery (edited) | 8 | 1 | Commit checksum valid only for the header |
| `ext4-val-journal-037` | (defaults); VM killed; journal UUID edited | needs recovery (edited) | 8 | 1 | First-tag UUID differing from the journal superblock |
| `ext4-4k-rev0-features` | -r 0; feature word set by field edit | clean (edited) | 4 | 1 | Revision 0 with a non-zero feature word |
| `ext4-val-journal-023` | (defaults); debugfs feature needs_recovery | needs recovery (edited) | 8 | 1 | needs_recovery set while s_start is 0 |
| `ext4-4k-state-recovery-one` | (defaults); VM killed after one commit | needs recovery | 8 | 1 | A single transaction to replay |
| `ext4-val-csum-006` | (defaults), then tune2fs -U | clean | 8 | 1 | Checksum seed differing from the current UUID |
| `ext4-4k-verity-edit` | -O verity; field edit | clean (edited) | 8 | 1 | VERITY_FL on a directory |
| `ext4-4k-want-extra-isize-120` | (defaults); debugfs ssv want_extra_isize 120 before populating | clean | 8 | 1 | Inodes with 8 bytes left for xattrs |

## Combination fixtures

Exactly the combination the cases need.

| Slug | Format (against the defaults) | Volume state | Image (MiB) | Cases | Purpose |
|---|---|---|---|---|---|
| `ext4-4k-e2fsprogs-1.43` | mke2fs 1.43 -O quota,project,inline_data | clean | 8 | 7 | libext2fs 1.43 forms: sorted xattrs, symlinks, ACL format, project quota usage |
| `ext4-4k-kernel-2.6.28` | (defaults of that era); built in a v2.6.28 VM | clean | 8 | 7 | Past kernel forms: resize bitmaps, unwritten zeroing, epoch bits, TOPDIR, journal at mount |
| `ext4-val-4k-casefold-encrypt` | -O casefold,encrypt | clean | 16 | 6 | Encrypted casefolded names and htrees (has an -unlocked twin) |
| `ext4-4k-e2fsprogs-1.42` | mke2fs and tune2fs 1.42.4 -O quota | clean | 8 | 6 | Visible quota inode names, usage over every inode, extra_isize 28, 32-bit times, root owner |
| `ext4-val-inode-027` | -O quota,project | clean | 8 | 5 | Project quota inode and usage |
| `ext4-4k-kernel-3.10` | (defaults); built in a v3.10 VM; VM killed | needs recovery | 8 | 4 | Journal checksum v2 tags of 14 bytes, epoch bits for old dates |
| `ext4-4k-kernel-5.10-fast-commit` | -O fast_commit,inline_data,encrypt; built in a v5.10 VM; VM killed | needs recovery | 16 | 4 | Pre-6.2 TAIL and PAD tags, pre-5.16 inline INODE tags, encrypted dentry tags |
| `ext4-4k-e2fsprogs-1.41` | mke2fs 1.41 -O extent,uninit_bg,^flex_bg | clean | 8 | 3 | Past mke2fs layout, block-mapped journal on extent volumes, zero crtime |
| `ext4-4k-kernel-4.19` | -O project,encrypt; built in a v4.19 VM | clean | 8 | 3 | PROJINHERIT on files, EOFBLOCKS, Speck policies |
| `ext4-val-group-002` | -b 1024 -I 128 -g 1024 -N <8 per group> | clean | 2 | 2 | Smallest inode bitmap and table |
| `ext4-4k-e2fsprogs-1.41-64k` | mke2fs 1.41 -b 65536; e2fsck -D 1.41 | clean | 8 | 2 | rec_len 0 for a whole 64 KiB block |
| `ext4-val-4k-ea-inode-i128` | -O ea_inode -I 128 | clean | 8 | 2 | EA inodes referenced from xattr blocks; hash in i_atime |
| `ext4-4k-kernel-2.6.35-mmp` | -O mmp; built in a v2.6.35 VM | clean | 8 | 2 | Original MMP forms |
| `ext4-val-group-006` | (defaults) -g 256, resize2fs past the reserved GDT | clean | 16 | 2 | s_first_meta_bg above zero |
| `ext4-val-journal-030` | -O ^metadata_csum,^metadata_csum_seed; mount -o journal_checksum; VM killed; commit edited | needs recovery | 8 | 2 | Journal checksum v1 commits |
| `ext4-val-group-015` | -b 1024 -O bigalloc | clean | 4 | 1 | First data block 0 at 1 KiB |
| `ext4-val-group-007` | -b 1024 -O bigalloc,meta_bg,^resize_inode | clean | 4 | 1 | Descriptor 0 shifted by one block |
| `ext4-1k-convert-migrate` | -b 1024 -O ^extent; tune2fs -O extent; chattr +e | clean | 48 | 1 | A migrated run longer than 32768 blocks in one extent |
| `ext4-val-group-012` | -b 1024 -E desc_size=1024 | clean | 4 | 1 | One descriptor per block |
| `ext4-val-fastcommit-008` | -b 1024 -O fast_commit; VM killed | needs recovery | 40 | 1 | ADD_RANGE of 32768 blocks |
| `ext4-val-htree-007` | -b 1024 -O large_dir | clean | 40 | 1 | Three-level htree |
| `ext4-val-inline-009` | -b 65536 -I 16384 -O inline_data | clean | 8 | 1 | Inline read length above 4096 (tally key to be checked) |
| `ext4-val-dir-009` | -b 65536 -O ^metadata_csum,^metadata_csum_seed | clean | 8 | 1 | rec_len 65535 spanning a block |
| `ext4-4k-blockmap-journal-tind` | -O ^extent -J size=4200 | clean | 20 (e2image) | 1 | Block-mapped journal reaching the triple indirect block |
| `ext4-val-dir-014` | -O casefold,encrypt; dirent hash edited | clean (edited) | 8 | 1 | Stored hash disagreeing without no-compat-fallback |
| `ext4-4k-e2fsprogs-1.42-journal-removed` | tune2fs 1.42.12 -O ^has_journal | clean | 8 | 1 | s_jnl_blocks kept after removal |
| `ext4-4k-e2fsprogs-1.42-meta-bg` | mke2fs 1.42.8 -O meta_bg -E resize= | clean | 8 | 1 | meta_bg and resize_inode together |
| `ext4-4k-e2fsprogs-1.45` | mke2fs and debugfs 1.45.6 | clean | 8 | 1 | ext2fs_link clearing INDEX_FL on a deep htree |
| `ext4-4k-e2fsprogs-1.47.3` | mke2fs 1.47.3 | clean | 8 | 1 | Past default orphan file size |
| `ext4-val-xattr-013` | -O ea_inode,^extent | clean | 8 | 1 | Block-mapped EA inode |
| `ext4-val-xattr-024` | -O ea_inode,^metadata_csum,^metadata_csum_seed | clean | 8 | 1 | EA hash seeded from the UUID seed |
| `ext4-4k-ea-inode-orphan-list` | -O ea_inode,^orphan_file; VM killed | orphans | 8 | 2 | EA inode and an xattr block on the orphan list |
| `ext4-val-crypt-002` | -O encrypt -I 128 | clean | 8 | 1 | Encryption context in an xattr block |
| `ext4-val-crypt-014` | -O encrypt,stable_inodes | clean | 8 | 1 | IV_INO_LBLK policies |
| `ext4-val-fastcommit-049` | -O fast_commit,casefold; VM killed | needs recovery | 16 | 1 | Dentry tags in a casefolded directory |
| `ext4-4k-fast-commit-encrypt-edit` | -O fast_commit,encrypt; VM killed; tag edited | needs recovery (edited) | 16 | 1 | UNLINK tag under an encrypted parent |
| `ext4-val-fastcommit-010` | -O fast_commit -I 128; VM killed | needs recovery | 16 | 1 | 128-byte INODE tags |
| `ext4-val-fastcommit-023` | -O fast_commit on a 17 TiB sparse volume; VM killed | needs recovery | 30 (e2image) | 1 | ADD_RANGE above block 2^32 |
| `ext4-val-group-024` | -O ^64bit on a 16 TiB sparse volume | clean | 20 (e2image) | 1 | Largest 32-bit block count |
| `ext4-val-inode-012` | -o hurd -I 256 | clean | 8 | 1 | Hurd inodes with extra space |
| `ext4-val-journal-015` | mount -o data=journal; VM killed | needs recovery | 8 | 1 | Escaped data blocks in an unreplayed transaction |
| `ext4-4k-kernel-3.10-hurd` | -o hurd; built in a v3.10 VM | clean | 8 | 1 | i_version in the translator field |
| `ext4-4k-kernel-3.10-no64` | -O ^64bit; built in a v3.10 VM; VM killed | needs recovery | 8 | 1 | Checksum v2 tags of 10 bytes |
| `ext4-4k-kernel-4.19-i128` | -I 128; built in a v4.19 VM | clean | 8 | 1 | Unclamped 32-bit times |
| `ext4-val-htree-008` | -O large_dir on a sparse volume | clean | 40 (e2image) | 1 | Directory past 2 GiB |
| `ext4-val-htree-013` | -O ^metadata_csum,^metadata_csum_seed; field edit | clean (edited) | 8 | 1 | dx_root info_length above 8 |
| `ext4-4k-project-i128` | -O project -I 128 (field edit if mkfs refuses) | clean (edited) | 8 | 1 | Project feature with no room for i_projid |
| `ext4-val-super-004` | -O ^orphan_file; VM killed with orphans; ERROR_FS set | errors, orphans | 8 | 2 | Orphan list of one inode kept because of ERROR_FS |
| `ext4-val-csum-002` | -O uninit_bg,^metadata_csum,^metadata_csum_seed,^64bit | clean | 8 | 1 | crc16 over 32-byte descriptors |
| `ext4-4k-verity-64k-page` | -b 65536 -O verity, built on a 64 KiB-page kernel | clean | 8 | 1 | Merkle blocks above 4096 bytes |
| `ext4-val-verity-011` | -O verity,encrypt | clean | 8 | 1 | Encrypted Merkle tree and descriptor |

## Environment and writer prerequisites (our end, before building)

- **Older kernels** for 9 fixtures: v2.6.28, v2.6.35, v3.10, v4.19, v5.10 and v6.1 in the build VM
  (corpus-base-setup builds other kernel versions). The oldest need an older compiler.
- **Older e2fsprogs** for 10 fixtures: 1.41, 1.42.4, 1.42.8, 1.42.12, 1.43, 1.45.6 and 1.47.3, built beside 1.47.4.
- **Kernel config**: Adiantum (EXT4-VAL-CRYPT-012/019) is missing from the build kernel.
- **A 64 KiB-page VM** for `ext4-64k-verity-64k-page` (arm64 or ppc64 under QEMU emulation).
- **Tools in the VM step allow-list**: quota-tools (`setquota`, `quotacheck`) for `ext4-4k-quota`,
  `fsfreeze`, `resize2fs` on a mounted volume, and gdb break points for the 11 `interrupt` cases.
- **e2image fixtures** (10): `ext4-val-4k-huge`, `ext4-val-group-017`, `ext4-val-journal-025`, `ext4-4k-journal-2g`, `ext4-4k-blockmap-journal-tind`, `ext4-4k-e2fsprogs-1.42-journal-2g`, `ext4-val-fastcommit-023`, `ext4-val-group-024`, `ext4-4k-hurd-huge`, `ext4-val-htree-008`. Whether `e2image` keeps zeroed journal blocks and lazily
  initialised inode tables out of the image is unverified. That decides their size.

## Build time estimate

From the build logs of the 40 existing ext4 build records: prepare plus build (two VM boots) took 6 to 49 seconds, median 10 s.
The largest were `ext4-4k-max` (49 s, 94 tagged cases) and `ext4-1k-dense` (42 s). A full `build-design.sh` round adds the
tally, `replay.py` (a second build), observe (three working copies, the reader VM, e2fsck, the dumps) and lint. That is
about four times the build: roughly 1 minute for a small fixture and 3 to 4 minutes for the base. One extra build in four
is allowed for `tally.py tagged` retries.

| Part | Fixtures | Machine time |
|---|---|---|
| Ordinary fixtures (clean, field edits, VM kills) | 240 | about 5 h |
| Large sparse volumes captured with e2image | 10 | 3 to 5 h (`largedir-huge` alone 1 to 2 h) |
| Older writers: one-time kernel and e2fsprogs builds, then the fixtures | 19 | 3 to 4 h |
| Interrupted tools (gdb break points) and the 64 KiB-page VM | 11 cases, 1 fixture | 2 to 3 h |
| **Whole set** | **269** | **about 13 to 17 h of machine time** |

These times cover the machine only. For the 22 design fixtures built so far, the agent writing each design and readme took
longer than the build itself. Expect that part to dominate across 269 designs.

## Invariants (not placed in this job)

The checklist holds 314 invariants (kind `invariant`). By area: journal 35, layout 32, xattr 27, htree 24, inodes 24, extents 23, alloc 22, dir 21, quota 16, state 14, crypt 13, links 11, superblock 11, inline 9, fastcommit 8, verity 8, csum 5, mmp 5, blockmap 4, convert 1, owner 1.

To place them: each invariant break is a state of its own (corpus-build section 1), because the reader's refusal or the
checker's repair covers the whole volume. So each needs its own fixture, made from a parent fixture that holds the broken
structure plus one host-step field edit. The parent design is reused unchanged, and only the edit and its tag are new. Most
parents are already in this plan. Journal (35) and fast-commit (8) breaks start from `ext4-val-4k-state-recovery` and
`ext4-val-4k-fast-commit-replay`. Crypt, verity, inline, quota and MMP breaks start from their topic fixtures. Layout, alloc,
superblock and csum breaks start from `ext4-val-group-008` or the base. That gives about 314 more single-edit fixtures of 8 MiB
each, about 1 minute each, built from a few dozen parents. Where an invariant names an e2fsck problem code, its fixture's
checker word is the proof. Placing them is mostly mechanical: map each invariant's structure to a parent, write the edit,
and group none.

## Points to check

- No option set was test-formatted (WSL was unreachable). These may be refused by mke2fs 1.47.4 and need a field edit
  instead: `-E desc_size`, `-O metadata_csum_seed` without `metadata_csum`, `-O inline_data -I 128`, `-O project -I 128`,
  `-E orphan_file_size=4096`.
- A tally key that looks wrong: EXT4-VAL-INLINE-009 (claimed by the old `ext4-4k-inline-1k-inode`, but an inline read length over 4096 needs a larger inode).
- Uncertain writers, noted per case in the TSV: EXT4-VAL-EXTENT-013, EXT4-VAL-INLINE-007, EXT4-DMG-ACL-004, EXT4-VAL-INODE-014.
- The old `fixture-set.md` described the previous set. It now points here.

## Corrections (wave 1, 2026-12-13)

Made while building wave 1 (the base and the 25 largest topic fixtures). Each moved case's `note` in the TSV says why.

- `EXT4-VAL-DIR-011`: `ext4-val-4k-default` -> `ext4-val-dir-011`.
- `EXT4-VAL-EXTENT-016`: `ext4-val-4k-default` -> `ext4-val-extent-005`.
- `EXT4-VAL-INODE-014`: `ext4-val-4k-default` -> `ext4-4k-e2fsprogs-1.42`.
- `EXT4-VAL-INODE-014`: `ext4-val-4k-default` -> `ext4-val-4k-edit-inode`.
- `EXT4-VAL-LINK-001`: `ext4-val-4k-default` -> `ext4-val-4k-edit-inode`.
- `EXT4-DMG-LINK-003`: `ext4-val-4k-default` -> `ext4-val-4k-edit-inode`.
- `EXT4-VAL-INODE-025`: `ext4-val-4k-default` -> `ext4-val-4k-edit-inode`.
- `EXT4-VAL-GROUP-023`: `ext4-val-4k-default` -> `ext4-val-group-023`.
- `EXT4-VAL-HTREE-005`: `ext4-val-4k-default` -> `ext4-4k-htree-rehash`.
- `EXT4-VAL-HTREE-009`: `ext4-val-4k-default` -> `ext4-val-1k-blocks`.
- `EXT4-VAL-HTREE-016`: `ext4-val-4k-default` -> `ext4-val-1k-blocks`.

New fixtures (their table rows are listed here, not in the tables above):

| Slug | Format (against the defaults) | Volume state | Image (MiB) | Cases | Purpose |
|---|---|---|---|---|---|
| `ext4-val-group-023` | (defaults) with a blocks-count argument of 4096 on a 32 MiB image file | clean | 32 | 1 | Volume shorter than its device |
| `ext4-4k-htree-rehash` | (defaults); directories filled by debugfs ln, then e2fsck -fyD | clean | 16 | 2 | dx root and dx node with count equal to limit |

| `ext4-val-4k-max-file` | (defaults); a file whose last block is at the 16 TiB limit | clean | 8 | 2 | Largest file size and extent offset (needs the view to hash sparse files without reading holes) |

`ext4-val-group-008` adds `-E lazy_itable_init=0`. Rules changed alongside (case-rules.tsv): EXT4-VAL-TIME-006.

`ext4-val-4k-journal-debugfs` formats with `-O ^64bit`: EXT4-VAL-JOURNAL-073, 058 and 063 require it (8-byte journal tags; on 64bit debugfs journal_open sets the journal 64BIT feature, debugfs/do_journal.c:843-863).

EXT4-VAL-EXTENT-012 and EXT4-VAL-INODE-002 moved from `ext4-val-4k-default` to `ext4-val-4k-max-file`: the view's content hash reads a 16 TiB sparse file in full, which did not finish in an hour.

## Older writers as built (2026-12-13)

The older-writer fixtures were built with pinned older environments (corpus-base-setup step 7; each design names its
`writers`): e2fsprogs 1.41.0, 1.42.4, 1.43.3, 1.47.3 and Linux 3.1, 3.6, 3.16, 4.19, 5.10, 6.12. Slugs carry no dots
(`ext4-4k-kernel-3-6`, not `...-3.6`): new-fixture refuses them. Corrections to the tables above, each case's reason in
`fixture-plan.tsv`:

- **One v3.6 kernel** replaces v3.10, v3.10-hurd and v2.6.35-mmp (v2.6.35 has no MMP; it came in v3.0). The checksum-v2 journal cases need
  **v3.16**: v3.6 writes a journal superblock checksum it refuses at its own next mount.
- **v4.19**: EXT4-VAL-CRYPT-021. **v5.10** holds the fast-commit cases (EXT4-VAL-FASTCOMMIT-004, EXT4-VAL-FASTCOMMIT-007, EXT4-VAL-FASTCOMMIT-011) and takes XATTR-016 and EXT4-VAL-INLINE-007 (a driver route) from the v6.1 and 1.43 fixtures. **v6.12**: EXT4-VAL-CASEFOLD-007.
- **e2fsprogs**: the 1.43 forms are written by that release's debugfs and tune2fs.
- **Not built**: the v2.6.28 cases (EXT4-VAL-TIME-007, EXT4-VAL-EXTENT-013): the kernel builds and
  mounts its 9p root, but the VM's userspace (WSL's glibc 2.39) dies as init on it. Also not built:
  EXT4-DMG-FASTCOMMIT-028 (no fast commit for a file created in an encrypted directory on v5.10). Not attempted: HTREE-024 (fuse2fs 1.45.6 is built without fuse2fs).

## Corrections (wave 3, 2026-12-13)

Each case's new home and reason is in `fixture-plan.tsv`; the tables above keep the planned slugs.

- **Renamed slugs**: new-fixture refuses dots and capitals, so `ext4-4k-e2fsprogs-1.45` is `ext4-4k-e2fsprogs-1-45`, and so on.
- **Gap fixtures** for cases their planned fixture did not hold: `ext4-val-fastcommit-027` (EXT4-VAL-FASTCOMMIT-027),
  `ext4-val-htree-023`, `ext4-64k-htree` (DIR-019), `ext4-dmg-fastcommit-028` (EXT4-DMG-FASTCOMMIT-028, with encrypt).
- **Smaller routes for large cases**: EXT4-VAL-INODE-017 by a field edit on an 8 MiB image (`ext4-val-inode-017`), EXT4-VAL-VERITY-015 in `ext4-val-verity-015` (2 GiB sparse, ~1.1 GiB data).
- **Size rule** (the user, wave 3): images up to 4 GiB apparent size, sparse, about 1 GiB real data. Not built, with the size
  needed: `ext4-val-4k-huge` (17-40 TiB), `ext4-val-group-024` (16 TiB), `ext4-val-blockmap-006` (9 and 16 TiB),
  `ext4-val-fastcommit-023` (over 4 TiB), `ext4-val-journal-025` (10-80 GiB), `ext4-4k-journal-2g` and `ext4-4k-e2fsprogs-1-42-journal-2g` (4.1-5 GiB), `ext4-val-htree-008` (over 2 GiB real data),
  EXT4-VAL-VERITY-014 (8 GiB of real data).
- **Not built for other reasons**: the v2.6.28 cases (executable pages read from the VM's 9p root are corrupt under that
  kernel; CPU models ruled out; a block-device root is the next route), EXT4-VAL-VERITY-005 (needs a 64 KiB-page guest).
- `ext4-val-inline-009` and the two `convert-isize` fixtures have no journal, nor has `ext4-val-group-017` (mke2fs fails to make one at that cluster size).
- **Disks whose case did not show** (a reader with the case's mistake gave the same listing), built again or replaced:
  `ext4-val-group-005` (EXT4-VAL-GROUP-005: objects behind the second descriptor block), `ext4-4k-sparse-super-groups` (BG-001, before in
  `ext4-val-group-008`, which has meta_bg), `ext4-4k-fast-commit-csum-v2` (FC-062: a commit to replay), `ext4-val-extent-010` (EXTENTS-018, -019),
  `ext4-val-htree-015` (HTREE-015), `ext4-val-verity-013` (EXT4-VAL-VERITY-013), `ext4-4k-inv-dir-019` with `-unlocked`, `ext4-4k-inv-xattr-015`. EXT4-VAL-VERITY-009 to -016
  moved to `ext4-val-4k-verity-signed`, EXT4-VAL-SUPER-005 and -004 to `ext4-val-super-005`.
- **Disks whose case did not show, second pass (2026-12-26, SI-127)**, looked at on their bytes; the proof of each case is in the
  `note` column of `fixture-plan.tsv`. New disks: `ext4-val-1k-blockmap-max` (EXT4-VAL-BLOCKMAP-005, EXT4-VAL-INODE-001), `ext4-val-inode-003` (EXT4-VAL-INODE-003), `ext4-val-super-007` (EXT4-VAL-SUPER-007), `ext4-val-4k-jcsum-v1-crash` (JOURNAL-014), `ext4-val-1k-tree-shapes` (DIR-009, HTREE-001, HTREE-003, EXT4-VAL-INODE-022),
  `ext4-val-htree-001` (EXT4-VAL-HTREE-001), `ext4-val-htree-018` (HTREE-024), `ext4-val-fastcommit-006` (EXT4-VAL-FASTCOMMIT-006), `ext4-1k-inv-htree-017` (INV-HTREE-017). `ext4-1k-inv-htree-017`, `ext4-val-htree-001` and
  `ext4-val-htree-018` replace the 4 KiB disks of the same names, whose folders held thousands of names;
  Built again with the fault of
  their record, under the same name: `ext4-chk-csum-015`, `-inv-csum-002`, `-inv-state-007`, `-inv-state-009`,
  `-inv-state-014`, `-inv-superblock-011`, `-inv-xattr-006`. Homes corrected without a build: EXT4-VAL-FASTCOMMIT-020, JOURNAL-033, EXT4-VAL-JOURNAL-022.
- **Refused disks made small (2026-12-26, SI-127)**, under the same name and with the same single edit, so that the whole listing
  can stand as the lenient answer: `ext4-4k-inv-layout-001`, `-005`, `-006`, `-007`, `-009`, `-010`, `-012`, `-013`,
  `ext4-chk-super-022`, `-005`, `-006` and `ext4-4k-inv-inodes-002`. Each was a copy of a volume of 11,620 objects; now it
  is a volume of its own, 64 MiB and one group, with a folder, two files and a link. The sizes that the edits name (16384 blocks,
  4096 inodes, 7 reserved descriptor blocks, descriptors of 64 bytes) are as before. On `ext4-4k-inv-layout-005`
  and `ext4-4k-inv-superblock-005` the lost block or inode size is stored nowhere else, so their lenient answer is only the label,
  the UUID and a root that fails.

## Changes with the reduction (2026-12-27)

- New: `ext4-val-group-010` (EXT4-VAL-GROUP-010), `ext4-val-crypt-015` with `-unlocked` (EXT4-VAL-CRYPT-015).
- Built again: `ext4-val-4k-journal-debugfs-more`. Its log held only blocks that no file has, so no mistake could show. Now it holds new blocks of five files; a reader with the
  mistake of EXT4-VAL-JOURNAL-010, EXT4-VAL-JOURNAL-035 or EXT4-GRD-JOURNAL-036 leaves e, a or b with its old bytes, tried with a small replay that makes each of them.
- Found on disks that were there: EXT4-VAL-GROUP-022 on `ext4-val-1k-stale-inode-table`; EXT4-VAL-CRYPT-023, EXT4-VAL-CRYPT-024 and EXT4-VAL-CRYPT-025 now also on the unlocked fixtures of their disks, where the mistake shows.
- `ext4-4k-encrypt-no-context` holds EXT4-INV-CRYPT-014, a case until then. `ext4-val-htree-023` holds EXT4-VAL-HTREE-023, whose break it always was.

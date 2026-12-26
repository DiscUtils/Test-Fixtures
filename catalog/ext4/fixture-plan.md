# ext4 fixture plan: every case and the fixture that will hold it

The set to build from scratch under the checklist plan. Each of the 945 cases of `checklist.tsv` (kind `case`) has exactly one
home in [fixture-plan.tsv](fixture-plan.tsv) (`id`, `home`, `needs`, `method`, `note`). Nothing here is built yet. The existing
fixtures were used only as evidence: their tallies show where a case was held before. The `note` column gives that, or the
reason for a placement.

## Totals

- **269 fixtures**: 1 base, 181 topic, 87 combination. 174 of them hold a single case.
- **942 cases placed**, **3 unbuildable** (below), 945 in all.
- The base holds 213 cases. The biggest topic fixtures are
  `ext4-4k-encrypt` (30), `ext4-4k-fast-commit-replay` (29), `ext4-4k-blockmap` (22), `ext4-4k-groups` (22), `ext4-4k-inline` (20), `ext4-4k-verity` (19).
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
1024 blocks (`ext2fs_default_journal_size`), the smallest journal (EXT4-JOURNAL-047). Cases that need several groups go to
`ext4-4k-groups` (`-g 256`).

Every topic and combination command below adds its options to the base command, or replaces the base value it names
(`-b 1024` replaces `-b 4096`). The older-writer fixtures use that release's mke2fs with the same pinned values. Images use `auto` size unless a number is
given. "(e2image)" means the volume is a large sparse file captured with `e2image`, whose content claims do not apply
(corpus-build section 1).

## Base

| Slug | Format (against the defaults) | Volume state | Image (MiB) | Cases | Purpose |
|---|---|---|---|---|---|
| `ext4-4k-default` | (defaults, written out) | clean | 32 | 192 | Every form the mkfs.ext4 defaults can hold: files, directories, htrees, extents, xattrs, ACLs, links, names, times, the default journal and orphan file |

## Topic fixtures

One option or one state each, against the defaults.

| Slug | Format (against the defaults) | Volume state | Image (MiB) | Cases | Purpose |
|---|---|---|---|---|---|
| `ext4-4k-encrypt` | -O encrypt | clean | 16 | 30 | Encrypted files, directories, symlinks and policies (observed without keys; an -unlocked twin shares the image) |
| `ext4-4k-fast-commit-replay` | -O fast_commit; VM killed after fsyncs | needs recovery (fast commits) | 16 | 29 | Every fast-commit tag the kernel writes, left for replay |
| `ext4-4k-blockmap` | -O ^extent -J size=8 | clean | 16 | 22 | Block-mapped files, directories, symlinks, journal and orphan file |
| `ext4-4k-groups` | -g 256 -E lazy_itable_init=0 | clean | 32 | 23 | Multi-group layout at 4 KiB: backups, UNINIT flags, flex groups, descriptor table over one block |
| `ext4-4k-inline` | -O inline_data | clean | 8 | 20 | Inline files, directories and symlinks at every size edge |
| `ext4-4k-verity` | -O verity | clean | 16 | 19 | fs-verity files: tree depths, hashes, salts, signatures, holes |
| `ext4-4k-quota` | -O quota | clean | 8 | 17 | Hidden quota inodes 3 and 4 and their quota trees, limits and usage |
| `ext4-4k-edit-inode` | (defaults); field edits | clean (edited) | 8 | 21 | extra_isize values, unknown flags, reserved bytes, projid without project, unnormalised nanoseconds |
| `ext4-4k-journal-debugfs` | -O ^64bit; debugfs journal open/write/close | needs recovery | 8 | 15 | Descriptor, revoke and commit layouts only debugfs writes |
| `ext4-4k-state-recovery` | (defaults); VM killed after many transactions | needs recovery | 16 | 15 | Unreplayed transactions: descriptors, revokes, commits, wrap, uncommitted tail |
| `ext4-4k-bigalloc` | -O bigalloc -g 256 | clean | 16 | 14 | Cluster allocation with the default 16-block cluster |
| `ext4-4k-edit-xattr` | (defaults); field edits | clean (edited) | 8 | 13 | ACL headers and order, long names, magic, hashes, refcounts, duplicates |
| `ext4-4k-huge` | -m 50 on a 32 TiB sparse volume, -N near 2^32 | clean | 40 (e2image) | 12 | Block numbers, counts and positions above 2^32 |
| `ext4-4k-edit-sb` | (defaults); field edits | clean (edited) | 8 | 11 | Undefined and unused superblock fields and bits, s_errors 0, zero max mount count |
| `ext4-4k-casefold` | -O casefold | clean | 8 | 10 | Casefolded directories under utf8-12.1 with flags 0 |
| `ext4-4k-hurd` | -o hurd | clean | 8 | 9 | Hurd inodes: 32-bit ids, translator, mode high, author, gnu. xattrs |
| `ext4-4k-inode128` | -I 128 | clean | 8 | 9 | Inodes without extra fields: 32-bit times, no crtime, xattrs only in blocks |
| `ext4-4k-state-orphan-list` | -O ^orphan_file -g 256; VM killed with open unlinked files | orphans | 8 | 7 | The s_last_orphan chain, truncates in progress, ORPHAN_FS, backups with s_last_orphan |
| `ext4-4k-mmp` | -O mmp | clean | 8 | 7 | MMP block written by mke2fs and the kernel, host names |
| `ext4-4k-ea-inode` | -O ea_inode | clean | 16 | 7 | Values in EA inodes, shared EA inodes, 64 KiB values |
| `ext4-4k-no-csum` | -O ^metadata_csum,^metadata_csum_seed | clean | 8 | 7 | Volume without metadata_csum or uninit_bg |
| `ext4-4k-nojournal-edit` | -O ^has_journal; field edits | not clean (edited) | 4 | 7 | Journal-less cut points: directory growth, extent splits, htree splits, xattr blocks, orphan chain |
| `ext4-4k-sb-limits` | (defaults); tune2fs -c -i -E mount_opts,stride,test_fs -m 50; many mounts | clean | 8 | 7 | Mount counts past the maximum, check interval, mount options, RAID hints, half reserved |
| `ext4-4k-edit-extents` | (defaults); field edits | clean (edited) | 8 | 8 | Hand-made depth-4 and depth-5 trees, eh_max below capacity, unmerged neighbours |
| `ext4-4k-fast-commit` | -O fast_commit | clean | 16 | 6 | The fast-commit area after use, with checksum v3 |
| `ext4-1k-blocks` | -b 1024 | clean | 40 | 7 | Block-size thresholds that need 1 KiB blocks: s_first_data_block 1 and extents of 32768 blocks inside the size cap |
| `ext4-4k-encrypt-edit` | -O encrypt; field edits | clean (edited) | 8 | 5 | Malformed encryption metadata: algorithm slots, special files, missing contexts, zero blocks, 149-byte names |
| `ext4-4k-journal-dev` | fs: -J device=; journal: mke2fs -O journal_dev | clean | 8+4 (two images) | 5 | A volume using an external journal device with 4 KiB blocks |
| `ext4-4k-journal-edit` | (defaults); journal superblock and inode edits | clean (edited) | 8 | 5 | s_maxlen below the file, unknown compat bits, reserved fields, s_head out of range, unwritten journal extents |
| `ext4-4k-mmp-edit` | -O mmp; field edits | clean (edited) | 8 | 6 | MMP block at the last block, interval 0, check interval below 5, sequence maximum, pad bytes |
| `ext4-4k-quota-visible` | (defaults); quotacheck vfsold, vfsv0, vfsv1; mount usrjquota | clean | 8 | 5 | Visible aquota files in each format |
| `ext4-64k-blocks` | -b 65536 | clean | 8 | 4 | The largest block size: 64 KiB directory records, xattr offsets, blocks-per-group and inodes-per-group caps |
| `ext4-4k-convert` | -t ext3 -O ^sparse_super -g 256, then tune2fs -O extent,uninit_bg,flex_bg,sparse_super | clean | 16 | 4 | Block-mapped and extent files side by side, flex_bg with log 0, sparse_super set late |
| `ext4-4k-convert-off` | (defaults), then tune2fs -O ^dir_index,^filetype,^resize_inode | clean | 8 | 4 | Former htrees, type bytes and resize inode left behind |
| `ext4-4k-csum-off` | (defaults), then tune2fs -O ^metadata_csum | clean | 8 | 4 | Stale checksum bytes and type left after the feature was cleared |
| `ext4-4k-edit-fc-tags` | -O fast_commit; VM killed; tags added by field edit, CRC recomputed | needs recovery (edited) | 16 | 4 | ADD_RANGE/DEL_RANGE of length 0, CREAT for special files, tags for free inodes |
| `ext4-4k-meta-bg` | -O meta_bg,^resize_inode -g 256 | clean | 128 | 4 | Descriptor blocks per metablock group, with flex_bg |
| `ext4-4k-sb-names` | (defaults); 16-byte non-ASCII label, zero UUID, 64-byte last-mounted path | clean | 8 | 4 | Superblock strings without terminators |
| `ext4-4k-state-errors` | (defaults); error fields by debugfs ssv | errors | 8 | 4 | ERROR_FS with full first and last error records |
| `ext4-4k-state-orphan-file` | (defaults) -g 256; VM killed with many open unlinked files | orphans | 8 | 4 | orphan_present with entries over several orphan blocks |
| `ext4-4k-ea-inode-edit` | -O ea_inode; field edits | clean (edited) | 8 | 3 | Lustre-style EA inodes, values over 64 KiB, offsets on EA-inode entries |
| `ext4-4k-edit-bg` | (defaults) -g 256; field edits | clean (edited) | 8 | 3 | Reserved bytes, undefined flags and stale counts in descriptors |
| `ext4-4k-edit-dir` | (defaults); field edits | clean (edited) | 8 | 4 | Long name lengths, INDEX_FL cleared over dx blocks, interrupted renames |
| `ext4-4k-edit-migrate` | -O ^extent, tune2fs -O extent; chattr +e interrupted and field edits | orphans | 8 | 3 | Leaked temporary inodes of an interrupted EXT4_IOC_MIGRATE |
| `ext4-4k-ext3` | -t ext3 | clean | 8 | 3 | Block maps without huge_file, 8-byte tags, no checksums, no flex_bg or 64bit |
| `ext4-4k-groups-badblocks` | (defaults) -g 256 -l <list> | clean | 8 | 3 | Bad block inode listing backup and descriptor blocks |
| `ext4-4k-journal-removed` | (defaults), then tune2fs -O ^has_journal | clean | 8 | 3 | Volume whose journal was removed (orphan_file kept) |
| `ext4-4k-journal-v1` | (defaults); journal superblock edited to blocktype 3 | clean (edited) | 8 | 3 | Version 1 journal superblock on a 64bit, metadata_csum volume |
| `ext4-1k-dir-no-tail` | -b 1024 -O ^metadata_csum,^orphan_file,^dir_index; then tune2fs -O metadata_csum | clean | auto | 1 | A folder block with no room for its checksum |
| `ext4-1k-htree-one-leaf` | -b 1024; e2fsck -D with slack 0 | clean | auto | 1 | An index with one leaf |
| `ext4-4k-encrypt-no-context` | -O encrypt; field edit | clean | auto | 1 | An encrypted file without its context |
| `ext4-4k-extent-tail-root` | (defaults); field edits | clean | auto | 2 | Smaller eh_max in a leaf; old bytes in the extent root |
| `ext4-4k-fast-commit-ranges` | -O fast_commit | unreplayed log | 256 | 2 | ADD_RANGE tags of unwritten blocks; a CREAT name that is not UTF-8 |
| `ext4-4k-journal-v1-32bit` | -O ^64bit,^metadata_csum -J v1_superblock | clean | 8 | 1 | Version 1 journal superblock that the driver accepts |
| `ext4-4k-journal-v1-csum` | -O metadata_csum,^64bit,^has_journal; tune2fs -J v1_superblock | clean | 8 | 1 | Version 1 journal superblock with checksums |
| `ext4-4k-links-wrapped` | (defaults); mke2fs -d | clean | auto | 1 | 65536 names of one file, link count 0 |
| `ext4-4k-many-inodes` | -N 70000 | clean | 40 | 3 | Directory link count overflow under dir_nlink |
| `ext4-4k-no-64bit` | -O ^64bit | clean | 8 | 3 | 32-byte descriptors, 16-bit bitmap checksums, 16-byte tags without 64bit |
| `ext4-4k-no-huge-file` | -O ^huge_file | clean | 8 | 3 | 32-bit i_blocks; huge_file flag ignored |
| `ext4-4k-project` | -O project | clean | 8 | 3 | Project IDs and PROJINHERIT without quota |
| `ext4-4k-sb-blank` | -L "" ; populated by host tools only | clean | 8 | 4 | Empty label, s_last_mounted and s_mtime zero |
| `ext4-4k-sparse-super2` | -O sparse_super2 -E num_backup_sb=2 -g 256 | clean | 8 | 3 | Backups only in the two named groups |
| `ext4-4k-uninit-bg` | -O ^metadata_csum,^metadata_csum_seed,uninit_bg -g 256 | clean | 16 | 3 | gdt_csum on 64-byte descriptors, lazy inode tables |
| `ext4-4k-bigalloc-c256m` | -O bigalloc -C 268435456 | clean | 20 (e2image) | 2 | The largest clusters; sparse volume captured with e2image |
| `ext4-4k-convert-csum` | -O ^metadata_csum, then tune2fs -O metadata_csum | clean | 8 | 2 | Full htree nodes and orphan blocks without room for checksums |
| `ext4-4k-convert-isize-int1` | -I 128; tune2fs -I 256 stopped in expand_inode_table | interrupted | 8 | 2 | Inode tables half laid out |
| `ext4-4k-convert-journal` | -O ^has_journal; tune2fs -j while mounted | clean | 8 | 2 | Journal in /.journal and without a superblock backup |
| `ext4-4k-edit-blockmap` | -O ^extent; field edits | clean (edited) | 8 | 2 | Block pointers of 2^31 and 0xFFFFFFFF |
| `ext4-4k-edit-htree` | (defaults); field edits | clean (edited) | 8 | 3 | dx block high bits, unused root flags |
| `ext4-4k-encrypt-ioctl` | (defaults) -g 256; encrypt set through the kernel's tune ioctl | clean | 16 | 2 | Encrypt feature with s_encrypt_algos zero, present only in the primary superblock |
| `ext4-4k-fast-commit-lazy` | -O fast_commit -E lazy_journal_init=1 | clean | 16 | 1 | Fast-commit area before its first fast commit |
| `ext4-4k-fast-commit-tune2fs` | (defaults), then tune2fs -O fast_commit | clean | 8 | 2 | Compat flag set on a journal without a fast-commit area |
| `ext4-4k-imagic` | (defaults); debugfs feature imagic_inodes, dir_prealloc; flag edits | clean (edited) | 8 | 2 | Obsolete compat features and the IMAGIC flag |
| `ext4-4k-inode4096` | -I 4096 | clean | 16 | 2 | Inode records larger than 256 bytes, up to the block size |
| `ext4-4k-journal-max` | -J size=40000 | clean | 30 (e2image) | 2 | Journal of 10,240,000 blocks (also over 4 GiB) |
| `ext4-4k-mmp-crash` | -O mmp; VM killed while mounted | mounted (MMP running) | 8 | 2 | Running MMP sequence, kernel-measured check interval |
| `ext4-4k-no-64bit-edit` | -O ^64bit; superblock field edits | clean (edited) | 8 | 2 | High words and a 64-byte s_desc_size without 64bit |
| `ext4-4k-no-large-file` | -O ^large_file | clean | 8 | 2 | Files of 2^31-1 bytes and over 2 GiB without large_file |
| `ext4-4k-nojournal-crash` | -O ^has_journal; VM killed | not clean | 4 | 2 | s_state without VALID_FS; unlinked inode left holding its mode |
| `ext4-4k-orphan-file-max` | -E orphan_file_size=16M (clamped) | clean | 8 | 2 | Largest orphan file the kernel mounts |
| `ext4-4k-os-freebsd` | -o freebsd | clean | 8 | 2 | Non-Linux creator: inode checksums not checked |
| `ext4-4k-quota-edit` | -O quota, then tune2fs -O ^quota and field edits | clean (edited) | 8 | 2 | Stale quota inode fields and an empty quota inode |
| `ext4-4k-resize-int-edit` | (defaults) -g 256; field edits after resize2fs | errors (edited) | 16 | 2 | Superblock and descriptors out of step, ERROR_FS set before the first change |
| `ext4-4k-rev0` | -r 0 | clean | 4 | 2 | GOOD_OLD_REV: no feature words, zero reserved inodes |
| `ext4-4k-shared-blocks` | (defaults); debugfs feature shared_blocks, blocks shared by field edit | clean (edited) | 8 | 2 | Deduplicated blocks under shared_blocks |
| `ext4-4k-badblocks-int1` | (defaults); e2fsck -l stopped | interrupted | 8 | 1 | Bad blocks inode updated, pass 1 not done |
| `ext4-4k-badblocks-int2` | (defaults); e2fsck -l stopped | interrupted | 8 | 1 | Bad blocks inode listing in-use blocks |
| `ext4-4k-bigalloc-c1` | -O bigalloc -C 4096 | clean | 8 | 1 | bigalloc with a cluster ratio of 1 |
| `ext4-4k-bigalloc-c32` | -O bigalloc -C 131072 | clean | 16 | 1 | bigalloc with a non-default cluster size |
| `ext4-4k-casefold-badflags` | -O casefold; field edit of s_encoding_flags | clean (edited) | 8 | 1 | Encoding flags outside the supported mask |
| `ext4-4k-casefold-nofallback` | -O casefold; flag set by EXT4_IOC_SET_TUNE_SB_PARAM | clean | 8 | 1 | The no-compat-fallback encoding flag |
| `ext4-4k-casefold-strict` | -O casefold -E encoding_flags=strict | clean | 8 | 1 | The strict encoding flag |
| `ext4-4k-convert-csum-int` | -O ^metadata_csum; tune2fs -O metadata_csum stopped midway | interrupted | 8 | 1 | Half the metadata carrying checksums |
| `ext4-4k-convert-isize-int2` | -I 128; tune2fs -I 256 stopped before expand_inode_table | interrupted | 8 | 1 | Moved blocks copied, tables not yet expanded |
| `ext4-4k-csum-seed-no-csum` | -O ^metadata_csum,metadata_csum_seed (tune2fs if mkfs refuses) | clean | 8 | 1 | Seed feature on a volume without checksums |
| `ext4-4k-csum-seed-off` | (defaults), then tune2fs -O ^metadata_csum_seed | clean | 8 | 1 | Stale s_checksum_seed |
| `ext4-4k-desc128` | -E desc_size=128 | clean | 8 | 1 | Descriptor padding past 64 bytes |
| `ext4-4k-ea-inode-crash` | -O ea_inode; VM killed after the last reference drops | orphans in the orphan file | 8 | 1 | An EA inode left in the orphan file |
| `ext4-4k-edit-bpg-low` | -g 256, then s_blocks_per_group edited | clean (edited) | 4 | 1 | Groups below the mke2fs floor |
| `ext4-4k-edit-bpg8` | -g 256, then s_blocks_per_group edited to 8 on a hand-sized volume | clean (edited) | 4 | 1 | The smallest group e2fsprogs accepts |
| `ext4-4k-edit-fc-crc` | -O fast_commit; TAIL CRC edited | needs recovery (edited) | 16 | 1 | TAIL with the right tid and a wrong CRC |
| `ext4-4k-edit-fc-midblock` | -O fast_commit; field edit of the area | needs recovery (edited) | 16 | 1 | A second fast commit right after a short TAIL |
| `ext4-4k-edit-fc-rereplay` | -O fast_commit; recovery flag restored after replay | needs recovery (edited) | 16 | 1 | Fast-commit area already applied once |
| `ext4-4k-encrypt-cleared` | -O encrypt, then debugfs feature -encrypt | clean (edited) | 8 | 1 | Encrypted inode on a volume without the encrypt feature |
| `ext4-4k-fast-commit-crash-badsecond` | -O fast_commit; VM killed mid fast commit | needs recovery | 16 | 1 | A valid fast commit followed by one without a valid TAIL |
| `ext4-4k-fast-commit-crash-notail` | -O fast_commit; VM killed mid fast commit | needs recovery | 16 | 1 | Fast-commit blocks without a valid TAIL |
| `ext4-4k-fast-commit-csum-v2` | -O fast_commit; crash; journal superblock edited to CSUM_V2 | needs recovery (edited) | 16 | 1 | Checksum v2 journal with a fast-commit area |
| `ext4-4k-fast-commit-fsck-int` | -O fast_commit; e2fsck stopped during replay | interrupted (FC_REPLAY) | 16 | 1 | s_state with FC_REPLAY and ERROR_FS |
| `ext4-4k-fast-commit-journal-v1` | -O fast_commit; journal superblock edited to v1 | clean (edited) | 16 | 1 | v1 journal superblock with s_num_fc_blks set |
| `ext4-4k-fast-commit-minjournal` | -O fast_commit -J size=4,fast_commit_size=... | clean | 16 | 1 | Regular journal area of exactly 1024 blocks |
| `ext4-4k-fast-commit-tune2fs-crash` | (defaults), tune2fs -O fast_commit; VM killed | needs recovery | 8 | 1 | Dirty log whose journal superblock lacks INCOMPAT_FAST_COMMIT |
| `ext4-4k-fc-debug-force` | (defaults), mount -o fc_debug_force; VM killed | needs recovery | 16 | 1 | Fast-commit data in a journal of a volume without fast_commit |
| `ext4-4k-groups-backup-mount` | (defaults) -g 256; mounted with -o sb= | clean | 8 | 1 | Backups newer than the primary |
| `ext4-4k-groups-edit` | (defaults) -g 256; field edit of a backup | clean (edited) | 8 | 1 | Backup superblock with a bad checksum |
| `ext4-4k-hash-seed-zero` | (defaults); s_hash_seed zeroed before populating | clean (edited) | 8 | 1 | Hashes from the built-in default seed |
| `ext4-4k-journal-2g` | -J size=2048 | clean | 20 (e2image) | 1 | Journal inode of 2 to 4 GiB |
| `ext4-4k-journal-async` | mount -o journal_async_commit | clean | 8 | 1 | Async-commit journal feature |
| `ext4-4k-journal-async-crash` | mount -o journal_async_commit; VM killed | needs recovery | 8 | 1 | Last async commit block failing its checksum |
| `ext4-4k-journal-dev-48` | journal device with 48 attached volumes | clean | 4 (device image) | 1 | JBD2_USERS_MAX users |
| `ext4-4k-journal-dev-49` | journal device with 49 attached volumes | clean | 4 (device image) | 1 | The 49th user libext2fs adds |
| `ext4-4k-journal-dev-fresh` | mke2fs -O journal_dev | clean | 4 | 1 | Journal device with no users |
| `ext4-4k-journal-dev-huge` | mke2fs -O journal_dev on a 40 GiB sparse device | clean | sparse device (uncertain) | 1 | s_maxlen equal to the device size past JBD2_MAX |
| `ext4-4k-journal-dev-shared` | two volumes on one journal device | clean | 4+8+8 (three images) | 1 | s_nr_users 2 |
| `ext4-4k-journal-lazy` | -E lazy_journal_init=1 over a pre-filled image | clean | 8 | 1 | Journal blocks holding earlier device content |
| `ext4-4k-journal-no64` | (defaults); journal feature cleared by field edit | clean (edited) | 8 | 1 | The older journal form without INCOMPAT_64BIT |
| `ext4-4k-journal-readded` | (defaults); tune2fs -O ^has_journal, fragment, tune2fs -j | clean | 16 | 1 | Journal inode with a depth-1 extent tree |
| `ext4-4k-journal-removed-recover` | (defaults); VM killed; tune2fs -f -f -O ^has_journal | needs recovery, no journal | 8 | 1 | needs_recovery left on a volume without has_journal |
| `ext4-4k-journal-tid-wrap` | (defaults); journal s_sequence edited near 2^32; VM killed | needs recovery | 8 | 1 | Commit ids that cross 2^32 |
| `ext4-4k-lostfound-file` | (defaults); rmdir lost+found, file created under its name | clean | 8 | 1 | Root entry lost+found naming a file |
| `ext4-4k-max-ipg` | -N 32768 | clean | 16 | 1 | 32768 inodes in one 4 KiB group |
| `ext4-4k-mkfs-S` | (defaults), then mke2fs -S | clean | 8 | 1 | has_journal set with inode 8 not created |
| `ext4-4k-mmp-block0` | -O mmp; e2fsck repair of an invalid block number | clean | 8 | 1 | s_mmp_block cleared by e2fsck |
| `ext4-4k-mmp-edit-big` | -O mmp; s_mmp_update_interval edited | clean (edited) | 8 | 1 | Interval past the accepted maximum |
| `ext4-4k-mmp-fsck` | -O mmp; e2fsck stopped | interrupted (MMP fsck) | 8 | 1 | Sequence e24d4d50 |
| `ext4-4k-mmp-interval-300` | -O mmp -E mmp_update_interval=300 | clean | 8 | 1 | The largest accepted interval |
| `ext4-4k-mmp-interval-low` | -O mmp -E mmp_update_interval=1 | clean | 8 | 1 | Check interval larger than the update interval |
| `ext4-4k-mmp-removed` | -O mmp, then tune2fs -O ^mmp | clean | 8 | 1 | Freed MMP block with stale content |
| `ext4-4k-no-csum-seed` | -O ^metadata_csum_seed | clean | 8 | 1 | Checksum seed derived from the UUID |
| `ext4-4k-no-dir-index` | -O ^dir_index | clean | 8 | 1 | Linear multi-block directories |
| `ext4-4k-no-extra-isize` | (defaults), then tune2fs -O ^extra_isize | clean | 8 | 1 | s_want_extra_isize kept without the feature |
| `ext4-4k-no-filetype` | -O ^filetype | clean | 8 | 1 | Directory entries without the type byte |
| `ext4-4k-no-flex-bg` | -O ^flex_bg | clean | 8 | 1 | Bitmaps and inode table in each group |
| `ext4-4k-no-lostfound` | (defaults); rmdir lost+found | clean | 8 | 1 | Root directory without lost+found |
| `ext4-4k-no-resize-inode` | -O ^resize_inode | clean | 8 | 1 | s_reserved_gdt_blocks 0 |
| `ext4-4k-no-sparse-super` | -O ^sparse_super -g 256 | clean | 8 | 1 | Backups in every group |
| `ext4-4k-nojournal` | -O ^has_journal | clean | 4 | 1 | Volume without a journal |
| `ext4-4k-orphan-file-big` | -E orphan_file_size=4M | clean (unmountable) | 8 | 1 | Orphan file the kernel refuses |
| `ext4-4k-orphan-file-empty` | (defaults); orphan inode truncated by field edit | clean (edited) | 8 | 1 | Orphan file with no slots |
| `ext4-4k-orphan-file-small` | -E orphan_file_size=4096 | clean | 8 | 1 | Smallest orphan file |
| `ext4-4k-orphan-file-unwritten` | (defaults); extent flags edited | clean (edited) | 8 | 1 | Orphan blocks mapped unwritten |
| `ext4-4k-packed-meta` | -E packed_meta_blocks=1 -g 256 | clean | 8 | 1 | All bitmaps and inode tables at the start |
| `ext4-4k-quota-big` | -O quota; field edit of the quota inode | clean (edited) | 8 | 1 | The largest quota file e2fsprogs accepts |
| `ext4-4k-quota-disable-int` | -O quota; field edit | clean (edited) | 8 | 1 | Quota inode zeroed while its superblock field remains |
| `ext4-4k-quota-hide-int` | -O quota; field edit | clean (edited) | 8 | 1 | New hidden quota inode sharing the old visible file's blocks |
| `ext4-4k-quota-none` | -O quota; quota inode fields cleared | clean (edited) | 8 | 1 | Quota feature on with every quota inode field 0 |
| `ext4-4k-quota-usr` | -O quota -E quotatype=usrquota | clean | 8 | 1 | Quota feature with only the user quota inode |
| `ext4-4k-read-only` | (defaults), then tune2fs -O read-only | clean | 8 | 1 | ro_compat read-only |
| `ext4-4k-recovery-bad-commit` | (defaults); VM killed; commit block edited | needs recovery (edited) | 8 | 1 | Recovery stops at a bad commit |
| `ext4-4k-recovery-bad-first` | (defaults); first log block edited | needs recovery (edited) | 8 | 1 | Dirty journal whose first block is invalid |
| `ext4-4k-recovery-stale-blocks` | (defaults); field edit after the live log | needs recovery (edited) | 8 | 1 | Blocks of an older pass with a wrong sequence |
| `ext4-4k-recovery-stale-tx` | (defaults); field edit after the live log | needs recovery (edited) | 8 | 1 | Older transaction with a bad commit after the live log |
| `ext4-4k-recovery-torn-commit` | (defaults); VM killed; commit block tail zeroed | needs recovery (edited) | 8 | 1 | Commit checksum valid only for the header |
| `ext4-4k-recovery-uuid-mismatch` | (defaults); VM killed; journal UUID edited | needs recovery (edited) | 8 | 1 | First-tag UUID differing from the journal superblock |
| `ext4-4k-resize` | (defaults); resize2fs to a larger size | clean | 16 | 1 | s_overhead_clusters zero after resize2fs |
| `ext4-4k-resize-int-itable` | (defaults); resize2fs stopped midway | interrupted | 16 | 1 | Descriptors naming old and new inode tables |
| `ext4-4k-resize-max` | -E resize=<max> | clean | 16 | 1 | s_reserved_gdt_blocks at blocksize/4 |
| `ext4-4k-resize-none` | -E resize=<current size> | clean | 8 | 1 | Inode 7 mapping no reserved block |
| `ext4-4k-resize-online` | (defaults) -g 256; resize2fs on the mounted volume | clean | 16 | 1 | Backups copied by the kernel's online resize |
| `ext4-4k-rev0-features` | -r 0; feature word set by field edit | clean (edited) | 4 | 1 | Revision 0 with a non-zero feature word |
| `ext4-4k-sb-time-2038` | (defaults) with the format time past 2038 | clean | 8 | 1 | Superblock time _hi bytes |
| `ext4-4k-sparse-super2-unsorted` | -O sparse_super2 -g 256; s_backup_bgs edited | clean (edited) | 8 | 1 | s_backup_bgs out of order |
| `ext4-4k-stable-inodes` | -O stable_inodes | clean | 8 | 1 | The stable_inodes compat feature alone |
| `ext4-4k-state-error-count-stale` | (defaults); field edit | clean (edited) | 8 | 1 | s_error_count left by an old e2fsck |
| `ext4-4k-state-errors-fsck` | (defaults); errors recorded, then e2fsck | clean | 8 | 1 | Error times and counters cleared, errcode kept |
| `ext4-4k-state-errors-fuse2fs` | (defaults); fuse2fs hits an error | errors | 8 | 1 | fuse2fs's form of the error record |
| `ext4-4k-state-errors-no-record` | (defaults); s_state edited | errors | 8 | 1 | ERROR_FS with error count 0 |
| `ext4-4k-state-freeze` | (defaults); fsfreeze, then VM killed | orphans, journal clean | 8 | 1 | Clean journal while orphans remain |
| `ext4-4k-state-full` | (defaults); filled to 0 free blocks | clean | 8 | 1 | Every cluster in use |
| `ext4-4k-state-journal-abort` | (defaults); journal aborted in the VM (error injection) | errors | 8 | 1 | s_errno in the journal superblock with the error in s_state |
| `ext4-4k-state-journal-abort-early` | (defaults); journal superblock s_errno by field edit | errors (edited) | 8 | 1 | s_errno set while the main superblock lacks ERROR_FS |
| `ext4-4k-state-needs-recovery-empty` | (defaults); debugfs feature needs_recovery | needs recovery (edited) | 8 | 1 | needs_recovery set while s_start is 0 |
| `ext4-4k-state-orphan-file-full` | -E orphan_file_size=4096; VM killed with more orphans than slots | orphans | 8 | 1 | Orphan list used beside a full orphan file |
| `ext4-4k-state-orphan-present-empty` | (defaults); field edit | orphans (edited) | 8 | 1 | orphan_present with every slot zero |
| `ext4-4k-state-recovery-one` | (defaults); VM killed after one commit | needs recovery | 8 | 1 | A single transaction to replay |
| `ext4-4k-uuid-change` | (defaults), then tune2fs -U | clean | 8 | 1 | Checksum seed differing from the current UUID |
| `ext4-4k-verity-cleared` | -O verity, then the feature cleared | clean (edited) | 8 | 1 | Verity file on a volume without the verity feature |
| `ext4-4k-verity-edit` | -O verity; field edit | clean (edited) | 8 | 1 | VERITY_FL on a directory |
| `ext4-4k-verity-int` | -O verity; VM killed during FS_IOC_ENABLE_VERITY | orphans | 8 | 1 | Half-built Merkle tree on the orphan list |
| `ext4-4k-want-extra-isize-120` | (defaults); debugfs ssv want_extra_isize 120 before populating | clean | 8 | 1 | Inodes with 8 bytes left for xattrs |

## Combination fixtures

Exactly the combination the cases need.

| Slug | Format (against the defaults) | Volume state | Image (MiB) | Cases | Purpose |
|---|---|---|---|---|---|
| `ext4-4k-e2fsprogs-1.43` | mke2fs 1.43 -O quota,project,inline_data | clean | 8 | 7 | libext2fs 1.43 forms: sorted xattrs, symlinks, ACL format, project quota usage |
| `ext4-4k-kernel-2.6.28` | (defaults of that era); built in a v2.6.28 VM | clean | 8 | 7 | Past kernel forms: resize bitmaps, unwritten zeroing, epoch bits, TOPDIR, journal at mount |
| `ext4-4k-casefold-encrypt` | -O casefold,encrypt | clean | 16 | 6 | Encrypted casefolded names and htrees (has an -unlocked twin) |
| `ext4-4k-e2fsprogs-1.42` | mke2fs and tune2fs 1.42.4 -O quota | clean | 8 | 6 | Visible quota inode names, usage over every inode, extra_isize 28, 32-bit times, root owner |
| `ext4-4k-quota-project` | -O quota,project | clean | 8 | 5 | Project quota inode and usage |
| `ext4-4k-kernel-3.10` | (defaults); built in a v3.10 VM; VM killed | needs recovery | 8 | 4 | Journal checksum v2 tags of 14 bytes, epoch bits for old dates |
| `ext4-4k-kernel-5.10-fast-commit` | -O fast_commit,inline_data,encrypt; built in a v5.10 VM; VM killed | needs recovery | 16 | 4 | Pre-6.2 TAIL and PAD tags, pre-5.16 inline INODE tags, encrypted dentry tags |
| `ext4-4k-e2fsprogs-1.41` | mke2fs 1.41 -O extent,uninit_bg,^flex_bg | clean | 8 | 3 | Past mke2fs layout, block-mapped journal on extent volumes, zero crtime |
| `ext4-4k-kernel-4.19` | -O project,encrypt; built in a v4.19 VM | clean | 8 | 3 | PROJINHERIT on files, EOFBLOCKS, Speck policies |
| `ext4-4k-kernel-6.1-casefold` | -O casefold; built in a v6.1 VM, finished in v7.3 | clean | 8 | 3 | Signed xattr hashes, mixed hashes, older casefold mapping |
| `ext4-1k-i128-minipg` | -b 1024 -I 128 -g 1024 -N <8 per group> | clean | 2 | 2 | Smallest inode bitmap and table |
| `ext4-4k-bigalloc-noflex` | -O bigalloc,^flex_bg -g 256 | clean | 8 | 2 | Group metadata sharing clusters |
| `ext4-4k-e2fsprogs-1.41-64k` | mke2fs 1.41 -b 65536; e2fsck -D 1.41 | clean | 8 | 2 | rec_len 0 for a whole 64 KiB block |
| `ext4-4k-ea-inode-i128` | -O ea_inode -I 128 | clean | 8 | 2 | EA inodes referenced from xattr blocks; hash in i_atime |
| `ext4-4k-kernel-2.6.35-mmp` | -O mmp; built in a v2.6.35 VM | clean | 8 | 2 | Original MMP forms |
| `ext4-4k-meta-bg-resize` | (defaults) -g 256, resize2fs past the reserved GDT | clean | 16 | 2 | s_first_meta_bg above zero |
| `ext4-4k-no-csum-jcsum-v1` | -O ^metadata_csum,^metadata_csum_seed; mount -o journal_checksum; VM killed; commit edited | needs recovery | 8 | 2 | Journal checksum v1 commits |
| `ext4-1k-bigalloc` | -b 1024 -O bigalloc | clean | 4 | 1 | First data block 0 at 1 KiB |
| `ext4-1k-bigalloc-meta-bg` | -b 1024 -O bigalloc,meta_bg,^resize_inode | clean | 4 | 1 | Descriptor 0 shifted by one block |
| `ext4-1k-convert-migrate` | -b 1024 -O ^extent; tune2fs -O extent; chattr +e | clean | 48 | 1 | A migrated run longer than 32768 blocks in one extent |
| `ext4-1k-desc1024` | -b 1024 -E desc_size=1024 | clean | 4 | 1 | One descriptor per block |
| `ext4-1k-fast-commit-replay` | -b 1024 -O fast_commit; VM killed | needs recovery | 40 | 1 | ADD_RANGE of 32768 blocks |
| `ext4-1k-journal-dev` | -b 1024 -J device=; journal device -b 1024 | clean | 4+2 (two images) | 1 | Journal superblock in block 2 |
| `ext4-1k-largedir` | -b 1024 -O large_dir | clean | 40 | 1 | Three-level htree |
| `ext4-1k-mmp` | -b 1024 -O mmp | clean | 2 | 1 | MMP struct filling the block |
| `ext4-1k-no-large-file` | -b 1024 -O ^large_file | clean | 2 | 1 | Resize inode below 2 GiB without large_file |
| `ext4-1k-resize-max` | -b 1024 -E resize=<max> | clean | 8 | 1 | Resize inode whose dind index wraps |
| `ext4-64k-encrypt` | -b 65536 -O encrypt | clean | 8 | 1 | Encryption with blocks above PAGE_SIZE |
| `ext4-64k-inline-big-inode` | -b 65536 -I 16384 -O inline_data | clean | 8 | 1 | Inline read length above 4096 (tally key to be checked) |
| `ext4-64k-no-csum` | -b 65536 -O ^metadata_csum,^metadata_csum_seed | clean | 8 | 1 | rec_len 65535 spanning a block |
| `ext4-4k-bigalloc-mmp` | -O bigalloc,mmp | clean | 8 | 1 | MMP block in a whole cluster |
| `ext4-4k-bigalloc-no64` | -O bigalloc,^64bit | clean | 8 | 1 | 32-byte descriptors with clusters |
| `ext4-4k-bigalloc-quota` | -O bigalloc,quota | clean | 8 | 1 | Quota files in cluster-allocated space |
| `ext4-4k-blockmap-journal-tind` | -O ^extent -J size=4200 | clean | 20 (e2image) | 1 | Block-mapped journal reaching the triple indirect block |
| `ext4-4k-casefold-encrypt-edit` | -O casefold,encrypt; dirent hash edited | clean (edited) | 8 | 1 | Stored hash disagreeing without no-compat-fallback |
| `ext4-4k-e2fsprogs-1.41-resize-int` | resize2fs 1.41 stopped | interrupted | 16 | 1 | Interrupted resize without ERROR_FS |
| `ext4-4k-e2fsprogs-1.42-journal-2g` | mke2fs 1.42.12 -O ^large_file -J size=2048 | clean | 20 (e2image) | 1 | Journal inode over 2 GiB without large_file |
| `ext4-4k-e2fsprogs-1.42-journal-removed` | tune2fs 1.42.12 -O ^has_journal | clean | 8 | 1 | s_jnl_blocks kept after removal |
| `ext4-4k-e2fsprogs-1.42-meta-bg` | mke2fs 1.42.8 -O meta_bg -E resize= | clean | 8 | 1 | meta_bg and resize_inode together |
| `ext4-4k-e2fsprogs-1.45` | mke2fs and debugfs 1.45.6 | clean | 8 | 1 | ext2fs_link clearing INDEX_FL on a deep htree |
| `ext4-4k-e2fsprogs-1.47.3` | mke2fs 1.47.3 | clean | 8 | 1 | Past default orphan file size |
| `ext4-4k-ea-inode-blockmap` | -O ea_inode,^extent | clean | 8 | 1 | Block-mapped EA inode |
| `ext4-4k-ea-inode-no-csum` | -O ea_inode,^metadata_csum,^metadata_csum_seed | clean | 8 | 1 | EA hash seeded from the UUID seed |
| `ext4-4k-ea-inode-orphan-list` | -O ea_inode,^orphan_file; VM killed | orphans | 8 | 2 | EA inode and an xattr block on the orphan list |
| `ext4-4k-ea-inode-quota` | -O ea_inode,quota | clean | 8 | 1 | Quota charged for EA-inode values |
| `ext4-4k-encrypt-i128` | -O encrypt -I 128 | clean | 8 | 1 | Encryption context in an xattr block |
| `ext4-4k-encrypt-stable-inodes` | -O encrypt,stable_inodes | clean | 8 | 1 | IV_INO_LBLK policies |
| `ext4-4k-fast-commit-casefold-replay` | -O fast_commit,casefold; VM killed | needs recovery | 16 | 1 | Dentry tags in a casefolded directory |
| `ext4-4k-fast-commit-encrypt-edit` | -O fast_commit,encrypt; VM killed; tag edited | needs recovery (edited) | 16 | 1 | UNLINK tag under an encrypted parent |
| `ext4-4k-fast-commit-i128-replay` | -O fast_commit -I 128; VM killed | needs recovery | 16 | 1 | 128-byte INODE tags |
| `ext4-4k-fast-commit-inline-replay` | -O fast_commit,inline_data; VM killed | needs recovery | 16 | 1 | INODE tag of an inline inode |
| `ext4-4k-fast-commit-no-csum-replay` | -O fast_commit,^metadata_csum,^metadata_csum_seed; VM killed | needs recovery | 16 | 1 | INODE tags without checksums |
| `ext4-4k-huge-fast-commit` | -O fast_commit on a 17 TiB sparse volume; VM killed | needs recovery | 30 (e2image) | 1 | ADD_RANGE above block 2^32 |
| `ext4-4k-huge-no64` | -O ^64bit on a 16 TiB sparse volume | clean | 20 (e2image) | 1 | Largest 32-bit block count |
| `ext4-4k-hurd-64bit` | -o hurd, then tune2fs -O 64bit | clean | 8 | 1 | Features HURD_COMPAT cannot support |
| `ext4-4k-hurd-huge` | -o hurd -O huge_file on a sparse 3 TiB volume | clean | 20 (e2image) | 1 | i_blocks_high in osd2 |
| `ext4-4k-hurd-i256` | -o hurd -I 256 | clean | 8 | 1 | Hurd inodes with extra space |
| `ext4-4k-hurd-i256-project` | -o hurd -I 256 -O project | clean | 8 | 1 | i_projid on a Hurd volume |
| `ext4-4k-inline-casefold` | -O inline_data,casefold | clean | 8 | 1 | Inline casefolded directory |
| `ext4-4k-inline-encrypt` | -O inline_data,encrypt; flags edited | clean (edited) | 8 | 1 | ENCRYPT_FL and INLINE_DATA_FL together |
| `ext4-4k-inline-i128` | -O inline_data -I 128 (field edit if mkfs refuses) | clean (edited) | 8 | 1 | inline_data with no room for system.data |
| `ext4-4k-inline-nojournal-edit` | -O inline_data,^has_journal; field edits | not clean (edited) | 4 | 1 | Inline-to-extent conversion cut without a journal |
| `ext4-4k-journal-data-recovery` | mount -o data=journal; VM killed | needs recovery | 8 | 1 | Escaped data blocks in an unreplayed transaction |
| `ext4-4k-journal-dev-fast-commit` | -O fast_commit -J device= | clean | 8+4 (two images) | 1 | Fast-commit area on an external journal |
| `ext4-4k-kernel-3.10-hurd` | -o hurd; built in a v3.10 VM | clean | 8 | 1 | i_version in the translator field |
| `ext4-4k-kernel-3.10-no64` | -O ^64bit; built in a v3.10 VM; VM killed | needs recovery | 8 | 1 | Checksum v2 tags of 10 bytes |
| `ext4-4k-kernel-4.19-i128` | -I 128; built in a v4.19 VM | clean | 8 | 1 | Unclamped 32-bit times |
| `ext4-4k-largedir-huge` | -O large_dir on a sparse volume | clean | 40 (e2image) | 1 | Directory past 2 GiB |
| `ext4-4k-many-inodes-no-dir-nlink` | -N 70000, then tune2fs -O ^dir_nlink | clean | 40 | 1 | Overflowed link count without dir_nlink |
| `ext4-4k-meta-bg-no64` | -O meta_bg,^resize_inode,^64bit -g 256 | clean | 16 | 1 | Partial last metablock group |
| `ext4-4k-meta-bg-uninit-bg` | -O meta_bg,^resize_inode,uninit_bg,^metadata_csum,^metadata_csum_seed -g 256 | clean | 8 | 1 | BLOCK_UNINIT overhead on meta_bg |
| `ext4-4k-mmp-300-crash` | -O mmp -E mmp_update_interval=300; VM killed | mounted (MMP running) | 8 | 1 | Check interval 600 written at mount |
| `ext4-4k-no-64bit-recovery` | -O ^64bit; VM killed | needs recovery | 8 | 1 | Revoke records of 4 bytes |
| `ext4-4k-no-csum-edit-htree` | -O ^metadata_csum,^metadata_csum_seed; field edit | clean (edited) | 8 | 1 | dx_root info_length above 8 |
| `ext4-4k-no-csum-mmp` | -O ^metadata_csum,^metadata_csum_seed,mmp | clean | 8 | 1 | MMP block without a checksum |
| `ext4-4k-no-csum-recovery` | -O ^metadata_csum,^metadata_csum_seed; VM killed | needs recovery | 8 | 1 | Commit blocks without checksums |
| `ext4-4k-no-flex-bg-stride` | -O ^flex_bg -E stride=4 -g 256 | clean | 8 | 1 | Bitmaps offset by the stride |
| `ext4-4k-nojournal-quota-crash` | -O ^has_journal,quota; VM killed | not clean | 4 | 1 | Stale quota usage after a journal-less crash |
| `ext4-4k-project-i128` | -O project -I 128 (field edit if mkfs refuses) | clean (edited) | 8 | 1 | Project feature with no room for i_projid |
| `ext4-4k-quota-blockmap` | -O quota,^extent | clean | 8 | 1 | Block-mapped quota inodes |
| `ext4-4k-quota-project-noprj` | -O quota,project -E quotatype=usrquota:grpquota | clean | 8 | 1 | s_prj_quota_inum 0 |
| `ext4-4k-state-errors-orphan-list` | -O ^orphan_file; VM killed with orphans; ERROR_FS set | errors, orphans | 8 | 2 | Orphan list of one inode kept because of ERROR_FS |
| `ext4-4k-state-errors-orphans` | (defaults); VM killed with orphans; ERROR_FS set | errors, orphans | 8 | 1 | Orphan file entries kept because of ERROR_FS |
| `ext4-4k-uninit-bg-no64` | -O uninit_bg,^metadata_csum,^metadata_csum_seed,^64bit | clean | 8 | 1 | crc16 over 32-byte descriptors |
| `ext4-4k-uninit-bg-noflex` | -O uninit_bg,^metadata_csum,^metadata_csum_seed,^flex_bg -g 256; online resize | clean | 16 | 1 | Groups added by the kernel |
| `ext4-4k-verity-64k-page` | -b 65536 -O verity, built on a 64 KiB-page kernel | clean | 8 | 1 | Merkle blocks above 4096 bytes |
| `ext4-4k-verity-encrypt` | -O verity,encrypt | clean | 8 | 1 | Encrypted Merkle tree and descriptor |

## Unbuildable

- **EXT4-VERITY-021**: unbuildable within the 64 MiB cap: a Merkle tree of 2^23 blocks is 8 to 32 GiB of file data (not metadata, so e2image cannot drop it). Needs the user's decision on the cap.
- **EXT4-VERITY-022**: unbuildable within the 64 MiB cap: over 2^23 Merkle blocks of 4096 bytes is over 32 GiB of file data.
- **EXT4-VERITY-024**: unbuildable within the 64 MiB cap: a 7-level tree over a 16 GiB file is about 1 GiB of Merkle blocks (file data).

What was checked on our side: the writer produces each form, and the reference reader accepts it. The limit is the size of
the Merkle tree, which is file data, not metadata. `e2image` cannot drop it, and no image under the 64 MiB cap can hold it.
Raising the cap for these three cases, or storing images compressed, would make them buildable. That is the user's decision.

## Environment and writer prerequisites (our end, before building)

- **Older kernels** for 9 fixtures: v2.6.28, v2.6.35, v3.10, v4.19, v5.10 and v6.1 in the build VM
  (corpus-base-setup builds other kernel versions). The oldest need an older compiler.
- **Older e2fsprogs** for 10 fixtures: 1.41, 1.42.4, 1.42.8, 1.42.12, 1.43, 1.45.6 and 1.47.3, built beside 1.47.4.
- **Kernel config**: Adiantum (EXT4-CRYPT-018/019) is missing from the build kernel.
- **A 64 KiB-page VM** for `ext4-64k-verity-64k-page` (arm64 or ppc64 under QEMU emulation).
- **Tools in the VM step allow-list**: quota-tools (`setquota`, `quotacheck`) for `ext4-4k-quota` and `ext4-4k-quota-visible`,
  `fsfreeze`, `resize2fs` on a mounted volume, and gdb break points for the 11 `interrupt` cases.
- **e2image fixtures** (10): `ext4-4k-huge`, `ext4-4k-bigalloc-c256m`, `ext4-4k-journal-max`, `ext4-4k-journal-2g`, `ext4-4k-blockmap-journal-tind`, `ext4-4k-e2fsprogs-1.42-journal-2g`, `ext4-4k-huge-fast-commit`, `ext4-4k-huge-no64`, `ext4-4k-hurd-huge`, `ext4-4k-largedir-huge`. Whether `e2image` keeps zeroed journal blocks and lazily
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
parents are already in this plan. Journal (35) and fast-commit (8) breaks start from `ext4-4k-state-recovery` and
`ext4-4k-fast-commit-replay`. Crypt, verity, inline, quota and MMP breaks start from their topic fixtures. Layout, alloc,
superblock and csum breaks start from `ext4-4k-groups` or the base. That gives about 314 more single-edit fixtures of 8 MiB
each, about 1 minute each, built from a few dozen parents. Where an invariant names an e2fsck problem code, its fixture's
checker word is the proof. Placing them is mostly mechanical: map each invariant's structure to a parent, write the edit,
and group none.

## Points to check

- No option set was test-formatted (WSL was unreachable). These may be refused by mke2fs 1.47.4 and need a field edit
  instead: `-E desc_size`, `-O metadata_csum_seed` without `metadata_csum`, `-O inline_data -I 128`, `-O project -I 128`,
  `-E orphan_file_size=4096`.
- Tally keys that look wrong: EXT4-SB-038 (names revision 0; the form holds on any volume) and EXT4-INLINE-020 (claimed by
  the old `ext4-4k-inline-1k-inode`, but an inline read length over 4096 needs a larger inode).
- Uncertain writers, noted per case in the TSV: EXT4-JOURNAL-037, JOURNAL-067, EXTENTS-025, BG-010, INLINE-016, ACL-008,
  INODE-003.
- The old `fixture-set.md` described the previous set. It now points here.

## Corrections (wave 1, 2026-12-13)

Made while building wave 1 (the base and the 25 largest topic fixtures). Each moved case's `note` in the TSV says why.

- `EXT4-ALLOC-028`: `ext4-4k-default` -> `ext4-4k-groups`.
- `EXT4-DIR-021`: `ext4-4k-default` -> `ext4-4k-edit-dir`.
- `EXT4-EXTENTS-022`: `ext4-4k-default` -> `ext4-4k-edit-extents`.
- `EXT4-EXTENTS-040`: `ext4-4k-default` -> `ext4-4k-edit-extents`.
- `EXT4-HTREE-018`: `ext4-4k-default` -> `ext4-4k-edit-htree`.
- `EXT4-INODE-003`: `ext4-4k-default` -> `ext4-4k-e2fsprogs-1.42`.
- `EXT4-INODE-004`: `ext4-4k-default` -> `ext4-4k-edit-inode`.
- `EXT4-INODE-016`: `ext4-4k-default` -> `ext4-4k-edit-inode`.
- `EXT4-INODE-041`: `ext4-4k-default` -> `ext4-4k-edit-inode`.
- `EXT4-LINK-002`: `ext4-4k-default` -> `ext4-4k-edit-inode`.
- `EXT4-LINK-008`: `ext4-4k-default` -> `ext4-4k-edit-inode`.
- `EXT4-OWNER-004`: `ext4-4k-default` -> `ext4-4k-edit-inode`.
- `EXT4-JOURNAL-090`: `ext4-4k-default` -> `ext4-4k-sb-blank`.
- `EXT4-GEOM-009`: `ext4-4k-default` -> `ext4-4k-volume-short`.
- `EXT4-HTREE-019`: `ext4-4k-default` -> `ext4-4k-htree-rehash`.
- `EXT4-HTREE-020`: `ext4-4k-default` -> `ext4-4k-htree-rehash`.
- `EXT4-SPECIAL-006`: `ext4-4k-default` -> `ext4-4k-swap-boot`.
- `EXT4-HTREE-008`: `ext4-4k-default` -> `ext4-1k-blocks`.
- `EXT4-HTREE-016`: `ext4-4k-default` -> `ext4-1k-blocks`.
- `EXT4-MMP-022`: `ext4-4k-mmp` -> `ext4-4k-mmp-edit`.

New fixtures (their table rows are listed here, not in the tables above):

| Slug | Format (against the defaults) | Volume state | Image (MiB) | Cases | Purpose |
|---|---|---|---|---|---|
| `ext4-4k-volume-short` | (defaults) with a blocks-count argument of 4096 on a 32 MiB image file | clean | 32 | 1 | Volume shorter than its device |
| `ext4-4k-htree-rehash` | (defaults); directories filled by debugfs ln, then e2fsck -fyD | clean | 16 | 2 | dx root and dx node with count equal to limit |
| `ext4-4k-swap-boot` | (defaults); EXT4_IOC_SWAP_BOOT | clean | 8 | 1 | Boot loader inode 5 filled by the swap-boot ioctl |

| `ext4-4k-max-file` | (defaults); a file whose last block is at the 16 TiB limit | clean | 8 | 2 | Largest file size and extent offset (needs the view to hash sparse files without reading holes) |

`ext4-4k-groups` adds `-E lazy_itable_init=0` for EXT4-ALLOC-028. Rules changed alongside (case-rules.tsv): EXT4-SB-038, EXT4-SB-063, EXT4-TIME-013.

`ext4-4k-journal-debugfs` formats with `-O ^64bit`: EXT4-JOURNAL-026, 058 and 063 require it (8-byte journal tags; on 64bit debugfs journal_open sets the journal 64BIT feature, debugfs/do_journal.c:843-863).

EXT4-EXTENTS-024 and EXT4-FILESIZE-003 moved from `ext4-4k-default` to `ext4-4k-max-file`: the view's content hash reads a 16 TiB sparse file in full, which did not finish in an hour.

## Older writers as built (2026-12-13)

The older-writer fixtures were built with pinned older environments (corpus-base-setup step 7; each design names its
`writers`): e2fsprogs 1.41.0, 1.42.4, 1.43.3, 1.47.3 and Linux 3.1, 3.6, 3.16, 4.19, 5.10, 6.12. Slugs carry no dots
(`ext4-4k-kernel-3-6`, not `...-3.6`): new-fixture refuses them. Corrections to the tables above, each case's reason in
`fixture-plan.tsv`:

- **One v3.6 kernel** replaces v3.10, v3.10-hurd and v2.6.35-mmp: its windows cover TIME-016, EXTENTS-029, EXTENTS-030 (right
  neighbour), INODE-047, HURD-002 and MMP-006 (v2.6.35 has no MMP; it came in v3.0). The checksum-v2 journal cases need **v3.16**:
  v3.6 writes a journal superblock checksum it refuses at its own next mount. **v3.1** holds MMP-008 and the left-neighbour form
  of EXTENTS-030.
- **v4.19**: CRYPT-031, INODE-023, and TIME-017 in the i128 fixture. **v5.10** holds the fast-commit cases (FC-013, FC-017,
  FC-026) and takes XATTR-016 and INLINE-016 (a driver route) from the v6.1 and 1.43 fixtures. **v6.12**: CASEFOLD-013.
- **e2fsprogs**: ORPHAN-031 needs 1 KiB blocks (`ext4-1k-e2fsprogs-1-47-3`); BG-010 belongs to 1.42 (the form ends at 1.42.11);
  BG-019 and the 1.41 cases share `ext4-1k-e2fsprogs-1-41`; the 1.43 forms are written by that release's debugfs and tune2fs.
- **Not built**: the v2.6.28 cases (ALLOC-021, ALLOC-022, INODE-022, JOURNAL-052, TIME-018, EXTENTS-025): the kernel builds and
  mounts its 9p root, but the VM's userspace (WSL's glibc 2.39) dies as init on it. BG-018 (the 1.42.4 meta_bg + resize_inode
  format overwrites the root directory block), OWNER-006 (a non-root format run), QUOTA-009 (quotacheck-made aquota files),
  FC-065 (no fast commit for a file created in an encrypted directory on v5.10) and XATTR-033 (two writer kernels). Not
  attempted: HTREE-024 (fuse2fs 1.45.6 is built without fuse2fs), JOURNAL-049, DIR-020 and STATE-013 (large volumes, an
  interrupted resize).

## Corrections (wave 3, 2026-12-13)

Each case's new home and reason is in `fixture-plan.tsv`; the tables above keep the planned slugs.

- **Renamed slugs** (new-fixture refuses dots and capitals): `ext4-4k-mkfs-S` is `ext4-4k-mkfs-rewrite-sb`,
  `ext4-4k-e2fsprogs-1.45` is `ext4-4k-e2fsprogs-1-45`, `ext4-4k-e2fsprogs-1.41-resize-int` is `ext4-4k-e2fsprogs-1-41-resize-int`,
  and `ext4-4k-kernel-6.1-casefold` is `ext4-4k-kernel-5-10-casefold` (no v6.1 build kernel; v5.10 then v7.3 by a per-step kernel).
- **Gap fixtures** for cases their planned fixture did not hold: `ext4-4k-fast-commit-replay-2` (FC-055, FC-063),
  `ext4-4k-ea-inode-orphan-list-2` (XATTR-037), `ext4-4k-state-orphan-list-2` (SB-067), `ext4-4k-convert-dirindex-off`
  (CONVERT-002), `ext4-64k-htree` (DIR-019), `ext4-4k-e2fsprogs-1-42-owner` (OWNER-006), `ext4-4k-e2fsprogs-1-42-quota`
  (QUOTA-009), `ext4-4k-kernel-5-10-fast-commit-2` (FC-065, with encrypt).
- **Smaller routes for large cases**: INODE-010 by a field edit on an 8 MiB image (`ext4-4k-edit-iblocks-high`), JOURNAL-092 on
  1 KiB blocks (`ext4-1k-blockmap-journal-tind`, 160 MiB), VERITY-024 in `ext4-4k-verity-deep-tree` (2 GiB sparse, ~1.1 GiB data).
- **Size rule** (the user, wave 3): images up to 4 GiB apparent size, sparse, about 1 GiB real data. Not built, with the size
  needed: `ext4-4k-huge` (17-40 TiB), `ext4-4k-huge-no64` (16 TiB), `ext4-4k-edit-blockmap` (9 and 16 TiB),
  `ext4-4k-huge-fast-commit` (over 4 TiB), `ext4-4k-journal-max` (10-80 GiB), `ext4-4k-journal-dev-huge` (9.8 GiB),
  `ext4-4k-journal-2g` and `ext4-4k-e2fsprogs-1-42-journal-2g` (4.1-5 GiB), `ext4-4k-largedir-huge` (over 2 GiB real data),
  VERITY-021 and VERITY-022 (8 and 32 GiB of real data).
- **Not built for other reasons**: the v2.6.28 cases (executable pages read from the VM's 9p root are corrupt under that
  kernel; CPU models ruled out; a block-device root is the next route), DIR-020 (e2fsck -D of 1.41.0 loops on the htree
  volume), VERITY-010 (needs a 64 KiB-page guest), CONVERT-008 (chattr +e on a long block-map run leaves a file e2fsck flags;
  a field-edit image was not kept, since the case is a writer's form).
- `ext4-4k-many-inodes-no-dir-nlink` adds inline_data (65,000 subdirectories in blocks need about 260 MB); `ext4-64k-inline-big-inode`
  and the two `convert-isize` fixtures have no journal; `ext4-4k-resize-int-itable` uses 1 KiB blocks; `ext4-4k-bigalloc-c256m`
  has no journal (mke2fs fails to make one at that cluster size).
- **Disks whose case did not show** (a reader with the case's mistake gave the same listing), built again or replaced:
  `ext4-4k-meta-bg` (BG-005: objects behind the second descriptor block), `ext4-4k-sparse-super-groups` (BG-001, before in
  `ext4-4k-groups`, which has meta_bg), `ext4-4k-fast-commit-lazy-reuse` (FC-054: old commits in the area),
  `ext4-4k-fast-commit-csum-v2` (FC-062: a commit to replay), `ext4-4k-extent-max-unwritten` (EXTENTS-018, -019),
  `ext4-1k-casefold-crypt-rehash` (HTREE-015), `ext4-4k-bigalloc-journal-part-cluster` (JOURNAL-088),
  `ext4-4k-verity-desc-max` (VERITY-020), `ext4-4k-inv-dir-019` with `-unlocked`, `ext4-4k-inv-xattr-015`. VERITY-014 to -016
  moved to `ext4-4k-verity-signed`, ORPHAN-003 and -004 to `ext4-4k-orphan-live-truncate`.
- **Disks whose case did not show, second pass (2026-12-26, SI-127)**, looked at on their bytes; the proof of each case is in the
  `note` column of `fixture-plan.tsv`. New disks: `ext4-1k-blockmap-max` (BLOCKMAP-007, FILESIZE-001), `ext4-4k-no-huge-file-max`
  (FILESIZE-004), `ext4-1k-bigalloc-orphan-cluster` (ORPHAN-028), `ext4-4k-hurd-no-filetype` (SB-005), `ext4-4k-jcsum-v1-crash`
  (JOURNAL-014), `ext4-1k-tree-shapes` (DIR-009, DIR-024, EXTENTS-006, HTREE-001, HTREE-003, INODE-036, SPARSE-012, SPARSE-013),
  `ext4-4k-orphan-xattr-block` (ORPHAN-026), `ext4-4k-quota-visible-root` (QUOTA-010), `ext4-1k-resize-uninit` (BG-014),
  `ext4-1k-convert-csum` (CONVERT-013), `ext4-1k-e2fsprogs-1-45` (HTREE-024), `ext4-4k-fast-commit-tune2fs-used` (FC-004, FC-016,
  FC-023, FC-036), `ext4-1k-inv-htree-017` (INV-HTREE-017). `ext4-1k-inv-htree-017`, `ext4-1k-convert-csum` and
  `ext4-1k-e2fsprogs-1-45` replace the 4 KiB disks of the same names, whose folders held thousands of names;
  `ext4-4k-ea-inode-orphan-list` is gone, its case ORPHAN-026 is on `ext4-4k-orphan-xattr-block`. Built again with the fault of
  their record, under the same name: `ext4-4k-inv-csum-001`, `-inv-csum-002`, `-inv-state-007`, `-inv-state-009`,
  `-inv-state-014`, `-inv-superblock-011`, `-inv-xattr-006`. Homes corrected without a build: FC-046, JOURNAL-033, JOURNAL-042,
  ORPHAN-018, ORPHAN-029, QUOTA-026.
- **Refused disks made small (2026-12-26, SI-127)**, under the same name and with the same single edit, so that the whole listing
  can stand as the lenient answer: `ext4-4k-inv-layout-001`, `-005`, `-006`, `-007`, `-009`, `-010`, `-012`, `-013`,
  `ext4-4k-inv-superblock-003`, `-005`, `-006` and `ext4-4k-inv-inodes-002`. Each was a copy of a volume of 11,620 objects; now it
  is a volume of its own, 64 MiB and one group, with a folder, two files and a link. The sizes that the edits name (16384 blocks,
  4096 inodes, 7 reserved descriptor blocks, descriptors of 64 bytes) are as before. On `ext4-4k-inv-layout-005`
  and `ext4-4k-inv-superblock-005` the lost block or inode size is stored nowhere else, so their lenient answer is only the label,
  the UUID and a root that fails.

# Trace: the build lines of the other areas run on v7.3

Seen on runs of 2026-12-27: linux v7.3 (`vm-run.sh --kernel 7.3-btrfs`, 4 KiB pages), btrfs-progs v7.3 (normal build), sparse images. Each volume was made in one
boot and read in the next (`mount -o ro,subvolid=5`), its content compared with what was written, then `btrfs check --readonly --check-data-csum`. Trial runs for the
records, not fixtures. The corrections are in the records.

## Runs: volume, tree, checksum


Counts: 45 of 47 live records run (all complete routes and variants; fix-up trials listed in results.tsv); not-runnable 2 (BTRFS-VAL-SUPER-010, BTRFS-VAL-TREE-010: no build). No mkfs line refused.
Every run volume reads as written after a fresh `ro,subvolid=5` mount and checks clean, except: BTRFS-VAL-SUPER-003 (mount refused on 4 KiB pages, as recorded), BTRFS-DMG-SUPER-017, BTRFS-VAL-SUPER-007.
Field edits made: BTRFS-VAL-CSUM-005 (both), BTRFS-DMG-SUPER-001 (both), BTRFS-DMG-SUPER-017, BTRFS-VAL-SUPER-006 (both), BTRFS-VAL-SUPER-007, BTRFS-VAL-VERITY-002, BTRFS-VAL-TREE-003, BTRFS-VAL-TREE-009.
BTRFS-VAL-SUPER-008 (label `caf\xe9`) and BTRFS-VAL-SUPER-009 (32 MiB, `mkfs.btrfs -M`) have no build/expected yet; trialled: both mount, read and check clean.

### Facts worth keeping
- Linux zeroes label[255] before verifying the super block checksum, so a full 256-byte label is refused.
- btrfs check fails on a METADUMP-flagged volume that is not a dump; ERROR and METADUMP_V2 alone are clean.
- 7.3 has no v1 space cache writer: `space_cache=v1` mounts as nospace_cache.
- Reading files under default relatime after a `sync` rewrites every fs-tree leaf (BTRFS-VAL-TREE-007 needs noatime if it reads before unmount).


## Runs: inodes and file data

Make in one boot, read in a fresh `ro,subvolid=5` boot, content and attributes compared; dump-tree / leaf parse; `btrfs check --readonly --check-data-csum` on the host.

### Counts
67 records. 87 route/variant lines run (84 form ok, 3 differ); 5 records not runnable (BTRFS-VAL-COMPRESS-010, BTRFS-VAL-EXTENT-014, BTRFS-VAL-SUPER-003, BTRFS-VAL-EXTENT-013 have no build route; BTRFS-VAL-INODE-015 needs an old kernel with btrfs).
3 of the lines are extra trials of records with no route (BTRFS-VAL-SYMLINK-005, BTRFS-VAL-SYMLINK-006, BTRFS-VAL-XATTR-009): they work from plain driver calls.
`btrfs check` exit 0 on every volume, edited ones included. Reads ok on every mounted line; BTRFS-VAL-SUPER-003 is not mountable on x86 (message as recorded).

### Corrections
- BTRFS-VAL-COMPRESS-003, BTRFS-VAL-SUPER-003: "random bytes then zeros" never gives the wanted segment length; put the zeros first. mkfs.btrfs may leave non-zero padding.
- BTRFS-VAL-INODE-015: the older kernel is missing; its mkfs line likely needs `-O ^block-group-tree` (not run).

### Facts worth keeping
- BTRFS-VAL-EXTENT-013: open for write of the READONLY inode gives EACCES on a rw mount.
- btrfs-convert of an 8 GiB ext4 (BTRFS-VAL-EXTENT-013): check exits 0 but warns that chunk 1048576 is not aligned to BTRFS_STRIPE_LEN.
- Not checked: statx attributes (BTRFS-VAL-INODE-010); the arm64 64 KiB read (BTRFS-VAL-SUPER-003).

## Runs: subvolumes and accounting

linux v7.3 VM (`--kernel 7.3-btrfs`, run with `wsl -u root`, as /dev/kvm needs it), btrfs-progs v7.3, sparse 1 GiB images; write boot, then `ro,subvolid=5` boot with SHA-256 compare and `btrfs check --readonly --check-data-csum`.
### Counts
26 records, 39 lines: 37 run, none refused; 2 not-runnable (BTRFS-VAL-SUBVOL-011 route 1, BTRFS-VAL-SUBVOL-012: older kernel); BTRFS-VAL-SUBVOL-013 route 1 stopped at its base. Every run line gave the form; check clean on all.
### Corrections
BTRFS-VAL-SPACE-004 (RESCAN recipe, checker messages), BTRFS-VAL-SPACE-005 (checker no-change), BTRFS-VAL-SUBVOL-008 (no btime), BTRFS-VAL-SUBVOL-013 (random UUID; progs shows stale fields).
### Facts worth keeping
- Reading files on a relatime mount after a snapshot updates atimes and unshares the leaves (BTRFS-VAL-SPACE-001 lost all shared and keyed tree-block refs, BTRFS-VAL-SUBVOL-007 the shared leaves, BTRFS-VAL-SUBVOL-004 the set atime). Builders must not read after those steps, or mount noatime.
- dump-tree shows the status flag RESCAN as SCANNING. Node key pointers also match `*_REF` greps: count leaf items only.
- With no `default` entry, mounts list subvolume 5; `btrfs subvolume get-default` errors.
- A default mkfs with `-O ^free-space-tree` also drops block-group-tree (compat_ro 0).

## Runs: log


34 lines in results.tsv: 32 routes and variants of 26 records, BTRFS-VAL-LOG-020 (not run) and BTRFS-VAL-LOG-021 (no build yet). BTRFS-VAL-LOG-001 to BTRFS-VAL-LOG-001 share an image, and so do BTRFS-VAL-LOG-009 and BTRFS-VAL-LOG-009.

| | Lines |
|---|---|
| run, none refused (incl. BTRFS-VAL-LOG-021) | 33 |
| not runnable: BTRFS-VAL-LOG-020 (needs a v5.15 driver; no older kernel here has btrfs) | 1 |
| of the 32 lines, as recorded (incl. the 5 field edits, all copies, checksum recomputed) | 30 |

`btrfs check --readonly --check-data-csum` exits 0 on every crash image (and before and after each field edit and after replay).

Facts worth keeping:
- The VM needs `wsl -u root` (/dev/kvm is refused to the user), as pilot-mount.py's header says; images and vm-run stayed under mike's scratch folder.
- The log inode item's nbytes is leftover buffer content (0, 7384884, 42949672970 seen), never the file's.
- BTRFS-VAL-LOG-019: the log of m/big holds only INODE_EXTREF items (9), no INODE_REF (that leaf was unchanged); the extref hypothesis of the note holds.
- BTRFS-VAL-LOG-021 as its scenario says: a, b, c logged as inode items of generation 0 with INODE_REF, no DIR_INDEX; a/b/c/f reads after replay; check 0.

## Runs: records written last


linux v7.3 (`vm-run.sh --kernel 7.3-btrfs`, 4 KiB pages), btrfs-progs v7.3, sparse images. Written in one boot, read in the next
(`ro,subvolid=5`), then `btrfs check --readonly --check-data-csum`. Trial runs, not fixtures.

### Counts

12 records, 13 routes: 11 reach the form (BTRFS-VAL-SUPER-003 route 1 included), 1 needs another host (BTRFS-VAL-SUPER-003 route 2), 1 not runnable

### Facts worth keeping

- 64 KiB sectors: this kernel refuses the mount ("not yet supported for page size 4096"). BTRFS-VAL-SUPER-003 route 1 content was read with
  `btrfs restore` instead, so "reads back through the driver" stays unobserved; route 2 wrote nothing.
- BTRFS-VAL-LOG-021: log_root non-zero at the first try; a, b, c are INODE_ITEMs of generation 0 with INODE_REFs, no DIR_INDEX; the ro mount replays.
- BTRFS-VAL-SUPER-010: check prints "unaligned total_bytes" and "minor unaligned/mismatch device size" warnings and exits 0; statfs has 262143 blocks.
- BTRFS-VAL-COMPRESS-010: the encoded write of a 6068-byte zlib stream for 8192 bytes is accepted (disk_num_bytes 8192).

## Runs: after the closing review

3 routes (BTRFS-VAL-COMPRESS-011 by the driver and by mkfs.btrfs, BTRFS-VAL-EXTENT-013 by btrfs-convert): 3 reach the form, read as recorded, check exits 0.

- BTRFS-VAL-COMPRESS-011: ram_bytes 131072, disk_num_bytes 8192, segment lengths 44, 4116, 44, ... (32 segments).
- BTRFS-VAL-EXTENT-013: `ext2_saved/image` has flags 0x5 and mode 0400; opening it for write gives EACCES as root; lsattr shows no bit.

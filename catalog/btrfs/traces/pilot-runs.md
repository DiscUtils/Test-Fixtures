# Trace: the pilot's build lines run on v7.3

Seen on runs of 2026-12-27: linux v7.3 (`vm-run.sh --kernel 7.3-btrfs`), btrfs-progs v7.3 (normal build), sparse images. Each volume was made in one boot
and read in the next (`mount -o ro,subvolid=5`), every file compared by SHA-256 with what was written, then `btrfs check --readonly --check-data-csum`.
These are trial runs for the records, not fixtures.

## Counts

| | Lines |
|---|---|
| `mkfs.btrfs` lines of the live pilot records and rules | 107 |
| not runnable: an older `mkfs.btrfs` (BTRFS-VAL-CHUNK-005, one route of BTRFS-VAL-CHUNK-008), a second line for the device nodes of BTRFS-VAL-DIR-006 | 3 |
| run, none refused | 104 |
| form already there after mkfs | 35 |
| needed a mount | 69 |
| of these, mounted and reached the form or the base of a field edit | 67 |
| not tried: `btrfstune -m` stopped midway (BTRFS-DMG-DEVICE-009, second route), 2^32 creates (BTRFS-VAL-DIR-012, second route) | 2 |

The `--rootdir` route of BTRFS-VAL-DIR-006 and the `btrfs-convert` route of BTRFS-VAL-LINK-001 were run too and give the form.
Of the field edits only those of BTRFS-DMG-RAID-012, BTRFS-DMG-RAID-013, BTRFS-DMG-RAID-014, BTRFS-DMG-RAID-015, BTRFS-VAL-RAID-009, BTRFS-CHK-CSUM-010, BTRFS-DMG-CSUM-011 and BTRFS-DMG-DEVICE-009 were made; BTRFS-VAL-DIR-007, BTRFS-VAL-DIR-012, BTRFS-DMG-DEVICE-009 and BTRFS-VAL-TREE-010 stop at the base.

## Routes that did not give the form as written (records corrected)

- BTRFS-VAL-CHUNK-007: deleting a file and writing another keeps the chunks in order; a data balance reorders them.
- BTRFS-VAL-CHUNK-010: the 8 MiB chunk of mkfs keeps free space beside a 6 GiB filler, so the files land below 4 GiB; small fillers use it up.
- BTRFS-VAL-DEVICE-015: a cancelled replace is written to disk only by a later commit; `sync` and an unmount without a change leave the state STARTED.
- BTRFS-VAL-RAID-017: the chunks of one volume list the devices in different orders, so devices 1 and 3 are a pair in one of them; devices 1 and 4 are in none.

## What Linux does

- **Missing device.** Without `degraded` the mount fails with ENOENT. With `ro,degraded` every file reads for raid1, raid10, raid1c3 (two missing), raid1c4 (three missing), raid5
  (one), raid6 (one and two), and raid10 with one device of each pair missing. Raid1 metadata with raid0 data and one of two devices missing: every second 64 KiB
  unit reads, the others give EIO, never zeros.
- **Sprout without its seed.** Refused with `degraded` too (EINVAL), without it ENOENT.
- **Stray devices** (BTRFS-VAL-DEVICE-004, BTRFS-VAL-DEVICE-005, BTRFS-VAL-DEVICE-006, BTRFS-VAL-DEVICE-007, BTRFS-VAL-DEVICE-019): in every order of the images the current content is read, when a current member is mounted. An older copy of a member cannot itself be mounted beside the newer one (EEXIST).
- **Seed alone.** `mount -o rw` succeeds and comes up read-only.
- **Bad data block whose rebuild fails too (raid5).** A read of 4 or 16 KiB gives EIO. A read of 64 KiB or more returns zeros for that block and no error, with the checksum failure in the log only.
  The same on a `single` data chunk gives EIO at every read size. Reads in the build are therefore made in 4 KiB blocks.
- **Chunks by file size.** A file of 100 KiB goes to another data chunk than one of 1 MiB written before it; a record that needs both in one chunk must check the dump.

## What the checker does

- Raid6 with a device missing, or with a bad tree block on a data stripe: it does not rebuild the block and does not open the volume (exit 1). Raid5 does.
- A bad data sector on raid5 or raid6 is named in the output, and the exit code is 0; on dup, raid1, raid1c3, raid1c4 and raid10 it is 1.
- An attached image that is no counted member (a running replace's target, a left-over device) gives `super total bytes ... smaller than real device(s) size` and exit 1.
- `--mode=lowmem` is clean on extended inode references (BTRFS-VAL-LINK-004).

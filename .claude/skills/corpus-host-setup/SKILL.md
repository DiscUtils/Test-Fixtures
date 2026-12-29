---
name: corpus-host-setup
description: Set up the build machine of the disk format conformance corpus for FAT, SquashFS, UDF, XFS, LVM2, btrfs, exFAT and ISO 9660, rerunnably, beside the ext4 one - one Linux 7.3 kernel with every driver built in (vm-run.sh --kernel 7.3-all), the pinned format tools built from upstream into /opt/corpus/tools, the older writer releases and kernels of the catalogs' older: routes, /opt/corpus/env-<fs>.tsv, and smoke tests. Use it on a new machine before FAT, SquashFS, UDF, XFS, LVM2, btrfs, exFAT or ISO 9660 Phase 2 work, when one of these tools or the 7.3-all kernel is missing or broken, when smoke.sh fails, when an older: route needs a release, or when a driver or tool has to be added.
---

# Build machine setup for FAT, SquashFS, UDF, XFS, LVM2, btrfs, exFAT and ISO 9660

This adds to the machine `corpus-base-setup` makes (WSL Ubuntu 24.04 with KVM, the VM runtime `/opt/corpus/vm/`, `/job`, e2fsprogs
for the LVM smoke test): run that setup first. Nothing it installed is changed; `/opt/corpus/env.tsv` stays the ext4 one.

## Pins

The tools and the kernel are the pins of each catalog's `sources.json`; when one changes, change `scripts/lib.sh` too.

| What | Version | From |
|---|---|---|
| Driver (all formats) | Linux 7.3, kernel.org tarball, SHA-256 in `lib.sh` | `https://cdn.kernel.org/pub/linux/kernel/v7.x/` |
| dosfstools | 4.2 | `github.com/dosfstools/dosfstools` |
| mtools | 4.0.50, release tarball, SHA-256 in `lib.sh` | `https://ftp.gnu.org/gnu/mtools/` |
| squashfs-tools | 4.7.5 (gzip, lzo, lz4, xz, zstd, lzma) | `github.com/plougher/squashfs-tools` |
| squashfs-tools-ng | 1.3.2 (gzip, lzo, lz4, xz, lzma, zstd) | `github.com/AgentD/squashfs-tools-ng` |
| udftools | 2.3 | `github.com/pali/udftools` |
| xfsprogs | 7.3.0 | `git.kernel.org/pub/scm/fs/xfs/xfsprogs-dev.git` |
| lvm2 with device-mapper | 2.03.44 | `gitlab.com/lvmteam/lvm2` |
| vdo | 8.3.2.1 | `github.com/dm-vdo/vdo` |
| btrfs-progs (with btrfs-convert for ext2/3/4) | 7.3 | `git.kernel.org/pub/scm/linux/kernel/git/kdave/btrfs-progs.git` |
| exfatprogs | 1.4.5 | `github.com/exfatprogs/exfatprogs` |
| exfat (relan's tools and FUSE driver) | 1.4.0 | `github.com/relan/exfat` |
| libisoburn: xorriso with its own libburn and libisofs | 1.5.8.pl02, GNU release tarball, SHA-256 in `lib.sh` | `https://ftp.gnu.org/gnu/xorriso/` |
| schilytools: mkisofs, isoinfo | 2024-03-21 | `codeberg.org/schilytools/schilytools` |
| libarchive: bsdtar | 3.8.12 | `github.com/libarchive/libarchive` |
| genisoimage, makefs (ISO 9660) | Ubuntu 9:1.1.11-3.5 and 20190105-3 | Ubuntu packages |
| thin-provisioning-tools | 1.3.5 | `github.com/jthornber/thin-provisioning-tools`; crates from crates.io at upstream's `Cargo.lock` |

The upstream sources, the kernel tarball and Ubuntu packages fall under the standing approval for downloads (conventions,
"Sources"). The user has approved the crates.io downloads for thin-provisioning-tools; another package's crates need a new yes.

SquashFS image bytes depend on Ubuntu's zlib, xz, zstd, lz4 and lzo, linked dynamically: `lib.sh` pins their package versions
(`PKG_PINS`), `env-squashfs.tsv` records them, and `write-env.sh` and `smoke.sh` fail when the machine holds others. A new pin
is a decision: images built after it can differ.

## Steps

Run in WSL as root (`wsl -d Ubuntu -u root -- sh <script>`), from a checkout with LF line ends. Each script is rerunnable and prints
one line per step; full output is in `/opt/corpus/logs/host-*.log`.

`/etc/systemd/system/init.scope.d/oom.conf` holds `[Scope]` and `OOMPolicy=continue`: without it, one process killed for memory makes systemd end every WSL session about 90 seconds after each start.

1. `scripts/setup-packages.sh`: the pinned libraries, then the other Ubuntu packages.
2. `scripts/setup-kernel.sh`: the kernel, from its own copy of the source, into `/opt/corpus/kernels/linux-7.3-all/`. Every option
   and value it wants is listed in the script and checked in the final `.config` (Kconfig drops an option with a missing
   dependency without a word); nothing is a module. A kernel already there with another `.config` is left alone: `--replace`
   overwrites it, which changes the config hash in the env rows, so fixtures built on the old one name a kernel that is gone.
3. `scripts/setup-tools.sh`: the tools, each into `/opt/corpus/tools/<name>-<version>/`, in the order they need each other:
   thin-provisioning-tools (`cargo build --locked`, Ubuntu's rustc 1.91 and libclang, against a device-mapper built from the
   pinned lvm2 source) before lvm2, whose configure runs `thin_check`, `cache_check` and `vdoformat` to set its defaults.
   A tool installed from something else than the pin fails; `--rebuild` rebuilds.
4. `scripts/write-env.sh [<fs>...]`: `/opt/corpus/env-<fs>.tsv` for the eight formats (none given: all), in the format of `env.tsv`; the `linux` row holds the
   kernel's config hash. A format's build scripts take theirs through `CORPUS_ENV`.
5. `scripts/smoke.sh [<fs>...]`: the done check, one `PASS` or `FAIL` line per format. It refuses an env file that does not match
   the machine, and the guest jobs take the tools from that file and check each reports its version. The LVM2 test checks that
   activation runs `thin_check` and `cache_check`, that both refuse a damaged copy of the metadata, and writes a VDO volume.
   The XFS test includes ASCII-CI and a zoned realtime device.

## The guest

**The kernel with the Apple partition map (partition tables).** `scripts/setup-mac-kernel.sh`, after `setup-kernel.sh`: the 7.3-all
configuration with `CONFIG_MAC_PARTITION`, from its own copy of the source, into `/opt/corpus/kernels/linux-7.3-mac/`; MBR and GPT
stay read as before. `vm-run.sh --kernel 7.3-mac` boots it (the checkout's `corpus-base-setup/scripts/vm/vm-run.sh`, which also takes
`--sector-size` and `--append`). `scripts/write-env.sh partitions` (not part of "all") writes `env-partitions.tsv`: this kernel's
`linux` row, and the writers and readers that `corpus-partitions/scripts/install-tools.sh` puts in `/opt/corpus/tools`.

`/opt/corpus/vm/vm-run.sh --kernel 7.3-all` boots it; disks appear as `/dev/vda` onwards. The guest's `PATH` holds no corpus tool:
name them by full path under `/opt/corpus/tools/`.

- **`/dev`:** `init.sh` leaves a tmpfs `/dev` that holds `/dev/vda` to `/dev/vdd` and no loop or `loop-control` node. A job that
  needs loop devices (`mount -o loop`, `losetup`) runs `mount -t devtmpfs dev /dev` first.

- **XFS:** v4 and ASCII-CI are built in; `XFS_DEBUG` is off. `mkfs.xfs` wants at least 300 MiB of data device; sparse files do.
- **LVM2:** the root is read-only and there is no udev: set `LVM_SYSTEM_DIR` to a folder under `/run` with an `lvm.conf` that sets
  `devices/use_devicesfile=0`, `devices/obtain_device_list_from_udev=0`, a filter for `/dev/vd*`, `activation/udev_sync=0`,
  `udev_rules=0`, `monitoring=0` and no backup or archive (`scripts/smoke/lvm.sh`).
- **Zoned devices (XFS):** `null_blk` (configfs, `/sys/kernel/config/nullb/<name>`; memory-backed, `zone_capacity` below
  `zone_size`, conventional, read-only and offline zones) holds its data only while the guest runs; the zoned loop device
  (`/dev/zloop-control`) keeps zones as files. `scripts/smoke/xfs.sh` shows both. The guest always has a plain `/dev/nullb0`.
- **SquashFS:** the kernel has no lzma decompressor (compressor id 2): it refuses such an image; userspace reads it.

## btrfs, exFAT and ISO 9660

`vm-run.sh --kernel 7.3-btrfs` boots the kernel for these three (`corpus-base-setup` step 4, `--btrfs`; `lib.sh` `kernel_of`);
`7.3-all` has ISO 9660 but neither btrfs nor exFAT. Steps 2 and 3 above are then: `corpus-base-setup` step 4, and
`setup-tools.sh btrfs-progs`, `setup-tools.sh exfatprogs exfat` or `setup-tools.sh libisoburn schilytools libarchive`; then `write-env.sh <fs>` and `smoke.sh <fs>`.

- **64 KiB sectors:** the x86 kernels refuse such a volume. `scripts/setup-arm64-btrfs-kernel.sh` (after `corpus-base-setup`
  step 8) builds `linux-7.3-arm64-64k-btrfs`, row `linux@7.3-arm64-64k-btrfs`; it reads only. `scripts/arm64-read.sh IMAGE DIR`
  mounts the image read-only on it (the image is not written), copies every regular file into `DIR` and prints the kernel's
  btrfs lines. `vm-run.sh` does not boot it, so a design's step cannot name it.
- **btrfs-convert** takes an ext volume: `env-btrfs.tsv` repeats `env.tsv`'s `e2fsprogs` row for its `mkfs.ext4`.
  4.1 writes a file of more than a sector and less than a leaf as one inline extent, of which Linux 7.3 reads the first 4096
  bytes, and `btrfs check` 7.3 reports errors on what it converts (data extents in metadata chunks).
- **Old `mkfs.btrfs`** (4.14, 4.1) has no `--device-uuid`.
- The 7.3-btrfs kernel has no FUSE, so relan's `mount.exfat-fuse` cannot write in the guest.
- **ISO 9660:** Ubuntu's `mkisofs` is a link to genisoimage and its xorriso is too old: take each program by its row. The driver only reads.

## Older releases (`older:` routes)

`scripts/older.tsv` is the table of older releases: kind, name, version, formats, tag, commit, and the compiler's Debian suite
(kernel) or build recipe (tool). Adding a release is one line there; a new recipe or patch only when the source does not build.
Run setup-tools.sh first (the old lvm2 builds use the pinned tools), then:

1. `scripts/setup-older-tools.sh [<name>-<version>...]`: into `/opt/corpus/tools/<name>-<version>/`. Old C is built with older
   language flags, the shim headers of `scripts/patches/compat/` and small source edits in the script; none changes what a tool
   writes. vdo releases give `vdoformat` alone, and 6.x also `libuds.a` with its headers.
2. `scripts/setup-older-kernels.sh [<version>...]`: into `/opt/corpus/kernels/linux-<version>-all/` (a version with a suffix, `5.10-btrfs`: `linux-<version>/`, with that
   filesystem added to the options), built in a Debian jessie or
   buster chroot (copied from the ext4 ones, else debootstrap from `archive.debian.org`), from tags of kernel.org's git tree.
3. `scripts/write-env.sh`: adds a `<name>@<version>` row per installed older release (`linux@<version>` for kernels) to its
   formats' env files. A release that is not installed has no row.
4. `scripts/smoke-older/host-tools.sh`, `kernels.sh` and `lvm.sh`, each with the releases to check: every one reports its
   version, writes a small image, and a dump shows the old form of the record named in the PASS line.

Running them:

- Kernels 3.10 and later boot with `vm-run.sh --kernel <version>-all`, with the current userspace.
- 2.6 kernels do not take `vm-run.sh`: use `scripts/old-vm.sh` (next section).
- Old lvm2 takes a `lvm.conf` with `devices/types = ["virtblk", 16]` and `sysfs_scan = 0`, a `global/locking_dir` under `/run` and empty
  `thin_check_executable` and `cache_check_executable` (`scripts/smoke-older/lvm.sh`).
- `vdoformat` of the old releases takes a block device, not a file. The old xfsprogs 1.3.0 writes version 1 inodes, which
  only xfsprogs before 4 reads (`xfsprogs-3.2.4/sbin/xfs_db`).

### Kernel steps on a 2.6 kernel

```
wsl -d Ubuntu -u root -- sh scripts/old-vm.sh --kernel 2.6.12-all --job JOBFILE [--out DIR] [--timeout SECONDS] IMAGE...
```

`--kernel` is the folder suffix, as for `vm-run.sh` (the `linux@<version>` env row names the folder). The images are `@D1`,
`@D2`, ... in the job, in the order given; they are written in place. The job is one operation per line, words split on blanks
(no blanks in paths or values), `#` a comment; it stops at the first operation that fails. `DIR` gets:

- `results.tsv`: one line per operation run, tab-separated: job line number, operation, arguments, errno (0: done; `-`: the VM
  ended during it), then the error text or the operation's output.
- `kernel.log`: the kernel's log (the whole console when the VM ended before the job did); `console.log`: the console.

Stdout is `results.tsv` and then `old-vm:` lines. Exit 0: every operation done; 1: one failed; 2: usage; 3: the VM ended
before the job did (panic, or a hang until the timeout, 120 s by default).

The kernels are booted with `reboot=t`, so the guest's reset ends QEMU. Should QEMU still run 5 s after `oldjob-exit N` and
`Restarting system.`, the script ends it with SIGTERM (QEMU flushes the images) and takes `N` as the result. A job with
`shutdown` or `poweroff` is left alone: its timing matters, so it ends by the reset, or at the timeout, with `N` still the result.

| Operation | Notes |
|---|---|
| `mount DEV DIR TYPE OPTS`, `remount DIR OPTS`, `umount DIR` | `DEV` is `@D1`...; `OPTS` `-` or comma-separated, `ro`/`rw` included |
| `mkdir P`, `rmdir P`, `create P`, `rm P`, `rename OLD NEW`, `link OLD NEW`, `symlink TARGET P` | `create` fails on an existing file |
| `mknod P p`, `mknod P c\|b MAJOR MINOR` | |
| `fill P BYTES CHAR`, `write P OFFSET BYTES CHAR`, `append P BYTES CHAR`, `pwrite P OFFSET CHAR` | `fill`: new file, fsynced; the others do not truncate or sync |
| `truncate P SIZE`, `fallocate P MODE OFFSET LEN` | `fallocate` from 2.6.23, XFS |
| `chmod P OCTAL`, `chown P UID GID`, `utime P ATIME [MTIME]` | seconds since 1970, may be negative |
| `setxattr P NAME BYTES CHAR`, `removexattr P NAME` | XFS; UDF has no extended attributes in these kernels |
| `fsync P`, `sync`, `drop_caches`, `stat P` | `drop_caches` from 2.6.16 |
| `quotaoff DEV u\|g` | XFS, accounting and enforcement (`mount ... uquota` first) |
| `shutdown DIR [default\|logflush\|nologflush]` | XFS; `logflush` when not said |
| `poweroff` | ends the job at once, without sync or unmount |

A job that ends without `poweroff` syncs before the VM stops; a volume it left mounted stays not unmounted. The program is
`scripts/oldjob.c` (from the ext4 setup's `oldinit.c`), compiled with `musl-gcc` on each run. A new operation goes there and
into `scripts/smoke-older/oldops.sh`, which runs every operation on each 2.6 kernel on UDF and XFS and reads the volume back
under 7.3. UDF volumes for these kernels take 2048-byte blocks unless the job mounts with `bs=`.

### Which release serves which records

| Format | Release | Records |
|---|---|---|
| UDF | linux 2.6.12 | AD-070, AD-071, FID-070, SPACE-072 |
| XFS | linux 2.6.12 | INODE-003, LOG-083, LOG-142 |
| UDF, XFS | linux 2.6.20 | AD-123 (also written by 3.18); SB-081 |
| UDF | linux 2.6.37 | SPACE-071, FID-272, FID-070 (second route) |
| XFS, LVM2 | linux 3.10 | LOG-083, LOG-181 (i386 build), SB-101; THIN-152 |
| UDF, LVM2 | linux 4.4 | AD-127, NAME-095; RAID-064 |
| LVM2 | linux 4.8 | RAID-206 |
| UDF | linux 5.0 | LVID-095, SPACE-095, UNIQUE-095, AD-035, AD-122, AD-128, AD-130 |
| UDF | linux 5.17 | AD-129 |
| btrfs | btrfs-progs 4.14 | CHUNK-005 (`mkfs.btrfs -m single -d single`) |
| btrfs | btrfs-progs 4.1 | TREE-010 (`btrfs-convert -N 16384`) |
| btrfs | linux 5.10-btrfs | LOG-020 |
| FAT | dosfstools 3.0.17 | BPB-056, CHAIN-003 |
| SquashFS | squashfs-tools 4.1 | COMP-006 |
| UDF | udftools 1.0.0b1 | FSD-195 |
| UDF | udftools 1.0.0b3 | ANCHOR-220, NAME-220, REV-220, REV-221, VDS-220 |
| UDF | udftools 1.3 | ANCHOR-245, ANCHOR-270, FSD-245, NAME-030, REV-270, SPARING-001, VAT-245 |
| UDF | udftools 2.2 | ANCHOR-320, BLOCK-320 |
| XFS | xfsprogs 1.3.0, 3.1.11-g906b762f | 1.3.0: BMAP-080 and the mkfs of the 2.6.12 routes; 3.1.11: the mkfs of the 3.10 v5 routes |
| LVM2 | vdo 6.1.0.61, 6.2.0.35, 8.1.0.264 | 6.1: VDO-315; 6.2: VDO-323; 8.1: VDO-032 |
| LVM2 | lvm2 2.00.15 | MDA-130, LV-109, LV-110, TEXT-079, PVHDR-014 |
| LVM2 | lvm2 2.02.05, 2.02.93, 2.02.111 | 05: MIRROR-016; 93: THIN-066; 111: CACHE-171 |
| LVM2 | lvm2 2.02.117, 2.02.171, 2.02.177 | 117: RAID-157, PVHDR-015; 171: RAID-279; 177: VG-025 |
| LVM2 | lvm2 2.03.02, 2.03.05, 2.03.39 | 02: VDO-275; 05: CACHE-219; 39: VDO-291 |

Built and checked by `smoke-older/`, but with no record left since the reduction of the catalogs: linux 4.1, squashfs-tools 4.0,
udftools 2.0, xfsprogs 3.2.4 (its `xfs_db` still reads the version 1 inodes of 1.3.0).

No writer here: UDF VAT-295 and LVM2 MDA-034 (big-endian host), UDF AD-126 (no release writes it), SquashFS SB-039 (the 4.0
release writes all-ones).

## Not here

FreeDOS, and the closed writers (DOS, Windows, macOS) are not set up by these scripts.

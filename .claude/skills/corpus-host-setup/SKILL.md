---
name: corpus-host-setup
description: Set up the build machine of the disk format conformance corpus for FAT, SquashFS, UDF, XFS and LVM2, rerunnably, beside the ext4 one - one Linux 7.3 kernel with every driver built in (vm-run.sh --kernel 7.3-all), the pinned format tools built from upstream into /opt/corpus/tools, the older writer releases and kernels of the catalogs' older: routes, /opt/corpus/env-<fs>.tsv, and smoke tests. Use it on a new machine before FAT, SquashFS, UDF, XFS or LVM2 Phase 2 work, when one of these tools or the 7.3-all kernel is missing or broken, when smoke.sh fails, when an older: route needs a release, or when a driver or tool has to be added.
---

# Build machine setup for FAT, SquashFS, UDF, XFS and LVM2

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
4. `scripts/write-env.sh`: `/opt/corpus/env-<fs>.tsv` for the five formats, in the format of `env.tsv`; the `linux` row holds the
   kernel's config hash. A format's build scripts take theirs through `CORPUS_ENV`.
5. `scripts/smoke.sh [<fs>...]`: the done check, one `PASS` or `FAIL` line per format. It refuses an env file that does not match
   the machine, and the guest jobs take the tools from that file and check each reports its version. The LVM2 test checks that
   activation runs `thin_check` and `cache_check`, that both refuse a damaged copy of the metadata, and writes a VDO volume.
   The XFS test includes ASCII-CI and a zoned realtime device.

## The guest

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

## Older releases (`older:` routes)

`scripts/older.tsv` is the table of older releases: kind, name, version, formats, tag, commit, and the compiler's Debian suite
(kernel) or build recipe (tool). Adding a release is one line there; a new recipe or patch only when the source does not build.
Run setup-tools.sh first (the old lvm2 builds use the pinned tools), then:

1. `scripts/setup-older-tools.sh [<name>-<version>...]`: into `/opt/corpus/tools/<name>-<version>/`. Old C is built with older
   language flags, the shim headers of `scripts/patches/compat/` and small source edits in the script; none changes what a tool
   writes. vdo releases give `vdoformat` alone, and 6.x also `libuds.a` with its headers.
2. `scripts/setup-older-kernels.sh [<version>...]`: into `/opt/corpus/kernels/linux-<version>-all/`, built in a Debian jessie or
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
| UDF | linux 2.6.12 | AD-070, AD-071, FE-070, FE-071, FE-072, FID-070, SPACE-070, SPACE-072, SPACE-073, TIME-070 |
| XFS | linux 2.6.12 | ATTR-066, INODE-003, INODE-082, LOG-083, LOG-142 |
| UDF, XFS | linux 2.6.20 | FE-120, AD-123 (also written by 3.18); SB-081 |
| UDF | linux 2.6.37 | SPACE-071, FID-070 (second route) |
| XFS, UDF, LVM2 | linux 3.10 | AG-057, LOG-083, LOG-255, QUOTA-079, QUOTA-080, SB-101; FE-121; THIN-152 |
| XFS | linux 4.1 | ATTR-094 |
| UDF, LVM2 | linux 4.4 | AD-072, AD-127, NAME-095, NAME-096; CACHE-107, CACHE-108, RAID-064 |
| LVM2 | linux 4.8 | CACHE-115, CACHE-116, RAID-206 |
| UDF | linux 5.0 | LVID-095, PERM-095, SPACE-095, STREAM-095, UNIQUE-095, AD-035, AD-122, AD-128 |
| UDF | linux 5.17 | AD-120, AD-121, AD-124, AD-125, AD-129, FID-120, LVID-120 |
| FAT | dosfstools 3.0.17 | BOOT-032, BPB-056, CHAIN-003 |
| SquashFS | squashfs-tools 4.0, 4.1 | 4.0: SB-037; 4.1: COMP-006 |
| UDF | udftools 1.0.0b1 | FSD-195, ICB-195, SPACE-195, SPACE-196, SPACE-197 |
| UDF | udftools 1.0.0b3 | ANCHOR-220, FE-220, FE-221 (wrudf), FSD-220, NAME-220, REV-220, REV-221, SPACE-220, STREAM-220, STREAM-221, VDS-220 |
| UDF | udftools 1.3 | ANCHOR-245, ANCHOR-270, BLOCK-245, FID-270 (wrudf), FSD-245, NAME-030, PERM-270, REV-270, SPACE-270, SPARING-001, TAG-270, VAT-245 |
| UDF | udftools 2.0, 2.2 | 2.0: ANCHOR-295, SPACE-013, VAT-296; 2.2: ANCHOR-320, BLOCK-320, VRS-320 |
| XFS | xfsprogs 1.3.0, 3.1.11-g906b762f, 3.2.4 | 1.3.0: BMAP-080 and the mkfs of the 2.6.12 routes; 3.1.11: the mkfs of the 3.10 v5 routes; 3.2.4: ATTR-094 |
| LVM2 | vdo 6.1.0.61, 6.2.0.35, 8.1.0.264 | 6.1: VDO-315, VDO-316, VDO-318 (needs a program on libuds); 6.2: VDO-323; 8.1: VDO-032 |
| LVM2 | lvm2 2.00.15 | MDA-130, LV-109, LV-110, SNAP-094, MIRROR-107, TEXT-079, VG-097, VG-098, PVHDR-014, PVHDR-109 |
| LVM2 | lvm2 2.02.05, 2.02.93, 2.02.111 | 05: MIRROR-016, MIRROR-115; 93: THIN-064, THIN-066; 111: CACHE-171, CACHE-187 |
| LVM2 | lvm2 2.02.117, 2.02.171, 2.02.177 | 117: CACHE-180, RAID-157, PVHDR-015; 171: CACHE-195, RAID-278, RAID-279; 177: MDA-202, MDA-203, VG-025 |
| LVM2 | lvm2 2.03.02, 2.03.05, 2.03.39 | 02: VDO-275, VDO-276; 05: CACHE-219, CACHE-220; 39: VDO-291 |

No writer here: UDF MISC-195 (needs CD-RW hardware), VAT-295 and LVM2 MDA-034, MDA-146 (big-endian host), THIN-297
(big-endian), UDF AD-126 (no release writes it), LVM2 VDO-324 (the kvdo module), THIN-296, CACHE-243, CACHE-244
(thin-provisioning-tools 1.0.3 needs crates that are not approved), SquashFS SB-039 (the 4.0 release writes all-ones).

## Not here

NetBSD and cdrkit (`genisoimage`), FreeDOS, and the closed writers (DOS, Windows, macOS) are not set up by these scripts.

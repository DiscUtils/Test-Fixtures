# Getting an origin driver to run

An image is "origin built" when the format's own driver code wrote it. Each format has **one pinned environment**, named at
pre-flight in `sources.json` `environment` (the standard build host of record-format section 12): the hosts, the driver and tool
versions, the checker run. Every record is built and observed there, so a reader or checker word means
the same in every record; a record that cannot be deviates and says so in `how` after `Host:`.

- **The pinned environment.** For ext4 (and the other Linux filesystems): a QEMU/KVM VM inside WSL that boots the pinned mainline
  kernel (v7.3 for ext4, `/opt/corpus/kernels/linux-7.3`), set up by the `corpus-ext4-setup` skill and driven by `vm-run.sh`
  (section "Linux, the pinned VM"), with e2fsprogs built from its pinned tag in WSL. The same VM gives the crash states (device
  mapper) and the debugger cut points. For VHDX: the row below. The VM runtime (`vm-run.sh`, `init.sh`, `oldvm.sh`, in
  `corpus-ext4/scripts/vm/`) is shared by every Linux format; `corpus-ext4-setup` owns it and installs it into `/opt/corpus/vm/`. The
  kernel config is shared too, and each format's setup skill extends it with its own options (SquashFS and its compressors, FAT and
  its NLS code pages) and adds its own tools and pins.
- **Set up once.** Before Phase 2 builds anything, one worker (the Environment unit, corpus-build) builds the pinned tools and
  driver hosts and writes the setup as a skill of its own, `corpus-<fs>-setup` (rerunnable scripts and a smoke test); the
  format's `prepare`, `build` and `observe` scripts go in the `corpus-<fs>` skill. It builds the base fixture with them and records
  the versions they report. What needs an administrator (a VM, a group membership) is done once by a person (conventions section 0).
  Case workers use those scripts and never trigger a prompt.
- **Versions in every result.** Each build record and observation holds the driver version, the tools version and the route, as
  reported by the running code (`uname -r` inside the VM, `mkfs.ext4 -V`), not as intended.

| Need | Route | Notes |
|---|---|---|
| Format tools at the pinned version | Build them from the pinned tag on WSL2 or any Linux | e2fsprogs builds in minutes; do not use the distribution's package unless its version matches |
| The pinned Linux driver (ext4, Btrfs, XFS) | QEMU/KVM inside WSL booting the pinned mainline kernel: `.claude/skills/corpus-ext4/scripts/vm/vm-run.sh` | WSL's root is mounted read-only over 9p, images are `/dev/vda`..., the command's output and exit code come back. Record `uname -r` from inside the VM. The driver's own interfaces work there (statx, `FS_IOC_GETFLAGS`, FIEMAP) |
| A specific older kernel (an `older:` route) | The same VM with that kernel: corpus-ext4-setup's `setup-older-kernel.sh <version> [<suite>]` (kernel.org tag, shallow, a worktree of one git repository; compiled in a Debian chroot of its era), then a design's `"writers": {"linux": "<version>"}` (`vm-run.sh --kernel <version>`) | Each kernel in `/opt/corpus/kernels/linux-<version>/`, row `linux@<version>` in env.tsv; built and booted: 3.1, 3.6, 3.16 (jessie GCC 4.9), 4.19, 5.10 (buster GCC 8), 6.12 (host GCC). The VM runs WSL's own userspace (glibc 2.39), which works from v3.1 and dies as init on v2.6.28, so kernels before 3.x need an old userspace first |
| An older e2fsprogs (an `older:` writer) | corpus-ext4-setup's `setup-older-e2fsprogs.sh <version>`: a git worktree of the pinned clone at the release tag, built into `/opt/corpus/e2fsprogs-<version>`; a design's `"writers": {"e2fsprogs": "<version>"}` runs it by full path with its own mke2fs.conf | Row `e2fsprogs@<version>`; built: 1.41.0, 1.42.4 (--enable-quota), 1.43.3, 1.45.6, 1.47.3. The dump tools and the checker stay the pinned ones |
| Crash states (`dm-log-writes`, `dm-flakey`) and cut points | The same VM: its kernel is built with device mapper (log-writes, flakey) and gdb debug info, KASLR off; `vm-run.sh --gdb` waits for gdb on tcp::1234 | |
| Fast iteration when the host kernel matches the pin | WSL2 loop mount as root | The kernel is WSL's, not the pin: never for a fixture. Record `uname -r` |
| NTFS, ReFS, exFAT | Windows VM, driven by `tools/lab` | See `tools/lab/README.md`; reuse its orchestrator and generators |
| VHDX (and other image formats) | Windows host or VM with the Hyper-V module (`New-VHD`, `Mount-VHD`, `Test-VHD`); qemu-img at its pinned tag as the open reader and common writer | The unit's account is in Hyper-V Administrators, set up once by a person. Attach and `Test-VHD` give the reader and checker verdicts; record the Windows build and the module version. Build steps as in conventions section 4, "Image formats". |

The notes on which modules WSL2 ships are from memory unless a fixture's report confirmed them. Check before relying on
them, and record what you find here.

**Format-time settings are explicit.** Pass every format-time setting the configuration names on the command line, and pin
the tool's configuration to the one built with the tool (ext4: `MKE2FS_CONFIG` for e2fsprogs). *Example (ext4):* never rely on the
size-based types of `mke2fs.conf`: at 64 MiB its `small` type picks 1 KiB blocks, so a small image silently gets another block size
than a large one. The format time can be pinned (ext4: e2fsprogs `E2FSPROGS_FAKE_TIME`); the times the driver writes, inode generation numbers, the journal and the checksums over them cannot, so two builds differ there, as expected.

## Linux, the pinned VM

The `corpus-ext4-setup` skill (its SKILL.md lists the steps and pins): `setup-wsl-tools.sh` builds the pinned e2fsprogs in
`/opt/corpus`; `install-vm.sh` installs the VM runtime from `corpus-ext4/scripts/vm/` into `/opt/corpus/vm/`; `setup-vm-kernel.sh
<version>` downloads the kernel.org tarball, checks its SHA-256 and builds `bzImage` (filesystems, device mapper, gdb debug info) into
`/opt/corpus/kernels/linux-<version>/`; `vm-run.sh [--kernel V] [--disk IMG]... [--gdb] -- <cmd>` boots it under KVM with WSL's root
read-only over 9p, attaches each image as `/dev/vda`... (raw, no cache), runs the command in `/job` and returns its output and exit
code. A build step, the view walk and the reader run are commands inside the VM; the image never needs a host mount. Log each
`vm-run.sh` call with `fixture-log.py run`; a VM that stays up while a debugger drives it across other entries is a `start` and a
`stop` (fixture.md section 5). `/job` is deleted when the command exits 0, so the host takes what it needs from stdout (`vmjob`
prints one `@@CORPUS-RESULT@@ <json>` line), or runs `vm-run.sh --keep-job DIR` to copy `/job` back (corpus-ext4's SKILL.md states the contract).

The v7.3 kernel has `/proc/fs/ext4/<dev>/options` and `mb_groups` (`smoke.sh` checks both): `CONFIG_PROC_FS=y`, `fs/ext4/sysfs.c`
creates `options`, `mb_groups`, `mb_stats`, `mb_structs_summary`, `es_shrinker_info` and `fc_info` for every mounted ext4, and no
kernel option is involved. Their folder is named after the block device (`/proc/fs/ext4/vda/`) and exists only while the filesystem
is mounted; a proc file has size 0, so `test -s` says empty (read it with `cat`). The mount options may be taken from
`/proc/self/mountinfo`; `mb_groups` gives the per-group buddy state.

## WSL notes

- **WSL2** (kernel 6.6.114.1) has `/dev/fuse` and loop devices.
- Whatever the route, keep the kernel log of every mount (the VM's console output) for the reader word and the `Linux version` line.
- **Running scripts in WSL from Windows:** `wsl.exe -- bash -c '...'` expands `$` in the Windows-side shell first, so put the
  commands in a script file and run the file (`wsl.exe -- bash /mnt/n/.../x.sh`); from Git Bash set `MSYS_NO_PATHCONV=1` so paths
  are not rewritten.

## Linux, loop mount (scratch iteration only)

WSL's kernel is not the pin, so this is for trying a command quickly, never for a fixture. The scratch image size is the format's:
256M below is an example for ext4; `mkfs.xfs` refuses an image under 300 MB; SquashFS has no scratch image, as `mksquashfs` reads
a staging directory.

```sh
truncate -s 256M scratch.img
mkfs.ext4 -q <options> scratch.img          # record the full command line and `mkfs.ext4 -V`
sudo mount -o loop scratch.img /mnt/scratch
# try the commands of a step on /mnt/scratch
sudo umount /mnt/scratch
```

Format tools (`mkfs.*`, `debugfs`, `dumpe2fs`, `xfs_db`, `btrfs inspect-internal`) are userspace programs and run directly; they do not
need the VM. Record their versions separately from the kernel's.

## What to record, always

Through the logger (`fixture-log.py`, or `fixture-log.ps1` on a Windows host or VM; fixture.md section 5), into the
build record:

- kernel version or OS build, and how it was hosted (host or VM)
- format tool name and version
- the exact format command line
- anything pinned to make the result more repeatable (UUID, hash seed, explicit timestamps)

## Reading an image back without changing it

Mounting can replay a journal, update access times, or migrate structures to a newer form. Before any read-back:

1. Copy the image and work on the copy.
2. Hash the original before and after; fail if it changed.
3. Mount read-only, and disable journal replay when the as-is view is wanted (ext4: `-o ro,noload`; XFS: `-o ro,norecovery`;
   SquashFS is always read-only and has no log).

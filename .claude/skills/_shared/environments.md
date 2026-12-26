# Getting an origin driver to run

An image is "origin built" when the format's own driver code wrote it. Each format has **one pinned environment**, named at
pre-flight in `sources.json` `environment` (the standard build host of record-format section 12): the hosts, the driver and tool
versions, the checker run. Every record is built and observed there, so a reader or checker word means
the same in every record; a record that cannot be deviates and says so in `how` after `Host:`.

- **The pinned environment.** For a Linux filesystem: a QEMU/KVM VM inside WSL that boots the format's pinned mainline kernel
  (`/opt/corpus/kernels/linux-<version>`), set up by the setup skills and driven by `vm-run.sh` (section "Linux, the
  pinned VM"), with the format's tools built from their pinned tags in WSL. The same VM gives the crash states (device mapper)
  and the debugger cut points. For an image format hosted on Windows: the Windows rows below. The VM runtime (`vm-run.sh`,
  `init.sh`, `oldvm.sh`, in `corpus-base-setup/scripts/vm/`) is shared by every Linux format; `corpus-base-setup` owns it and installs it
  into `/opt/corpus/vm/`. The kernel config is shared too, and `corpus-host-setup` extends it with the options each format
  needs and adds its own tools and pins.
- **Set up once.** Before Phase 2 builds anything, one worker (the Environment unit, corpus-build) builds the pinned tools and
  driver hosts and adds them to `corpus-host-setup` (rerunnable scripts and a smoke test per format); the
  format's engine plug-in (`phase2.py`, corpus-build section 6) goes in the `corpus-<fs>` skill. It builds the base fixture with it and records
  the versions they report. What needs an administrator (a VM, a group membership) is done once by a person (conventions section 0).
  Case workers use those scripts and never trigger a prompt.
- **Versions in every result.** Each build record and observation holds the driver version, the tools version and the route, as
  reported by the running code (`uname -r` inside the VM, `mkfs.ext4 -V`), not as intended.

| Need | Route | Notes |
|---|---|---|
| Format tools at the pinned version | Build them from the pinned tag on WSL2 or any Linux | Do not use the distribution's package unless its version matches |
| The pinned Linux driver | QEMU/KVM inside WSL booting the pinned mainline kernel: `.claude/skills/corpus-base-setup/scripts/vm/vm-run.sh` | WSL's root is mounted read-only over 9p, images are `/dev/vda`..., the command's output and exit code come back. Record `uname -r` from inside the VM. The driver's own interfaces work there (statx, `FS_IOC_GETFLAGS`, FIEMAP) |
| A specific older kernel (an `older:` route) | The same VM with that kernel: the shared setup skill's `setup-older-kernel.sh <version> [<suite>]` (kernel.org tag, shallow, a worktree of one git repository; compiled in a Debian chroot of its era), then a design's `"writers": {"linux": "<version>"}` (`vm-run.sh --kernel <version>`) | Each kernel in `/opt/corpus/kernels/linux-<version>/`, row `linux@<version>` in env.tsv; which are built, and the userspace limits of old kernels, are in the setup skill |
| An older tool release (an `older:` writer) | The setup skills: a git worktree of the pinned clone at the release tag, built into `/opt/corpus/<tool>-<version>`; a design's `"writers": {"<tool>": "<version>"}` runs it by full path with its own configuration | Row `<tool>@<version>` in env.tsv. The dump tools and the checker stay the pinned ones |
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

The `corpus-base-setup` skill (its SKILL.md lists the steps and pins; `corpus-host-setup` adds the other formats' tools): `setup-wsl-tools.sh` builds the pinned tools in
`/opt/corpus`; `install-vm.sh` installs the VM runtime from `corpus-base-setup/scripts/vm/` into `/opt/corpus/vm/`; `setup-vm-kernel.sh
<version>` downloads the kernel.org tarball, checks its SHA-256 and builds `bzImage` (filesystems, device mapper, gdb debug info) into
`/opt/corpus/kernels/linux-<version>/`; `vm-run.sh [--kernel V] [--disk IMG]... [--gdb] -- <cmd>` boots it under KVM with WSL's root
read-only over 9p, attaches each image as `/dev/vda`... (raw, no cache), runs the command in `/job` and returns its output and exit
code. A build step, the view walk and the reader run are commands inside the VM; the image never needs a host mount. Log each
`vm-run.sh` call with `fixture-log.py run`; a VM that stays up while a debugger drives it across other entries is a `start` and a
`stop` (fixture.md section 5). `/job` is deleted when the command exits 0, so the host takes what it needs from stdout (`vmjob`
prints one `@@CORPUS-RESULT@@ <json>` line), or runs `vm-run.sh --keep-job DIR` to copy `/job` back (corpus-base-setup's SKILL.md states the contract).

## WSL notes

- **WSL2** (kernel 6.6.114.1) has `/dev/fuse` and loop devices.
- Whatever the route, keep the kernel log of every mount (the VM's console output) for the reader word and the `Linux version` line.
- **Running scripts in WSL from Windows:** `wsl.exe -- bash -c '...'` expands `$` in the Windows-side shell first, so put the
  commands in a script file and run the file (`wsl.exe -- bash /mnt/n/.../x.sh`); from Git Bash set `MSYS_NO_PATHCONV=1` so paths
  are not rewritten.

## Linux, loop mount (scratch iteration only)

WSL's kernel is not the pin, so this is for trying a command quickly, never for a fixture. The scratch image size is the format's
(the minimum its formatter accepts, and none at all for a writer that reads a staging directory); 256M below is an example.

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
3. Mount read-only, and disable log replay when the as-is view is wanted (the format's mount option for it, e.g. ext4's
   `-o ro,noload`; a read-only format has no log).

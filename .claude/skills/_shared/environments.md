# Getting an original driver to run

Each format has **one pinned environment**, named in `sources.json` `environment`: hosts, driver and tool versions, the checker run. Every image is built and observed there, so a
result means the same everywhere; a record that cannot be deviates and says so in `how` after `Host:`.

- **Linux filesystems**: a QEMU/KVM VM inside WSL that boots the format's pinned mainline kernel, with the format's tools built from their pinned tags in WSL.
  [corpus-base-setup](../corpus-base-setup/SKILL.md) owns the VM runtime and the shared kernel configuration; [corpus-host-setup](../corpus-host-setup/SKILL.md) adds each format's
  options, tools and pins.
- **Set up once.** Before step 6 builds anything, one worker (the Environment unit, corpus-build) adds the format's tools and driver hosts to `corpus-host-setup` as rerunnable
  scripts with a smoke test, writes `phase2.py` in the `corpus-<fs>` skill and builds the base fixture. What needs an administrator (a VM, a group membership) a person does once.
- **Versions as reported by the running code** (`uname -r` inside the VM, `mkfs.ext4 -V`), not as intended, in every build record and observation.

| Need | Route | Notes |
|---|---|---|
| Format tools at the pin | Built from the pinned tag on WSL2 or any Linux | The distribution's package only if its version matches |
| The pinned Linux driver | `corpus-base-setup/scripts/vm/vm-run.sh` | The driver's own interfaces work there: statx, `FS_IOC_GETFLAGS`, FIEMAP |
| An older kernel (`older:` route) | `setup-older-kernel.sh <version> [<suite>]`, then `"writers": {"linux": "<version>"}` in the design | Row `linux@<version>` in env.tsv; the userspace limits of old kernels are in the setup skill |
| An older tool release | A worktree of the pinned clone at that tag, in `/opt/corpus/<tool>-<version>`, then `"writers": {"<tool>": "<version>"}` | Runs by full path with its own configuration; row `<tool>@<version>`. Dump tools and checker stay the pinned ones |
| Crash states and cut points | The same VM: device mapper (`dm-log-writes`, `dm-flakey`) and gdb debug info, KASLR off; `vm-run.sh --gdb` waits on tcp::1234 | |
| NTFS, ReFS, exFAT by Windows | Windows VM, driven by `tools/lab` | `tools/lab/README.md`; reuse its orchestrator and generators |
| VHDX and other image formats | Windows host or VM with the Hyper-V module (`New-VHD`, `Mount-VHD`, `Test-VHD`); qemu-img at its pinned tag as open reader and common writer | The unit's account is in Hyper-V Administrators. Attach and `Test-VHD` give the verdicts of reader and checker. Record the Windows build and the module version |

**An image format that is not mounted as a file tree** is built by writer commands (`New-VHD`, `qemu-img create`) or field edits on a base, through the logger, with the image under
`$WORK` and no `$MOUNT`. Its form is shown by a dump of the structure (the format's dumper, or a script over the specified layout); the control is the base image.

**Format-time settings are explicit.** Pass every one that the configuration names, and pin the tool's configuration file to the one built with it (ext4: `MKE2FS_CONFIG`). Trap: at
64 MiB the `small` type of `mke2fs.conf` picks 1 KiB blocks, so a small image silently gets another block size than a large one. The format time can be pinned
(`E2FSPROGS_FAKE_TIME`); times the driver writes, inode generations, the journal and the checksums over them cannot, so two builds differ there.

## Linux, the pinned VM

`vm-run.sh [--kernel V] [--disk IMG]... [--gdb] -- <cmd>` boots the kernel under KVM with WSL's root read-only over 9p, attaches each image as `/dev/vda`... (raw, no cache), runs
the command in `/job` and returns its output and exit code. The contract and the setup steps are in corpus-base-setup.

- A build step, the view walk and the reader's run are commands inside the VM; the image never needs a mount on the host.
- Log each call with `fixture-log.py run`; a VM that stays up while a debugger drives it across other entries is a `start` and a `stop` (fixture.md section 5).
- `/job` is deleted when the command exits 0: take what you need from stdout (`vmjob` prints one `@@CORPUS-RESULT@@ <json>` line), or use `--keep-job DIR`.
- Keep the kernel log of every mount (the VM's console): the reader's result and the `Linux version` line come from it.

## WSL

- WSL2's own kernel has `/dev/fuse` and loop devices. Which other modules it ships: check before relying on them, and record what you find here.
- `wsl.exe -- bash -c '...'` expands `$` in the Windows shell first: put the commands in a script file and run that (`wsl.exe -- bash /mnt/c/.../x.sh`). From Git Bash set
  `MSYS_NO_PATHCONV=1`, or paths are rewritten.
- Format tools (`mkfs.*`, `debugfs`, `dumpe2fs`, `xfs_db`, `btrfs inspect-internal`) are userspace programs and need no VM. Record their versions apart from the kernel's.

**A loop mount is for trying a command only, never for a fixture**, since WSL's kernel is not the pin. The size is the least that the formatter accepts:

```sh
truncate -s 256M scratch.img
mkfs.ext4 -q <options> scratch.img
sudo mount -o loop scratch.img /mnt/scratch     # needs root without a prompt: a worker runs it as `wsl -u root`
sudo umount /mnt/scratch
```

## What to record, always

Through the logger (`fixture-log.py`, or `fixture-log.ps1` on Windows), into the build record: the kernel version or OS build and how it was hosted; name and version of the format
tool; the exact format command line; whatever was pinned to make the result repeatable (UUID, hash seed, times).

## Reading an image back without changing it

A mount can replay a journal, update access times or move structures to a newer form. So:
1. Work on a copy, and hash the original before and after; fail if it changed.
2. Mount read-only, and without log replay when the state as it is on the disk is wanted (ext4: `-o ro,noload`; each format has its own option).

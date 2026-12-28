---
name: corpus-base-setup
description: Recreate the base of the build machine of the disk format conformance corpus, which every Linux format's build VM and ext4's tools need, from nothing, rerunnably - WSL Ubuntu 24.04 with the build packages, e2fsprogs 1.47.4 built from source into /opt/corpus, the pinned Linux v7.3 kernel for the QEMU/KVM build VM, the VM runtime in /opt/corpus/vm and /job - and check it with the smoke test. Use this on a new machine before any Phase 2 work on a Linux format, when /opt/corpus or the build VM is missing or broken, when smoke.sh fails, or when another kernel version is needed for an older-driver route.
---

# Build machine setup: the base, and ext4's tools

Sets up what the Phase 2 engine (`tools/corpus/phase2/`) runs on: the VM and its runtime for every Linux format, and ext4's tools; `corpus-host-setup` adds the other formats' tools. Every script is rerunnable: a step already done is kept, and
`/opt/corpus/env.tsv` gets one row per tool (replaced, never appended twice). The done check is `smoke.sh`. The machine's paths
reach the fixtures only as the placeholders `$REPO`, `$WORK`, `$MOUNT` and `$TOOLS` (fixture.md section 11); `$TOOLS` is
`/opt/corpus`.

## Pins

| What | Pin | From |
|---|---|---|
| Host | WSL2, Ubuntu 24.04, with KVM (`/dev/kvm`) | the Windows host |
| Format tools | e2fsprogs 1.47.4 (tag `v1.47.4`), built from source into `/opt/corpus/e2fsprogs-1.47.4`; never the distribution's package | `https://git.kernel.org/pub/scm/fs/ext2/e2fsprogs.git`, via the source cache |
| Driver | Linux 7.3, kernel.org tarball `linux-7.3.tar.xz`, SHA-256 `87363c24f10e06321eb362765521094e94471f6bff8bce2d6b3e40f39f004953`, built into `/opt/corpus/kernels/linux-7.3` | `https://cdn.kernel.org/pub/linux/kernel/v7.x/`, checked against its `sha256sums.asc` |
| Quota tools (a source, not built) | quota-tools `v4.11` | `https://git.kernel.org/pub/scm/utils/quota/quota-tools.git`, via the source cache |
| Older writers (only for designs that name them) | e2fsprogs 1.41.0, 1.42.4, 1.43.3, 1.45.6, 1.47.3 (release tags, commits in env.tsv); Linux 3.1, 3.6, 3.16, 4.19, 5.10, 6.12 (kernel.org tags, commits in env.tsv); toolchains Debian jessie (GCC 4.9.2) and buster (GCC 8), Release file SHA-256 in env.tsv | e2fsprogs: the pinned clone's tags (`git worktree`); Linux: `https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git`, one tag at a time, depth 1; toolchains: `http://archive.debian.org/debian` |

This skill's `sources.json` and `catalog/ext4/sources.json` (branch `corpus-ext4`) name the same pins; when they change, change all. The older writers are
not pins of the catalog: each design that uses one names it (`"writers"`), and its build record's dependencies name the version
and commit.

## Sources

- **The source cache** is outside the repository: `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<tag>`; on Windows
  `C:\Users\<user>\.cache\corpus-src\`, seen from WSL as `/mnt/c/Users/<user>/.cache/corpus-src/`. `tools/corpus/common/fetch-sources.sh`
  fills it (step 2): `e2fsprogs/v1.47.4`, and from `catalog/ext4/sources.json` also `quota-tools` and `linux/<tag>`, each a
  sparse checkout of only the paths the catalog reads (so the kernel itself comes from the tarball). Building e2fsprogs needs the
  whole tree: when `configure` is missing, widen that checkout (`git -C <cache>/e2fsprogs/v1.47.4 sparse-checkout disable`).
- **apt** for the packages, **kernel.org** for the kernel tarball.

**Downloads.** Upstream sources, the kernel tarball and Ubuntu packages in WSL fall under the standing approval (conventions,
"Sources"): name each in `run-facts.md` and go on. Any other download is named to the user and waits for a yes. A step whose download is already present (the cache, `/opt/corpus/downloads/`)
downloads nothing.

## Steps

Run in WSL as root (`wsl -d Ubuntu -u root -- sh <script>`). A script in a Windows checkout may have CRLF line ends: copy it with
`\r` stripped and run the copy, or run it from a checkout made with LF.

1. **WSL and KVM.** Ubuntu 24.04 under WSL2, nested virtualisation on (`/dev/kvm` exists). Done once by a person.
2. **Sources.** `tools/corpus/common/fetch-sources.sh --fs ext4 --sources .claude/skills/corpus-base-setup/sources.json` (Git Bash or WSL; standing approval): e2fsprogs at its pin, whichever
   corpus is checked out. A checkout of `corpus-ext4` fetches the rest of ext4's sources with `--fs ext4` alone.
3. **Packages and e2fsprogs.** `scripts/setup-wsl-tools.sh /mnt/c/Users/<user>/.cache/corpus-src/e2fsprogs/v1.47.4`: installs
   build-essential, pkg-config, uuid-dev, libblkid-dev, libarchive-dev, git, flex, bison, bc, libelf-dev, libssl-dev, libfuse3-dev,
   fuse3, python3, dos2unix, qemu-system-x86, xz-utils, cpio and attr; builds e2fsprogs 1.47.4 into `/opt/corpus/e2fsprogs-1.47.4`
   (CRLF stripped from the cached source first); writes the `e2fsprogs` and `wsl-kernel` rows. `--rebuild` rebuilds.
4. **Kernel.** `scripts/setup-vm-kernel.sh 7.3`: downloads the tarball into `/opt/corpus/downloads/linux-7.3/`, checks its SHA-256,
   builds `bzImage` with ext4, 9p, virtio, device mapper (log-writes, flakey, snapshot), quota, encryption, verity and gdb debug
   info (KASLR off) into `/opt/corpus/kernels/linux-7.3/` (`bzImage`, `vmlinux`, `config`); writes the `linux` row. Another
   version for an `older:` route: the same script with that version.
   `--btrfs` builds the kernel for btrfs, exFAT and ISO 9660 (Joliet, zisofs) from its own tree into
   `/opt/corpus/kernels/linux-7.3-btrfs/` (btrfs with POSIX ACLs, experimental off; `vm-run.sh --kernel 7.3-btrfs`); its row is
   in `/opt/corpus/env-btrfs.tsv`, `env.tsv` is untouched. `JOBS=N` caps the compile jobs.
5. **VM runtime.** `scripts/install-vm.sh [<folder>]`: copies `vm-run.sh`, `init.sh` and `oldvm.sh` from this skill's `scripts/vm/`
   (the default when run from the repository) into `/opt/corpus/vm/` with LF line ends, copies `oldinit.c` beside them and builds it
   static with musl (`musl-tools`, installed when missing) as `oldinit`, and makes `/job` in the WSL root (the VM mounts that
   root read-only, so the mount point must exist beforehand). The Phase 2 engine runs the checkout's `vm-run.sh`, which boots with
   the installed `init.sh`; the installed `vm-run.sh` serves the setup and smoke scripts. `CORPUS_VM_RUN` names another for the engine.
6. **Smoke test.** `scripts/smoke.sh`: formats a 64 MiB image with the pinned `mke2fs`, then in the VM mounts it, writes a file
   with an xattr and a 1950 time, checks that `/proc/fs/ext4/vda/options` and `mb_groups` are there while mounted
   (`proc-ext4-ok`), unmounts; then `e2fsck -fn` on the host says clean and `debugfs` reads the file. Exit 0 means done.
7. **Older writers (optional; they download, under the standing approval).** `scripts/setup-older-e2fsprogs.sh <version>...` adds a git
   worktree of `/opt/corpus/src/e2fsprogs-1.47.4` at each release tag (fetching a tag the clone lacks) and builds it into
   `/opt/corpus/e2fsprogs-<version>` with the build fixes old releases need under GCC 13 and glibc 2.39 (CFLAGS, sysmacros
   includes, the 1.43 copy_file_range rename; `--enable-quota` where it exists); row `e2fsprogs@<version>`.
   `scripts/setup-older-kernel.sh <version> [<suite>]` fetches the kernel.org tag (depth 1) into `/opt/corpus/src/linux.git`,
   adds a worktree, compiles it in a Debian chroot (`jessie` for 2.6 and 3.x, `buster` for 4.x and 5.x; none: the host GCC) made
   by debootstrap from archive.debian.org (squeeze and wheezy do not run under WSL's vsyscall=none), and installs bzImage, vmlinux
   and config into `/opt/corpus/kernels/linux-<version>`; rows `linux@<version>` and `toolchain@<suite>`. The pinned `e2fsprogs`
   and `linux` rows are never touched. A design names the writers it needs (`"writers": {"e2fsprogs": ..., "linux": ...}`);
   `install-vm.sh` must have installed the vm-run.sh and init.sh that boot old kernels (the /dev/root tag before v6, 9p2000.u and
   an ext2 job disk for 2.6, a tmpfs /dev without devtmpfs).
   A 2.6 kernel cannot run WSL's userspace at all: glibc 2.39 is built for Linux 3.2 and later, so every program on the 9p root
   ends with "FATAL: kernel too old" and vm-run.sh's 2.x route returns no output. Its writes go through the
   **initramfs route** instead: `/opt/corpus/vm/oldvm.sh --kernel 2.6.28 --job FILE IMAGE` packs `oldinit` (static musl) as `/init`
   and the job file as `/job.txt` into a fresh initramfs per run, boots the kernel with the image as `/dev/vda`, prints the job's
   lines and powers off (a design's host step `$OLDVM 2.6.28 JOBFILE $IMG`; corpus-ext4). Rebuild: `install-vm.sh` (oldinit);
   the kernel is the one `setup-older-kernel.sh 2.6.28` built. Nothing else is needed in the guest.
8. **The arm64 guest with 64 KiB pages (optional).** `scripts/setup-arm64-kernel.sh [--rebuild]`: installs `qemu-system-arm`,
   `gcc-aarch64-linux-gnu` and `libc6-dev-arm64-cross` when missing, extracts the checked v7.3 tarball of step 4 afresh into
   `/opt/corpus/src/linux-7.3-arm64-64k` (the x86 tree stays as it is), configures tinyconfig plus 64 KiB pages, the qemu virt
   machine (PL011 console, virtio-mmio disks, PSCI), an initramfs, ext4 and fs-verity, builds `Image` (under a minute with 16
   CPUs) into `/opt/corpus/kernels/linux-7.3-arm64-64k/` (`Image`, `config`), cross-builds `oldinit-arm64` (static glibc) from
   `/opt/corpus/vm/oldinit.c` (step 5 first), and writes the `linux@7.3-arm64-64k` row. `oldvm.sh --kernel 7.3-arm64-64k` boots
   it in `qemu-system-aarch64 -M virt -cpu max` (TCG, no KVM): the only guest whose page size allows fs-verity tree blocks above
   4 KiB (EXT4-VERITY-010). The image is made and observed on the x86 side as usual (v7.3 mounts block sizes above the page size).

## What exists afterwards

```
/opt/corpus/
  env.tsv                       e2fsprogs <version> <prefix>; linux <version> <tarball sha256> <kernel folder>; wsl-kernel <uname -r> -
  e2fsprogs-1.47.4/             the pinned format tools (sbin/mke2fs, e2fsck, debugfs, dumpe2fs; etc/mke2fs.conf)
  kernels/linux-7.3/            bzImage, vmlinux, config
  kernels/linux-7.3-btrfs/      bzImage, vmlinux, config (step 4, --btrfs); env-btrfs.tsv
  vm/                           vm-run.sh, init.sh; oldvm.sh, oldinit, oldinit-arm64, oldinit.c (the initramfs route)
  kernels/linux-7.3-arm64-64k/  Image, config (step 8)
  e2fsprogs-1.47.4-gdtspill/    EXT4-INV-LAYOUT-025's writer (step 3)
  downloads/, src/, logs/       the tarball, the build trees, each step's full output
/job                            the VM's job mount point
```

The images the builds make are kept in the image store (`images/ext4/` of the main checkout, git-ignored), not under `/opt/corpus`.

## The build VM's stdout contract (`vm/vm-run.sh`)

`vm-run.sh [--kernel 7.3] [--disk IMG]... [--gdb] [--mem 2G] [--smp 1] [--keep-job DIR] -- <cmd>` boots `/opt/corpus/kernels/linux-<V>/bzImage`
under KVM with WSL's root read-only over 9p (`init.sh` is PID 1), attaches each image as `/dev/vda`... (raw, no cache) and runs the
command in `/job`.

- Stdout is what the command printed (stdout and stderr, in order) and nothing else, except one line when it failed:
  `vm-run: command exited N (console: <path>)`, or `vm-run: the VM ended without running the command (console: <path>)`.
- The guest has no loop device nodes (`init.sh` leaves a tmpfs `/dev` with the disks): a job of its own that needs one runs `mount -t devtmpfs dev /dev` first; the Phase 2 engine's jobs do that themselves (`vmjob.py`).
- Exit code: the command's; 2 for bad arguments or no kernel; 3 when the VM ended without running the command.
- `--smp` is the VM's CPU count, 1 by default, and `envlib` passes `--smp 1`: mballoc places a small file in the preallocation
  of the CPU its writer runs on (per-CPU locality groups, `fs/ext4/mballoc.c` `ext4_mb_group_or_file`), so with two CPUs two builds
  put the same small files in different blocks.
- `--gdb` waits for gdb on tcp::1234 (`vmlinux` is beside `bzImage`, KASLR off): the route to a writer's cut point. Device mapper
  (`dm-log-writes`, `dm-flakey`) is built in for crash states.

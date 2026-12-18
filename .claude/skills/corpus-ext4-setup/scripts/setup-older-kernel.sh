#!/bin/sh
# Build an older Linux kernel (an `older:` driver route) for the corpus build VM, beside the pinned v7.3 (never replacing it).
# Run as root in WSL. Usage: setup-older-kernel.sh [--rebuild] <version> [<toolchain suite>]   e.g. 3.6 squeeze, 4.19 buster, 6.12
#
# Source: one git repository for every older kernel, /opt/corpus/src/linux.git, each tag fetched alone and shallow (depth 1) from
# kernel.org (torvalds/linux.git), with one worktree per version in /opt/corpus/src/linux-v<version>. (The pinned v7.3 tree stays
# the kernel.org tarball of setup-vm-kernel.sh.)
# Toolchain: a kernel older than the host's GCC 13 can build is compiled inside a Debian chroot of its era,
# /opt/corpus/toolchains/debian-<suite>, made with debootstrap (--variant=buildd) from archive.debian.org; the suite's Release
# file SHA-256 is recorded with the toolchain. No suite: the host's GCC. The suite must be jessie or later: WSL's kernel runs
# with vsyscall=none (CONFIG_LEGACY_VSYSCALL_NONE), and the glibc of squeeze and wheezy calls the vsyscall page (dpkg segfaults
# in debootstrap's second stage). jessie (GCC 4.9) for 2.6.x and 3.x, buster (GCC 8) for 4.x and 5.x.
# Config: x86_64_defconfig, then the corpus's options (ext4, 9p root, virtio, device mapper, quota, encryption, debug info, KASLR
# off), each appended and settled with `make oldconfig` (an option the version does not know is dropped). Into
# /opt/corpus/kernels/linux-<version>/ (bzImage, vmlinux, config). env.tsv rows (replaced, not appended):
#   linux@<version>   <version>  git:<commit>  <kernel folder>  <toolchain or host gcc>
#   toolchain@<suite> <gcc version>  <Release sha256>  <chroot folder>
# The pinned `linux` row is never touched. One line per step; full output in /opt/corpus/logs/.
set -eu
REBUILD=""
[ "${1:-}" = "--rebuild" ] && { REBUILD=1; shift; }
[ $# -ge 1 ] || { echo "usage: setup-older-kernel.sh [--rebuild] <version> [<suite>]"; exit 2; }
V="$1"; SUITE="${2:-}"
ROOT=/opt/corpus; GIT=$ROOT/src/linux.git; WT=$ROOT/src/linux-v$V; OUT=$ROOT/kernels/linux-$V; LOG=$ROOT/logs
UPSTREAM=https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git
MIRROR=http://archive.debian.org/debian
mkdir -p "$OUT" "$LOG" "$ROOT/src" "$ROOT/toolchains"
step() { echo "$(date +%H:%M:%S) $*"; }
env_row() {
  n="$1"; shift
  touch "$ROOT/env.tsv"
  grep -v "^$n	" "$ROOT/env.tsv" >"$ROOT/env.tsv.new" || true
  (IFS='	'; printf '%s\t%s\n' "$n" "$*") >>"$ROOT/env.tsv.new"
  mv "$ROOT/env.tsv.new" "$ROOT/env.tsv"
}

# --- source: the shared repository, the tag alone, a worktree
[ -d "$GIT" ] || { git init -q --bare "$GIT"; step "git: $GIT"; }
if ! git -C "$GIT" rev-parse -q --verify "refs/tags/v$V" >/dev/null; then
  step "git: fetching tag v$V (depth 1) from $UPSTREAM"
  git -C "$GIT" fetch -q --depth 1 "$UPSTREAM" "refs/tags/v$V:refs/tags/v$V" >"$LOG/k-$V-fetch.log" 2>&1
fi
COMMIT=$(git -C "$GIT" rev-parse "v$V^{commit}")
if [ ! -d "$WT" ]; then
  step "git: worktree $WT at v$V ($COMMIT)"
  git -C "$GIT" worktree add -q --detach "$WT" "v$V" >>"$LOG/k-$V-fetch.log" 2>&1
fi
[ "$(git -C "$WT" rev-parse HEAD)" = "$COMMIT" ] || { echo "$WT is not at v$V"; exit 1; }

# --- toolchain: a Debian chroot of the kernel's era, or the host
RUN="sh -c"; TOOL="host gcc $(gcc -dumpversion)"
if [ -n "$SUITE" ]; then
  TC=$ROOT/toolchains/debian-$SUITE
  if [ ! -x "$TC/usr/bin/gcc" ]; then
    command -v debootstrap >/dev/null || DEBIAN_FRONTEND=noninteractive apt-get install -y -q debootstrap >"$LOG/apt-debootstrap.log" 2>&1
    step "toolchain: debootstrap $SUITE from $MIRROR into $TC"
    rm -rf "$TC"   # a half-made chroot of an earlier failed run
    # The archived suites' signing keys have expired: the Release file is pinned by its SHA-256 below instead.
    debootstrap --variant=buildd --no-check-gpg --arch=amd64 \
      --include=bc,perl,flex,bison,libelf-dev,libssl-dev,cpio,xz-utils,kmod "$SUITE" "$TC" "$MIRROR" >"$LOG/tc-$SUITE.log" 2>&1 \
      || debootstrap --variant=buildd --no-check-gpg --arch=amd64 --include=bc,perl,cpio "$SUITE" "$TC" "$MIRROR" >>"$LOG/tc-$SUITE.log" 2>&1
    curl -fsSL -o "$TC/Release.pinned" "$MIRROR/dists/$SUITE/Release"
  fi
  REL=$(sha256sum "$TC/Release.pinned" | cut -d' ' -f1)
  GCCV=$(chroot "$TC" gcc -dumpversion)
  env_row "toolchain@$SUITE" "gcc $GCCV" "$REL" "$TC"
  TOOL="debian-$SUITE gcc $GCCV"
  mkdir -p "$TC/build"
  mountpoint -q "$TC/build" || mount --bind "$WT" "$TC/build"
  mountpoint -q "$TC/proc" || mount -t proc proc "$TC/proc"
  RUN="chroot $TC sh -c"
  B=/build
else
  B=$WT
fi

if [ -z "$REBUILD" ] && [ -f "$OUT/bzImage" ] && [ -f "$OUT/vmlinux" ]; then
  step "kernel $V already built in $OUT"
else
  step "configure ($TOOL)"
  git -C "$WT" clean -fdxq
  git -C "$WT" checkout -q -- .
  # Build fixes for 2.6 trees under GNU make 4 and GCC 4.9 (the worktree keeps them; `git -C <worktree> diff` shows them; no
  # file under fs/ changes): the top Makefile's mixed implicit and normal rules, and the vDSO's `-m elf_x86_64` linker flags,
  # which GCC 4.9 no longer passes through.
  if grep -q '^config %config:' "$WT/Makefile"; then
    sed -i 's/^config %config:/%config:/; s|^/ %/:|%/:|' "$WT/Makefile"
    [ -f "$WT/arch/x86/vdso/Makefile" ] && sed -i 's/-m elf_x86_64/-m64/g; s/-m elf_i386/-m32/g' "$WT/arch/x86/vdso/Makefile"
    # GCC 4.6+ drops static functions only the inline asm of the mutex fastpath calls: mark kernel/mutex.c's noinline ones used
    sed -i 's/^static \(.*\)noinline/static __used \1noinline/' "$WT/kernel/mutex.c"
    step "build fixes for make 4 / GCC 4.9 applied (Makefile, arch/x86/vdso/Makefile, kernel/mutex.c)"
  fi
  $RUN "cd $B && make -s x86_64_defconfig" >"$LOG/k-$V-config.log" 2>&1
  # Appended options win over defconfig's; oldconfig drops the ones this version lacks and asks nothing (yes "").
  cat >>"$WT/.config" <<'EOF'
CONFIG_EXT4_FS=y
CONFIG_EXT4DEV_COMPAT=y
CONFIG_EXT4_USE_FOR_EXT23=n
CONFIG_EXT4_FS_XATTR=y
CONFIG_EXT4_FS_POSIX_ACL=y
CONFIG_EXT4_FS_SECURITY=y
CONFIG_EXT4_ENCRYPTION=y
CONFIG_EXT2_FS=y
CONFIG_EXT3_FS=y
CONFIG_EXT3_FS_XATTR=y
CONFIG_JBD2=y
CONFIG_FS_ENCRYPTION=y
CONFIG_FS_VERITY=y
CONFIG_CRYPTO_SPECK=y
CONFIG_CRYPTO_XTS=y
CONFIG_CRYPTO_CTS=y
CONFIG_CRYPTO_AES=y
CONFIG_CRYPTO_SHA256=y
CONFIG_CRYPTO_SHA512=y
CONFIG_QUOTA=y
CONFIG_QFMT_V2=y
CONFIG_QUOTACTL=y
CONFIG_UNICODE=y
CONFIG_NET_9P=y
CONFIG_NET_9P_VIRTIO=y
CONFIG_9P_FS=y
CONFIG_9P_FS_POSIX_ACL=y
CONFIG_VIRTIO=y
CONFIG_VIRTIO_PCI=y
CONFIG_VIRTIO_PCI_LEGACY=y
CONFIG_VIRTIO_BLK=y
CONFIG_VIRTIO_RING=y
CONFIG_VIRTIO_CONSOLE=y
CONFIG_PARAVIRT=y
CONFIG_KVM_GUEST=y
CONFIG_KVM_CLOCK=y
CONFIG_BLK_DEV_LOOP=y
CONFIG_MD=y
CONFIG_BLK_DEV_DM=y
CONFIG_DM_LOG_WRITES=y
CONFIG_DM_FLAKEY=y
CONFIG_DM_SNAPSHOT=y
CONFIG_TMPFS=y
CONFIG_TMPFS_POSIX_ACL=y
CONFIG_DEVTMPFS=y
CONFIG_DEVTMPFS_MOUNT=y
CONFIG_TRANSPARENT_HUGEPAGE=y
CONFIG_SERIAL_8250=y
CONFIG_SERIAL_8250_CONSOLE=y
CONFIG_MAGIC_SYSRQ=y
CONFIG_DEBUG_INFO=y
CONFIG_DEBUG_INFO_BTF=n
CONFIG_RANDOMIZE_BASE=n
CONFIG_MODULES=y
CONFIG_MODULE_SIG=n
CONFIG_SYSTEM_TRUSTED_KEYRING=n
CONFIG_STACK_VALIDATION=n
CONFIG_UNWINDER_ORC=n
CONFIG_UNWINDER_FRAME_POINTER=y
CONFIG_RETPOLINE=n
CONFIG_WERROR=n
CONFIG_DRM=n
CONFIG_SOUND=n
CONFIG_USB_SUPPORT=n
CONFIG_WLAN=n
EOF
  $RUN "cd $B && yes '' | make oldconfig" >>"$LOG/k-$V-config.log" 2>&1
  step "build bzImage"
  $RUN "cd $B && make -j$(nproc) bzImage" >"$LOG/k-$V-build.log" 2>&1 || { grep -E -B3 -A3 "error|undefined reference" "$LOG/k-$V-build.log" | tail -30; echo "kernel $V: build failed ($LOG/k-$V-build.log)"; exit 1; }
  cp "$WT/arch/x86/boot/bzImage" "$OUT/bzImage"; cp "$WT/.config" "$OUT/config"; cp "$WT/vmlinux" "$OUT/vmlinux"
fi
[ -n "$SUITE" ] && { umount "$ROOT/toolchains/debian-$SUITE/build" 2>/dev/null || true; umount "$ROOT/toolchains/debian-$SUITE/proc" 2>/dev/null || true; }
env_row "linux@$V" "$V" "git:$COMMIT" "$OUT" "$TOOL"
step "done: $OUT/bzImage ($(stat -c %s "$OUT/bzImage") bytes); $(grep -c '=y' "$OUT/config") options =y"

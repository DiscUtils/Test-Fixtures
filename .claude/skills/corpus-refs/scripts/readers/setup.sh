#!/bin/sh
# Set up the three open-source ReFS readers (linux-refs, OpenReFS, forefst) in /opt/corpus/refs-readers/. Run as root in WSL:
#   wsl -d Ubuntu -u root -- sh setup.sh
# The readers are untrusted code: git fetches them here, and they are compiled and run only inside a QEMU guest without a
# network, whose root is its own debootstrap folder turned into a disk image. Nothing of theirs runs on the host.
# Rerunnable: sources, root folder and kernel are kept; the guest disk and the reader builds are made again.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
B=/opt/corpus/refs-readers
KVER=7.3
TAR=/opt/corpus/downloads/linux-$KVER/linux-$KVER.tar.xz
SUITE=noble
MIRROR=http://archive.ubuntu.com/ubuntu
mkdir -p $B/src $B/kernel $B/logs $B/disk
step() { echo "$(date +%H:%M:%S) $*"; }

fetch() {  # name url commit
  d=$B/src/$1
  [ -d $d/.git ] || git init -q $d
  [ "$(git -C $d rev-parse -q --verify HEAD 2>/dev/null || true)" = "$3" ] ||
    git -C $d -c core.hooksPath=/dev/null fetch -q --depth 1 $2 $3
  git -C $d -c core.hooksPath=/dev/null -c core.symlinks=false checkout -q -f $3
  step "source $1 $3"
}
fetch linux-refs https://github.com/nvaert1986/linux-refs a5c737231cc0e4dbe71614ac56674a33b1450c18
fetch openrefs https://github.com/unsound/openrefs dd041a07a00b1e5298e7a9d775ec7761cb788cb1
fetch forefst https://github.com/xbqt/forefst b6f90b5b10cf306f87d3ce4336baa68ba9ef21b0

if [ ! -f $B/rootfs.done ]; then
  step "debootstrap $SUITE"
  rm -rf $B/rootfs
  debootstrap --variant=minbase $SUITE $B/rootfs $MIRROR >$B/logs/debootstrap.log 2>&1
  # apt resolves the dependencies (debootstrap's --include does not); these are Ubuntu's own packages
  mount -t proc proc $B/rootfs/proc
  cp /etc/resolv.conf $B/rootfs/etc/resolv.conf
  rc=0
  { chroot $B/rootfs apt-get update -q &&
    chroot $B/rootfs env DEBIAN_FRONTEND=noninteractive apt-get install -y -q --no-install-recommends \
      build-essential pkg-config autoconf automake libtool libfuse3-dev fuse3 liblz4-dev libzstd-dev zlib1g-dev libssl-dev \
      libelf-dev flex bison bc kmod python3; } >>$B/logs/debootstrap.log 2>&1 || rc=$?
  umount $B/rootfs/proc
  [ $rc = 0 ] || { echo "apt failed: $B/logs/debootstrap.log"; exit 1; }
  rm -f $B/rootfs/etc/resolv.conf
  chroot $B/rootfs apt-get clean
  touch $B/rootfs.done
fi
step "root folder ready"

K=$B/kernel/linux-$KVER
if [ ! -f $B/kernel/done ]; then
  step "kernel: unpack and build (plain kernel.org source, no reader code)"
  [ -f $TAR ] || { echo "no $TAR"; exit 1; }
  grep -q "$(sha256sum $TAR | cut -d' ' -f1)" "$(dirname $TAR)/sha256sums.asc" || { echo "sha256 mismatch: $TAR"; exit 1; }
  rm -rf $K
  tar -xJf $TAR -C $B/kernel
  (
    cd $K
    make -s x86_64_defconfig
    make -s kvm_guest.config
    # everything built in; SQUASHFS_LZ4 and _ZSTD only to bring in the decompressors that refs.ko calls
    scripts/config -e MODULES -e MODULE_UNLOAD -e VIRTIO_PCI -e VIRTIO_BLK -e NET_9P -e NET_9P_VIRTIO -e 9P_FS \
      -e EXT4_FS -e FUSE_FS -e DEVTMPFS -e DEVTMPFS_MOUNT -e TMPFS -e MISC_FILESYSTEMS -e SQUASHFS -e SQUASHFS_LZ4 \
      -e SQUASHFS_ZSTD -e NLS_UTF8 -d DEBUG_INFO_BTF
    make -s olddefconfig
    ! grep -q '=m$' .config || sed -i 's/=m$/=y/' .config
    make -s olddefconfig
    make -j"$(nproc)" bzImage modules
  ) >$B/logs/kernel.log 2>&1 || { echo "kernel build failed: $B/logs/kernel.log"; exit 1; }
  cp $K/arch/x86/boot/bzImage $B/kernel/bzImage
  touch $B/kernel/done
fi
step "kernel ready"

if [ ! -f $B/disk/kbuild.img ] || [ $B/kernel/done -nt $B/disk/kbuild.img ]; then
  step "kernel tree image"
  rm -f $B/disk/kbuild.img
  mke2fs -q -F -t ext4 -d $K $B/disk/kbuild.img $(($(du -sm $K | cut -f1) * 13 / 10 + 200))M
fi

step "guest disk"
rm -rf $B/rootfs/build $B/rootfs/opt/refs
mkdir -p $B/rootfs/build $B/rootfs/opt/refs $B/rootfs/job $B/rootfs/kbuild
for n in linux-refs openrefs forefst; do
  mkdir $B/rootfs/build/$n
  git -C $B/src/$n archive HEAD | tar -x -C $B/rootfs/build/$n   # the pinned tree, without .git
done
rm -f $B/disk/root.img.new
mke2fs -q -F -t ext4 -d $B/rootfs $B/disk/root.img.new $(($(du -sm $B/rootfs | cut -f1) * 14 / 10 + 500))M
rm -rf $B/rootfs/build

step "build the readers in the guest"
JOB=$(mktemp -d $B/logs/job.XXXXXX)
cp "$here/guest-build.sh" $JOB/cmd.sh
timeout -s KILL 900 qemu-system-x86_64 -enable-kvm -cpu host -smp 4 -m 4G -nodefaults -display none -serial stdio \
  -nic none -no-reboot -kernel $B/kernel/bzImage \
  -append "console=ttyS0 quiet panic=-1 root=/dev/vda rw init=/bin/sh -- -c \"mount -t proc p /proc; mount -t 9p -o trans=virtio,version=9p2000.L job /job; exec sh /job/cmd.sh\"" \
  -drive file=$B/disk/root.img.new,format=raw,if=virtio \
  -drive file=$B/disk/kbuild.img,format=raw,if=virtio,readonly=on \
  -fsdev local,id=job,path=$JOB,security_model=mapped-xattr -device virtio-9p-pci,fsdev=job,mount_tag=job \
  >$B/logs/build-console.log 2>&1 </dev/null || true
for f in result build-linux-refs.log build-linux-refs-tools.log build-openrefs.log; do
  [ -f $JOB/$f ] && [ ! -L $JOB/$f ] && cp $JOB/$f $B/logs/$f || rm -f $B/logs/$f
done
rm -rf $JOB
[ -f $B/logs/result ] || { echo "the build guest did not finish: $B/logs/build-console.log"; exit 1; }
sed 's/^/  /' $B/logs/result
mv $B/disk/root.img.new $B/disk/root.img
step "done"

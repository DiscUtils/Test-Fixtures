#!/bin/sh
# Runs inside the build guest (setup.sh): compiles the three readers. Never run it on the host.
export PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/tmp
mount -t sysfs s /sys
mount -t devtmpfs d /dev 2>/dev/null
mount -t tmpfs t /tmp
mount -t ext4 -o ro /dev/vdb /kbuild
r=/job/result
cp -r /build/linux-refs /build/openrefs /build/forefst /opt/refs/
cd /opt/refs/linux-refs
if make -C /kbuild M=/opt/refs/linux-refs/fs/refs -j4 modules >/job/build-linux-refs.log 2>&1 && [ -f fs/refs/refs.ko ]
then echo "linux-refs module: built" >>$r; else echo "linux-refs module: FAILED" >>$r; fi
if make -C userspace -j4 tools >/job/build-linux-refs-tools.log 2>&1
then echo "linux-refs tools: built" >>$r; else echo "linux-refs tools: FAILED (the module does not need them)" >>$r; fi
cd /opt/refs/openrefs
if { ./autogen.sh && { [ -x configure ] || autoreconf -fi; } && { [ -f Makefile ] || ./configure; } &&
     ./configure --prefix=/opt/refs/openrefs-inst --disable-library && make -j4 && make install; } >/job/build-openrefs.log 2>&1
then echo "openrefs: built ($(ls /opt/refs/openrefs-inst/bin /opt/refs/openrefs-inst/sbin 2>/dev/null | tr '\n' ' '))" >>$r
else echo "openrefs: FAILED" >>$r; fi
if python3 -I -c 'import sys; sys.path.insert(0,"/opt/refs/forefst"); import forefst' >>$r 2>&1
then echo "forefst: imports" >>$r; else echo "forefst: FAILED" >>$r; fi
cd /
umount /kbuild
sync
mount -o remount,ro /
# The power-off takes the disks away while this shell still runs: wait with builtins only, so that nothing is loaded.
echo o >/proc/sysrq-trigger
while :; do :; done

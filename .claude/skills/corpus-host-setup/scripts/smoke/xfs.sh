# Guest job (run by ../smoke.sh): /dev/vda data (v5, then v4); /dev/vdb data with external log /dev/vdc and realtime /dev/vdd.
X=$(tool xfsprogs)/sbin
uname -r
ver xfsprogs $X/mkfs.xfs -V
ver xfsprogs $X/xfs_repair -V
printf 'hello\n' >/tmp/hello
$X/mkfs.xfs -q -f /dev/vda
mount -t xfs -o uquota,gquota,pquota /dev/vda /run/m
cp /tmp/hello /run/m/f
setfacl -m u:1000:rw /run/m/f; getfacl -n /run/m/f 2>/dev/null | grep -q '^user:1000:rw'
for q in u g p; do
  $X/xfs_quota -x -c "state -$q" /run/m >/tmp/q
  { grep -q 'Accounting: ON' /tmp/q && grep -q 'Enforcement: ON' /tmp/q; } || { echo "quota type $q is not on:"; cat /tmp/q; exit 1; }
done
$X/xfs_scrub -n /run/m >/tmp/scrub 2>&1 || { cat /tmp/scrub; exit 1; }
$X/xfs_io -x -c 'scrub probe' /run/m
$X/xfs_io -x -c 'repair probe' /run/m
umount /run/m
$X/xfs_repair -n /dev/vda >/tmp/rep 2>&1 || { cat /tmp/rep; exit 1; }
$X/mkfs.xfs -q -f -m crc=0 /dev/vda >/tmp/mk4 2>&1 || { cat /tmp/mk4; exit 1; }
mount -t xfs /dev/vda /run/m; cp /tmp/hello /run/m/f; umount /run/m
$X/xfs_repair -n /dev/vda >/tmp/rep 2>&1 || { cat /tmp/rep; exit 1; }
# ASCII-CI: a name is found in another case.
$X/mkfs.xfs -q -f -n version=ci /dev/vda >/tmp/mkci 2>&1 || { cat /tmp/mkci; exit 1; }
mount -t xfs /dev/vda /run/m
$X/xfs_info /run/m | grep -q 'ascii-ci=1'
cp /tmp/hello /run/m/MixedCase; cmp /tmp/hello /run/m/mixedcase
umount /run/m
$X/xfs_repair -n /dev/vda >/tmp/rep 2>&1 || { cat /tmp/rep; exit 1; }
# Zoned realtime on sequential zones: a memory-backed null_blk, 16 zones of 64 MiB with 48 MiB capacity, none conventional.
mount -t devtmpfs dev /dev
mount -t configfs none /sys/kernel/config
n=/sys/kernel/config/nullb/zoned0
mkdir $n
for kv in blocksize=4096 size=1024 memory_backed=1 zoned=1 zone_size=64 zone_capacity=48 zone_nr_conv=0 power=1; do
  echo ${kv#*=} >$n/${kv%=*}
done
Z=/dev/zoned0; [ -b $Z ] || Z=/dev/nullb$(cat $n/index)
[ "$(cat /sys/block/${Z#/dev/}/queue/zoned)" = host-managed ]
$X/mkfs.xfs -q -f -d rtinherit=1 -r rtdev=$Z /dev/vda >/tmp/mkz 2>&1 || { cat /tmp/mkz; exit 1; }
mount -t xfs -o rtdev=$Z /dev/vda /run/m
# sb_features_incompat: ZONED (0x200) and ZONE_GAPS (0x400, capacity below zone size)
f=$($X/xfs_db -r -c 'sb 0' -c 'p features_incompat' /dev/vda); f=${f##* }
[ $((f & 0x600)) = $((0x600)) ] || { echo "not a zoned filesystem with zone gaps: features_incompat $f"; exit 1; }
dd if=/dev/urandom of=/tmp/big bs=64k count=16 status=none
cp /tmp/big /run/m/z; sync; umount /run/m
mount -t xfs -o ro,rtdev=$Z /dev/vda /run/m; cmp /tmp/big /run/m/z; umount /run/m
$X/xfs_repair -n -r $Z /dev/vda >/tmp/rep 2>&1 || { cat /tmp/rep; exit 1; }
# The zoned loop device (zones kept as files) is there too.
mkdir -p /tmp/zl/0
echo "add id=0,capacity_mb=256,zone_size_mb=64,zone_capacity_mb=48,conv_zones=0,base_dir=/tmp/zl" >/dev/zloop-control
[ "$(cat /sys/block/zloop0/queue/zoned)" = host-managed ]
echo "remove id=0" >/dev/zloop-control
$X/mkfs.xfs -q -f -l logdev=/dev/vdc -r rtdev=/dev/vdd -d rtinherit=1 /dev/vdb
mount -t xfs -o logdev=/dev/vdc,rtdev=/dev/vdd /dev/vdb /run/m
dd if=/dev/urandom of=/tmp/big bs=64k count=16 status=none
cp /tmp/big /run/m/rt; sync
$X/xfs_io -r -c 'lsattr -v' /run/m/rt | grep -q realtime
umount /run/m
mount -t xfs -o ro,logdev=/dev/vdc,rtdev=/dev/vdd /dev/vdb /run/m; cmp /tmp/big /run/m/rt; umount /run/m
$X/xfs_repair -n -l /dev/vdc -r /dev/vdd /dev/vdb >/tmp/rep 2>&1 || { cat /tmp/rep; exit 1; }
echo "SMOKE-OK xfs: v5 (quota, ACL, scrub/repair ioctls), v4, ASCII-CI, external log + realtime, zoned realtime on null_blk; zloop present; xfs_repair -n clean"

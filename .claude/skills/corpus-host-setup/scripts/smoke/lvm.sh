# Guest job (run by ../smoke.sh): two PVs (/dev/vda, /dev/vdb) with a thin pool and thin LV, a cached LV and a RAID1 LV; a VDO
# volume on a third (/dev/vdc). thin_check and cache_check must pass the pool's and the cache's metadata and refuse a damaged copy.
L=$(tool lvm2)/sbin
TP=$(tool thin-provisioning-tools)/bin
VD=$(tool vdo)/bin
E=$(awk -F'\t' '$1 == "e2fsprogs" { print $3 }' /opt/corpus/env.tsv)/sbin
uname -r
ver lvm2 $L/lvm version
ver thin-provisioning-tools $TP/thin_check -V
ver thin-provisioning-tools $TP/cache_check -V
ver vdo $VD/vdoformat --version
mount -t devtmpfs dev /dev
export LVM_SYSTEM_DIR=/run/lvmetc
mkdir -p $LVM_SYSTEM_DIR /run/lock/lvm
cat >$LVM_SYSTEM_DIR/lvm.conf <<CONF
devices { use_devicesfile=0 obtain_device_list_from_udev=0 filter=["a|^/dev/vd|","r|.*|"] }
activation { udev_sync=0 udev_rules=0 monitoring=0 }
backup { backup=0 archive=0 }
CONF
$L/pvcreate -qq /dev/vda /dev/vdb
$L/vgcreate -qq vg /dev/vda /dev/vdb
t=" $($L/dmsetup targets | awk '{print $1}' | tr '\n' ' ') "
for n in linear striped error snapshot mirror thin thin-pool cache writecache raid integrity vdo zero flakey; do
  case "$t" in *" $n "*) ;; *) echo "no dm target $n in:$t"; exit 1 ;; esac
done
$L/lvcreate -qq --type thin-pool -L 16M -n pool vg
$L/lvcreate -qq -V 24M --thinpool vg/pool -n thin
$L/lvcreate -qq -L 16M -n cached vg /dev/vda
$L/lvcreate -qq --type cache-pool -L 16M -n cpool vg /dev/vdb
$L/lvconvert -qq -y --type cache --cachepool vg/cpool vg/cached
$L/lvcreate -qq -y --type raid1 -m 1 -L 8M -n mirrored vg
for i in $(seq 1 60); do [ "$($L/lvs --noheadings -o sync_percent vg/mirrored | tr -d ' ')" = 100.00 ] && break; sleep 1; done
[ "$($L/lvs --noheadings -o sync_percent vg/mirrored | tr -d ' ')" = 100.00 ] || { echo "raid1 not in sync after 60 s"; exit 1; }
printf 'hello\n' >/tmp/hello
for v in thin cached mirrored; do
  $E/mke2fs -q -t ext4 /dev/vg/$v
  mount /dev/vg/$v /run/m; cp /tmp/hello /run/m/f; umount /run/m
done
$L/vgchange -qq -an vg
$L/vgchange -ay -vvvv vg >/tmp/act 2>&1 || { tail -20 /tmp/act; exit 1; }
# lvm2 itself runs both checkers on activation, with the flag its configure chose for this version of them.
for c in thin_check cache_check; do
  grep -q "Executing.*$TP/$c .*--clear-needs-check-flag" /tmp/act || { echo "activation did not run $c:"; grep -m5 "$c" /tmp/act; exit 1; }
done
for v in thin cached mirrored; do
  mount -o ro /dev/vg/$v /run/m; cmp /tmp/hello /run/m/f; umount /run/m
  $E/e2fsck -fn /dev/vg/$v >/dev/null 2>&1
done
$L/lvs -a --noheadings -o lv_name,segtype vg
$L/vgck vg
$L/pvck /dev/vda >/dev/null
$L/vgchange -qq -an vg
# The metadata of the inactive pool and cache, activated alone (component activation, read-only).
for m in "thin_check pool_tmeta" "cache_check cpool_cpool_cmeta"; do
    set -- $m
    $L/lvchange -qq -y -ay vg/$2
    $TP/$1 /dev/vg/$2 >/tmp/check 2>&1 || { echo "$1 refuses clean metadata:"; cat /tmp/check; exit 1; }
    dd if=/dev/vg/$2 of=/tmp/$2 bs=1M status=none
    $L/lvchange -qq -an vg/$2
    # 16 bytes of the superblock (block 0) overwritten: its checksum no longer matches
    printf 'XXXXXXXXXXXXXXXX' | dd of=/tmp/$2 bs=1 seek=64 conv=notrunc status=none
    rc=0; $TP/$1 /tmp/$2 >/tmp/check 2>&1 || rc=$?
    [ $rc != 0 ] || { echo "$1 accepts damaged metadata"; exit 1; }
    echo "$1: clean passes, damaged exits $rc: $(grep -v '^$' /tmp/check | tail -1)"
done
# VDO: the smallest slab and index settings; the pool's size is mostly the UDS index, which stays sparse on the host.
$L/pvcreate -qq /dev/vdc
$L/vgcreate -qq vg2 /dev/vdc
$L/lvcreate -qq -y --type vdo -L 5G -V 64M --vdosettings 'vdo_slab_size_mb=128 vdo_index_memory_size_mb=256' -n vdov vg2/vpool
$E/mke2fs -q -t ext4 /dev/vg2/vdov
mount /dev/vg2/vdov /run/m; cp /tmp/hello /run/m/f; umount /run/m
$L/vgchange -qq -an vg2
$L/vgchange -qq -ay vg2
mount -o ro /dev/vg2/vdov /run/m; cmp /tmp/hello /run/m/f; umount /run/m
$L/vgchange -qq -an vg2
echo "SMOKE-OK lvm: thin, cache, raid1, VDO written and re-activated, vgck+pvck clean, all dm targets present; activation runs thin_check+cache_check, which pass the metadata and refuse a damaged copy"

ID = 'UDF-INV-DIRECTORY-018'; ELEMENT = 0
# the record's base, UDF-FID-001, with its build step: 69 nested directories of 14-character names
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw img.img /mnt
touch /mnt/file1 /mnt/file2; mkdir /mnt/dir1
p=/mnt
for n in $(seq 69); do p="$p/$(printf 'd%013d' "$n")"; mkdir "$p"; done
sync; umount /mnt
'''
BASE = 'fresh image'; CHECKSUM = 'recompute'
EDITS = [dict(at='fsd', offset=28, size=2, value=2, old=3),
         dict(at='fsd', offset=30, size=2, value=2, old=3)]

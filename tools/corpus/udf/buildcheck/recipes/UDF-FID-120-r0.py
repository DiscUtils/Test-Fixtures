CASE = 'UDF-FID-120'; ROUTE = 0
WRITER = ('linux@5.17',)
# The route's field edit: Linux first makes a deleted last FID "abcdefg" (48 bytes) in the in-ICB root; the shell edit
# then gives it lengthOfImpUse 4 and lengthFileIdent 4 (same 48 bytes) and redoes both descriptor CRCs.
# "ZZZZZZZZZ" (10-byte identifier) gives the same entry length with no padding: with padding, the second udf_write_fi
# of the create zeroes bytes at 38 + its length, inside the displaced name. NOT CHECKED that the reader accepts the CRC.
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop img.img /mnt
: >/mnt/abcdefg; sync; rm /mnt/abcdefg; sync; umount /mnt
get() { od -An -v -tu1 -j$1 -N$2 img.img; }
put() { o=$1; shift; for v in "$@"; do printf "\\$(printf %03o $v)"; done | dd of=img.img bs=1 seek=$o conv=notrunc 2>/dev/null; }
retag() {
  set -- $1 $(get $(($1+10)) 2); t=$1; n=$(($2+$3*256)); c=0
  for b in $(get $((t+16)) $n); do
    c=$((c ^ (b<<8))); k=0
    while [ $k -lt 8 ]; do
      if [ $((c & 32768)) -ne 0 ]; then c=$((((c<<1) ^ 4129) & 65535)); else c=$(((c<<1) & 65535)); fi
      k=$((k+1))
    done
  done
  put $((t+8)) $((c & 255)) $((c >> 8))
  s=0; i=0; for b in $(get $t 16); do [ $i -eq 4 ] || s=$((s+b)); i=$((i+1)); done
  put $((t+4)) $((s & 255))
}
p=$(grep -abo abcdefg img.img | head -n 1 | cut -d: -f1)
f=$((p-39))
put $((f+19)) 4
put $((f+36)) 4 0
put $((f+42)) 8
retag $f
retag $((f/512*512))
mount -t udf -o loop img.img /mnt
: >/mnt/ZZZZZZZZZ; sync; umount /mnt
'''
# root EFE header 216; the parent FID (40 bytes) puts the reused FID at directory offset 40 (absolute 256)
NAME = b'\x08ZZZZZZZZZ'
CHECKS = [
    ('fe:/', 0, 2, 266),
    ('fe:/', 34, 2, ('mask', 7, 3)),
    ('fe:/', 256, 2, 257),
    ('fe:/', 274, 1, ('mask', 4, 0)),              # reused, no longer deleted
    ('fe:/', 275, 1, 10),                           # lengthFileIdent
    ('fe:/', 292, 2, 0),                           # lengthOfImpUse reads 0
    ('fe:/', 294, 10, ('ne', int.from_bytes(NAME, 'little'))),   # stale bytes at offset 38
    ('fe:/', 298, 10, NAME),                        # name stored at 38 + old lengthOfImpUse 4
]

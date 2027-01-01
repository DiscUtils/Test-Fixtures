CASE = 'UDF-DMG-SPACE-004'; ROUTE = 0
WRITER = ('linux@5.0',)
# Choices: 4 MiB volume at 512-byte blocks, image then enlarged to 5 MiB; up to 16 bitmap bytes (128 blocks) past the end.
# The partition blocks past the end overlie the descriptors behind the partition.
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS --media-type=hd --space=unallocbitmap img.img
truncate -s 5M img.img

rd() { od -v -An -tu1 -j "$1" -N "$2" img.img; }
le() { v=0; m=1; for b in $(rd $1 $2); do v=$((v + b*m)); m=$((m*256)); done; echo $v; }
wr() {  # offset value nbytes
  v=$2; k=0
  while [ $k -lt $3 ]; do
    printf "\\$(printf %o $((v & 255)))" | dd of=img.img bs=1 seek=$(($1+k)) conv=notrunc 2>/dev/null
    v=$((v >> 8)); k=$((k+1))
  done
}
fixtag() {  # byte offset of a descriptor: CRC over descCRCLength bytes, then the tag checksum
  len=$(le $(($1+10)) 2); c=0
  for b in $(rd $(($1+16)) $len); do
    c=$((c ^ (b << 8))); k=0
    while [ $k -lt 8 ]; do
      if [ $((c & 32768)) -ne 0 ]; then c=$((((c << 1) ^ 4129) & 65535)); else c=$(((c << 1) & 65535)); fi
      k=$((k+1))
    done
  done
  wr $(($1+8)) $c 2
  s=0; n=0
  for b in $(rd $1 16); do if [ $n -ne 4 ]; then s=$((s+b)); fi; n=$((n+1)); done
  wr $(($1+4)) $((s & 255)) 1
}
vds() {  # block of the main sequence descriptor with tag $1
  n=$(le $((256*512+20)) 4); k=0
  while [ $k -lt 16 ]; do
    if [ $(le $(((n+k)*512)) 2) -eq $1 ]; then echo $((n+k)); return 0; fi
    k=$((k+1))
  done
  return 1
}
p=$(($(vds 5)*512))
start=$(le $((p+188)) 4); plen=$(le $((p+192)) 4)
sbd=$(((start + $(le $((p+68)) 4))*512))
size=$(le $((p+64)) 4); n=$(le $((sbd+20)) 4)
extra=$((size - 24 - n)); if [ $extra -gt 16 ]; then extra=16; fi
[ $extra -gt 0 ]
j=0; while [ $j -lt $extra ]; do wr $((sbd+24+n+j)) 255 1; j=$((j+1)); done
wr $((sbd+16)) $((plen + extra*8)) 4
wr $((sbd+20)) $((n + extra)) 4
fixtag $sbd
mount -t udf -o loop img.img /mnt
head -c 4096 /dev/zero | tr '\0' A >/mnt/f; sync
dd if=/dev/zero bs=4096 >>/mnt/f 2>/dev/null || :
sync; umount /mnt
'''

def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')

# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def plen(i):
    return le(i.get('pd'), 192)
def past(i):
    return [a for a in i.ads(*i.lookup('/f')) if a[1] == 0 and a[4] + -(-a[2] // i.bs) > plen(i)]
CHECKS = [
    ok(lambda i: le(i.get('sbd'), 16) > plen(i)),       # the bitmap has bits past the partition end
    ok(lambda i: len(past(i)) > 0),                     # file data at or past partitionLength
    ('fe:/f', 0, 2, 266),
    ('data:/f', 0, 4096, b'A' * 4096),
]

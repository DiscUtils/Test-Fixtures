CASE = 'UDF-UNIQUE-095'; ROUTE = 0
WRITER = ('linux@5.0',)
# Base UDF-LVID-003 (mkudffs default, main LVD integritySeqExt length 0), 4 MiB is a choice
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS img.img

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
lvd=$(($(vds 6)*512))
wr $((lvd+432)) 0 4
fixtag $lvd
mount -t udf -o loop img.img /mnt
echo hello >/mnt/f; sync; umount /mnt
'''
CHECKS = [
    ('lvd', 432, 4, 0),                       # no integrity descriptor
    ('fe:/f', 0, 2, 261),                     # Linux 5.0 without an LVID takes revision 0: File Entry
    ('fe:/f', 160, 8, 0),                     # uniqueID
    ('data:/f', 0, 6, b'hello\n'),
]

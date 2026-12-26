CASE = 'UDF-STREAM-095'; ROUTE = 0
WRITER = ('linux@5.0',)
# Base UDF-STREAM-013 (mkudffs default, then the root EFE's streamDirectoryICB set), 4 MiB is a choice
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
start=$(le $(($(vds 5)*512+188)) 4)
fsd=$(((start + $(le $(($(vds 6)*512+252)) 4))*512))
root=$(((start + $(le $((fsd+404)) 4))*512))
wr $((root+152)) 512 4
wr $((root+156)) $(le $((fsd+468)) 4) 4
wr $((root+160)) 0 2
fixtag $root
mount -t udf -o loop img.img /mnt
echo hello >/mnt/f; sync; umount /mnt
'''

def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')

# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def sdir(i):
    return le(i.get('fsd'), 468)
def used(i):
    p = i.get('pd')
    b = i.block(le(p, 188) + le(p, 68) + (24 + sdir(i) // 8) // i.bs)
    return not b[(24 + sdir(i) // 8) % i.bs] >> (sdir(i) % 8) & 1
CHECKS = [
    ('fe:/', 0, 2, 266),
    ('fe:/', 152, 16, bytes(16)),             # streamDirectoryICB lost
    ('fe:/', 64, 8, lambda i: i.get('fe:/')[56:64]),     # objectSize = informationLength
    ('fsd', 464, 4, ('ne', 0)),               # the FSD still references the system stream directory
    ok(used),                                 # its block stays allocated
    ('data:/f', 0, 6, b'hello\n'),
]

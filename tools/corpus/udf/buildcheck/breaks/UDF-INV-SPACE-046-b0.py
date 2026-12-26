ID = 'UDF-INV-SPACE-046'; ELEMENT = 0
BASE = 'UDF-STREAM-016-r0'; CHECKSUM = 'recompute'
GUEST = r'''
$MKUDFFS --new-file --media-type=cdrw --udfrev=0x0201 img.img 4096
mount -t udf -o loop img.img /mnt
touch /mnt/f; sync; umount /mnt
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
  n=$(le $((256*2048+20)) 4); k=0
  while [ $k -lt 16 ]; do
    if [ $(le $(((n+k)*2048)) 2) -eq $1 ]; then echo $((n+k)); return 0; fi
    k=$((k+1))
  done
  return 1
}
start=$(le $(($(vds 5)*2048+188)) 4)
fsd=$(((start + $(le $(($(vds 6)*2048+252)) 4))*2048))
sd=$(((start + $(le $((fsd+468)) 4))*2048))
fid=$((sd+216+40))        # the NAS FID, renamed to the mapping stream
wr $((fid+19)) 28 1
printf '\010*UDF Unique ID Mapping Data' | dd of=img.img bs=1 seek=$((fid+38)) conv=notrunc 2>/dev/null
wr $((fid+10)) 52 2
fixtag $fid
fixtag $sd
'''
EDITS = [dict(at='fe:$sys/*UDF Unique ID Mapping Data', offset=34, size=2, value=lambda v: v.num('fe:$sys/*UDF Unique ID Mapping Data', 34, 2) & ~7 | 3),
         dict(at='fe:$sys/*UDF Unique ID Mapping Data', offset=56, size=8, value=64, old=0),
         dict(at='fe:$sys/*UDF Unique ID Mapping Data', offset=64, size=8, value=64),
         dict(at='fe:$sys/*UDF Unique ID Mapping Data', offset=212, size=4, value=64, old=0),
         dict(at='fe:$sys/*UDF Unique ID Mapping Data', offset=10, size=2, value=264),
         dict(at='fe:$sys/*UDF Unique ID Mapping Data+216', offset=36, size=4, value=1),
         dict(at='fe:$sys/*UDF Unique ID Mapping Data+216', offset=48, size=4, value=lambda v: v.num('fid:/f', 32, 4)),
         dict(at='fe:$sys/*UDF Unique ID Mapping Data+216', offset=52, size=4, value=lambda v: v.num('fsd', 404, 4)),
         dict(at='fe:$sys/*UDF Unique ID Mapping Data+216', offset=56, size=4, value=lambda v: v.num('fid:/f', 24, 4) + 1),
         dict(at='fe:$sys/*UDF Unique ID Mapping Data+216', offset=60, size=2, value=lambda v: v.num('fsd', 408, 2), same_ok='the root ICB is in partition 0, as is f: may equal the zero bytes there'),
         dict(at='fe:$sys/*UDF Unique ID Mapping Data+216', offset=62, size=2, value=lambda v: v.num('fid:/f', 28, 2), same_ok='the root ICB is in partition 0, as is f: may equal the zero bytes there')]
NOTE = 'own GUEST: the base of the record plus the empty file f in the root that its how asks for'

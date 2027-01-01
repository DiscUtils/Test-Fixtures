# era: the record notes give about v4.5..v5.11; no 5.2 kernel here, 5.0 is inside the range
CASE = 'UDF-DMG-EXTENT-021'; ROUTE = 0
WRITER = ('linux@5.0',)
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=2048 --media-type=hd --udfrev=0x0150 img.img
mount -t udf -o loop,longad,noadinicb img.img /mnt
i=1                                         # one recorded block, one hole: every descriptor stays its own
while [ $i -lt 250 ]; do
  dd if=/dev/zero of=/mnt/f bs=2048 count=1 seek=$i conv=notrunc 2>/dev/null
  i=$((i+2))
done
sync
truncate -s 237568 /mnt/f; sync              # 116 long_ads: what the ICB holds before the continuation
dd if=/dev/zero of=/mnt/f bs=2048 seek=116 count=1 conv=notrunc 2>/dev/null
sync; umount /mnt
'''
def claim(cond):
    # the FE/EFE tag identifier when cond holds, else a value that never matches (expected 'adde' in a failure)
    return ('fe:/f', 0, 2, lambda i: int.from_bytes(i.get('fe:/f')[0:2], 'little') if cond(i) else 0xDEAD)
def ads(i):
    # (raw, type, length, partition, block) of /f
    return i.ads(*i.lookup('f'))
def icb(i):
    # raw descriptors of the ICB only (L_AD bytes, AED pointers not followed): (type, length, block)
    fe = i.get('fe:/f'); base, lea, lad = i.lens(fe); a = fe[base + lea:base + lea + lad]
    size = 8 if fe[34] & 7 == 0 else 16
    w = [(int.from_bytes(a[o:o + 4], 'little'), int.from_bytes(a[o + 4:o + 8], 'little')) for o in range(0, len(a) - size + 1, size)]
    return [(x >> 30, x & 0x3FFFFFFF, b) for x, b in w]
def pstart(i):
    return int.from_bytes(i.get('pd')[188:192], 'little')
def ptr(i):
    return [b for t, l, b in icb(i) if t == 3][0]
def aed(i):
    return i.block(pstart(i) + ptr(i)) if any(t == 3 for t, l, b in icb(i)) else bytes(24)
CHECKS = [
    claim(lambda i: aed(i)[0:2] == (258).to_bytes(2, 'little')),
    claim(lambda i: int.from_bytes(aed(i)[12:16], 'little') != ptr(i)),           # tagLocation overwritten ...
    claim(lambda i: int.from_bytes(aed(i)[12:16], 'little') == [b for t, l, b in icb(i) if t == 0][-1]),   # ... with the last extent's block
    # bytes 8..11 also took the extent's length, but udf_update_tag then writes descCRC and descCRCLength there again
]

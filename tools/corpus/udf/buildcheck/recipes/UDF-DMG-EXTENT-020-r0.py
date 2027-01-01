CASE = 'UDF-DMG-EXTENT-020'; ROUTE = 0
WRITER = ('linux@4.4',)
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=2048 --media-type=hd --udfrev=0x0150 img.img
mount -t udf -o loop,shortad,noadinicb img.img /mnt
i=0                                         # one recorded block, one hole: every descriptor stays its own
while [ $i -lt 250 ]; do
  dd if=/dev/zero of=/mnt/f bs=2048 count=1 seek=$i conv=notrunc 2>/dev/null
  i=$((i+2))
done
sync
truncate -s 477184 /mnt/f; sync              # 233 extents: what the ICB held before the continuation; AED empty
dd if=/dev/zero of=/mnt/f bs=2048 seek=235 count=1 conv=notrunc 2>/dev/null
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
def orphan(i):
    # an AED marked allocated that no type 3 descriptor of the file names
    named = [b for t, l, b in icb(i) if t == 3]
    p = i.get('pd'); start = pstart(i)
    bm = (start + int.from_bytes(p[68:72], 'little')) * i.bs + 24
    for n in range(int.from_bytes(p[192:196], 'little')):
        b = i.d[(start + n) * i.bs:(start + n + 1) * i.bs]
        if n not in named and i.tag_ok(b, 258) and int.from_bytes(b[12:16], 'little') == n and not i.d[bm + n // 8] >> (n % 8) & 1:
            return True
    return False
def last_aed(i):
    # the AED the last ICB slot points to
    return i.pblock(0, int.from_bytes(i.get('fe:/f')[2044:2048], 'little'))
CHECKS = [
    ('fe:/f', 168, 4, 0),
    ('fe:/f', 172, 4, 1888),                                                      # 236 short_ads, 1872 bytes of room
    ('fe:/f', 2040, 4, ('mask', 0xC0000000, 0xC0000000)),                         # the last slot: a pointer
    claim(lambda i: i.tag_ok(last_aed(i), 258) and int.from_bytes(last_aed(i)[20:24], 'little') == 16),   # to the new AED: hole and block
    claim(orphan),                                                                # the old AED allocated, unreferenced
]

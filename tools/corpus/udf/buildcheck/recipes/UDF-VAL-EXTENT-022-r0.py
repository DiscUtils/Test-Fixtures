# How the type 1 extent gets last in the ICB with an empty AED behind it: with /f held open (preallocation kept), blocks
# 1, 3, ... 233 give 235 descriptors, 233 in the ICB and the last block and its preallocation in the AED. Filling the
# hole at block 4 merges three descriptors into one; the list moves up two and the AED is left empty.
CASE = 'UDF-VAL-EXTENT-022'; ROUTE = 0
WRITER = ('linux@5.17',)
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=2048 --media-type=hd --udfrev=0x0150 img.img
mount -t udf -o loop,shortad,noadinicb img.img /mnt
exec 3>/mnt/f; i=1
while [ $i -lt 233 ]; do
  dd if=/dev/zero of=/mnt/f bs=2048 count=1 seek=$i conv=notrunc 2>/dev/null
  i=$((i+2))
done
dd if=/dev/zero of=/mnt/f bs=1 count=100 seek=$((233*2048)) conv=notrunc 2>/dev/null    # size not a block multiple
dd if=/dev/zero of=/mnt/f bs=2048 count=1 seek=4 conv=notrunc 2>/dev/null
exec 3>&-                                    # the last close discards the preallocation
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
def found(i):
    for n in range(i.nblocks):
        b = i.block(n)
        if i.tag_ok(b, 258) and b[20:24] == b'\xf8\xff\xff\xff':
            return True
    return False
CHECKS = [
    claim(lambda i: found(i)),                                  # an AED with lengthAllocDescs 0xFFFFFFF8
    claim(lambda i: any(t == 1 for t, l, b in icb(i))),         # the preallocated extent stays listed
]

CASE = 'UDF-VAL-EXTENT-017'; ROUTE = 0
WRITER = ('linux@2.6.12',)
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=2048 img.img
'''
JOB = '''
mount @D1 /mnt udf noadinicb
create /mnt/f
sync
truncate /mnt/f 10240   # several blocks (5)
sync
umount /mnt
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
CHECKS = [
    ('fe:/f', 56, 8, 10240),
    # not a correct list: anything but a single hole of 10240 bytes
    claim(lambda i: [(t, l, b) for t, l, b in icb(i) if l] != [(2, 10240, 0)]),
]

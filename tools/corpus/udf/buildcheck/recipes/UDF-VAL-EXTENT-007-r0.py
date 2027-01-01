CASE = 'UDF-VAL-EXTENT-007'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --media-type=hd img.img
mount -t udf -o loop,noadinicb,shortad img.img /mnt
head -c 512 /dev/zero | tr '\\0' A >chunk
i=0; while [ $i -lt 38 ]; do cat chunk >>/mnt/a; cat chunk >>/mnt/b; i=$((i+1)); done
sync; umount /mnt
'''
def aed(i, path, n):
    a = i.ads(*i.lookup(path))[n]
    return i.pblock(a[3], a[4])
def num(b, o, s):
    return int.from_bytes(b[o:o + s], 'little')
# a claim on an AED field has no locator: compared against the anchor's tag (2) when it holds, 0 when not
def holds(c):
    return 2 if c else 0
CHECKS = [
    ('fe:/a', 0, 2, 266),
    ('fe:/a', 34, 2, ('mask', 7, 0)),
    ('fe:/a', 56, 8, 38 * 512),
    ('fe:/a', 212, 4, 37 * 8),              # 36 data ADs + the type-3 AD
    ('nads:/a', 0, 4, 39),                  # 38 extents + the pointer
    ('ad:/a:36', 0, 4, 0xC0000000 | 512),
    ('avdp', 0, 2, lambda i: holds(num(aed(i, '/a', 36), 0, 2) == 258)),
    ('avdp', 0, 2, lambda i: holds(num(aed(i, '/a', 36), 20, 4) == 16)),      # 2 ADs in the AED
    ('data:/a', 0, 38 * 512, b'A' * (38 * 512)),
]

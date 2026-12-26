CASE = 'UDF-AD-033'; ROUTE = 0
# 235 extents, the smallest that overflows the 234 slots of the FE
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 --blocksize=2048 img.img
mount -t udf -o loop,nostrict,shortad img.img /mnt
head -c 2048 /dev/zero | tr '\\0' A >chunk
i=0; while [ $i -lt 235 ]; do cat chunk >>/mnt/f; cat chunk >>/mnt/filler; i=$((i+1)); done
rm /mnt/filler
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
    ('fe:/f', 0, 2, 261),
    ('fe:/f', 34, 2, ('mask', 7, 0)),
    ('fe:/f', 56, 8, 235 * 2048),
    ('fe:/f', 172, 4, 234 * 8),
    ('nads:/f', 0, 4, 236),
    ('ad:/f:233', 0, 4, 0xC0000000 | 2048),
    ('avdp', 0, 2, lambda i: holds(num(aed(i, '/f', 233), 0, 2) == 258)),
    # previousAllocExtLocation = block of the FE (the ICB location in /f's FID), non-zero
    ('fid:/f', 24, 4, lambda i: aed(i, '/f', 233)[16:20]),
    ('fid:/f', 24, 4, ('ne', 0)),
]

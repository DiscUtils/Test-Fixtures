CASE = 'UDF-AD-034'; ROUTE = 1
# 230 extents: more than the 229 slots of the EFE
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0201 --blocksize=2048 img.img
mount -t udf -o loop,shortad img.img /mnt
head -c 2048 /dev/zero | tr '\\0' A >chunk
i=0; while [ $i -lt 230 ]; do cat chunk >>/mnt/f; cat chunk >>/mnt/filler; i=$((i+1)); done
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
    ('fe:/f', 0, 2, 266),
    ('fe:/f', 34, 2, ('mask', 7, 0)),
    ('fe:/f', 56, 8, 230 * 2048),
    ('ad:/f:228', 0, 4, 0xC0000000 | 2048),
    ('avdp', 0, 2, lambda i: holds(num(aed(i, '/f', 228), 0, 2) == 258)),
    ('avdp', 0, 2, lambda i: holds(num(aed(i, '/f', 228), 2, 2) == 3)),     # descVersion
    ('avdp', 0, 2, lambda i: holds(num(aed(i, '/f', 228), 10, 2) == 8 + num(aed(i, '/f', 228), 20, 4))),
]

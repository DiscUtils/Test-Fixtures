CASE = 'UDF-VAL-DIR-014'; ROUTE = 0
GUEST = """
truncate -s 8M img.img; $MKUDFFS --blocksize=2048 --ad=short img.img
mount -t udf -o rw,loop img.img /mnt
for i in $(seq -w 1 44); do : >/mnt/f$i; done
: >/mnt/nnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnn
: >/mnt/g; sync; umount /mnt
"""
def count(i):
    fe, ref = i.lookup('/')
    return len(list(i.fids(fe, ref)))
CHECKS = [
    ('fe:/', 34, 2, ('mask', 7, 0)),
    ('fidpos:/f01', 0, 8, 40),
    ('fid:/f01', 19, 1, 4),
    ('fidpos:/nnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnn', 0, 8, 1976),
    ('fid:/nnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnn', 19, 1, 34),   # 72-byte FID ends at 2048
    ('fidpos:/g', 0, 8, 2048),                # next FID at offset 0 of block 2
    ('fe:/', 56, 8, 2088),
    ('fe:/', 56, 8, lambda i: 2088 if count(i) == 47 else count(i)),   # 47 FIDs
]

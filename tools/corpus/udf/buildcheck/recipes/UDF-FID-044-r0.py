CASE = 'UDF-FID-044'; ROUTE = 0
GUEST = """
truncate -s 4M img.img; $MKUDFFS --ad=short --blocksize=2048 img.img
mount -t udf -o rw,loop img.img /mnt
: >/mnt/f01; : >/mnt/f02; : >/mnt/f03; sync; umount /mnt
"""
def size(i):
    return int.from_bytes(i.get('fe:/')[56:64], 'little')
CHECKS = [
    ('fe:/', 34, 2, ('mask', 7, 0)),
    ('nads:/', 0, 4, 1),
    ('ad:/:0', 0, 4, size),                   # the one extent holds all the FIDs
    ('fe:/', 56, 8, lambda i: size(i) if size(i) <= 2048 else 2048),   # within one block
    ('data:/', 0, 2, 257),
    ('fid:/f03', 0, 2, 257),
]

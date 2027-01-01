CASE = 'UDF-VAL-DIR-001'; ROUTE = 0
GUEST = """
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop img.img /mnt
mkdir /mnt/dir1; sync; umount /mnt
"""
def rootlbn(i):
    return int.from_bytes(i.fsd()[404:408], 'little')
CHECKS = [
    ('fid:/', 18, 1, 0x0A), ('fid:/', 19, 1, 0),
    ('fid:/', 24, 4, rootlbn), ('fid:/', 28, 2, 0),       # the root's parent FID points at the root
    ('fidpos:/', 0, 8, 0),
    ('fid:/dir1/', 18, 1, 0x0A), ('fid:/dir1/', 19, 1, 0),
    ('fid:/dir1/', 24, 4, rootlbn), ('fid:/dir1/', 28, 2, 0),
    ('fidpos:/dir1/', 0, 8, 0),
]

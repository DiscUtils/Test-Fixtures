CASE = 'UDF-VAL-DIR-010'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 --blocksize=2048 --ad=short img.img
mount -t udf -o loop img.img /mnt
: >/mnt/a; ln /mnt/a /mnt/b; sync; umount /mnt
'''
CHECKS = [
    ('fid:/b', 24, 6, lambda i: i.get('fid:/a')[24:30]),                               # same file entry
    ('fid:/b', 32, 4, lambda i: ('ne', int.from_bytes(i.get('fid:/a')[32:36], 'little'))),   # unique IDs differ
    ('fe:/a', 48, 2, 2),
]

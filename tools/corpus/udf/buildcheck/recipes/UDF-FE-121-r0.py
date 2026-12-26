CASE = 'UDF-FE-121'; ROUTE = 0
WRITER = ('linux@3.10',)
# era: record says v2.6.12..v3.16; 3.16 is not among the releases, 3.10 is inside the range
GUEST = '''
truncate -s 8M img.img; $MKUDFFS --blocksize=2048 --media-type=hd --udfrev=0x0150 img.img
mount -t udf -o loop,nostrict img.img /mnt
mkdir /mnt/d; sync; rmdir /mnt/d; sync; umount /mnt
'''
CHECKS = [
    ('fid:/d', 18, 1, ('mask', 4, 4)),             # deleted
    ('fid:/d', 24, 4, ('ne', 0)),                  # ICB kept under nostrict
    ('fe:/d', 0, 2, 261),
    ('fe:/d', 48, 2, 0xFFFF),
]

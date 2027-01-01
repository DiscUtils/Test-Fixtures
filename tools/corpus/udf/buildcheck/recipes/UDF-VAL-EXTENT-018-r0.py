# era: the record notes give v2.6.33..v5.2 for this form; no 5.2 kernel here, 5.0 is inside the range
CASE = 'UDF-VAL-EXTENT-018'; ROUTE = 0
WRITER = ('linux@5.0',)
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=2048 --media-type=hd --udfrev=0x0150 img.img
mount -t udf -o loop,shortad,noadinicb img.img /mnt
head -c 100 /dev/zero | tr '\0' A >/mnt/f; truncate -s 10000 /mnt/f
sync; umount /mnt
'''
CHECKS = [
    ('fe:/f', 56, 8, 10000),
    ('nads:/f', 0, 4, 2),
    ('ad:/f:0', 0, 4, 2048),
    ('ad:/f:1', 0, 4, 0x80000000 | 8192),     # hole ends at the block boundary 10240
    ('data:/f', 0, 10000, b'A' * 100 + bytes(9900)),
]

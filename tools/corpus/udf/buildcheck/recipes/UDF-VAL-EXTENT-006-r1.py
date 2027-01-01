CASE = 'UDF-VAL-EXTENT-006'; ROUTE = 1
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --media-type=hd img.img
mount -t udf -o loop,shortad img.img /mnt
: >/mnt/f
truncate -s 4096 /mnt/f
sync; umount /mnt
'''
CHECKS = [
    ('fe:/f', 0, 2, 266),
    ('fe:/f', 34, 2, ('mask', 7, 0)),
    ('fe:/f', 56, 8, 4096),
    ('fe:/f', 72, 8, 0),                    # no data block
    ('nads:/f', 0, 4, 1),
    ('ad:/f:0', 0, 4, 0x80000000 | 4096), ('ad:/f:0', 4, 4, 0),
]

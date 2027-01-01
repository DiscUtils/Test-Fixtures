CASE = 'UDF-VAL-EXTENT-013'; ROUTE = 0
# sparse 5 GiB file: holes take no blocks
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 --blocksize=2048 img.img
mount -t udf -o loop,shortad img.img /mnt
: >/mnt/f
truncate -s 5G /mnt/f
sync; umount /mnt
'''
CHECKS = [
    ('fe:/f', 0, 2, 261),
    ('fe:/f', 34, 2, ('mask', 7, 0)),
    ('fe:/f', 56, 8, 5 << 30),
    ('fe:/f', 64, 8, 0),                    # logicalBlocksRecorded
    ('fe:/f', 172, 4, 48),
    ('nads:/f', 0, 4, 6),
] + [('ad:/f:%d' % n, 0, 8, (0xBFFFF800).to_bytes(4, 'little') + bytes(4)) for n in range(5)] + [
    ('ad:/f:5', 0, 8, (0x80002800).to_bytes(4, 'little') + bytes(4)),
]

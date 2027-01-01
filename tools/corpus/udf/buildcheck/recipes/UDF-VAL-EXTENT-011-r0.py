CASE = 'UDF-VAL-EXTENT-011'; ROUTE = 0
# sparse 2 GiB file: holes take no blocks
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --media-type=hd --blocksize=2048 img.img
mount -t udf -o loop img.img /mnt
: >/mnt/f
truncate -s 2G /mnt/f
sync; umount /mnt
'''
CHECKS = [
    ('fe:/f', 34, 2, ('mask', 7, 1)),       # long_ad (default mount)
    ('fe:/f', 56, 8, 2 << 30),
    ('fe:/f', 212, 4, 48),
    ('nads:/f', 0, 4, 3),
    ('ad:/f:0', 0, 4, 0xBFFFF800), ('ad:/f:0', 4, 6, bytes(6)),   # location 0, partition 0
    ('ad:/f:1', 0, 4, 0xBFFFF800), ('ad:/f:1', 4, 6, bytes(6)),
    ('ad:/f:2', 0, 4, 0x80001000), ('ad:/f:2', 4, 6, bytes(6)),
]

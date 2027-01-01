CASE = 'UDF-VAL-SYMLINK-002'; ROUTE = 0
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop img.img /mnt
ln -s /a/b /mnt/link
sync; umount /mnt
'''
# NOT CHECKED root component type 2 (field-edit variant, not this route)
D = b'\x01\x00\x00\x00\x05\x02\x00\x00\x08a\x05\x02\x00\x00\x08b'
CHECKS = [
    ('fe:/link', 27, 1, 12),      # symlink
    ('fe:/link', 56, 8, 16),
    ('fe:/link', 34, 2, ('mask', 7, 3)),
    ('data:/link', 0, 16, D),
]

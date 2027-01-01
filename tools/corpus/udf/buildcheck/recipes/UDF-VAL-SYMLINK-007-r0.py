CASE = 'UDF-VAL-SYMLINK-007'; ROUTE = 0
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop img.img /mnt
ln -s "$(printf 'a%.0s' $(seq 254))" /mnt/link
sync; umount /mnt
'''
D = b'\x05\xff\x00\x00\x08' + b'a' * 254
CHECKS = [
    ('fe:/link', 27, 1, 12),      # symlink
    ('fe:/link', 56, 8, 259),
    ('fe:/link', 34, 2, ('mask', 7, 3)),
    ('data:/link', 0, 259, D),
    ('fe:/link', 212, 4, 259), ('lvd', 212, 4, 512),
]

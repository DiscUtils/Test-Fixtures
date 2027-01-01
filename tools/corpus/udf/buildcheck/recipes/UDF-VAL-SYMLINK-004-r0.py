CASE = 'UDF-VAL-SYMLINK-004'; ROUTE = 0
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop img.img /mnt
ln -s "$(printf '\316\261')" /mnt/link
sync; umount /mnt
'''
D = b'\x05\x03\x00\x00\x10\x03\xb1'
CHECKS = [
    ('fe:/link', 27, 1, 12),      # symlink
    ('fe:/link', 56, 8, 7),
    ('fe:/link', 34, 2, ('mask', 7, 3)),
    ('data:/link', 0, 7, D),
]

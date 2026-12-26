CASE = 'UDF-NAME-002'; ROUTE = 0
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop img.img /mnt
echo hello >"/mnt/$(printf '\316\224a')"
sync; umount /mnt
'''
CHECKS = [
    ('fid:/Δa', 36, 2, 0),
    ('fid:/Δa', 19, 1, 5),
    ('fid:/Δa', 38, 5, b'\x10\x03\x94\x00a'),
    ('fid:/Δa', 43, 1, bytes(1)),     # padded to 44
]

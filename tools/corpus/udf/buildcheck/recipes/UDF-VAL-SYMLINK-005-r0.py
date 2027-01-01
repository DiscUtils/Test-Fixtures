CASE = 'UDF-VAL-SYMLINK-005'; ROUTE = 0
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=2048 img.img
mount -t udf -o loop,noadinicb img.img /mnt
a=$(printf 'a%.0s' $(seq 254)); b=$(printf 'a%.0s' $(seq 230))
ln -s "$a/$a/$a/$a/$a/$a/$a/$b" /mnt/link
sync; umount /mnt
'''
D = (b'\x05\xff\x00\x00\x08' + b'a' * 254) * 7 + b'\x05\xe7\x00\x00\x08' + b'a' * 230
CHECKS = [
    ('fe:/link', 27, 1, 12),      # symlink
    ('fe:/link', 56, 8, 2048),
    ('fe:/link', 34, 2, ('mask', 6, 0)),     # short_ad or long_ad
    ('nads:/link', 0, 4, 1),
    ('data:/link', 0, 2048, D),
    ('lvd', 212, 4, 2048),
]

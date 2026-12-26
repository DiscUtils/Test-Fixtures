CASE = 'UDF-SYMLINK-021'; ROUTE = 0
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=2048 img.img
mount -t udf -o loop,noadinicb img.img /mnt
t=a; for n in $(seq 340); do t=$t/a; done
ln -s "$t" /mnt/link
sync; umount /mnt
'''
D = b'\x05\x02\x00\x00\x08a' * 341
CHECKS = [
    ('fe:/link', 27, 1, 12),      # symlink
    ('fe:/link', 56, 8, 2046),
    ('fe:/link', 34, 2, ('mask', 6, 0)),     # short_ad or long_ad
    ('nads:/link', 0, 4, 1),
    ('data:/link', 0, 2046, D),
    ('lvd', 212, 4, 2048),
]

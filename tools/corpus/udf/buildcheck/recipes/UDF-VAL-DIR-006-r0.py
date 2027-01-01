CASE = 'UDF-VAL-DIR-006'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 --blocksize=2048 --ad=short img.img
mount -t udf -o loop img.img /mnt
for f in a ab abc abcd; do : >/mnt/$f; done; sync; umount /mnt
'''
CHECKS = [
    ('fe:/', 0, 2, 261), ('fe:/', 34, 2, ('mask', 7, 0)), ('nads:/', 0, 4, 1), ('fe:/', 56, 8, 212),
    ('fidpos:/a', 0, 8, 40), ('fidpos:/ab', 0, 8, 80), ('fidpos:/abc', 0, 8, 124), ('fidpos:/abcd', 0, 8, 168),
    ('fid:/a', 19, 1, 2), ('fid:/ab', 19, 1, 3), ('fid:/abc', 19, 1, 4), ('fid:/abcd', 19, 1, 5),
    ('fid:/ab', 41, 3, bytes(3)), ('fid:/abc', 42, 2, bytes(2)), ('fid:/abcd', 43, 1, bytes(1)),
]

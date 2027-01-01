CASE = 'UDF-VAL-DIR-007'; ROUTE = 0
# header straddle
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 --blocksize=2048 --ad=short img.img
mount -t udf -o loop img.img /mnt
for i in $(seq -w 1 46); do : >/mnt/f$i; done; sync; umount /mnt
'''
CHECKS = [
    ('fe:/', 34, 2, ('mask', 7, 0)), ('fe:/', 56, 8, 2064),
    ('fid:/f46', 19, 1, 4), ('fidpos:/f46', 0, 8, 2020),
]

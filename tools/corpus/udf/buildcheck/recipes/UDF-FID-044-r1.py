CASE = 'UDF-FID-044'; ROUTE = 1
# 41 files: the number that triggers the expansion with the EFE root of the default revision
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --blocksize=2048 --ad=inicb img.img
mount -t udf -o loop,rw,shortad img.img /mnt
for i in $(seq -w 1 41); do : >/mnt/f$i; done; sync; umount /mnt
'''
CHECKS = [
    ('fe:/', 0, 2, 266), ('fe:/', 34, 2, ('mask', 7, 0)), ('nads:/', 0, 4, 1), ('fe:/', 56, 8, 1844),
    ('ad:/:0', 0, 4, 1844), ('fidpos:/f41', 0, 8, 1800), ('fid:/f41', 19, 1, 4),
]

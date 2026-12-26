CASE = 'UDF-FID-021'; ROUTE = 0
# 16384 blocks of 2048 bytes (the record's choice), sparse
GUEST = '''
truncate -s 32M img.img; $MKUDFFS --blocksize=2048 img.img
mount -t udf -o loop,rw img.img /mnt
mkdir /mnt/d; (cd /mnt/d; seq -f 'f%04g' 0 2999 | xargs touch); sync; umount /mnt
'''
def nfids(i):
    return sum(1 for _ in i.fids(*i.lookup('/d')))
CHECKS = [
    ('fe:/d', 56, 8, 132040), ('fe:/d', 34, 2, ('mask', 7, 1)),
    ('fe:/d', 56, 4, lambda i: 132040 if nfids(i) == 3001 else 0),      # parent and 3000 entries, so no f3000
    ('fidpos:/d/f0000', 0, 8, 40), ('fidpos:/d/f1500', 0, 8, 40 + 1500 * 44), ('fidpos:/d/f2999', 0, 8, 40 + 2999 * 44),
    ('fid:/d/f0000', 19, 1, 6), ('fid:/d/f0000', 36, 2, 0), ('fid:/d/f0000', 38, 6, b'\x08f0000'),
    ('fid:/d/f2999', 38, 6, b'\x08f2999'),
]
# NOT CHECKED whether the directory has one extent or several (the record leaves it to the dump)

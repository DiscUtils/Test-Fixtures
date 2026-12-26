CASE = 'UDF-FID-049'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw img.img /mnt
touch /mnt/a; touch /mnt/b; touch /mnt/c; rm /mnt/b; touch /mnt/x; sync; umount /mnt
'''
def deleted(i):
    return sum(1 for _, _, raw in i.fids(*i.lookup('/')) if raw[18] & 4)
CHECKS = [
    ('fidpos:/a', 0, 8, 40), ('fidpos:/x', 0, 8, 80), ('fidpos:/c', 0, 8, 120), ('fe:/', 56, 8, 160),
    ('fid:/x', 18, 1, 0), ('fid:/x', 6, 2, 1), ('fid:/x', 16, 2, 1), ('fid:/x', 36, 2, 0),
    ('fid:/x', 18, 1, deleted),                    # number of DELETED FIDs, 0 (the same byte as x's characteristics)
]

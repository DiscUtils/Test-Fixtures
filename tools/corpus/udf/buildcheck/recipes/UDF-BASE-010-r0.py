CASE = 'UDF-BASE-010'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw img.img /mnt
touch /mnt/file1 /mnt/file2; mkdir /mnt/dir1; sync; umount /mnt
'''
CHECKS = [('fidpos:/', 0, 8, 0), ('fid:/', 18, 1, ('mask', 8, 8))]       # parent FID first
def crclen(p):
    return lambda i: len(i.get(p)) - 16                                   # padded entry length = 16 + descCRCLength
for p in ('fid:/', 'fid:/file1', 'fid:/file2', 'fid:/dir1'):
    CHECKS += [(p, 0, 2, 257), (p, 16, 2, 1), (p, 36, 2, 0), (p, 10, 2, crclen(p))]

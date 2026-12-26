CASE = 'UDF-AD-027'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --media-type=hd --blocksize=2048 img.img
mount -t udf -o loop,longad img.img /mnt
head -c 4096 /dev/zero | tr '\\0' A >/mnt/f
sync; umount /mnt
'''
def ads(i):
    return i.ads(*i.lookup('/f'))
CHECKS = [
    ('fe:/f', 34, 2, ('mask', 7, 1)),
    ('fe:/f', 56, 8, 4096),
    ('ad:/f:0', 0, 4, ('mask', 0xC0000000, 0)),
    ('ad:/f:0', 8, 2, 0),                   # partitionReferenceNum 0
    ('fe:/f', 56, 8, lambda i: sum(a[2] for a in ads(i) if a[1] == 0 and a[3] == 0)),
    ('data:/f', 0, 4096, b'A' * 4096),
]

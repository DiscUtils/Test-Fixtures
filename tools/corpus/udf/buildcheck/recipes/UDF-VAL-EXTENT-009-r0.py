CASE = 'UDF-VAL-EXTENT-009'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --media-type=hd --blocksize=2048 img.img
mount -t udf -o loop img.img /mnt
head -c 3000 /dev/zero | tr '\\0' A >/mnt/f
sync; umount /mnt
'''
def lens(i):
    return [a[2] for a in i.ads(*i.lookup('/f'))]
CHECKS = [
    ('fe:/f', 56, 8, 3000),
    # extents sum to informationLength exactly; the last is not a block multiple (one of 3000, or 2048 + 952)
    ('fe:/f', 56, 8, lambda i: sum(lens(i))),
    ('avdp', 0, 2, lambda i: 2 if lens(i) in ([3000], [2048, 952]) else 0),
    ('data:/f', 0, 3000, b'A' * 3000),
]

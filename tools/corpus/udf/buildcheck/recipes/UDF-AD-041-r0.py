CASE = 'UDF-AD-041'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --media-type=hd --blocksize=2048 img.img
mount -t udf -o loop,shortad img.img /mnt
mkdir /mnt/d
n=0; while [ $n -lt 100 ]; do : >/mnt/d/$(printf '%040d' $n); n=$((n+1)); done
sync; umount /mnt
'''
def fids(i):
    return list(i.fids(*i.lookup('/d')))
CHECKS = [
    ('fe:/d', 0, 2, 266),
    ('fe:/d', 27, 1, 4),
    ('fe:/d', 34, 2, ('mask', 7, 0)),       # short_ad extents, left the ICB
    ('fe:/d', 56, 8, 8040),
    ('fe:/d', 56, 8, lambda i: sum(a[2] for a in i.ads(*i.lookup('/d')))),   # lengths sum to 8040, over 4 blocks
    ('fid:/d/' + '0' * 40, 19, 1, 41),
    ('avdp', 0, 2, lambda i: 2 if [len(f[2]) for f in fids(i)] == [40] + [80] * 100 else 0),
    ('avdp', 0, 2, lambda i: 2 if any(o // 2048 != (o + len(r) - 1) // 2048 for o, _, r in fids(i)) else 0),  # a FID straddles
]

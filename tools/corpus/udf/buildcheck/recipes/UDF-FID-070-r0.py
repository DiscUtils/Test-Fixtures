CASE = 'UDF-FID-070'; ROUTE = 0
WRITER = ('linux@2.6.12',)
# 43 files of 44-byte FIDs: the directory leaves the ICB at about the 41st, one or more are added after it
HOST = r'''
truncate -s 8M img.img; $MKUDFFS --blocksize=2048 img.img
'''
JOB = 'mount @D1 /mnt udf -\nmkdir /mnt/d\n' + ''.join('create /mnt/d/f%02d\n' % i for i in range(1, 44)) + 'sync\numount /mnt\n'
def short(i):
    # claim: the directory's extents cover less than informationLength
    fe, ref = i.lookup('/d')
    want = int.from_bytes(fe[56:64], 'little')
    cover = sum(a[2] for a in i.ads(fe, ref))
    return want if cover < want else want + 1
CHECKS = [
    ('fe:/d', 34, 2, ('mask', 4, 0)),              # short_ad or long_ad: outside the ICB
    ('fe:/d', 56, 8, short),
]

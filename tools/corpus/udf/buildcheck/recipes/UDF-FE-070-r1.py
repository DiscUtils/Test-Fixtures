# era: no 3.1 kernel here with UDF; the record notes give v2.6.35..v3.3 for the stale value, 2.6.37 is inside
CASE = 'UDF-FE-070'; ROUTE = 1
WRITER = ('linux@2.6.37',)
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=2048 --media-type=hd img.img
'''
JOB = '''
mount @D1 /mnt udf noadinicb
write /mnt/f 0 6144 A
sync
umount /mnt
'''
def claim(cond):
    # the FE/EFE tag identifier when cond holds, else a value that never matches (expected 'adde' in a failure)
    return ('fe:/f', 0, 2, lambda i: int.from_bytes(i.get('fe:/f')[0:2], 'little') if cond(i) else 0xDEAD)
def ads(i):
    # (raw, type, length, partition, block) of /f
    return i.ads(*i.lookup('f'))
def lbr(i):
    fe = i.get('fe:/f'); o = 72 if fe[0:2] == b'\x0a\x01' else 64
    return int.from_bytes(fe[o:o + 8], 'little')
CHECKS = [
    ('fe:/f', 56, 8, 6144),
    claim(lambda i: lbr(i) == 0),
    claim(lambda i: sum(a[2] for a in ads(i)) >= 6144),
]

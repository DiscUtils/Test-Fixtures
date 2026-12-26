CASE = 'UDF-FE-070'; ROUTE = 0
WRITER = ('linux@2.6.12',)
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=2048 img.img
'''
# 130 one-block writes to f and g in turn, each with its own open and close
JOB = 'mount @D1 /mnt udf -\n' + ''.join(
    'write /mnt/%s %d 2048 A\n' % (n, i * 2048) for i in range(130) for n in 'fg') + 'sync\ntruncate /mnt/f 4096\nsync\numount /mnt\n'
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
    ('fe:/f', 56, 8, 4096),
    claim(lambda i: all(a[1] != 3 for a in ads(i))),                             # the AED was freed
    claim(lambda i: lbr(i) < sum(-(-a[2] // 2048) for a in ads(i) if a[1] != 2)),
]

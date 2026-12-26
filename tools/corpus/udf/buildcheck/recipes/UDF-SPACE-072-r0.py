CASE = 'UDF-SPACE-072'; ROUTE = 0
WRITER = ('linux@2.6.12',)
# 4 MiB and the file sizes are choices: keep 3 data blocks, gone 32 (so a free count shows whether it was returned)
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --space=freedbitmap --blocksize=2048 img.img
cp img.img fresh.img
'''
JOB = '''
mount @D1 /mnt udf -
fill /mnt/keep 6144 A
fill /mnt/gone 65536 0
sync
rm /mnt/gone
sync
umount /mnt
'''

def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')

def hdr(i, o):
    p = i.get('pd')
    return i.block(le(p, 188) + le(p, o + 4))

# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
S = {}
def bit(i, n):
    b = hdr(i, 88) + i.block(le(i.get('pd'), 188) + le(i.get('pd'), 92) + 1)
    return b[24 + n // 8] >> (n % 8) & 1
def free(i):
    b = hdr(i, 88)
    return sum(bin(x).count('1') for x in b[24:24 + le(b, 20)])
def fresh(i):
    S['free'] = free(i)
    return True
def kept_blocks(i):
    return [le(a, 4) + k for a in [i.get('ad:/keep:0')] for k in range(-(-(le(a, 0) & 0x3FFFFFFF) // i.bs))]
CHECKS = [
    ('pd', 56, 4, 0), ('pd', 64, 4, 0),       # no unallocated structure
    ('pd', 88, 4, ('ne', 0)),                 # freed space bitmap
    ('fresh!avdp', 0, 2, lambda i: 2 if fresh(i) else 0),
    ok(lambda i: all(bit(i, n) == 0 for n in kept_blocks(i))),   # allocated from the freed bitmap
    ok(lambda i: 4 <= S['free'] - free(i) < 20),                 # gone's 32 blocks were freed into it
    ('data:/keep', 0, 6144, b'A' * 6144),
]

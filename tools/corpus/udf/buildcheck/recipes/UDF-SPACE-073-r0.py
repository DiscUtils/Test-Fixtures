CASE = 'UDF-SPACE-073'; ROUTE = 0
WRITER = ('linux@2.6.12',)
# 4 MiB and the file sizes are choices: keep 4 data blocks, gone 128
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --space=freedtable img.img
cp img.img fresh.img
'''
JOB = '''
mount @D1 /mnt udf bs=512
fill /mnt/keep 2048 A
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
def extents(i):
    """(first block, blocks) of the freed table, in unallocated space entry form (tag 263) or File Entry form."""
    t = hdr(i, 80)
    if le(t, 0, 2) == 263:
        a = t[40:40 + le(t, 36)]
    else:
        a = t[176 + le(t, 168):176 + le(t, 168) + le(t, 172)]
    return [(le(a, o + 4), (le(a, o) & 0x3FFFFFFF) // i.bs) for o in range(0, len(a) - 7, 8) if le(a, o)]
def free(i):
    return sum(n for _, n in extents(i))
def fresh(i):
    S['free'] = free(i)
    return True
def kept_not_free(i):
    a = i.get('ad:/keep:0')
    blocks = range(le(a, 4), le(a, 4) + -(-(le(a, 0) & 0x3FFFFFFF) // i.bs))
    return not any(s <= b < s + n for b in blocks for s, n in extents(i))
CHECKS = [
    ('pd', 56, 4, 0), ('pd', 64, 4, 0),       # no unallocated structure
    ('pd', 80, 4, ('ne', 0)),                 # freed space table
    ('fresh!avdp', 0, 2, lambda i: 2 if fresh(i) else 0),
    ok(lambda i: le(hdr(i, 80), 0, 2) == 261),          # rewritten by 2.6.12 in File Entry form
    ok(kept_not_free),                                  # allocated from the freed table
    ok(lambda i: 5 <= S['free'] - free(i) < 40),        # gone's 128 blocks were freed into it
    ('data:/keep', 0, 2048, b'A' * 2048),
]

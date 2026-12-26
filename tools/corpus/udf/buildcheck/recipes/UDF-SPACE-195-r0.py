CASE = 'UDF-SPACE-195'; ROUTE = 0
WRITER = ('udftools@1.0.0b1',)
# 8 MiB is a choice; the file is made first
HOST = 'truncate -s 8M img.img; $MKUDFFS --space=unalloctable img.img'

def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')

def hdr(i, o):
    p = i.get('pd')
    return i.block(le(p, 188) + le(p, o + 4))

# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def plen(i):
    return le(i.get('pd'), 192)
def ads(i):
    t = hdr(i, 56)
    return [(le(t, 40 + o), le(t, 44 + o)) for o in range(0, le(t, 36), 8)]
CHECKS = [
    ('pd', 56, 4, ('ne', 0)),
    ok(lambda i: le(hdr(i, 56), 0, 2) == 263),
    ok(lambda i: le(hdr(i, 56), 20, 2) == 4),           # strategy 4
    ('pd', 56, 4, lambda i: i.bs),                      # one-block table
    # LVID free space is one block less than the table's extents
    ('lvid', 80, 4, lambda i: sum(w & 0x3FFFFFFF for w, _ in ads(i)) // i.bs - 1),
]

CASE = 'UDF-SPACE-197'; ROUTE = 0
WRITER = ('udftools@1.0.0b1',)
# sparse 2.5 GiB is a choice: at least 2 GiB free, below 4 GiB
HOST = 'truncate -s 2560M img.img; $MKUDFFS --space=unalloctable img.img'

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
    ok(lambda i: len(ads(i)) == 1),
    ok(lambda i: (plen(i) - ads(i)[0][1]) * i.bs >= 0x80000000),
    ok(lambda i: ads(i)[0][0] >> 30 == 3),              # bits 31 and 30 set
    ok(lambda i: ads(i)[0][1] > le(i.get('pd'), 60) + 1),   # moved past the blocks allocated after the table
    # the block it names holds no allocation extent descriptor (tag 258)
    ok(lambda i: le(i.block(le(i.get('pd'), 188) + ads(i)[0][1]), 0, 2) != 258),
]

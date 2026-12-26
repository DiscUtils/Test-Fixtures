CASE = 'UDF-SPACE-196'; ROUTE = 0
WRITER = ('udftools@1.0.0b1',)
# sparse 1.5 GiB at the default 2048-byte blocks (the record's example): the free area needs 1 to 2 GiB
HOST = 'truncate -s 1536M img.img; $MKUDFFS --space=unalloctable img.img'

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
def area(i):    # bytes free: from the extent's position to the partition end
    return (plen(i) - ads(i)[0][1]) * i.bs
CHECKS = [
    ok(lambda i: len(ads(i)) == 1),
    ok(lambda i: 0x40000000 <= area(i) < 0x80000000),
    ok(lambda i: ads(i)[0][0] >> 30 == 1),
    ok(lambda i: ads(i)[0][0] & 0x3FFFFFFF == area(i) - 0x40000000),     # 1 GiB short
    ('lvid', 80, 4, lambda i: area(i) // i.bs - 1),     # one block less than the free space
]

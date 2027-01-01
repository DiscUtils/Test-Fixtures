CASE = 'UDF-VAL-SPARING-001'; ROUTE = 2
WRITER = ('udftools@1.3',)
# 16 MiB is a choice
HOST = 'truncate -s 16M img.img; $MKUDFFS --udfrev=0x0150 --spartable=2 img.img'

def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')

# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
CHECKS = [
    ('lvd', 240, 2, 0x0150),
    ('pmap:0', 0, 1, 2), ('pmap:0', 5, 23, b'*UDF Sparable Partition'), ('pmap:0', 40, 2, 32), ('pmap:0', 42, 1, 2),
    ('st:0', 0, 2, 0), ('st:1', 0, 2, 0),     # tag identifier 0
    ('st:0', 48, 2, 32), ('st:1', 48, 2, 32),
    ('st:0', 52, 4, 0), ('st:1', 52, 4, 0),   # sequenceNum
    ok(lambda i: i.sparing_table(0)[16:] == i.sparing_table(1)[16:]),     # both tables identical
]
def mapped(t, n):
    return lambda i: le(i.sparing_table(t), 60) + 32 * n
for t in (0, 1):
    for n in range(32):
        CHECKS.append(('st:%d' % t, 56 + 8 * n, 4, 0xFFFFFFFF))
        if n:
            CHECKS.append(('st:%d' % t, 60 + 8 * n, 4, mapped(t, n)))

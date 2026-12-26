CASE = 'UDF-SPACE-270'; ROUTE = 0
WRITER = ('udftools@1.3',)
# 4531 blocks of 512 bytes as the record says (partition 4000 blocks computed there, not run: checked)
HOST = 'truncate -s 2319872 img.img; $MKUDFFS --blocksize=512 --space=unallocbitmap img.img'

def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')

# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def whole(i):
    p = i.get('pd')
    at = le(p, 188) + le(p, 68)
    return i.block(at) + i.block(at + 1)
def setbits(i):
    return sum(bin(x).count('1') for x in whole(i)[24:524])
CHECKS = [
    ('pd', 192, 4, 4000),
    ('pd', 64, 4, 512),                       # one block, although 524 bytes need two
    ('sbd', 16, 4, 4000),
    ('sbd', 20, 4, 500),
    ok(lambda i: whole(i)[512:524] == b'\xff' * 12),     # written in full into the second block
    ('lvid', 80, 4, lambda i: setbits(i) + 1),           # inferred in the record
]

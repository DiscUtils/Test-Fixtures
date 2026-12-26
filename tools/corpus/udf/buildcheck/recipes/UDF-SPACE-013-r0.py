CASE = 'UDF-SPACE-013'; ROUTE = 0
WRITER = ('udftools@2.0',)
# 4001 blocks is a choice (not tried): the partition length must not be a multiple of 8, and the bitmap fits one block
HOST = '$MKUDFFS --new-file --media-type=hd --blocksize=2048 --space=unallocbitmap img.img 4001'

def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')

# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def plen(i):
    return le(i.get('pd'), 192)
def padding_zero(i):
    s = i.get('sbd')
    bits, n = le(s, 16), le(s, 20)
    return bits % 8 != 0 and s[24 + n - 1] >> (bits % 8) == 0
CHECKS = [
    ok(lambda i: plen(i) % 8 != 0),
    ('sbd', 0, 2, 264),
    ('sbd', 16, 4, plen),                     # numOfBits = partition length
    ('sbd', 20, 4, lambda i: -(-plen(i) // 8)),
    ok(padding_zero),                         # the bits of the last byte past numOfBits are 0
    ('pd', 64, 4, 2048),                      # the bitmap fits one block
]

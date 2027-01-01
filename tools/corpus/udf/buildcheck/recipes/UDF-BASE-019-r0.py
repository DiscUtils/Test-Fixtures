CASE = 'UDF-BASE-019'; ROUTE = 0
WRITER = ('udftools@2.0',)
# 4096 blocks is a choice
HOST = '$MKUDFFS --new-file --media-type=cdr --udfrev=0x0150 img.img 4096'

def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')

# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
CHECKS = [
    ('lvd', 240, 2, 0x0150),
    ('vatfe', 0, 2, 261),                     # File Entry
    ('vatfe', 27, 1, 0),                      # file type 0
    ('vatfe', 168, 4, 0),                     # lengthExtendedAttr
    ('vatfe', 34, 2, ('mask', 7, 3)),         # in-ICB
    # entries from the first byte of the allocation area, then the 36-byte trailer
    ok(lambda i: (le(i.vatfe(), 56, 8) - 36) % 4 == 0 and len(i.vatdata()) == le(i.vatfe(), 56, 8)),
    ('vat', -35, 22, b'*UDF Virtual Alloc Tbl'),
]

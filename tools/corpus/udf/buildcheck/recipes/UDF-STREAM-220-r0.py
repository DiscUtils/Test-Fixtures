CASE = 'UDF-STREAM-220'; ROUTE = 0
WRITER = ('udftools@1.0.0b3',)
# 4096*2048 bytes as the record says
HOST = 'truncate -s 8M img.img; $MKUDFFS --blocksize=2048 --media-type=cdrw --udfrev=0x0102 img.img'

def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')

# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def orphans(i):
    """File Entries (tag 261) with the STREAM and SYSTEM flags, anywhere on the volume."""
    out = []
    for n in range(257, i.nblocks):
        b = i.block(n)
        if le(b, 0, 2) == 261 and i.tag_ok(b) and le(b, 34, 2) & 0x2400 == 0x2400:
            out.append(n)
    return out
def names(i):
    return [n for _, n, _ in i.fids(*i.lookup('/'))]
CHECKS = [
    ('lvd', 240, 2, 0x0102),
    ('pmap:0', 0, 1, 2),                      # sparable
    ok(lambda i: len(orphans(i)) == 1),       # a File Entry, flags STREAM|SYSTEM
    ok(lambda i: '*UDF Non-Allocatable Space' not in names(i)),    # no directory holds it
    ('pd', 68, 4, 0),                         # the bitmap descriptor is at partition block 0
    ('sbd', 0, 2, 264),
    # 68 added to the 8 bytes at offset 56; assumes those bitmap bytes were all free (0xFF) before
    ('sbd', 56, 8, (0xFFFFFFFFFFFFFFFF + 68) & 0xFFFFFFFFFFFFFFFF),
]

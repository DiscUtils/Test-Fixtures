CASE = 'UDF-STREAM-221'; ROUTE = 0
WRITER = ('udftools@1.0.0b3',)
# 4096*2048 bytes as the record says
HOST = 'truncate -s 8M img.img; $MKUDFFS --blocksize=2048 --media-type=cdrw --noefe img.img'

def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')

# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def sdir(i):
    f = i.get('fsd')
    ref = le(f, 472, 2)
    return i.entry(ref, le(f, 468)), ref
def stream(i):
    fe, ref = sdir(i)
    fid = i.fid_in(fe, ref, '*UDF Non-Allocatable Space')[1]
    return i.entry(le(fid, 28, 2), le(fid, 24))
CHECKS = [
    ('lvd', 240, 2, 0x0201),
    ('pmap:0', 0, 1, 2),                      # sparable
    ('fe:/', 0, 2, 261),                      # no Extended File Entries
    ('fsd', 464, 4, ('ne', 0)),               # stream directory
    ok(lambda i: le(sdir(i)[0], 0, 2) == 261),            # File Entry stream directory
    ok(lambda i: le(stream(i), 0, 2) == 261),
    ok(lambda i: le(stream(i), 34, 2) & 0x2400 == 0x2400),    # STREAM|SYSTEM
]

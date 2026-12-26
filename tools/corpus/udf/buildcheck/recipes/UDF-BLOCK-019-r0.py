CASE = 'UDF-BLOCK-019'; ROUTE = 0
# 1000 blocks of 512, S = 100 (the record's choices). The raw reader needs an anchor at block 256, which this volume
# does not have, so h.img is a 400-block helper volume (only to load the reader) with img.img appended at byte 204800.
HOST = """
truncate -s 512000 img.img; $MKUDFFS --startblock=100 img.img
$MKUDFFS --new-file --blocksize=512 h.img 400; cat img.img >>h.img
"""
S = 400 * 512
def blk(i, n):
    return i.d[S + 512 * n:S + 512 * (n + 1)]
def u32(b, o):
    return int.from_bytes(b[o:o + 4], 'little')
def pdstart(i):
    loc = u32(blk(i, 356), 20)
    for k in range(16):
        b = blk(i, loc + k)
        if i.tag_ok(b, 5):
            return u32(b, 188)
    return 0
def cond(f):
    return ('h!avdp', 0, 2, lambda i: 2 if f(i) else 0)
CHECKS = [
    cond(lambda i: len(i.d) - S == 512000),
    cond(lambda i: i.d[S:S + 100 * 512] == bytes(100 * 512)),              # blocks 0..99 unused
    cond(lambda i: i.d[S + 32768 + 100 * 512 + 1:][:5] == b'BEA01'),
    cond(lambda i: i.d[S + 32768 + 100 * 512 + 2049:][:5] == b'NSR03'),
    cond(lambda i: i.d[S + 32768 + 100 * 512 + 4097:][:5] == b'TEA01'),
    cond(lambda i: i.tag_ok(blk(i, 356), 2) and u32(blk(i, 356), 12) == 356),
    cond(lambda i: i.tag_ok(blk(i, 999), 2) and u32(blk(i, 999), 12) == 999),
    cond(lambda i: not i.tag_ok(blk(i, 256), 2)),
    cond(lambda i: pdstart(i) > 100),                                       # partition lies after the session start
]

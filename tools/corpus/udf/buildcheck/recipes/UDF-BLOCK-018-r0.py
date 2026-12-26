# The raw reader finds no anchor in this volume at its file size, so h.img is a 400-block helper volume with img.img
# appended at byte 204800 (as UDF-BLOCK-019). So HOST makes the edit (512 zero bytes at block 256) and the 3 trailing
# blocks itself. NOT CHECKED the mount option lastblock=999 (a reader parameter)
CASE = 'UDF-BLOCK-018'; ROUTE = 0
HOST = r'''
$MKUDFFS --new-file --blocksize=512 img.img 1000
dd if=/dev/zero of=img.img bs=512 seek=256 count=1 conv=notrunc 2>/dev/null
truncate -s +1536 img.img
$MKUDFFS --new-file --blocksize=512 h.img 400; cat img.img >>h.img
'''

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def tagged(loc, base=0):
    """tag CRC and checksum of the descriptor at byte `base` of the locator's structure are right"""
    def sub(i):
        return i.get(loc)[base:]
    return [(loc, base + 8, 2, lambda i: crc(sub(i)[16:16 + le(sub(i), 10, 2)])),
            (loc, base + 4, 1, lambda i: (sum(sub(i)[:4]) + sum(sub(i)[5:16])) & 0xFF)]
def holds(cond):
    # a claim no single field holds: the anchor's tag identifier 2 when true, 0xFFFF expected when false
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0xFFFF)
S = 400 * 512
def blk(i, n):
    return i.d[S + 512 * n:S + 512 * (n + 1)]
def cond(f):
    return ('h!avdp', 0, 2, lambda i: 2 if f(i) else 0xFFFF)
CHECKS = [cond(lambda i: len(i.d) - S == 1003 * 512),
    cond(lambda i: blk(i, 256) == bytes(512)),
    cond(lambda i: i.tag_ok(blk(i, 999), 2) and le(blk(i, 999), 12) == 999),
    cond(lambda i: blk(i, 1000) + blk(i, 1001) + blk(i, 1002) == bytes(1536)),
    cond(lambda i: not i.tag_ok(blk(i, 512), 2)),
    cond(lambda i: not i.tag_ok(blk(i, 743), 2))]

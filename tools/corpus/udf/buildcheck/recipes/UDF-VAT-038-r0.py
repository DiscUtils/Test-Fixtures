CASE = 'UDF-VAT-038'; ROUTE = 0
# base UDF-VAT-018 route 0 (mkudffs cdr 1.50 with its own field edits, made by HOST)
# DOUBT the record's text calls this base makefs's; its buildable route is the mkudffs one, used here
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --media-type=cdr --udfrev=0x0150 --blocksize=2048 --minblocks=2048 img.img
python3 -I - <<'PY'
import struct
F = open('img.img', 'r+b')
def u(b, o, n=4): return int.from_bytes(b[o:o + n], 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def rd(off, n):
    F.seek(off); return bytearray(F.read(n))
def blk(n): return rd(n * BS, BS)
def put(off, data):
    F.seek(off); F.write(bytes(data))
def retag(b):
    b[8:10] = struct.pack('<H', crc(b[16:16 + u(b, 10, 2)])); b[4] = 0; b[4] = sum(b[:16]) & 255
    return b
for BS in (512, 1024, 2048, 4096):
    a = blk(256)
    if len(a) == BS and u(a, 0, 2) == 2 and u(a, 12) == 256:
        break
def vds(tag):
    for n in range(16):
        b = blk(u(a, 20) + n)
        if u(b, 0, 2) == tag:
            return b
    raise SystemExit('no descriptor %d' % tag)
PS = u(vds(5), 188)
def fsd(): return blk(PS + u(vds(6), 252))
VS = next(n for n in range(2047, 256, -1) if u(blk(n), 0, 2) == 261 and blk(n)[27] == 0)
assert VS == 2047, 'the VAT file entry is not the last block'
V = VS - PS
e = blk(VS)
assert u(e, 168) == 220 and u(e, 56, 8) == 44 and u(e, 172) == 44 and not any(blk(VS - 1))
data = bytearray(e[396:440]) + bytes(BS - 44)
put((VS - 1) * BS, data)
e[34:36] = struct.pack('<H', u(e, 34, 2) & ~7 | 1)
e[64:72] = struct.pack('<Q', 1)
e[172:176] = struct.pack('<I', 16)
e[396:440] = struct.pack('<IIH', 44, V - 1, 0) + bytes(6) + bytes(28)
e[10:12] = struct.pack('<H', 396)
put(VS * BS, retag(e))
F.close()
PY
'''
EDITS = [
    {'structure': 'virtualAllocationTable15 (trailer at byte 8 of the data)', 'field': 'previousVATICBLoc', 'offset': 40, 'size': 4, 'value': 2039, 'at': 'sector:2046'},
]
CHECKSUM = 'none'

def u(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def cks(b):
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def sealed(loc):
    """tag checksum and CRC of the descriptor hold"""
    return [(loc, 4, 1, lambda i: cks(i.get(loc))), (loc, 8, 2, lambda i: crc(i.get(loc)[16:16 + u(i.get(loc), 10, 2)]))]
def holds(cond):
    # reads the tag identifier of the file set descriptor (256) and expects it only when the condition holds
    return ('fsd', 0, 2, lambda i: 256 if cond(i) else 0)
def whole(b):
    return b[4] == cks(b) and u(b, 8, 2) == crc(b[16:16 + u(b, 10, 2)])
CHECKS = [
    ('vatfe', 27, 1, 0),
    ('vatfe', 34, 2, ('mask', 7, 1)),
    ('vat', -35, 22, b'*UDF Virtual Alloc Tbl'),
    ('vat', -4, 4, 2039),
    ('vat', -4, 4, lambda i: i.nblocks - 1 - 8),
    holds(lambda i: int.from_bytes(i.block(2039)[0:2], 'little') not in (261, 266)),
    holds(lambda i: i.vatfe() == i.block(i.nblocks - 1)),
    *sealed('vatfe'),
]

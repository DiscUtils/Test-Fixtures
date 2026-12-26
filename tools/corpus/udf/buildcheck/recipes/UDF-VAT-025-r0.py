CASE = 'UDF-VAT-025'; ROUTE = 0
# base UDF-VAT-024 short-AD form, 2048-byte blocks, --minblocks=1000; data copied to blocks 900, 901 by HOST. Only the
# 2.00 pair of edits is written (the record gives no 1.50 edits)
# OPEN: probe values A=5 B=6, the appended entries (0xFFFFFFFF), the two blocks
HOST = r'''
$MKUDFFS --blocksize=2048 --vat --udfrev=0x0200 --minblocks=1000 img.img 2048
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
k = next(k for k in range(F.seek(0, 2) // BS - 1, 256, -1) if u(blk(k), 0, 2) == 266 and blk(k)[27] == 248)
e = blk(k)
old = u(e, 56, 8)
assert u(e, 208) == 0 and u(e, 216, 2) == 152 and old < 2048 and k > 902
assert not any(blk(900)) and not any(blk(901))
L = 152 + 4 * 475
data = bytearray(e[216:216 + old])
data += b'\xff' * (L - old)
put(900 * BS, data + bytes(2 * BS - L))
e[34:36] = struct.pack('<H', u(e, 34, 2) & ~7)
e[56:64] = struct.pack('<Q', L)
e[64:72] = struct.pack('<Q', L)
e[72:80] = struct.pack('<Q', 2)
e[212:216] = struct.pack('<I', 8)
e[216:] = struct.pack('<II', L, 900 - PS) + bytes(BS - 224)
e[10:12] = struct.pack('<H', 208)
put(k * BS, retag(e))
F.close()
PY
'''
EDITS = [
    {'structure': 'data block 0 of the VAT file', 'field': 'entry 473', 'offset': 2044, 'size': 4, 'value': 5, 'at': 'sector:900'},
    {'structure': 'data block 1 of the VAT file', 'field': 'entry 474', 'offset': 0, 'size': 4, 'value': 6, 'at': 'sector:901'},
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
    ('vatfe', 27, 1, 248),
    ('vatfe', 34, 2, ('mask', 7, 0)),
    ('vatfe', 56, 8, 2052),
    ('vatfe', 64, 8, 2052),
    ('vatfe', 72, 8, 2),
    ('vatfe', 212, 4, 8),
    ('vatfe', 216, 4, 2052),
    ('vatfe', 10, 2, 208),
    ('vat', 0, 2, 152),
    ('vat', 2044, 4, 5),
    ('vat', 2048, 4, 6),
    holds(lambda i: len(i.vatentries()) == 4 * 475),
    holds(lambda i: i.vatfe() == i.block(i.nblocks - 1)),
    *sealed('vatfe'),
]

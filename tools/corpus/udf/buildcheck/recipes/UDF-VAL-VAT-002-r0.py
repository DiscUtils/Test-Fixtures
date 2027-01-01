CASE = 'UDF-VAL-VAT-002'; ROUTE = 0
# base UDF-VAL-VAT-001 route 0. HOST makes all the edits at once: with only the entries shifted, the field editor cannot open the tree
HOST = r'''
$MKUDFFS --vat --udfrev=0x0201 img.img 4096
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
assert u(e, 208) == 0 and u(e, 212) == 160 and u(e, 56, 8) == 160 and u(e, 216, 2) == 152 and u(e, 10, 2) == 360
e[368:380] = bytes(4) + bytes(e[368:376])      # impUse, then the entries
e[216:220] = struct.pack('<HH', 156, 4)
for at in (56, 64):
    e[at:at + 8] = struct.pack('<Q', 164)
e[212:216] = struct.pack('<I', 164)
e[10:12] = struct.pack('<H', 364)
put(k * BS, retag(e))
F.close()
PY
'''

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
    ('vatfe', 0, 2, 266),
    ('vatfe', 27, 1, 248),
    ('vatfe', 34, 2, ('mask', 7, 3)),
    ('vatfe', 56, 8, 164),
    ('vatfe', 64, 8, 164),
    ('vatfe', 212, 4, 164),
    *sealed('vatfe'),
    ('vat', 0, 2, 156),
    ('vat', 2, 2, 4),
    ('vat', 152, 4, 0),
    ('fe:/', 0, 2, 266),
]

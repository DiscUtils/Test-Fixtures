CASE = 'UDF-VAT-035'; ROUTE = 0
# base UDF-VAT-004 route 0; HOST shifts the two entries up by 32 bytes before the edits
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
e[368 + 32:376 + 32] = bytes(e[368:376])
put(k * BS, e)
F.close()
PY
'''
EDITS = [
    {'structure': 'VAT entries of the VAT file entry', 'field': 'regid at the start of the table data', 'offset': 368, 'size': 32, 'value': b'\x00*Microsoft Windows\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00', 'at': 'vat'},
    {'structure': 'VAT file entry', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 192, 'at': 'vat'},
    {'structure': 'VAT file entry', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 192, 'at': 'vat'},
    {'structure': 'VAT file entry', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 192, 'at': 'vat'},
    {'structure': 'VAT file entry', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 392, 'at': 'vat'},
]
CHECKSUM = 'recompute'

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
    # the anchor's tag identifier when the condition holds (the file set cannot be found: every entry is 8 off)
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def whole(b):
    return b[4] == cks(b) and u(b, 8, 2) == crc(b[16:16 + u(b, 10, 2)])
CHECKS = [
    ('vatfe', 0, 2, 266),
    ('vatfe', 27, 1, 248),
    ('vatfe', 34, 2, ('mask', 7, 3)),
    ('vatfe', 56, 8, 192),
    ('vatfe', 64, 8, 192),
    ('vatfe', 212, 4, 192),
    *sealed('vatfe'),
    ('vat', 0, 2, 152),
    ('vat', 2, 2, 0),
    ('vat', 152, 32, b'\x00*Microsoft Windows\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00'),
    ('vat', 152, 4, 0x694d2a00),
    holds(lambda i: len(i.vatdata()) == 152 + 32 + 8),
]

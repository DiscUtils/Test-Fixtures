CASE = 'UDF-VAL-VAT-010'; ROUTE = 0
# base: a VAT volume at --blocksize=2048; HOST moves the VAT data from 396 to 176 (its bytes come from the image)
HOST = r'''
# the file is not pre-created: it ends at the VAT file entry
$MKUDFFS --blocksize=2048 --vat --udfrev=0x0150 img.img 4096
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
n = next(n for n in range(F.seek(0, 2) // BS - 1, 256, -1) if u(blk(n), 0, 2) == 261 and blk(n)[27] == 0)
e = blk(n)
assert u(e, 168) == 220 and u(e, 172) == 44 and u(e, 10, 2) == 424
e[176:2048] = bytes(e[396:2048]) + bytes(220)
e[168:172] = bytes(4); e[10:12] = struct.pack('<H', 204)      # a readable VAT again, or the editor does not find it
put(n * BS, retag(e))
F.close()
PY
'''
EDITS = [
    {'structure': 'sector of the VAT file entry', 'field': 'lengthExtendedAttr', 'offset': 168, 'size': 4, 'value': 0, 'at': 'vat'},
    {'structure': 'sector of the VAT file entry', 'field': 'fileLinkCount', 'offset': 48, 'size': 2, 'value': 0, 'at': 'vat'},
    {'structure': 'sector of the VAT file entry', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 204, 'at': 'vat'},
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
    # reads the tag identifier of the file set descriptor (256) and expects it only when the condition holds
    return ('fsd', 0, 2, lambda i: 256 if cond(i) else 0)
def whole(b):
    return b[4] == cks(b) and u(b, 8, 2) == crc(b[16:16 + u(b, 10, 2)])
CHECKS = [
    ('vatfe', 0, 2, 261),
    ('vatfe', 27, 1, 0),
    ('vatfe', 34, 2, ('mask', 7, 3)),
    ('vatfe', 48, 2, 0),
    ('vatfe', 168, 4, 0),
    ('vatfe', 64, 8, 0),
    ('vatfe', 10, 2, 204),
    ('vatfe', 172, 4, 44),
    ('vatfe', 56, 8, 44),
    ('vatfe', 56, 8, lambda i: (len(i.vatentries()) // 4 + 9) * 4),
    ('vat', -35, 22, b'*UDF Virtual Alloc Tbl'),
    ('vatfe', 220, 1828, bytes(1828)),
    ('fe:/', 0, 2, 261),
    *sealed('vatfe'),
]

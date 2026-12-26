# base chain UDF-VAT-036 <- UDF-VAT-018 <- mkudffs (VAT-018 route 0, its field edit), 2048 blocks of 2048.
# HOST makes the edits of VAT-018 (values from the base), of VAT-036 and of this case in that order; file data, no CRC.
# DOUBT the record's how calls the base a makefs image; VAT-018's first route (mkudffs field edit) is the one built
CASE = 'UDF-VAT-270'; ROUTE = 0
HOST = r'''
# the image file is not pre-created: mkudffs makes it, so that it ends where mkudffs last wrote
$MKUDFFS --media-type=cdr --udfrev=0x0150 --blocksize=2048 --minblocks=2048 img.img 2048
python3 - <<'EOF'
import struct
d = bytearray(open('img.img', 'rb').read())
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def u(o, n=4):
    return int.from_bytes(d[o:o + n], 'little')
def tagok(o):
    return u(o, 2) != 0 and (sum(d[o:o + 16]) - d[o + 4]) & 0xFF == d[o + 4]
def cksum(o):
    d[o + 4] = 0
    d[o + 4] = sum(d[o:o + 16]) & 0xFF
def retag(o):
    struct.pack_into('<H', d, o + 8, crc(d[o + 16:o + 16 + u(o + 10, 2)]))
    cksum(o)
BS = next(u(o + 212) for o in range(0, len(d), 512) if u(o, 2) == 6 and tagok(o))
def blocks(ident):
    return [o for o in range(0, len(d), BS) if u(o, 2) == ident and tagok(o)]
def fe(ident, ftype=5):
    f = [o for o in blocks(ident) if d[o + 27] == ftype]
    assert len(f) == 1, 'file entries %d of type %d: %d' % (ident, ftype, len(f))
    return f[0]
def pstart():
    return u(blocks(5)[0] + 188)
def eahd(h, version, serial, loc, impl, app):
    struct.pack_into('<HHBBHHHI', d, h, 262, version, 0, 0, serial, 0, 8, loc)
    struct.pack_into('<II', d, h + 16, impl, app)
    retag(h)
def vatfe():
    return max(o for o in blocks(261) + blocks(266) if d[o + 27] in (0, 248))
o = vatfe()
L = o // BS
assert u(o, 2) == 261 and u(o + 168) == 220 and u(o + 56, 8) == 44, 'base VAT entry: L_EA 220, informationLength 44'
data = (L - 1) * BS
assert d[data:data + BS] == bytes(BS), 'block V-1 is used'
d[data:data + 44] = d[o + 396:o + 440]
struct.pack_into('<H', d, o + 34, u(o + 34, 2) & ~7 | 1)
struct.pack_into('<Q', d, o + 64, 1)
struct.pack_into('<I', d, o + 172, 16)
struct.pack_into('<IIH6x', d, o + 396, 44, L - 1 - pstart(), 0)
d[o + 412:o + 440] = bytes(28)
struct.pack_into('<H', d, o + 10, 396)
retag(o)
t = data + 44 - 36                        # the trailer
d[t + 24:t + 26] = bytes([0x01, 0x50])    # this case: UDFRevision as bytes 01 50
open('img.img', 'wb').write(d)
EOF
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
CHECKS = [('vatfe', 0, 2, 261), ('vatfe', 27, 1, 0), ('vatfe', 34, 2, ('mask', 7, 1)), ('vatfe', 56, 8, 44),
    ('vatfe', 396, 4, 44), ('vatfe', 172, 4, 16),
    ('vat', -36 + 1, 22, b'*UDF Virtual Alloc Tbl'), ('vat', -36 + 24, 2, b'\x01\x50'),
    ('vat', -36 + 26, 1, 4), ('vat', -36 + 27, 1, 5), ('vat', -4, 4, 0xFFFFFFFF)] + tagged('vatfe')

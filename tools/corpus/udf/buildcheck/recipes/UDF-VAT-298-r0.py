# base UDF-VAT-004; --blocksize=512 is the record's block size. Every value depends on the base, so HOST makes
# all the edits (raw bytes at the record's offsets)
CASE = 'UDF-VAT-298'; ROUTE = 0
HOST = r'''
$MKUDFFS --vat --udfrev=0x0201 --blocksize=512 img.img 4096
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
assert u(o, 2) == 266 and d[o + 27] == 248 and u(o + 208) == 0 and 240 + u(o + 56, 8) <= BS, 'base VAT entry'
d[o + 240:o + 512] = bytes(d[o + 216:o + 488])
eahd(o + 216, u(o + 2, 2), u(o + 6, 2), u(o + 12), 24, 24)
struct.pack_into('<I', d, o + 208, 24)
struct.pack_into('<H', d, o + 10, u(o + 10, 2) + 24)
retag(o)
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
CHECKS = [('lvd', 212, 4, 512), ('vatfe', 0, 2, 266), ('vatfe', 27, 1, 248), ('vatfe', 34, 2, ('mask', 7, 3)),
    ('vatfe', 208, 4, 24), ('vatfe', 216, 2, 262), ('vatfe', 218, 2, lambda i: le(i.vatfe(), 2, 2)),
    ('vatfe', 222, 2, lambda i: le(i.vatfe(), 6, 2)), ('vatfe', 226, 2, 8), ('vatfe', 228, 4, lambda i: le(i.vatfe(), 12)),
    ('vatfe', 232, 4, 24), ('vatfe', 236, 4, 24), ('vatfe', 240, 2, 152), ('vat', 132, 4, 0xFFFFFFFF),
    ('vatfe', 212, 4, lambda i: le(i.vatfe(), 56, 8)), ('vatfe', 10, 2, lambda i: 200 + 24 + le(i.vatfe(), 212))]
CHECKS += tagged('vatfe') + tagged('vatfe', 216)

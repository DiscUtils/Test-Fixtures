# base: fresh image of mkudffs defaults. The block (last of partition 0) depends on the base: HOST writes it, the editor
# then recomputes the tag
CASE = 'UDF-FSD-004'; ROUTE = 0
HOST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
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
f = blocks(256)
assert len(f) == 1, 'file set descriptors: %d' % len(f)
struct.pack_into('<I', d, f[0] + 452, u(blocks(5)[0] + 192) - 1)
retag(f[0])      # or the editor does not find it
open('img.img', 'wb').write(d)
EOF
'''
EDITS = [
    {'structure': 'fileSetDesc', 'field': 'nextExt.extLength', 'offset': 448, 'size': 4, 'value': 512, 'at': 'fsd'},
    {'structure': 'fileSetDesc', 'field': 'nextExt.extLocation.partitionReferenceNum', 'offset': 456, 'size': 2, 'value': 0, 'at': 'fsd'},
]
CHECKSUM = 'recompute'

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
CHECKS = [('fsd', 448, 4, 512), ('fsd', 452, 4, lambda i: le(i.get('pd'), 192) - 1), ('fsd', 456, 2, 0), ('fsd', 458, 6, bytes(6)),
    ('fsd', 28, 2, 3), ('fsd', 30, 2, 3), ('fsd', 32, 4, 1), ('fsd', 36, 4, 1)] + tagged('fsd')

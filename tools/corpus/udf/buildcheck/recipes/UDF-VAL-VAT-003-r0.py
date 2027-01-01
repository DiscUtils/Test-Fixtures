# base UDF-BASE-018; k = 1 of the variants; --minblocks=1024 (chosen) leaves unused blocks before the VAT entry.
# HOST does the file actions and the edit (the tag location depends on the base)
CASE = 'UDF-VAL-VAT-003'; ROUTE = 0
HOST = r'''
# the image file is not pre-created: mkudffs makes it, so that it ends where mkudffs last wrote
$MKUDFFS --vat --udfrev=0x0201 --blocksize=2048 --minblocks=1024 img.img 4096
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
L = len(d) // BS - 1
o = L * BS
assert vatfe() == o, 'the VAT file entry is not the last block'
assert d[o - 3 * BS:o] == bytes(3 * BS), 'blocks L-3..L-1 are used'
n = o - BS
d[n:n + BS] = d[o:o + BS]
d[o:o + BS] = bytes(BS)
struct.pack_into('<I', d, n + 12, L - 1 - pstart())
cksum(n)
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
CHECKS = [('lvd', 268, 4, 2), ('pmap:1', 5, 22, b'*UDF Virtual Partition'), ('vatfe', 27, 1, 248), ('vatfe', 34, 2, ('mask', 7, 3)), ('lvd', 212, 4, 2048),
    ('vatfe', 12, 4, lambda i: i.nblocks - 2 - le(i.get('pd'), 188)),
    holds(lambda i: i.vatfe() == i.block(i.nblocks - 2)),
    holds(lambda i: i.block(i.nblocks - 1) == bytes(i.bs)),
    holds(lambda i: i.block(i.nblocks - 4, 2) == bytes(2 * i.bs))]
CHECKS += tagged('vatfe')

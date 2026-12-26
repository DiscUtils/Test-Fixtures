CASE = 'UDF-FID-003'; ROUTE = 0
# base built in HOST by the base case's driver steps (mounted on a local folder m): EDITS need HOST
HOST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
mkdir m; mount -t udf -o loop img.img m
mkdir m/dir1; sync; umount m
python3 - <<'EOF'
import struct
d = bytearray(open('img.img', 'rb').read())
BS = 512
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def retag(o):
    n = struct.unpack_from('<H', d, o + 10)[0]
    struct.pack_into('<H', d, o + 8, crc(d[o + 16:o + 16 + n]))
    d[o + 4] = 0
    d[o + 4] = sum(d[o:o + 16]) & 0xFF
def tagok(o):
    return (sum(d[o:o + 16]) - d[o + 4]) & 0xFF == d[o + 4]
def blocks(ident):
    return [o for o in range(0, len(d), BS) if d[o:o + 2] == struct.pack('<H', ident) and tagok(o)]
def regfe():
    f = [o for o in blocks(261) if d[o + 27] == 5]
    assert len(f) == 1, 'regular file entries: %d' % len(f)
    return f[0]
def eahd(o, impl, app):
    # extendedAttrHeaderDesc at FE byte 176 of the FE at byte o (CRC over its bytes 16-23)
    h = o + 176
    struct.pack_into('<HHBBHHHI', d, h, 262, struct.unpack_from('<H', d, o + 2)[0], 0, 0,
                     struct.unpack_from('<H', d, o + 6)[0], 0, 8, struct.unpack_from('<I', d, o + 12)[0])
    struct.pack_into('<II', d, h + 16, impl, app)
    retag(h)
def save():
    open('img.img', 'wb').write(d)
def fids(o):
    base = 216 if struct.unpack_from('<H', d, o)[0] == 266 else 176
    lea, lad = struct.unpack_from('<II', d, o + base - 8)
    p, end = o + base + lea, o + base + lea + lad
    while p + 38 <= end:
        lfi, liu = d[p + 19], struct.unpack_from('<H', d, p + 36)[0]
        yield p, bytes(d[p + 38 + liu:p + 38 + liu + lfi])
        p += (38 + liu + lfi + 3) & ~3
def dirs():
    return [o for o in blocks(261) + blocks(266) if d[o + 27] == 4 and d[o + 34] & 7 == 3]

# the parent FID is the first entry of the root; its CRC and checksum are recomputed here (the editor retags the FE only)
lbn = struct.unpack_from('<I', d, blocks(256)[0] + 404)[0]
o = [x for x in dirs() if struct.unpack_from('<I', d, x + 12)[0] == lbn]
assert len(o) == 1 and struct.unpack_from('<H', d, o[0])[0] == 266 and d[o[0] + 208:o[0] + 212] == bytes(4), 'root EFE with L_EA 0'
p, name = next(fids(o[0]))
assert p == o[0] + 216 and name == b''
d[p + 18] = 0x08
retag(p)
save()
EOF
'''
EDITS = [
    {'structure': 'fileIdentDesc of the parent entry (FE offset 216 + 18)', 'field': 'fileCharacteristics', 'offset': 234, 'size': 1, 'value': 8, 'at': 'path:/'},
]
CHECKSUM = 'recompute'

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def tagged(loc, base=0, img=''):
    """tag checksum and CRC of the descriptor at byte `base` of the locator's structure are right"""
    def sub(i):
        return i.get(loc)[base:]
    return [(img + loc, base + 8, 2, lambda i: crc(sub(i)[16:16 + int.from_bytes(sub(i)[10:12], 'little')])),
            (img + loc, base + 4, 1, lambda i: (sum(sub(i)[:4]) + sum(sub(i)[5:16])) & 0xFF)]
def le(b, o, n):
    return int.from_bytes(b[o:o + n], 'little')
CHECKS = [('fid:/', 18, 1, 0x08), ('fid:/', 19, 1, 0), ('fidpos:/', 0, 8, 0),
          ('fid:/', 24, 4, lambda i: le(i.fsd(), 404, 4))]                  # still points at the root
CHECKS += tagged('fid:/') + tagged('fe:/')

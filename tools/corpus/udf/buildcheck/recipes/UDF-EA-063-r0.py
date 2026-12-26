CASE = 'UDF-EA-063'; ROUTE = 0
# base built in HOST by the base case's driver steps (mounted on a local folder m): EDITS need HOST
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 img.img
mkdir m; mount -t udf -o loop,rw,shortad img.img m
head -c 1536 /dev/zero | tr '\0' A >m/f; sync; umount m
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
o = regfe()
assert struct.unpack_from('<II', d, o + 168) == (0, 8), 'base FE: L_EA 0, L_AD 8'
d[o + 200:o + 208] = d[o + 176:o + 184]
eahd(o, 24, 24)
struct.pack_into('<I', d, o + 168, 24)
struct.pack_into('<H', d, o + 10, 192)
retag(o)
save()
EOF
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
# move short_ad from FE offset 200 to 248 before the new EA bytes overwrite it (values read from the base);
# EAHD tag CRC and checksum computed for the new locations, which EDITS then write
o = regfe()
ad = bytes(d[o + 200:o + 208])
d[o + 248:o + 256] = ad
eahd(o, 36, 60)
save()
EOF
'''
EDITS = [
    {'structure': 'fileEntry of path /f', 'field': 'lengthExtendedAttr', 'offset': 168, 'size': 4, 'value': 72, 'at': 'path:/f'},
    {'structure': 'extendedAttrHeaderDesc of path /f (FE byte 176)', 'field': 'impAttrLocation', 'offset': 192, 'size': 4, 'value': 36, 'at': 'path:/f'},
    {'structure': 'extendedAttrHeaderDesc of path /f (FE byte 176)', 'field': 'appAttrLocation', 'offset': 196, 'size': 4, 'value': 60, 'at': 'path:/f'},
    {'structure': 'genericFormat of path /f (attribute 1 at EA-space offset 24)', 'field': 'attrType', 'offset': 200, 'size': 4, 'value': 0x7FF, 'at': 'path:/f'},
    {'structure': 'genericFormat of path /f (attribute 1 at EA-space offset 24)', 'field': 'attrSubtype', 'offset': 204, 'size': 1, 'value': 1, 'at': 'path:/f'},
    {'structure': 'genericFormat of path /f (attribute 1 at EA-space offset 24)', 'field': 'reserved', 'offset': 205, 'size': 3, 'value': bytes.fromhex('000000'), 'at': 'path:/f'},
    {'structure': 'genericFormat of path /f (attribute 1 at EA-space offset 24)', 'field': 'attrLength', 'offset': 208, 'size': 4, 'value': 12, 'at': 'path:/f'},
    {'structure': 'genericFormat of path /f (attribute 2 at EA-space offset 36)', 'field': 'attrType', 'offset': 212, 'size': 4, 'value': 0x800, 'at': 'path:/f'},
    {'structure': 'genericFormat of path /f (attribute 2 at EA-space offset 36)', 'field': 'attrSubtype', 'offset': 216, 'size': 1, 'value': 1, 'at': 'path:/f'},
    {'structure': 'genericFormat of path /f (attribute 2 at EA-space offset 36)', 'field': 'attrLength', 'offset': 220, 'size': 4, 'value': 12, 'at': 'path:/f'},
    {'structure': 'genericFormat of path /f (attribute 3 at EA-space offset 48)', 'field': 'attrType', 'offset': 224, 'size': 4, 'value': 0xFFFF, 'at': 'path:/f'},
    {'structure': 'genericFormat of path /f (attribute 3 at EA-space offset 48)', 'field': 'attrSubtype', 'offset': 228, 'size': 1, 'value': 1, 'at': 'path:/f'},
    {'structure': 'genericFormat of path /f (attribute 3 at EA-space offset 48)', 'field': 'attrLength', 'offset': 232, 'size': 4, 'value': 12, 'at': 'path:/f'},
    {'structure': 'genericFormat of path /f (attribute 4 at EA-space offset 60)', 'field': 'attrType', 'offset': 236, 'size': 4, 'value': 0x10000, 'at': 'path:/f'},
    {'structure': 'genericFormat of path /f (attribute 4 at EA-space offset 60)', 'field': 'attrSubtype', 'offset': 240, 'size': 1, 'value': 1, 'at': 'path:/f'},
    {'structure': 'genericFormat of path /f (attribute 4 at EA-space offset 60)', 'field': 'attrLength', 'offset': 244, 'size': 4, 'value': 12, 'at': 'path:/f'},
    {'structure': 'fileEntry of path /f', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 240, 'at': 'path:/f'},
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
CHECKS = [('fe:/f', 0, 2, 261), ('fe:/f', 168, 4, 72), ('fe:/f', 172, 4, 8), ('fe:/f', 10, 2, 240),
          ('fe:/f', 176, 2, 262), ('fe:/f', 192, 4, 36), ('fe:/f', 196, 4, 60),
          ('fe:/f', 34, 2, ('mask', 7, 0)), ('fe:/f', 56, 8, 1536), ('data:/f', 0, 1536, b'A' * 1536),
          ('fe:/f', 248, 4, 1536),                  # the short_ad sits at its new offset
          ('fe:/f', 188, 4, lambda i: le(i.get('fe:/f'), 12, 4))]     # EAHD tagLocation = the FE's block
CHECKS += tagged('fe:/f') + tagged('fe:/f', 176)
CHECKS += [('fe:/f', 200, 4, 2047), ('fe:/f', 204, 1, 1), ('fe:/f', 205, 3, bytes(3)), ('fe:/f', 208, 4, 12)]
CHECKS += [('fe:/f', 212, 4, 2048), ('fe:/f', 216, 1, 1), ('fe:/f', 217, 3, bytes(3)), ('fe:/f', 220, 4, 12)]
CHECKS += [('fe:/f', 224, 4, 65535), ('fe:/f', 228, 1, 1), ('fe:/f', 229, 3, bytes(3)), ('fe:/f', 232, 4, 12)]
CHECKS += [('fe:/f', 236, 4, 65536), ('fe:/f', 240, 1, 1), ('fe:/f', 241, 3, bytes(3)), ('fe:/f', 244, 4, 12)]

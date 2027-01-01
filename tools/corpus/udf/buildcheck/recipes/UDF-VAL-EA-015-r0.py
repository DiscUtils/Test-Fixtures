CASE = 'UDF-VAL-EA-015'; ROUTE = 0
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
# move short_ad from FE offset 200 to 202 before the new EA bytes overwrite it (values read from the base);
# EAHD tag CRC and checksum computed for the new locations, which EDITS then write
o = regfe()
ad = bytes(d[o + 200:o + 208])
d[o + 202:o + 210] = ad
eahd(o, 26, 26)
save()
EOF
'''
EDITS = [
    {'structure': 'fileEntry of path /f', 'field': 'lengthExtendedAttr', 'offset': 168, 'size': 4, 'value': 26, 'at': 'path:/f'},
    {'structure': 'extendedAttrHeaderDesc of path /f (FE byte 176)', 'field': 'impAttrLocation', 'offset': 192, 'size': 4, 'value': 26, 'at': 'path:/f'},
    {'structure': 'extendedAttrHeaderDesc of path /f (FE byte 176)', 'field': 'appAttrLocation', 'offset': 196, 'size': 4, 'value': 26, 'at': 'path:/f'},
    {'structure': 'extended attributes of path /f', 'field': 'the two bytes after the EA header', 'offset': 200, 'size': 2, 'value': bytes.fromhex('0000'), 'at': 'path:/f'},
    {'structure': 'fileEntry of path /f', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 194, 'at': 'path:/f'},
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
CHECKS = [('fe:/f', 0, 2, 261), ('fe:/f', 168, 4, 26), ('fe:/f', 172, 4, 8), ('fe:/f', 10, 2, 194),
          ('fe:/f', 176, 2, 262), ('fe:/f', 192, 4, 26), ('fe:/f', 196, 4, 26),
          ('fe:/f', 34, 2, ('mask', 7, 0)), ('fe:/f', 56, 8, 1536), ('data:/f', 0, 1536, b'A' * 1536),
          ('fe:/f', 202, 4, 1536),                  # the short_ad sits at its new offset
          ('fe:/f', 188, 4, lambda i: le(i.get('fe:/f'), 12, 4))]     # EAHD tagLocation = the FE's block
CHECKS += tagged('fe:/f') + tagged('fe:/f', 176)
CHECKS += [('fe:/f', 200, 2, bytes(2)), ('fe:/f', 168, 4, lambda i: 26 if le(i.get('fe:/f'), 168, 4) % 4 else 0)]

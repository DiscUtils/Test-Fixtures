CASE = 'UDF-FE-002'; ROUTE = 0
# base built in HOST by the base case's driver steps (mounted on a local folder m): EDITS need HOST
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --udfrev=0x0150 img.img
mkdir m; mount -t udf -o loop,rw,shortad img.img m
head -c 2000 /dev/zero | tr '\0' A >m/f1; sync; umount m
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
# short_ad copied to AD-area offset 24 (FE 200), then the EAHD at FE 176 (both values from the base)
o = regfe()
assert struct.unpack_from('<II', d, o + 168) == (0, 8)
d[o + 200:o + 208] = d[o + 176:o + 184]
eahd(o, 24, 24)
save()
EOF
'''
EDITS = [
    {'structure': 'fileEntry of path /f1', 'field': 'lengthExtendedAttr', 'offset': 168, 'size': 4, 'value': 24, 'at': 'path:/f1'},
    {'structure': 'extendedAttrHeaderDesc of path /f1', 'field': 'impAttrLocation', 'offset': 192, 'size': 4, 'value': 24, 'at': 'path:/f1'},
    {'structure': 'extendedAttrHeaderDesc of path /f1', 'field': 'appAttrLocation', 'offset': 196, 'size': 4, 'value': 24, 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 192, 'at': 'path:/f1'},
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
CHECKS = [('fe:/f1', 168, 4, 24), ('fe:/f1', 172, 4, 8), ('fe:/f1', 10, 2, 192), ('fe:/f1', 176, 2, 262),
          ('fe:/f1', 192, 4, 24), ('fe:/f1', 196, 4, 24), ('fe:/f1', 200, 4, 2000), ('fe:/f1', 56, 8, 2000),
          ('fe:/f1', 188, 4, lambda i: le(i.get('fe:/f1'), 12, 4)), ('nads:/f1', 0, 4, 1), ('fe:/f1', 0, 2, 261), ('fe:/f1', 34, 2, ('mask', 7, 0)), ('data:/f1', 0, 2000, b'A' * 2000)]
CHECKS += tagged('fe:/f1') + tagged('fe:/f1', 176)
# the header's own fields, as the record's hex has them
CHECKS += [('fe:/f1', 178, 2, 2), ('fe:/f1', 181, 1, 0), ('fe:/f1', 182, 2, lambda i: le(i.get('fe:/f1'), 6, 2)),
           ('fe:/f1', 184, 2, 0xBD0A), ('fe:/f1', 186, 2, 8)]

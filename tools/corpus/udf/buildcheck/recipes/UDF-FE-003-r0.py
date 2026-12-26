CASE = 'UDF-FE-003'; ROUTE = 0
# base built in HOST by the base case's driver steps (mounted on a local folder m): EDITS need HOST
# DOUBT the record puts a bare EA header at extendedAttrICB, not an extended attribute file entry (its own notes)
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
# block 800 of partition 0: zeroed, serial number copied from /f1's entry; bitmap bit and free count changed
# (values read from the base); the editor writes the header and computes its CRC and checksum
pd = blocks(5)[0]
start = struct.unpack_from('<I', d, pd + 188)[0]
sbd = (start + struct.unpack_from('<I', d, pd + 68)[0]) * BS
h = (start + 800) * BS
assert d[sbd + 24 + 100] & 1, 'block 800 is not free'
d[h:h + BS] = bytes(BS)
d[h + 6:h + 8] = d[regfe() + 6:regfe() + 8]
d[sbd + 24 + 100] &= 0xFE
lvd = blocks(6)[0]
length, loc = struct.unpack_from('<II', d, lvd + 432)
lvid = [o for o in blocks(9) if loc * BS <= o < loc * BS + length][-1]
n = struct.unpack_from('<I', d, lvid + 80)[0]
struct.pack_into('<I', d, lvid + 80, n - 1)
retag(lvid)
save()
EOF
'''
EDITS = [
    {'structure': 'fileEntry of path /f1', 'field': 'extendedAttrICB.extLength', 'offset': 112, 'size': 4, 'value': 0x200, 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1', 'field': 'extendedAttrICB.extLocation.logicalBlockNum', 'offset': 116, 'size': 4, 'value': 0x320, 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1', 'field': 'extendedAttrICB.extLocation.partitionReferenceNum', 'offset': 120, 'size': 2, 'value': 0, 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1', 'field': 'extendedAttrICB.impUse', 'offset': 122, 'size': 6, 'value': bytes.fromhex('000000000000'), 'at': 'path:/f1'},
    {'structure': 'extendedAttrHeaderDesc (block 800 of partition 0)', 'field': 'descTag.tagIdent', 'offset': 0, 'size': 2, 'value': 0x106, 'at': 'lb:0:800'},
    {'structure': 'extendedAttrHeaderDesc (block 800 of partition 0)', 'field': 'descTag.descVersion', 'offset': 2, 'size': 2, 'value': 2, 'at': 'lb:0:800'},
    {'structure': 'extendedAttrHeaderDesc (block 800 of partition 0)', 'field': 'descTag.reserved', 'offset': 5, 'size': 1, 'value': 0, 'at': 'lb:0:800'},
    {'structure': 'extendedAttrHeaderDesc (block 800 of partition 0)', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 8, 'at': 'lb:0:800'},
    {'structure': 'extendedAttrHeaderDesc (block 800 of partition 0)', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 0x320, 'at': 'lb:0:800'},
    {'structure': 'extendedAttrHeaderDesc (block 800 of partition 0)', 'field': 'impAttrLocation', 'offset': 16, 'size': 4, 'value': 0xFFFFFFFF, 'at': 'lb:0:800'},
    {'structure': 'extendedAttrHeaderDesc (block 800 of partition 0)', 'field': 'appAttrLocation', 'offset': 20, 'size': 4, 'value': 0xFFFFFFFF, 'at': 'lb:0:800'},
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
def ea(i):
    return i.pblock(0, 800)
def bit800(i):
    p = i.get('pd')
    return i.block(le(p, 188, 4) + le(p, 68, 4))[124] & 1
def holds(f):
    return ('avdp', 0, 2, lambda i: 2 if f(i) else 0)        # avdp bytes 0-1 are 2: the claim f holds
CHECKS = [('fe:/f1', 112, 4, 512), ('fe:/f1', 116, 4, 800), ('fe:/f1', 120, 2, 0), ('fe:/f1', 122, 6, bytes(6)),
          holds(lambda i: (le(ea(i), 0, 2), le(ea(i), 2, 2)) == (262, 2)),
          holds(lambda i: ea(i)[6:8] == i.get('fe:/f1')[6:8]),
          holds(lambda i: (le(ea(i), 10, 2), le(ea(i), 12, 4)) == (8, 800)),
          holds(lambda i: ea(i)[16:24] == b'\xff' * 8),
          holds(lambda i: le(ea(i), 8, 2) == crc(ea(i)[16:24])),
          holds(lambda i: ea(i)[4] == (sum(ea(i)[:4]) + sum(ea(i)[5:16])) & 0xFF),
          holds(lambda i: bit800(i) == 0),
          ('fe:/f1', 0, 2, 261), ('fe:/f1', 34, 2, ('mask', 7, 0)), ('data:/f1', 0, 2000, b'A' * 2000)]
CHECKS += tagged('fe:/f1') + tagged('lvid')
# NOT CHECKED the free count is one less than in the base (no unedited copy kept)
